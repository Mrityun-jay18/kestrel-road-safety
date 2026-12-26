"""FastAPI Live Dashboard Backend for EchoNet-X v2.

100% self-contained (zero external CDN dependencies). Supports:
- Live synthetic scenario replay (play / pause / step / switch scenario)
- Annotated frame JPEG preview
- Camera Health 0-100% gauge & component scores
- Audio spectrogram bins, event probs & clipping guard
- Fusion mode toggle & manual weight sliders
- Blurred DPDP evidence preview + SHA-256 hash + Rule 6 audit chain verify
- Golden-Hour Odisha/Khurda trauma center vs. PHC readiness card
- Simulated IN865 SX1262 24-byte LoRa packet inspector + queue flush + link toggle
- Operator Confirm / False-Alarm feedback loop
"""

from __future__ import annotations

import base64
import threading
import time
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

import cv2
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..config import load_config
from ..inputs import iter_synthetic
from ..models import FrameInput
from ..pipeline import EchoNetXPipeline
from ..routing import simulate_random_hospital_route
from ..severity_ml import CrashSeverityClassifier
from ..synthetic import SCENARIOS, list_scenarios


STATIC_DIR = Path(__file__).resolve().parent / "static"


class SelectScenarioRequest(BaseModel):
    scenario: str
    seed: int = 42


class FusionConfigRequest(BaseModel):
    mode: str = Field(..., pattern="^(auto_health_gated|manual)$")
    vision: float = Field(0.48, ge=0.0, le=1.0)
    audio: float = Field(0.34, ge=0.0, le=1.0)
    imu: float = Field(0.18, ge=0.0, le=1.0)


class FeedbackRequest(BaseModel):
    event_id: str = Field(..., min_length=1, max_length=128)
    verdict: str = Field(..., pattern="^(CONFIRM_CRASH|FALSE_ALARM)$")
    reason: str = ""
    operator_id: str = "control_room_demo"


class LinkToggleRequest(BaseModel):
    link_up: bool


class SeverityPredictRequest(BaseModel):
    est_impact_speed_kmh: float = Field(45.0, ge=0.0, le=180.0)
    decel_drop_ratio: float = Field(0.65, ge=0.0, le=1.0)
    imu_peak_g: float = Field(2.8, ge=0.0, le=16.0)
    audio_impact_prob: float = Field(0.7, ge=0.0, le=1.0)
    audio_glass_prob: float = Field(0.5, ge=0.0, le=1.0)
    audio_screech_prob: float = Field(0.6, ge=0.0, le=1.0)
    dwell_duration_sec: float = Field(9.0, ge=0.0, le=120.0)
    vehicles_involved: int = Field(2, ge=0, le=20)
    vulnerable_road_user: int = Field(0, ge=0, le=1)
    visibility_pct: float = Field(85.0, ge=0.0, le=100.0)
    is_night_or_rain: int = Field(0, ge=0, le=1)


