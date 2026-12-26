"""End-to-End EchoNet-X v2 Pipeline Orchestrator."""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

from .audio import RoadAudioAnalyzer
from .buffer import BufferedSample, RollingRingBuffer
from .camera_health import CameraHealthMonitor
from .config import load_config
from .fusion import HealthGatedFusionEngine
from .models import TIER_TO_CODE, DispatchTier, FrameInput, PipelineOutput, PrivacyArtifact
from .privacy import DPDPPrivacyManager
from .trauma import TraumaReadinessAdvisor
from .triage import (
    LoRaStoreAndForwardQueue,
    OperatorFeedbackStore,
    build_irad_payload,
    encode_in865_packet,
)
from .vision import VisionAnalyzer


class EchoNetXPipeline:
    """Runs all 6 live EchoNet-X v2 modules on each synchronized frame+audio step."""

    def __init__(self, cfg: Optional[Dict[str, Any]] = None, persist_artifacts: bool = True) -> None:
        self.cfg = cfg if cfg is not None else load_config()
        self.persist_artifacts = bool(persist_artifacts)

        node_cfg = self.cfg.get("node", {})
        video_cfg = self.cfg.get("video", {})
        audio_cfg = self.cfg.get("audio", {})
        health_cfg = self.cfg.get("camera_health", {})
        vision_cfg = self.cfg.get("vision", {})
        fusion_cfg = self.cfg.get("fusion", {})
        privacy_cfg = self.cfg.get("privacy", {})
        transport_cfg = self.cfg.get("transport", {})
        trauma_cfg = self.cfg.get("trauma", {})

        self.node_cfg = node_cfg
        self.transport_cfg = transport_cfg
        self.fps = int(video_cfg.get("fps", 10))

        self.camera_health = CameraHealthMonitor(health_cfg, node_id=int(node_cfg.get("node_id", 1042)))
        self.vision = VisionAnalyzer(vision_cfg)
        self.audio = RoadAudioAnalyzer(audio_cfg)
        self.ring_buffer = RollingRingBuffer(
            pre_sec=float(video_cfg.get("pre_event_sec", 5.0)),
            post_sec=float(video_cfg.get("post_event_sec", 5.0)),
            fps=self.fps,
        )
        self.fusion = HealthGatedFusionEngine(fusion_cfg)
        self.privacy = DPDPPrivacyManager(privacy_cfg)
        self.lora_queue = LoRaStoreAndForwardQueue(
            transport_cfg.get("queue_file", "runtime/lora_queue.jsonl"),
            link_up=bool(transport_cfg.get("link_up", True)),
        )
        self.feedback_store = OperatorFeedbackStore(
            f"{privacy_cfg.get('runtime_dir', 'runtime')}/feedback.jsonl"
        )
        self.trauma = TraumaReadinessAdvisor(trauma_cfg)

        self._active_event_id: Optional[str] = None
        self._active_event_peak_tier: DispatchTier = DispatchTier.NORMAL
        self._last_output: Optional[PipelineOutput] = None
        self._last_artifact: Optional[PrivacyArtifact] = None
        self._last_irad: Optional[Dict[str, Any]] = None
        self._last_lora: Optional[Dict[str, Any]] = None
        self._events_emitted: List[Dict[str, Any]] = []
        self._last_alert_ts: float = -999.0

    def reset_stream(self) -> None:
        self.camera_health.reset()
        self.vision.reset()
        self.audio.reset()
        self.ring_buffer.reset()
        self._active_event_id = None
        self._active_event_peak_tier = DispatchTier.NORMAL
        self._last_output = None
        self._last_artifact = None
        self._last_irad = None
        self._last_lora = None
        self._last_alert_ts = -999.0

    def process_step(self, inp: FrameInput) -> PipelineOutput:
        t0 = time.perf_counter()

        health_res = self.camera_health.analyze(
            inp.frame_bgr,
            timestamp_sec=inp.timestamp_sec,
            pole_tilt_deg=inp.imu_tilt_deg,
        )
        vision_res = self.vision.analyze(inp.frame_bgr, timestamp_sec=inp.timestamp_sec)
        audio_res = self.audio.analyze(inp.audio_chunk, sample_rate=inp.sample_rate)
        fusion_res = self.fusion.fuse(
            health=health_res,
            vision=vision_res,
            audio=audio_res,
            imu_peak_g=inp.imu_peak_g,
            radar_presence=inp.radar_presence,
        )

        # Trauma recommendation card based on current weather & tier severity
        trauma_card = self.trauma.recommend(
            latitude=float(self.node_cfg.get("latitude", 20.1825)),
            longitude=float(self.node_cfg.get("longitude", 85.6164)),
            weather_condition=inp.weather_condition,
            critical_trauma=(fusion_res.tier == DispatchTier.MULTI_UNIT_CRITICAL),
        )

        # Check if an alert should trigger (debounced per active incident window)
        alert_emitted = False
        event_id = self._active_event_id
        irad_payload: Optional[Dict[str, Any]] = None
        lora_record: Optional[Dict[str, Any]] = None
        artifact: Optional[PrivacyArtifact] = None

        is_actionable = fusion_res.tier in (
            DispatchTier.VERIFY,
            DispatchTier.DISPATCH_108,
            DispatchTier.MULTI_UNIT_CRITICAL,
        )
        should_trigger_new = (
            is_actionable
            and self._active_event_id is None
            and (inp.timestamp_sec - self._last_alert_ts) >= 4.0
        )
        should_escalate = (
            is_actionable
            and self._active_event_id is not None
            and TIER_TO_CODE[fusion_res.tier] > TIER_TO_CODE[self._active_event_peak_tier]
        )
        if should_trigger_new or should_escalate:
            is_escalation = should_escalate
            if should_trigger_new:
                event_id = f"ENX-{int(self.node_cfg.get('node_id', 1042))}-{uuid.uuid4().hex[:8].upper()}"
                self._active_event_id = event_id
                self._last_alert_ts = inp.timestamp_sec
                self.ring_buffer.trigger_event(event_id, inp.timestamp_sec)
            else:
                event_id = str(self._active_event_id)
            prev_tier = self._active_event_peak_tier
            self._active_event_peak_tier = fusion_res.tier
            alert_emitted = True

            # Build compact 24-byte IN865 LoRa packet (SIMULATED_TRANSPORT)
            pkt_bytes = encode_in865_packet(
                node_id=int(self.node_cfg.get("node_id", 1042)),
                seq_id=self.lora_queue.next_seq(),
                epoch_sec=int(time.time()),
                latitude=float(self.node_cfg.get("latitude", 20.1825)),
                longitude=float(self.node_cfg.get("longitude", 85.6164)),
                tier=fusion_res.tier,
                confidence=fusion_res.confidence,
                vis_score=health_res.visibility_score,
                imu_peak_g=inp.imu_peak_g,
                dwell_sec=vision_res.stopped_dwell_sec,
                degraded_vis=health_res.degraded_vision,
                audio_clipped=audio_res.clipped,
                dwell_confirmed=vision_res.dwell_confirmed,
                audio_probs=audio_res.class_probs,
                health_flags=health_res.flags,
                simulated=bool(self.transport_cfg.get("simulated", True)),
            )

            irad_payload = build_irad_payload(
                event_id=event_id,
                node_cfg=self.node_cfg,
                fusion=fusion_res,
                health=health_res,
                vision=vision_res,
                audio=audio_res,
                imu_peak_g=inp.imu_peak_g,
                sha256_hash=None,
                trauma_summary=trauma_card.get("primary_recommendation"),
                simulated_transport=bool(self.transport_cfg.get("simulated", True)),
            )
            lora_record = self.lora_queue.enqueue_or_send(event_id, pkt_bytes, irad_payload)
            self._last_irad = irad_payload
            self._last_lora = lora_record
            self._events_emitted.append(
                {
                    "event_id": event_id,
                    "tier": fusion_res.tier.value,
                    "escalated_from": prev_tier.value if is_escalation else None,
                    "confidence": fusion_res.confidence,
                    "timestamp_sec": round(inp.timestamp_sec, 2),
                    "fusion_mode": fusion_res.fusion_mode,
                    "scenario": inp.scenario_name,
                }
            )
            self._events_emitted = self._events_emitted[-30:]

            if self.persist_artifacts:
                self.privacy.audit_log.append(
                    action="ALERT_ESCALATED" if is_escalation else "ALERT_TRIGGERED",
                    event_id=event_id,
                    details={
                        "tier": fusion_res.tier.value,
                        "escalated_from": prev_tier.value if is_escalation else None,
                        "confidence": fusion_res.confidence,
                        "fusion_mode": fusion_res.fusion_mode,
                        "visibility_score": health_res.visibility_score,
                        "audio_clipped": audio_res.clipped,
                        "lora_transport_status": lora_record["transport_status"],
                        "simulated_transport": bool(self.transport_cfg.get("simulated", True)),
                    },
                )

        # Push current sample into RAM-only rolling ring buffer
        finalized = self.ring_buffer.push(
            BufferedSample(
                frame_index=inp.frame_index,
                timestamp_sec=inp.timestamp_sec,
                frame_bgr=inp.frame_bgr,
                audio_chunk=inp.audio_chunk,
                active_boxes=list(vision_res.active_boxes),
                motion_ratio=vision_res.motion_ratio,
                visibility_score=health_res.visibility_score,
                audio_score=audio_res.audio_score,
                imu_peak_g=inp.imu_peak_g,
            )
        )

        if finalized is not None:
            artifact = self.privacy.export_incident_evidence(
                finalized,
                extra_meta={
                    "node_id": int(self.node_cfg.get("node_id", 1042)),
                    "chainage_km": self.node_cfg.get("chainage_km"),
                    "tier": self._active_event_peak_tier.value,
                    "scenario": inp.scenario_name,
                },
                persist_to_disk=self.persist_artifacts,
            )
            self._last_artifact = artifact
            if self._last_irad and self._last_irad.get("event_id") == finalized.event_id:
                self._last_irad["privacy_and_evidence"]["evidence_sha256"] = artifact.sha256_hash
            self._active_event_id = None

        latency_ms = (time.perf_counter() - t0) * 1000.0
        out = PipelineOutput(
            frame_meta=inp.to_meta(),
            camera_health=health_res,
            vision=vision_res,
            audio=audio_res,
            fusion=fusion_res,
            ring_buffer_frames=self.ring_buffer.frame_count,
            ring_buffer_span_sec=self.ring_buffer.span_sec,
            post_event_collecting=self.ring_buffer.is_collecting_post,
            alert_emitted=alert_emitted,
            event_id=event_id,
            irad_payload=irad_payload or self._last_irad,
            lora_packet=lora_record or self._last_lora,
            privacy_artifact=artifact or self._last_artifact,
            trauma_card=trauma_card,
            latency_ms=latency_ms,
        )
        self._last_output = out
        return out

    def flush_pending_event(self) -> Optional[PrivacyArtifact]:
        """Finalize any active post-event ring buffer window at end-of-stream."""
        win = self.ring_buffer.finalize_active(
            stationary_motion_ratio=float(self.cfg.get("vision", {}).get("stationary_motion_ratio", 0.012))
        )
        if win is None:
            return None
        artifact = self.privacy.export_incident_evidence(
            win,
            extra_meta={
                "node_id": int(self.node_cfg.get("node_id", 1042)),
                "chainage_km": self.node_cfg.get("chainage_km"),
                "tier": self._active_event_peak_tier.value,
                "finalized_at_eos": True,
            },
            persist_to_disk=self.persist_artifacts,
        )
        self._last_artifact = artifact
        if self._last_irad and self._last_irad.get("event_id") == win.event_id:
            self._last_irad["privacy_and_evidence"]["evidence_sha256"] = artifact.sha256_hash
        self._active_event_id = None
        return artifact

    @staticmethod
    def annotate_frame(frame_bgr: np.ndarray, output: PipelineOutput) -> np.ndarray:
        """Overlay clean telemetry HUD onto a copy of the frame for live display."""
        canvas = frame_bgr.copy()
        h, w = canvas.shape[:2]

        # Active motion bounding boxes
        for (x, y, bw, bh) in output.vision.active_boxes:
            cv2.rectangle(canvas, (x, y), (x + bw, y + bh), (0, 210, 255), 1)

        # Tier color banner
        tier = output.fusion.tier
        color_map = {
            DispatchTier.NORMAL: (42, 160, 88),
            DispatchTier.VERIFY: (0, 180, 245),
            DispatchTier.DISPATCH_108: (0, 105, 255),
            DispatchTier.MULTI_UNIT_CRITICAL: (35, 35, 230),
        }
        badge_col = color_map.get(tier, (90, 90, 90))
        cv2.rectangle(canvas, (0, 0), (w, 30), (16, 22, 28), -1)
        cv2.rectangle(canvas, (0, 0), (168, 30), badge_col, -1)
        cv2.putText(canvas, tier.value, (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(
            canvas,
            f"CONF {output.fusion.confidence:.2f} | VIS {output.camera_health.visibility_score:.0f}% | {output.fusion.fusion_mode}",
            (176, 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.39,
            (225, 235, 240),
            1,
            cv2.LINE_AA,
        )

        # Bottom telemetry strip
        cv2.rectangle(canvas, (0, h - 24), (w, h), (16, 22, 28), -1)
        clip_txt = " | AUDIO_CLIPPED!" if output.audio.clipped else ""
        dwell_txt = " | DWELL:OK" if output.vision.dwell_confirmed else f" | DWELL:{output.vision.stopped_dwell_sec:.1f}s"
        cv2.putText(
            canvas,
            f"t={output.frame_meta['timestamp_sec']:.1f}s | {output.audio.dominant_event}{dwell_txt}{clip_txt}",
            (8, h - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.40,
            (0, 230, 190) if not output.audio.clipped else (80, 120, 255),
            1,
            cv2.LINE_AA,
        )
        return canvas
