"""Shared data models for EchoNet-X v2 pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class DispatchTier(str, Enum):
    """Actionable emergency dispatch tiers.

    Replaces the August 2026 proposal's Green/Yellow/Red/Black labels because
    BLACK means deceased/expectant in medical START triage.
    """

    NORMAL = "NORMAL"
    VERIFY = "VERIFY"
    DISPATCH_108 = "DISPATCH_108"
    MULTI_UNIT_CRITICAL = "MULTI_UNIT_CRITICAL"


TIER_TO_CODE: Dict[DispatchTier, int] = {
    DispatchTier.NORMAL: 0,
    DispatchTier.VERIFY: 1,
    DispatchTier.DISPATCH_108: 2,
    DispatchTier.MULTI_UNIT_CRITICAL: 3,
}

CODE_TO_TIER: Dict[int, DispatchTier] = {v: k for k, v in TIER_TO_CODE.items()}


class CameraHealthStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED_VISION = "DEGRADED_VISION"
    FROZEN_FEED = "FROZEN_FEED"
    BLACKOUT = "BLACKOUT"
    TILTED_POLE = "TILTED_POLE"


@dataclass
class FrameInput:
    """Single multimodal sample step entering the EchoNet-X pipeline."""

    frame_index: int
    timestamp_sec: float
    frame_bgr: Any  # numpy ndarray (H, W, 3) uint8
    audio_chunk: Any  # numpy ndarray (N,) float32 mono in [-1.0, 1.0]
    sample_rate: int = 16000
    imu_peak_g: float = 0.0  # Simulated/live MPU6050 peak acceleration magnitude above 1g
    imu_tilt_deg: float = 0.0  # Simulated/live MPU6050 pole tilt from vertical
    radar_presence: bool = False  # Optional HLK-LD2410 near-zone proxy
    source_label: str = "unknown"
    ground_truth_crash: Optional[bool] = None
    scenario_name: Optional[str] = None
    weather_condition: str = "clear"  # clear | night | rain_fog

    def to_meta(self) -> Dict[str, Any]:
        return {
            "frame_index": self.frame_index,
            "timestamp_sec": round(self.timestamp_sec, 3),
            "sample_rate": self.sample_rate,
            "imu_peak_g": round(self.imu_peak_g, 3),
            "imu_tilt_deg": round(self.imu_tilt_deg, 2),
            "radar_presence": bool(self.radar_presence),
            "source_label": self.source_label,
            "ground_truth_crash": self.ground_truth_crash,
            "scenario_name": self.scenario_name,
            "weather_condition": self.weather_condition,
        }


@dataclass
class CameraHealthResult:
    visibility_score: float  # 0.0 to 100.0
    status: CameraHealthStatus
    degraded_vision: bool
    blur_score: float  # 0..100 (100 = sharp)
    laplacian_var: float
    glare_score: float  # 0..100 (100 = no glare)
    glare_saturated_fraction: float
    haze_score: float  # 0..100 (100 = clear)
    contrast_std: float
    luminance_score: float  # 0..100 (100 = well lit)
    mean_luminance: float
    frozen_feed: bool
    frozen_streak: int
    frame_hash: str
    tilted_pole: bool
    pole_tilt_deg: float
    flags: List[str] = field(default_factory=list)
    heartbeat: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        return d


@dataclass
class VisionResult:
    vision_score: float  # 0.0 to 1.0 crash likelihood
    motion_ratio: float
    motion_energy: float
    peak_motion_ratio: float
    decel_drop_detected: bool
    collision_spike: bool
    active_boxes: List[Tuple[int, int, int, int]] = field(default_factory=list)
    stationary_ratio: float = 0.0
    is_scene_stationary: bool = False
    stopped_dwell_sec: float = 0.0
    dwell_confirmed: bool = False
    frame_diff_mean: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["active_boxes"] = [list(b) for b in self.active_boxes]
        return d


@dataclass
class AudioResult:
    audio_score: float  # 0.0 to 1.0 crash likelihood
    backend: str  # "DSP_HEURISTIC" or "NEURAL_CHECKPOINT"
    rms_db: float
    peak_abs: float
    clipped: bool
    clipped_fraction: float
    max_consecutive_clipped: int
    class_probs: Dict[str, float]  # tire_screech, impact_thud, glass_shatter, air_horn, silence_drop, ambient_rain
    dominant_event: str
    spectrogram_bins: List[float] = field(default_factory=list)  # Downsampled log-energy spectrum for UI
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class FusionResult:
    confidence: float  # 0.0 to 1.0
    raw_confidence: float
    tier: DispatchTier
    fusion_mode: str
    effective_weights: Dict[str, float]
    component_scores: Dict[str, float]
    dwell_confirmed: bool
    suppress_reason: Optional[str] = None
    event_flags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["tier"] = self.tier.value
        return d


@dataclass
class PrivacyArtifact:
    event_id: str
    evidence_path: Optional[str]
    manifest_path: Optional[str]
    sha256_hash: str
    blurred_regions_count: int
    frame_count: int
    pre_sec: float
    post_sec: float
    purpose_code: str
    retention_days: int
    auto_purge_after_iso: str
    dpdp_notice_ref: str
    raw_disk_writes: int = 0
    preview_jpeg_b64: Optional[str] = None
    blur_method: str = "OFFLINE_HEURISTIC"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PipelineOutput:
    frame_meta: Dict[str, Any]
    camera_health: CameraHealthResult
    vision: VisionResult
    audio: AudioResult
    fusion: FusionResult
    ring_buffer_frames: int
    ring_buffer_span_sec: float
    post_event_collecting: bool
    alert_emitted: bool
    event_id: Optional[str]
    irad_payload: Optional[Dict[str, Any]]
    lora_packet: Optional[Dict[str, Any]]
    privacy_artifact: Optional[PrivacyArtifact]
    trauma_card: Dict[str, Any]
    latency_ms: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "frame_meta": self.frame_meta,
            "camera_health": self.camera_health.to_dict(),
            "vision": self.vision.to_dict(),
            "audio": self.audio.to_dict(),
            "fusion": self.fusion.to_dict(),
            "ring_buffer_frames": self.ring_buffer_frames,
            "ring_buffer_span_sec": round(self.ring_buffer_span_sec, 2),
            "post_event_collecting": self.post_event_collecting,
            "alert_emitted": self.alert_emitted,
            "event_id": self.event_id,
            "irad_payload": self.irad_payload,
            "lora_packet": self.lora_packet,
            "privacy_artifact": self.privacy_artifact.to_dict() if self.privacy_artifact else None,
            "trauma_card": self.trauma_card,
            "latency_ms": round(self.latency_ms, 2),
        }
