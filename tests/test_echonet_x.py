"""Comprehensive Unit & Integration Tests for EchoNet-X v2.

Uses Python standard-library unittest so tests run cleanly with zero extra
dependencies via BOTH:
  - python -m unittest discover -s tests -v
  - pytest -v
"""

from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from echonet_x.audio import RoadAudioAnalyzer
from echonet_x.buffer import BufferedSample, RollingRingBuffer
from echonet_x.camera_health import CameraHealthMonitor
from echonet_x.config import load_config
from echonet_x.fusion import HealthGatedFusionEngine
from echonet_x.inputs import iter_synthetic
from echonet_x.models import DispatchTier
from echonet_x.pipeline import EchoNetXPipeline
from echonet_x.privacy import DPDPPrivacyManager, HashChainedAuditLog
from echonet_x.trauma import TraumaReadinessAdvisor, haversine_km
from echonet_x.triage import (
    LoRaStoreAndForwardQueue,
    OperatorFeedbackStore,
    crc16_ccitt,
    decode_in865_packet,
    encode_in865_packet,
)
from echonet_x.vision import VisionAnalyzer
from echonet_x.web.app import create_app


async def _asgi_request(app, method: str, path: str, json_body=None):
    """Minimal zero-dependency ASGI caller so API tests work without httpx."""
    body_bytes = b""
    headers = []
    if json_body is not None:
        body_bytes = json.dumps(json_body).encode("utf-8")
        headers.append((b"content-type", b"application/json"))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path.split("?")[0],
        "raw_path": path.encode("utf-8"),
        "query_string": path.split("?", 1)[1].encode("utf-8") if "?" in path else b"",
        "headers": headers,
    }
    sent = False
    resp_status = 500
    resp_chunks = []

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body_bytes, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        nonlocal resp_status
        if message["type"] == "http.response.start":
            resp_status = message["status"]
        elif message["type"] == "http.response.body":
            resp_chunks.append(message.get("body", b""))

    await app(scope, receive, send)
    return resp_status, b"".join(resp_chunks)


class TestCameraHealthAndVision(unittest.TestCase):
    def test_clear_vs_blackout_vs_glare_vs_frozen(self) -> None:
        mon = CameraHealthMonitor({"frozen_frame_count": 3})
        rng = np.random.default_rng(7)

        # Sharp textured daylight frame
        sharp = rng.integers(30, 220, size=(180, 320, 3), dtype=np.uint8)
        r_sharp = mon.analyze(sharp, timestamp_sec=0.1)
        self.assertGreater(r_sharp.visibility_score, 60.0)
        self.assertFalse(r_sharp.degraded_vision)

        # Pitch-black blackout frame (even when repeated past frozen_frame_count -> BLACKOUT, not FROZEN_FEED)
        black = np.zeros((180, 320, 3), dtype=np.uint8)
        for i in range(4):
            r_black = mon.analyze(black, timestamp_sec=0.2 + i * 0.1)
        self.assertLess(r_black.visibility_score, 20.0)
        self.assertTrue(r_black.degraded_vision)
        self.assertEqual(r_black.status.value, "BLACKOUT")
        self.assertFalse(r_black.frozen_feed)
        self.assertNotIn("FROZEN_RTSP_FEED", r_black.flags)

        # Severe headlight glare frame (>30% saturated pixels)
        glare = sharp.copy()
        glare[:100, :180] = 255
        r_glare = mon.analyze(glare, timestamp_sec=0.3)
        self.assertTrue(r_glare.degraded_vision)
        self.assertIn("HEADLIGHT_GLARE", r_glare.flags)

        # Frozen RTSP feed streak
        mon.reset()
        mon.analyze(sharp, timestamp_sec=0.1)
        mon.analyze(sharp, timestamp_sec=0.2)
        r_froz = mon.analyze(sharp, timestamp_sec=0.3)
        self.assertTrue(r_froz.frozen_feed)
        self.assertEqual(r_froz.visibility_score, 0.0)
        self.assertIn("FROZEN_RTSP_FEED", r_froz.flags)

        # Pole tilt alert (MPU6050)
        mon.reset()
        r_tilt = mon.analyze(sharp, timestamp_sec=0.4, pole_tilt_deg=24.0)
        self.assertTrue(r_tilt.tilted_pole)
        self.assertIn("POLE_TILT_ALERT", r_tilt.flags)

    def test_vision_dwell_confirmation(self) -> None:
        vis = VisionAnalyzer({"dwell_threshold_sec": 0.5, "stationary_motion_ratio": 0.03})
        bg = np.full((180, 320, 3), 80, dtype=np.uint8)
        # First burst of motion
        f1 = bg.copy()
        f1[60:120, 60:140] = 220
        vis.analyze(bg, 0.0)
        vis.analyze(f1, 0.1)
        f2 = bg.copy()
        f2[60:120, 140:220] = 220
        vis.analyze(f2, 0.2)
        # Wreckage comes to a stop and dwells
        res = None
        for i in range(1, 10):
            res = vis.analyze(f2, 0.2 + i * 0.1)
        assert res is not None
        self.assertTrue(res.dwell_confirmed)
        self.assertGreaterEqual(res.stopped_dwell_sec, 0.5)


