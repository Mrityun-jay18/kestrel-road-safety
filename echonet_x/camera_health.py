"""Camera Health & 0-100% Visibility Score module.

Detects blur (Laplacian variance), headlight bloom/glare (saturated pixels),
rain/fog haze (contrast proxy), blackout/low-light luminance, frozen RTSP
frame hash streaks, and optional MPU6050 pole-tilt alerts.
"""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

from .models import CameraHealthResult, CameraHealthStatus


def _clamp(val: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return float(max(lo, min(hi, val)))


def _scale_score(value: float, bad: float, good: float) -> float:
    if good == bad:
        return 100.0
    if good > bad:
        return _clamp((value - bad) / (good - bad) * 100.0)
    # Inverted (lower is better, e.g., glare fraction)
    return _clamp((bad - value) / (bad - good) * 100.0)


def compute_frame_hash(gray: np.ndarray) -> str:
    """Fast perceptual-like digest of a downsampled grayscale frame to detect frozen RTSP feeds."""
    tiny = cv2.resize(gray, (32, 18), interpolation=cv2.INTER_AREA)
    # Quantize to suppress negligible sensor compression jitter
    quantized = (tiny // 4).astype(np.uint8)
    return hashlib.blake2b(quantized.tobytes(), digest_size=8).hexdigest()


class CameraHealthMonitor:
    """Tracks per-frame optical health and generates maintenance heartbeats."""

    def __init__(self, cfg: Optional[Dict[str, Any]] = None, node_id: int = 1042) -> None:
        cfg = cfg or {}
        self.node_id = node_id
        self.blur_good = float(cfg.get("blur_good_laplacian", 140.0))
        self.blur_bad = float(cfg.get("blur_bad_laplacian", 18.0))
        self.glare_sat_threshold = int(cfg.get("glare_sat_threshold", 245))
        self.glare_bad_fraction = float(cfg.get("glare_bad_fraction", 0.20))
        self.low_light_bad = float(cfg.get("low_light_bad_luma", 28.0))
        self.low_light_good = float(cfg.get("low_light_good_luma", 85.0))
        self.haze_bad_contrast = float(cfg.get("haze_bad_contrast", 18.0))
        self.haze_good_contrast = float(cfg.get("haze_good_contrast", 55.0))
        self.degraded_threshold = float(cfg.get("degraded_visibility_threshold", 55.0))
        self.frozen_frame_count = int(cfg.get("frozen_frame_count", 4))
        self.pole_tilt_alert_deg = float(cfg.get("pole_tilt_alert_deg", 15.0))

        self._last_hash: Optional[str] = None
        self._frozen_streak: int = 0
        self._frames_seen: int = 0

    def reset(self) -> None:
        self._last_hash = None
        self._frozen_streak = 0
        self._frames_seen = 0

    def analyze(
        self,
        frame_bgr: np.ndarray,
        timestamp_sec: float = 0.0,
        pole_tilt_deg: float = 0.0,
    ) -> CameraHealthResult:
        if frame_bgr is None or frame_bgr.size == 0:
            raise ValueError("Empty frame passed to CameraHealthMonitor.analyze")

        self._frames_seen += 1
        if frame_bgr.ndim == 2:
            gray = frame_bgr.astype(np.uint8)
        else:
            gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)

        # 1. Blur (Laplacian variance)
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        blur_score = _scale_score(lap_var, self.blur_bad, self.blur_good)

        # 2. Headlight bloom / glare (saturated pixel fraction)
        sat_frac = float(np.mean(gray >= self.glare_sat_threshold))
        glare_score = _scale_score(sat_frac, self.glare_bad_fraction, 0.01)

        # 3. Rain / fog haze (contrast std proxy + dark-channel brightness lift)
        contrast_std = float(np.std(gray))
        haze_score = _scale_score(contrast_std, self.haze_bad_contrast, self.haze_good_contrast)

        # 4. Blackout / low-light luminance
        mean_luma = float(np.mean(gray))
        luma_score = _scale_score(mean_luma, self.low_light_bad, self.low_light_good)

        # 5. Frozen RTSP feed hash streak
        is_blackout = mean_luma < 16.0
        frame_hash = compute_frame_hash(gray)
        if self._last_hash is not None and frame_hash == self._last_hash:
            self._frozen_streak += 1
        else:
            self._frozen_streak = 1
            self._last_hash = frame_hash
        # Pure pitch-black frames quantize identically to zero; classify them as BLACKOUT,
        # not FROZEN_FEED, so maintenance crews don't waste time rebooting a working RTSP encoder.
        frozen_feed = (self._frozen_streak >= self.frozen_frame_count) and (not is_blackout)

        # 6. Pole tilt flag from optional MPU6050 telemetry
        tilted_pole = abs(float(pole_tilt_deg)) >= self.pole_tilt_alert_deg

        # Weighted visibility score (0-100%)
        visibility = (
            0.30 * blur_score
            + 0.25 * luma_score
            + 0.25 * haze_score
            + 0.20 * glare_score
        )
        # Hard penalties for critical optical failures
        if mean_luma < 14.0:
            visibility = min(visibility, 12.0)
        if sat_frac >= 0.22:
            visibility = min(visibility, 38.0)
        if frozen_feed:
            visibility = 0.0
        if tilted_pole:
            visibility = min(visibility, 40.0)
        visibility = _clamp(visibility, 0.0, 100.0)

        flags: List[str] = []
        if mean_luma < self.low_light_bad:
            flags.append("LOW_LIGHT_BLACKOUT" if is_blackout else "LOW_LIGHT")
        if blur_score < 40.0:
            flags.append("HIGH_BLUR")
        if sat_frac >= 0.10:
            flags.append("HEADLIGHT_GLARE")
        if haze_score < 45.0 and mean_luma >= self.low_light_bad:
            flags.append("RAIN_FOG_HAZE")
        if frozen_feed:
            flags.append("FROZEN_RTSP_FEED")
        if tilted_pole:
            flags.append("POLE_TILT_ALERT")

        if frozen_feed:
            status = CameraHealthStatus.FROZEN_FEED
            degraded = True
        elif tilted_pole:
            status = CameraHealthStatus.TILTED_POLE
            degraded = True
        elif is_blackout:
            status = CameraHealthStatus.BLACKOUT
            degraded = True
        elif visibility < self.degraded_threshold or "HEADLIGHT_GLARE" in flags:
            status = CameraHealthStatus.DEGRADED_VISION
            degraded = True
        else:
            status = CameraHealthStatus.HEALTHY
            degraded = False

        heartbeat = {
            "node_id": self.node_id,
            "timestamp_sec": round(timestamp_sec, 2),
            "frames_seen": self._frames_seen,
            "visibility_score": round(visibility, 1),
            "status": status.value,
            "flags": list(flags),
            "maintenance_required": degraded,
        }

        return CameraHealthResult(
            visibility_score=round(visibility, 1),
            status=status,
            degraded_vision=degraded,
            blur_score=round(blur_score, 1),
            laplacian_var=round(lap_var, 2),
            glare_score=round(glare_score, 1),
            glare_saturated_fraction=round(sat_frac, 4),
            haze_score=round(haze_score, 1),
            contrast_std=round(contrast_std, 2),
            luminance_score=round(luma_score, 1),
            mean_luminance=round(mean_luma, 2),
            frozen_feed=frozen_feed,
            frozen_streak=self._frozen_streak,
            frame_hash=frame_hash,
            tilted_pole=tilted_pole,
            pole_tilt_deg=round(float(pole_tilt_deg), 2),
            flags=flags,
            heartbeat=heartbeat,
        )