class DashboardSession:
    """Thread-safe controller wrapping EchoNetXPipeline for live web stepping."""

    def __init__(self, cfg: Optional[Dict[str, Any]] = None) -> None:
        self.lock = threading.Lock()
        self.cfg = cfg if cfg is not None else load_config()
        self.pipeline = EchoNetXPipeline(cfg=self.cfg, persist_artifacts=True)
        self.current_scenario = "clean_daylight_crash"
        self.current_seed = 42
        self._iter: Optional[Iterator[FrameInput]] = None
        self.latest_output_dict: Optional[Dict[str, Any]] = None
        self.latest_frame_jpeg: Optional[bytes] = None
        self.scenario_finished = False
        self.load_scenario(self.current_scenario, self.current_seed)

    def load_scenario(self, scenario: str, seed: int = 42) -> None:
        if scenario not in SCENARIOS:
            raise ValueError(f"Unknown scenario: {scenario}")
        with self.lock:
            self.pipeline.reset_stream()
            self.current_scenario = scenario
            self.current_seed = int(seed)
            self._iter = iter_synthetic(
                scenario,
                width=int(self.cfg["video"]["width"]),
                height=int(self.cfg["video"]["height"]),
                fps=int(self.cfg["video"]["fps"]),
                sample_rate=int(self.cfg["audio"]["sample_rate"]),
                seed=self.current_seed,
            )
            self.scenario_finished = False
            self._step_unlocked()

    def _step_unlocked(self) -> Dict[str, Any]:
        if self._iter is None:
            return self.latest_output_dict or {}
        try:
            inp = next(self._iter)
        except StopIteration:
            self.scenario_finished = True
            art = self.pipeline.flush_pending_event()
            if self.latest_output_dict is not None and art is not None:
                self.latest_output_dict["privacy_artifact"] = art.to_dict()
                if self.latest_output_dict.get("irad_payload"):
                    self.latest_output_dict["irad_payload"]["privacy_and_evidence"]["evidence_sha256"] = art.sha256_hash
            return self.latest_output_dict or {}

        out = self.pipeline.process_step(inp)
        annotated = self.pipeline.annotate_frame(inp.frame_bgr, out)
        ok, buf = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
        if ok:
            self.latest_frame_jpeg = buf.tobytes()
        d = out.to_dict()
        d["scenario"] = self.current_scenario
        d["scenario_finished"] = self.scenario_finished
        d["frame_jpeg_b64"] = base64.b64encode(self.latest_frame_jpeg).decode("ascii") if self.latest_frame_jpeg else None
        d["lora_pending_count"] = self.pipeline.lora_queue.pending_count()
        d["lora_link_up"] = self.pipeline.lora_queue.link_up
        d["raw_disk_writes"] = self.pipeline.privacy.raw_disk_writes
        d["events_emitted_count"] = len(self.pipeline._events_emitted)
        self.latest_output_dict = d
        return d

    def step(self, count: int = 1) -> Dict[str, Any]:
        with self.lock:
            result: Dict[str, Any] = self.latest_output_dict or {}
            for _ in range(max(1, min(10, count))):
                result = self._step_unlocked()
                if self.scenario_finished:
                    break
            return result

    def state(self) -> Dict[str, Any]:
        with self.lock:
            d = dict(self.latest_output_dict or {})
            d["scenario"] = self.current_scenario
            d["scenario_finished"] = self.scenario_finished
            d["lora_pending_count"] = self.pipeline.lora_queue.pending_count()
            d["lora_link_up"] = self.pipeline.lora_queue.link_up
            d["raw_disk_writes"] = self.pipeline.privacy.raw_disk_writes
            d["events_emitted_count"] = len(self.pipeline._events_emitted)
            d["fusion_mode_cfg"] = self.pipeline.fusion.mode
            d["fusion_manual_weights"] = dict(self.pipeline.fusion.manual_weights)
            d["server_epoch_ms"] = int(time.time() * 1000)
            return d