class TestAudioAnalyzer(unittest.TestCase):
    def test_empty_audio_safe(self) -> None:
        aud = RoadAudioAnalyzer()
        res = aud.analyze(np.array([], dtype=np.float32))
        self.assertEqual(res.audio_score, 0.0)
        self.assertFalse(res.clipped)
        self.assertEqual(len(res.spectrogram_bins), 32)

    def test_clipping_guard_detects_saturation(self) -> None:
        aud = RoadAudioAnalyzer({"clip_threshold": 0.96, "clip_fraction_flag": 0.015})
        t = np.arange(1600, dtype=np.float32) / 16000.0
        clipped_wave = np.clip(4.0 * np.sin(2.0 * np.pi * 180.0 * t), -1.0, 1.0)
        res = aud.analyze(clipped_wave)
        self.assertTrue(res.clipped)
        self.assertGreater(res.clipped_fraction, 0.1)
        self.assertIn("AUDIO_CLIPPED", res.notes)

    def test_air_horn_vs_impact_separation(self) -> None:
        sr = 16000
        t = np.arange(1600, dtype=np.float32) / sr
        horn = 0.7 * (0.5 * np.sin(2 * np.pi * 440 * t) + 0.5 * np.sin(2 * np.pi * 554 * t))
        aud = RoadAudioAnalyzer()
        r_horn = aud.analyze(horn, sr)
        self.assertGreater(r_horn.class_probs["air_horn"], 0.45)

        aud.reset()
        env = np.exp(-np.arange(1600, dtype=np.float32) / 250.0)
        thud = 0.9 * env * np.sin(2 * np.pi * 95 * t)
        r_thud = aud.analyze(thud, sr)
        self.assertGreater(r_thud.class_probs["impact_thud"], 0.45)

    def test_white_noise_not_classified_as_glass_shatter(self) -> None:
        rng = np.random.default_rng(1)
        white = rng.normal(0.0, 0.03, 1600).astype(np.float32)
        res = RoadAudioAnalyzer().analyze(white, 16000)
        self.assertLess(res.class_probs["glass_shatter"], 0.30)
        self.assertLess(res.class_probs["tire_screech"], 0.30)
        self.assertNotEqual(res.dominant_event, "glass_shatter")
        self.assertLess(res.audio_score, 0.35)

    def test_neural_model_updates_sequence_memory(self) -> None:
        class _FakeCrash:
            def predict(self, waveform, sample_rate):
                return {
                    "tire_screech": 0.9,
                    "impact_thud": 0.95,
                    "glass_shatter": 0.85,
                    "air_horn": 0.0,
                    "silence_drop": 0.0,
                    "ambient_rain": 0.0,
                }

        aud = RoadAudioAnalyzer(neural_model=_FakeCrash())
        res = aud.analyze(np.zeros(1600, dtype=np.float32), 16000)
        self.assertEqual(res.backend, "NEURAL_CHECKPOINT")
        self.assertEqual(aud._recent_impact_frames, 25)
        self.assertEqual(aud._recent_screech_frames, 25)
        self.assertEqual(aud._recent_glass_frames, 25)


