"""Health-Gated Dynamic Reliability Fusion Engine.

Fixes the August 2026 PDF's fatal AND-fusion blind spot where pitch-black
night, headlight glare, monsoon fog, or a frozen RTSP feed suppressed real
crash alerts because Vision confidence collapsed to zero.

Supports both:
- `auto_health_gated` mode (dynamically reweights Vision / Audio / IMU)
- `manual` mode (dashboard slider override for live demos)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .models import AudioResult, CameraHealthResult, DispatchTier, FusionResult, VisionResult


class HealthGatedFusionEngine:
    """Dynamically fuses Vision, Road Audio, and IMU signals gated by sensor health."""

    def __init__(self, cfg: Optional[Dict[str, Any]] = None) -> None:
        cfg = cfg or {}
        base = cfg.get("base_weights", {})
        self.mode: str = str(cfg.get("mode", "auto_health_gated"))
        self.base_w_vision = float(base.get("vision", 0.48))
        self.base_w_audio = float(base.get("audio", 0.34))
        self.base_w_imu = float(base.get("imu", 0.18))
        self.manual_weights: Dict[str, float] = {
            "vision": self.base_w_vision,
            "audio": self.base_w_audio,
            "imu": self.base_w_imu,
        }

        self.verify_threshold = float(cfg.get("verify_threshold", 0.36))
        self.dispatch_threshold = float(cfg.get("dispatch_108_threshold", 0.56))
        self.critical_threshold = float(cfg.get("multi_unit_critical_threshold", 0.76))
        self.min_audio_for_rescue = float(cfg.get("min_audio_for_rescue", 0.42))
        self.min_imu_for_rescue = float(cfg.get("min_imu_for_rescue", 0.55))

    def set_weights(self, mode: str, vision: float, audio: float, imu: float) -> None:
        if mode not in ("auto_health_gated", "manual"):
            raise ValueError(f"Unsupported fusion mode: {mode}")
        v = max(0.0, float(vision))
        a = max(0.0, float(audio))
        i = max(0.0, float(imu))
        total = v + a + i
        if total <= 1e-6:
            raise ValueError("At least one fusion weight (vision, audio, imu) must be > 0")
        self.mode = mode
        self.manual_weights = {
            "vision": v / total,
            "audio": a / total,
            "imu": i / total,
        }

    @staticmethod
    def _normalize_imu_score(imu_peak_g: float) -> float:
        """Map MPU6050 impact peak acceleration (g above 1g baseline) to [0, 1]."""
        g = max(0.0, float(imu_peak_g))
        if g < 0.8:
            return 0.0
        # 1.5g -> ~0.28, 3.0g -> ~0.68, 4.5g+ -> 1.0
        return max(0.0, min(1.0, (g - 0.8) / 3.2))

    def fuse(
        self,
        health: CameraHealthResult,
        vision: VisionResult,
        audio: AudioResult,
        imu_peak_g: float = 0.0,
        radar_presence: bool = False,
    ) -> FusionResult:
        imu_score = self._normalize_imu_score(imu_peak_g)
        vis_score = 0.0 if health.frozen_feed else vision.vision_score
        aud_score = audio.audio_score

        flags: List[str] = list(health.flags)
        if audio.clipped:
            flags.append("AUDIO_CLIPPED")
        if vision.dwell_confirmed:
            flags.append("DWELL_CONFIRMED")
        if radar_presence:
            flags.append("RADAR_NEAR_ZONE")

        # 1. Compute effective weights
        if self.mode == "manual":
            wv = self.manual_weights["vision"]
            wa = self.manual_weights["audio"]
            wi = self.manual_weights["imu"]
            fusion_mode = "MANUAL_OVERRIDE"
        else:
            vis_rel = max(0.0, min(1.0, health.visibility_score / 100.0))
            if health.frozen_feed or health.status.value == "BLACKOUT":
                vis_rel = 0.0
            elif health.degraded_vision:
                vis_rel *= 0.45

            aud_rel = 0.55 if audio.clipped else 1.0
            imu_rel = 1.0

            wv_raw = self.base_w_vision * vis_rel
            wa_raw = self.base_w_audio * aud_rel
            wi_raw = self.base_w_imu * imu_rel

            total = max(1e-6, wv_raw + wa_raw + wi_raw)
            wv = wv_raw / total
            wa = wa_raw / total
            wi = wi_raw / total

            if health.frozen_feed or health.status.value == "BLACKOUT":
                fusion_mode = "AUDIO_IMU_RESCUE"
            elif health.degraded_vision and audio.clipped:
                fusion_mode = "SINGLE_MODALITY_DEGRADED"
            elif health.degraded_vision:
                fusion_mode = "AUDIO_IMU_RESCUE"
            elif audio.clipped:
                fusion_mode = "VISION_LED_CLIPPED_AUDIO"
            else:
                fusion_mode = "MULTIMODAL_BALANCED"

        raw_conf = wv * vis_score + wa * aud_score + wi * imu_score
        # Small boost when radar confirms a stationary/near-zone object in degraded visibility
        if radar_presence and (aud_score >= 0.35 or imu_score >= 0.35):
            raw_conf = min(1.0, raw_conf + 0.07)

        # Modality rescue bonus: strong audio + IMU crash sequence in dark/glare/frozen camera
        if fusion_mode == "AUDIO_IMU_RESCUE" and aud_score >= self.min_audio_for_rescue and imu_score >= self.min_imu_for_rescue:
            raw_conf = max(raw_conf, min(0.95, 0.52 * aud_score + 0.48 * imu_score + 0.10))
            flags.append("RESCUE_CORROBORATED")

        # Hard-negative & transient suppression logic
        suppress_reason: Optional[str] = None
        conf = raw_conf

        # Suppress pure air-horn burst when no impact/decel/IMU/dwell corroborates it
        if (
            audio.class_probs.get("air_horn", 0.0) >= 0.55
            and audio.class_probs.get("impact_thud", 0.0) < 0.42
            and imu_score < 0.30
            and not vision.dwell_confirmed
        ):
            conf *= 0.45
            suppress_reason = "AIR_HORN_HARD_NEGATIVE"

        # Suppress transient pothole/speed-bump spike if scene keeps moving and no screech/glass
        if (
            not vision.dwell_confirmed
            and not health.frozen_feed
            and health.visibility_score >= 45.0
            and vision.motion_ratio > 0.03
            and audio.class_probs.get("glass_shatter", 0.0) < 0.40
            and audio.class_probs.get("tire_screech", 0.0) < 0.40
            and imu_score < 0.72
        ):
            conf = min(conf, 0.34)
            suppress_reason = suppress_reason or "NO_STOPPED_WRECKAGE_DWELL"

        # If camera is completely healthy and scene shows continuous steady moving traffic with no dwell
        if (
            health.visibility_score >= 60.0
            and not vision.dwell_confirmed
            and imu_score < 0.25
            and audio.class_probs.get("glass_shatter", 0.0) < 0.45
            and not (audio.class_probs.get("impact_thud", 0.0) >= 0.60 and vision.decel_drop_detected)
        ):
            conf = min(conf, 0.35)
            suppress_reason = suppress_reason or "TRANSIENT_WITHOUT_DWELL"

        # Stopped bus / parked vehicle alone (dwell without acoustic/impact anomaly) MUST NOT alert
        if aud_score < 0.25 and imu_score < 0.20 and not vision.collision_spike and not vision.decel_drop_detected:
            conf = min(conf, 0.22)
            suppress_reason = suppress_reason or "STATIONARY_WITHOUT_ANOMALY"

        conf = max(0.0, min(1.0, conf))

        # Actionable dispatch tier mapping (no medical BLACK label!)
        if conf >= self.critical_threshold:
            tier = DispatchTier.MULTI_UNIT_CRITICAL
        elif conf >= self.dispatch_threshold:
            tier = DispatchTier.DISPATCH_108
        elif conf >= self.verify_threshold:
            tier = DispatchTier.VERIFY
        else:
            tier = DispatchTier.NORMAL

        return FusionResult(
            confidence=round(conf, 3),
            raw_confidence=round(raw_conf, 3),
            tier=tier,
            fusion_mode=fusion_mode,
            effective_weights={
                "vision": round(wv, 3),
                "audio": round(wa, 3),
                "imu": round(wi, 3),
            },
            component_scores={
                "vision": round(vis_score, 3),
                "audio": round(aud_score, 3),
                "imu": round(imu_score, 3),
            },
            dwell_confirmed=vision.dwell_confirmed,
            suppress_reason=suppress_reason,
            event_flags=sorted(set(flags)),
        )