def create_app(cfg: Optional[Dict[str, Any]] = None) -> FastAPI:
    app = FastAPI(
        title="EchoNet-X v2 — Road Safety Emergency Triage Dashboard",
        version="2.0.0",
        docs_url="/api/docs",
    )
    session = DashboardSession(cfg=cfg)
    app.state.session = session

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> Response:
        idx = STATIC_DIR / "index.html"
        if not idx.exists():
            return JSONResponse({"message": "EchoNet-X v2 API running; static UI missing."})
        return FileResponse(str(idx))

    @app.get("/api/health")
    def api_health() -> Dict[str, Any]:
        return {
            "status": "ok",
            "version": "2.0.0",
            "theme": "Theme 3 — Emergency Care that Saves Crash Victims",
            "simulated_transport": True,
            "raw_disk_writes": session.pipeline.privacy.raw_disk_writes,
        }

    @app.get("/api/scenarios")
    def api_scenarios() -> Dict[str, Any]:
        return {"scenarios": list_scenarios(), "current": session.current_scenario}

    @app.post("/api/scenario")
    def api_select_scenario(req: SelectScenarioRequest) -> Dict[str, Any]:
        try:
            session.load_scenario(req.scenario, seed=req.seed)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return session.state()

    @app.post("/api/step")
    def api_step(n: int = 1) -> Dict[str, Any]:
        return session.step(count=n)

    @app.get("/api/state")
    def api_state() -> Dict[str, Any]:
        return session.state()

    @app.get("/api/frame.jpg")
    def api_frame() -> Response:
        with session.lock:
            jpg = session.latest_frame_jpeg
        if not jpg:
            raise HTTPException(status_code=404, detail="No frame rendered yet")
        return Response(content=jpg, media_type="image/jpeg")

    @app.post("/api/fusion")
    def api_fusion(req: FusionConfigRequest) -> Dict[str, Any]:
        with session.lock:
            try:
                session.pipeline.fusion.set_weights(req.mode, req.vision, req.audio, req.imu)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "mode": session.pipeline.fusion.mode,
            "manual_weights": session.pipeline.fusion.manual_weights,
        }

    @app.get("/api/audit")
    def api_audit(limit: int = 30) -> Dict[str, Any]:
        entries = session.pipeline.privacy.audit_log.read_recent(limit=limit)
        integrity = session.pipeline.privacy.audit_log.verify_chain()
        return {"integrity": integrity, "entries": entries}

    @app.post("/api/audit/verify")
    def api_audit_verify() -> Dict[str, Any]:
        return session.pipeline.privacy.audit_log.verify_chain()

    @app.post("/api/feedback")
    def api_feedback(req: FeedbackRequest) -> Dict[str, Any]:
        with session.lock:
            rec = session.pipeline.feedback_store.record(
                event_id=req.event_id,
                verdict=req.verdict,
                reason=req.reason,
                operator_id=req.operator_id,
                snapshot_meta={
                    "scenario": session.current_scenario,
                    "confidence": (session.latest_output_dict or {}).get("fusion", {}).get("confidence"),
                    "visibility_score": (session.latest_output_dict or {}).get("camera_health", {}).get("visibility_score"),
                },
            )
            session.pipeline.privacy.audit_log.append(
                action=f"OPERATOR_FEEDBACK_{req.verdict}",
                actor=req.operator_id,
                event_id=req.event_id,
                details={"reason": req.reason, "scenario": session.current_scenario},
            )
        return {"saved": rec, "recent_count": len(session.pipeline.feedback_store.read_recent(100))}

    @app.get("/api/feedback")
    def api_feedback_list() -> Dict[str, Any]:
        return {"entries": session.pipeline.feedback_store.read_recent(30)}

    @app.get("/api/lora")
    def api_lora() -> Dict[str, Any]:
        with session.lock:
            return {
                "link_up": session.pipeline.lora_queue.link_up,
                "pending_count": session.pipeline.lora_queue.pending_count(),
                "pending_items": session.pipeline.lora_queue.pending_items(20),
                "sent_history": list(reversed(session.pipeline.lora_queue.sent_history[-15:])),
            }

    @app.post("/api/lora/link")
    def api_lora_link(req: LinkToggleRequest) -> Dict[str, Any]:
        with session.lock:
            session.pipeline.lora_queue.link_up = req.link_up
            return {"link_up": session.pipeline.lora_queue.link_up}

    @app.post("/api/lora/flush")
    def api_lora_flush() -> Dict[str, Any]:
        with session.lock:
            return session.pipeline.lora_queue.flush()

    @app.get("/api/events")
    def api_events() -> Dict[str, Any]:
        return {"events": list(reversed(session.pipeline._events_emitted))}

    @app.get("/api/routing/simulate")
    def api_routing_simulate(
        seed: int = 42,
        junctions: int = 16,
        hospitals: int = 4,
        weather: str = "clear",
        prefer_trauma: bool = False,
        blocked: str = "",
    ) -> Dict[str, Any]:
        blocked_ids = [b.strip() for b in blocked.split(",") if b.strip()]
        return simulate_random_hospital_route(
            seed=seed,
            num_junctions=junctions,
            num_hospitals=hospitals,
            weather=weather,
            prefer_trauma=prefer_trauma,
            blocked_edge_ids=blocked_ids,
        )

    @app.get("/api/severity/model-info")
    def api_severity_model_info() -> Dict[str, Any]:
        clf = CrashSeverityClassifier()
        return {
            "model_type": clf.metadata.get("model_type"),
            "training_provenance": clf.provenance,
            "trained_at_utc": clf.metadata.get("trained_at_utc"),
            "n_samples": clf.metadata.get("n_samples"),
            "classes": clf.classes,
            "feature_names": clf.feature_names,
            "cv_5fold_metrics": clf.metadata.get("cv_5fold_metrics"),
            "majority_baseline_accuracy": clf.metadata.get("majority_baseline_accuracy"),
        }

    @app.post("/api/severity/predict")
    def api_severity_predict(req: SeverityPredictRequest) -> Dict[str, Any]:
        clf = CrashSeverityClassifier()
        return clf.predict(req.model_dump()).to_dict()

    return app


app = create_app()