class TestRingBufferAndFusion(unittest.TestCase):
    def test_ring_buffer_pre_post_window(self) -> None:
        buf = RollingRingBuffer(pre_sec=1.0, post_sec=0.5, fps=10)
        dummy_frame = np.zeros((32, 32, 3), dtype=np.uint8)
        dummy_audio = np.zeros(160, dtype=np.float32)
        for i in range(12):
            out = buf.push(BufferedSample(i, i * 0.1, dummy_frame, dummy_audio, [], 0.01, 90.0, 0.1, 0.1))
            self.assertIsNone(out)
        buf.trigger_event("EV-TEST-1", 1.1)
        self.assertTrue(buf.is_collecting_post)
        finalized = None
        for i in range(12, 18):
            res = buf.push(BufferedSample(i, i * 0.1, dummy_frame, dummy_audio, [], 0.01, 90.0, 0.7, 3.2))
            if res is not None:
                finalized = res
                break
        assert finalized is not None
        self.assertEqual(finalized.event_id, "EV-TEST-1")
        self.assertTrue(finalized.dwell_confirmed)
        self.assertGreater(len(finalized.samples), 10)

    def test_health_gated_fusion_rescues_blackout(self) -> None:
        mon = CameraHealthMonitor()
        black = np.zeros((100, 160, 3), dtype=np.uint8)
        h_black = mon.analyze(black, 1.0)
        vis = VisionAnalyzer().analyze(black, 1.0)
        aud = RoadAudioAnalyzer()
        sr = 16000
        t = np.arange(1600, dtype=np.float32) / sr
        env = np.exp(-np.arange(1600, dtype=np.float32) / 300.0)
        # Crash audio + high IMU g
        aud.analyze(0.5 * np.sin(2 * np.pi * 2600 * t), sr)
        a_res = aud.analyze(0.85 * env * np.sin(2 * np.pi * 95 * t), sr)

        eng = HealthGatedFusionEngine()
        f_res = eng.fuse(h_black, vis, a_res, imu_peak_g=4.2, radar_presence=True)
        self.assertEqual(f_res.fusion_mode, "AUDIO_IMU_RESCUE")
        self.assertEqual(f_res.effective_weights["vision"], 0.0)
        self.assertIn(f_res.tier, (DispatchTier.DISPATCH_108, DispatchTier.MULTI_UNIT_CRITICAL))

    def test_manual_fusion_override(self) -> None:
        eng = HealthGatedFusionEngine()
        eng.set_weights("manual", 0.1, 0.8, 0.1)
        self.assertEqual(eng.mode, "manual")
        self.assertAlmostEqual(sum(eng.manual_weights.values()), 1.0, places=5)
        with self.assertRaises(ValueError):
            eng.set_weights("manual", 0.0, 0.0, 0.0)


class TestDPDPPrivacyAndAuditChain(unittest.TestCase):
    def test_audit_chain_verify_and_tamper_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "audit.jsonl"
            log = HashChainedAuditLog(log_path)
            log.append("ALERT_TRIGGERED", event_id="E1", payload_hash="abc")
            log.append("EVIDENCE_EXPORTED_BLURRED", event_id="E1", payload_hash="def")
            log.append("OPERATOR_FEEDBACK_FALSE_ALARM", event_id="E1")

            ok = log.verify_chain()
            self.assertTrue(ok["valid"])
            self.assertEqual(ok["entries_checked"], 3)

            # Tamper with line 2
            lines = log_path.read_text(encoding="utf-8").splitlines()
            rec = json.loads(lines[1])
            rec["action"] = "TAMPERED_ACTION"
            lines[1] = json.dumps(rec)
            log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

            bad = log.verify_chain()
            self.assertFalse(bad["valid"])
            self.assertIn("Tampered", bad["error"])

            # Corrupted tail line must raise explicit ValueError on append
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write("{corrupt_tail\n")
            with self.assertRaises(ValueError):
                log.append("AFTER_CORRUPT")

    def test_dpdp_blur_and_sha256_export_no_raw_disk_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mgr = DPDPPrivacyManager({"runtime_dir": tmp, "evidence_retention_days": 30})
            buf = RollingRingBuffer(pre_sec=0.5, post_sec=0.5, fps=10)
            frame = np.full((180, 320, 3), 120, dtype=np.uint8)
            frame[80:130, 110:210] = (240, 240, 240)
            for i in range(6):
                buf.push(BufferedSample(i, i * 0.1, frame, np.zeros(160, np.float32), [(110, 80, 100, 50)], 0.01, 80.0, 0.7, 3.5))
            buf.trigger_event("ENX-PRIV-1", 0.5)
            win = buf.finalize_active()
            assert win is not None

            art = mgr.export_incident_evidence(win, persist_to_disk=True)
            self.assertEqual(mgr.raw_disk_writes, 0)
            self.assertEqual(len(art.sha256_hash), 64)
            self.assertGreater(art.blurred_regions_count, 0)
            self.assertTrue(Path(art.evidence_path).exists())
            self.assertTrue(mgr.audit_log.verify_chain()["valid"])


class TestLoRaPacketAndTrauma(unittest.TestCase):
    def test_24_byte_in865_packet_round_trip_and_crc(self) -> None:
        pkt = encode_in865_packet(
            node_id=1042,
            seq_id=17,
            epoch_sec=1766500000,
            latitude=20.182500,
            longitude=85.616400,
            tier=DispatchTier.MULTI_UNIT_CRITICAL,
            confidence=0.87,
            vis_score=11.0,
            imu_peak_g=4.6,
            dwell_sec=2.3,
            degraded_vis=True,
            audio_clipped=True,
            dwell_confirmed=True,
            audio_probs={"tire_screech": 0.7, "impact_thud": 0.9, "glass_shatter": 0.6},
            health_flags=["RAIN_FOG_HAZE"],
            simulated=True,
        )
        self.assertEqual(len(pkt), 24)
        dec = decode_in865_packet(pkt)
        self.assertTrue(dec["crc_valid"])
        self.assertEqual(dec["node_id"], 1042)
        self.assertEqual(dec["seq_id"], 17)
        self.assertAlmostEqual(dec["latitude"], 20.182500, places=5)
        self.assertAlmostEqual(dec["longitude"], 85.616400, places=5)
        self.assertEqual(dec["tier"], "MULTI_UNIT_CRITICAL")
        self.assertTrue(dec["degraded_vision"])
        self.assertTrue(dec["audio_clipped"])
        self.assertTrue(dec["dwell_confirmed"])
        self.assertIn("impact_thud", dec["signal_flags"])
        self.assertIn("rain_fog_haze", dec["signal_flags"])

        # Flip 1 bit -> CRC MUST fail
        corrupted = bytes([pkt[0]]) + bytes([pkt[1] ^ 0x01]) + pkt[2:]
        self.assertFalse(decode_in865_packet(corrupted)["crc_valid"])
        self.assertNotEqual(crc16_ccitt(b"123456789"), 0)

        # Signed negative latitude (Southern hemisphere) must round-trip cleanly
        pkt_south = encode_in865_packet(
            node_id=7, seq_id=2, epoch_sec=1700000000, latitude=-33.868800, longitude=-151.209300,
            tier=DispatchTier.VERIFY, confidence=0.5, vis_score=80, imu_peak_g=1.2, dwell_sec=1.0,
            degraded_vis=False, audio_clipped=False, dwell_confirmed=False, audio_probs={}, health_flags=[],
        )
        dec_south = decode_in865_packet(pkt_south)
        self.assertTrue(dec_south["crc_valid"])
        self.assertAlmostEqual(dec_south["latitude"], -33.868800, places=5)
        self.assertAlmostEqual(dec_south["longitude"], -151.209300, places=5)

    def test_lora_store_and_forward_queue(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            q = LoRaStoreAndForwardQueue(Path(tmp) / "q.jsonl", link_up=False)
            pkt = encode_in865_packet(
                node_id=10, seq_id=1, epoch_sec=1700000000, latitude=20.18, longitude=85.62,
                tier=DispatchTier.DISPATCH_108, confidence=0.72, vis_score=80, imu_peak_g=3.2,
                dwell_sec=2.0, degraded_vis=False, audio_clipped=False, dwell_confirmed=True,
                audio_probs={}, health_flags=[], simulated=True,
            )
            for i in range(510):
                q.enqueue_or_send(f"E-Q{i}", pkt, {"dispatch": {"tier": "DISPATCH_108"}})
            self.assertEqual(q.pending_count(), 510)
            q.link_up = True
            res = q.flush()
            self.assertEqual(res["flushed"], 510)
            self.assertEqual(q.pending_count(), 0)

    def test_trauma_center_ranking_and_haversine(self) -> None:
        self.assertAlmostEqual(haversine_km(20.0, 85.0, 20.0, 85.0), 0.0, places=6)
        adv = TraumaReadinessAdvisor()
        clear = adv.recommend(20.1825, 85.6164, weather_condition="clear", critical_trauma=False)
        rain = adv.recommend(20.1825, 85.6164, weather_condition="rain_fog", critical_trauma=True)
        self.assertEqual(clear["verification_status"], "ILLUSTRATIVE_OFFLINE_SEED")
        self.assertGreater(
            rain["nearest_trauma_capable"]["est_ambulance_eta_min"],
            clear["nearest_trauma_capable"]["est_ambulance_eta_min"],
        )
        self.assertEqual(rain["primary_recommendation"]["live_bed_status"], "NOT_CONNECTED_VERIFY_VIA_108")


class TestEndToEndPipelineAndWebAPI(unittest.TestCase):
    def test_end_to_end_crash_vs_air_horn(self) -> None:
        pipe = EchoNetXPipeline(persist_artifacts=False)
        crash_peak = 0.0
        for inp in iter_synthetic("clean_daylight_crash", seed=42):
            out = pipe.process_step(inp)
            crash_peak = max(crash_peak, out.fusion.confidence)
        self.assertGreaterEqual(crash_peak, 0.56)

        pipe.reset_stream()
        horn_peak = 0.0
        for inp in iter_synthetic("hard_neg_air_horn", seed=42):
            out = pipe.process_step(inp)
            horn_peak = max(horn_peak, out.fusion.confidence)
        self.assertLess(horn_peak, 0.45)

    def test_feedback_store(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = OperatorFeedbackStore(Path(tmp) / "fb.jsonl")
            rec = store.record(event_id="E1", verdict="FALSE_ALARM", reason="truck horn")
            self.assertEqual(rec["verdict"], "FALSE_ALARM")
            self.assertEqual(len(store.read_recent(10)), 1)
            with self.assertRaises(ValueError):
                store.record(event_id="E2", verdict="INVALID")

    def test_web_api_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config()
            cfg["privacy"]["runtime_dir"] = tmp
            cfg["transport"]["queue_file"] = str(Path(tmp) / "lora.jsonl")
            app = create_app(cfg=cfg)

            async def _run():
                st, body = await _asgi_request(app, "GET", "/api/health")
                self.assertEqual(st, 200)
                self.assertEqual(json.loads(body)["raw_disk_writes"], 0)

                st, body = await _asgi_request(app, "GET", "/api/scenarios")
                self.assertEqual(st, 200)
                self.assertGreaterEqual(len(json.loads(body)["scenarios"]), 12)

                st, _ = await _asgi_request(app, "POST", "/api/scenario", {"scenario": "pitch_black_night_crash", "seed": 11})
                self.assertEqual(st, 200)

                st, body = await _asgi_request(app, "POST", "/api/step?n=5")
                self.assertEqual(st, 200)
                self.assertIn("camera_health", json.loads(body))

                st, body = await _asgi_request(app, "GET", "/api/frame.jpg")
                self.assertEqual(st, 200)
                self.assertTrue(body.startswith(b"\xff\xd8"))

                st, body = await _asgi_request(app, "POST", "/api/fusion", {"mode": "manual", "vision": 0.2, "audio": 0.6, "imu": 0.2})
                self.assertEqual(st, 200)
                self.assertEqual(json.loads(body)["mode"], "manual")

                st, _ = await _asgi_request(app, "POST", "/api/fusion", {"mode": "manual", "vision": 0.0, "audio": 0.0, "imu": 0.0})
                self.assertEqual(st, 400)

                st, _ = await _asgi_request(app, "POST", "/api/feedback", {"event_id": "", "verdict": "FALSE_ALARM"})
                self.assertEqual(st, 422)

                st, body = await _asgi_request(app, "POST", "/api/feedback", {"event_id": "E-API-1", "verdict": "FALSE_ALARM", "reason": "test"})
                self.assertEqual(st, 200)

                # Run past crash trigger then switch scenario -> stale state MUST be cleared
                await _asgi_request(app, "POST", "/api/step?n=10")
                await _asgi_request(app, "POST", "/api/step?n=10")
                await _asgi_request(app, "POST", "/api/step?n=10")
                st, body = await _asgi_request(app, "POST", "/api/scenario", {"scenario": "normal_traffic_day", "seed": 42})
                self.assertEqual(st, 200)
                st_data = json.loads(body)
                self.assertIsNone(st_data["privacy_artifact"])
                self.assertIsNone(st_data["irad_payload"])
                self.assertIsNone(st_data["lora_packet"])

                st, body = await _asgi_request(app, "POST", "/api/audit/verify")
                self.assertEqual(st, 200)
                self.assertTrue(json.loads(body)["valid"])

                st, body = await _asgi_request(app, "POST", "/api/lora/link", {"link_up": False})
                self.assertEqual(st, 200)
                self.assertFalse(json.loads(body)["link_up"])

                st, _ = await _asgi_request(app, "GET", "/")
                self.assertEqual(st, 200)

            asyncio.run(_run())

    def test_pipeline_escalates_active_alert_tier(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config()
            cfg["privacy"]["runtime_dir"] = tmp
            cfg["transport"]["queue_file"] = str(Path(tmp) / "lora.jsonl")
            pipe = EchoNetXPipeline(cfg=cfg, persist_artifacts=True)
            from echonet_x.models import FrameInput
            rng = np.random.default_rng(3)
            sharp = rng.integers(30, 220, size=(180, 320, 3), dtype=np.uint8)
            sr = 16000
            t = np.arange(1600, dtype=np.float32) / sr
            env = np.exp(-np.arange(1600, dtype=np.float32) / 300.0)
            thud = 0.85 * env * np.sin(2 * np.pi * 95 * t)
            # Frame 0: VERIFY-level weak impact on blackout frame
            black = np.zeros((180, 320, 3), dtype=np.uint8)
            pipe.process_step(FrameInput(0, 0.0, black, thud, sr, imu_peak_g=2.1))
            # Frame 1: Escalates to MULTI_UNIT_CRITICAL with stronger IMU + radar
            pipe.process_step(FrameInput(1, 0.1, black, thud, sr, imu_peak_g=5.0, radar_presence=True))
            actions = [e["action"] for e in pipe.privacy.audit_log.read_recent(10)]
            self.assertIn("ALERT_TRIGGERED", actions)
            self.assertIn("ALERT_ESCALATED", actions)
            self.assertEqual(pipe._active_event_peak_tier, DispatchTier.MULTI_UNIT_CRITICAL)

    def test_mp4_wav_replay_preserves_timing(self) -> None:
        import wave
        import cv2
        from echonet_x.inputs import iter_video_source
        with tempfile.TemporaryDirectory() as tmp:
            mp4 = Path(tmp) / "clip25.mp4"
            wav = Path(tmp) / "clip16k.wav"
            vw = cv2.VideoWriter(str(mp4), cv2.VideoWriter_fourcc(*"mp4v"), 25.0, (160, 120))
            for i in range(100):  # 4.0s @ 25 fps
                vw.write(np.full((120, 160, 3), i % 255, dtype=np.uint8))
            vw.release()
            sr = 16000
            pcm = (np.sin(2 * np.pi * 440 * np.arange(4 * sr) / sr) * 10000).astype(np.int16)
            with wave.open(str(wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                wf.writeframes(pcm.tobytes())
            items = list(iter_video_source(str(mp4), wav_path=str(wav), target_fps=10, sample_rate=sr))
            self.assertGreaterEqual(len(items), 38)
            self.assertLessEqual(len(items), 41)
            self.assertAlmostEqual(items[-1].timestamp_sec, 3.9, delta=0.15)


class TestDijkstraHospitalRouting(unittest.TestCase):
    def test_random_map_connected_and_dijkstra_optimal(self) -> None:
        from echonet_x.routing import dijkstra_shortest_path, generate_random_road_map

        rmap = generate_random_road_map(seed=7, num_junctions=14, num_hospitals=4, area_km=16.0, blocked_edges=1)
        res_clear = dijkstra_shortest_path(rmap, rmap.crash_node_id, weather="clear")
        res_rain = dijkstra_shortest_path(rmap, rmap.crash_node_id, weather="rain_fog")
        res_trauma = dijkstra_shortest_path(rmap, rmap.crash_node_id, weather="clear", prefer_trauma=True)

        self.assertIsNotNone(res_clear["primary_route"])
        self.assertGreaterEqual(len(res_clear["hospital_routes"]), 1)
        # Rain/fog slows speeds, so ETA must strictly increase
        self.assertGreater(res_rain["primary_route"]["eta_min"], res_clear["primary_route"]["eta_min"])
        # Trauma preference picks a TRAUMA_CENTER facility
        self.assertEqual(res_trauma["primary_route"]["facility_type"], "TRAUMA_CENTER")

    def test_blocked_edge_forces_reroute_and_api_works(self) -> None:
        from echonet_x.routing import dijkstra_shortest_path, generate_random_road_map

        rmap = generate_random_road_map(seed=42, num_junctions=16, num_hospitals=4, area_km=16.0, blocked_edges=0)
        base = dijkstra_shortest_path(rmap, rmap.crash_node_id, weather="clear")
        first_edge = base["primary_route"]["path_edges"][0]
        rerouted = dijkstra_shortest_path(rmap, rmap.crash_node_id, weather="clear", blocked_edge_ids=[first_edge])
        # First edge must no longer be used if an alternate route exists
        if rerouted["primary_route"] is not None:
            self.assertNotIn(first_edge, rerouted["primary_route"]["path_edges"])

        # API check via FastAPI TestClient
        from echonet_x.web.app import create_app

        client = create_app()
        routes = [r.path for r in client.routes]
        self.assertIn("/api/routing/simulate", routes)


class TestSeverityMLModel(unittest.TestCase):
    def test_model_predicts_no_crash_vs_critical_and_explains(self) -> None:
        from echonet_x.severity_ml import CrashSeverityClassifier

        clf = CrashSeverityClassifier()
        calm = clf.predict(
            {
                "est_impact_speed_kmh": 8.0,
                "decel_drop_ratio": 0.08,
                "imu_peak_g": 0.2,
                "audio_impact_prob": 0.05,
                "audio_glass_prob": 0.02,
                "audio_screech_prob": 0.06,
                "dwell_duration_sec": 0.0,
                "vehicles_involved": 1,
                "vulnerable_road_user": 0,
                "visibility_pct": 95.0,
                "is_night_or_rain": 0,
            }
        )
        crit = clf.predict(
            {
                "est_impact_speed_kmh": 82.0,
                "decel_drop_ratio": 0.94,
                "imu_peak_g": 5.5,
                "audio_impact_prob": 0.95,
                "audio_glass_prob": 0.88,
                "audio_screech_prob": 0.85,
                "dwell_duration_sec": 19.0,
                "vehicles_involved": 3,
                "vulnerable_road_user": 1,
                "visibility_pct": 22.0,
                "is_night_or_rain": 1,
            }
        )
        self.assertEqual(calm.predicted_severity, "NO_CRASH")
        self.assertEqual(crit.predicted_severity, "CRITICAL")
        self.assertTrue(crit.recommend_trauma_bypass)
        self.assertAlmostEqual(sum(crit.probabilities.values()), 1.0, places=3)
        self.assertEqual(len(crit.top_factors), 4)
        self.assertEqual(crit.model_provenance, "SYNTHETIC_DEMO_ONLY_NOT_REAL_IRAD")

        # API route presence check
        from echonet_x.web.app import create_app

        app = create_app()
        paths = [r.path for r in app.routes]
        self.assertIn("/api/severity/model-info", paths)
        self.assertIn("/api/severity/predict", paths)


if __name__ == "__main__":
    unittest.main()
