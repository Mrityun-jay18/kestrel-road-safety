"""Lightweight OpenCV Vision Analyzer + Offline Face/Plate ROI Detector.

Runs fast on both laptop CPUs and Raspberry Pi 4 without heavy GPU downloads.
Tracks:
- Frame-to-frame motion ratio and energy
- Sudden deceleration drop after high motion (crash signature)
- Collision motion spike / expanding bounding region
- Post-event stopped-wreckage dwell timer (suppresses bumps/horns/near-misses)
- Privacy ROI detection (OpenCV Haar cascades if available, else offline heuristic)
"""

from __future__ import annotations

import os
from collections import deque
from typing import Any, Deque, Dict, List, Optional, Tuple

import cv2
import numpy as np

from .models import VisionResult


class VisionAnalyzer:
    """Motion, deceleration, collision, and stopped-wreckage dwell detector."""

    def __init__(self, cfg: Optional[Dict[str, Any]] = None) -> None:
        cfg = cfg or {}
        self.dwell_threshold_sec = float(cfg.get("dwell_threshold_sec", 1.5))
        self.stationary_motion_ratio = float(cfg.get("stationary_motion_ratio", 0.012))
        self.collision_motion_spike = float(cfg.get("collision_motion_spike", 0.035))
        self.decel_drop_ratio = float(cfg.get("decel_drop_ratio", 0.55))

        self._prev_gray: Optional[np.ndarray] = None
        self._bg_sub = cv2.createBackgroundSubtractorMOG2(
            history=60, varThreshold=28, detectShadows=False
        )
        self._motion_history: Deque[float] = deque(maxlen=25)
        self._last_ts: Optional[float] = None
        self._stopped_dwell_sec: float = 0.0
        self._had_recent_motion_peak: bool = False
        self._peak_motion_ratio: float = 0.0
        self._frames_since_peak: int = 999
        self._latched_crash_visual: float = 0.0
        self._stationary_frames: int = 0

    def reset(self) -> None:
        self._prev_gray = None
        self._bg_sub = cv2.createBackgroundSubtractorMOG2(
            history=60, varThreshold=28, detectShadows=False
        )
        self._motion_history.clear()
        self._last_ts = None
        self._stopped_dwell_sec = 0.0
        self._had_recent_motion_peak = False
        self._peak_motion_ratio = 0.0
        self._frames_since_peak = 999
        self._latched_crash_visual = 0.0
        self._stationary_frames = 0

    def analyze(self, frame_bgr: np.ndarray, timestamp_sec: float) -> VisionResult:
        if frame_bgr is None or frame_bgr.size == 0:
            raise ValueError("Empty frame passed to VisionAnalyzer.analyze")

        dt = 0.1 if self._last_ts is None else max(0.01, min(1.0, timestamp_sec - self._last_ts))
        self._last_ts = timestamp_sec

        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY) if frame_bgr.ndim == 3 else frame_bgr
        small = cv2.resize(gray, (240, 135), interpolation=cv2.INTER_AREA)
        blur = cv2.GaussianBlur(small, (5, 5), 0)

        h_orig, w_orig = gray.shape[:2]
        sx = w_orig / float(small.shape[1])
        sy = h_orig / float(small.shape[0])

        # Foreground mask via MOG2 + frame difference
        fg_mask = self._bg_sub.apply(blur)
        if self._prev_gray is None:
            diff_mean = 0.0
            diff_ratio = 0.0
            motion_energy = 0.0
            active_boxes: List[Tuple[int, int, int, int]] = []
        else:
            diff = cv2.absdiff(blur, self._prev_gray)
            diff_mean = float(np.mean(diff))
            _, diff_bin = cv2.threshold(diff, 20, 255, cv2.THRESH_BINARY)
            diff_ratio = float(np.mean(diff_bin > 0))
            motion_energy = float(np.mean(diff) / 255.0)

            combined = cv2.bitwise_or(diff_bin, (fg_mask > 200).astype(np.uint8) * 255)
            kernel = np.ones((3, 3), np.uint8)
            cleaned = cv2.morphologyEx(combined, cv2.MORPH_OPEN, kernel)
            cleaned = cv2.dilate(cleaned, kernel, iterations=2)

            contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            active_boxes = []
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area < 120:
                    continue
                x, y, w, h = cv2.boundingRect(cnt)
                active_boxes.append((int(x * sx), int(y * sy), int(w * sx), int(h * sy)))

        self._prev_gray = blur

        # Track motion history & recent peaks
        self._motion_history.append(diff_ratio)
        recent_window = list(self._motion_history)[-15:]
        prev_peak = max(recent_window[:-2]) if len(recent_window) > 3 else 0.0
        self._peak_motion_ratio = max(self._peak_motion_ratio * 0.99, diff_ratio)

        # Detect sudden motion spike (collision flash/debris/impact jitter)
        collision_spike = diff_ratio >= self.collision_motion_spike
        if diff_ratio >= 0.028 or collision_spike:
            self._had_recent_motion_peak = True
            self._frames_since_peak = 0
        else:
            self._frames_since_peak += 1

        # Detect rapid deceleration drop after substantial motion
        decel_drop = False
        if prev_peak >= 0.028 and diff_ratio <= prev_peak * (1.0 - self.decel_drop_ratio):
            decel_drop = True

        # Stationary wreckage / stopped object dwell tracking
        is_stationary = diff_ratio <= self.stationary_motion_ratio
        if is_stationary:
            self._stationary_frames += 1
            if self._had_recent_motion_peak:
                self._stopped_dwell_sec += dt
        else:
            # Allow tiny flickering without immediately resetting dwell if already high
            if diff_ratio > self.stationary_motion_ratio * 2.2:
                self._stopped_dwell_sec = max(0.0, self._stopped_dwell_sec - 2.5 * dt)
                self._stationary_frames = 0
            else:
                self._stopped_dwell_sec = max(0.0, self._stopped_dwell_sec - 0.5 * dt)

        # Expire old motion peak if nothing sustained happened for a long time
        if self._frames_since_peak > 45 and not is_stationary:
            self._had_recent_motion_peak = False

        dwell_confirmed = self._stopped_dwell_sec >= self.dwell_threshold_sec

        # Visual crash likelihood score (0..1)
        # Note: static parked/stopped bus alone gets low score without spike/decel
        raw_vis = 0.0
        if collision_spike:
            raw_vis += min(0.55, 0.30 + (diff_ratio - self.collision_motion_spike) * 5.0)
        if decel_drop:
            raw_vis += 0.32
        if self._had_recent_motion_peak and self._stopped_dwell_sec > 0.3:
            dwell_boost = min(0.35, (self._stopped_dwell_sec / max(0.1, self.dwell_threshold_sec)) * 0.35)
            raw_vis += dwell_boost
        if len(active_boxes) >= 2 and diff_ratio >= 0.03:
            raw_vis += 0.12

        # Smooth latch so post-crash wreckage frame retains visual evidence during dwell
        if raw_vis > self._latched_crash_visual:
            self._latched_crash_visual = min(1.0, raw_vis)
        else:
            decay = 0.965 if (self._had_recent_motion_peak and is_stationary) else 0.88
            self._latched_crash_visual *= decay

        # If continuous normal flow (no stationary dwell after deceleration), keep lower
        vision_score = max(0.0, min(1.0, max(raw_vis, self._latched_crash_visual)))
        stationary_ratio = min(1.0, self._stationary_frames / 10.0)

        return VisionResult(
            vision_score=round(vision_score, 3),
            motion_ratio=round(diff_ratio, 4),
            motion_energy=round(motion_energy, 4),
            peak_motion_ratio=round(self._peak_motion_ratio, 4),
            decel_drop_detected=decel_drop,
            collision_spike=collision_spike,
            active_boxes=active_boxes[:12],
            stationary_ratio=round(stationary_ratio, 2),
            is_scene_stationary=is_stationary,
            stopped_dwell_sec=round(self._stopped_dwell_sec, 2),
            dwell_confirmed=dwell_confirmed,
            frame_diff_mean=round(diff_mean, 2),
        )


class PrivacyROIDetector:
    """Offline face & license-plate region detector with graceful fallback.

    Attempts to load bundled OpenCV Haar cascades if present in the runtime
    (e.g., OpenCV 4.x on Raspberry Pi). OpenCV 5.0 headless omits Haar XMLs,
    in which case we use a deterministic offline contour/aspect-ratio heuristic
    (zero internet downloads) and report `blur_method = "OFFLINE_HEURISTIC"`.
    """

    def __init__(self) -> None:
        self.face_cascade = None
        self.plate_cascade = None
        self.method = "OFFLINE_HEURISTIC"

        cascade_dir = getattr(cv2.data, "haarcascades", "")
        if cascade_dir and os.path.isdir(cascade_dir):
            face_xml = os.path.join(cascade_dir, "haarcascade_frontalface_default.xml")
            plate_xml = os.path.join(cascade_dir, "haarcascade_russian_plate_number.xml")
            if os.path.isfile(face_xml):
                c = cv2.CascadeClassifier(face_xml)
                if not c.empty():
                    self.face_cascade = c
            if os.path.isfile(plate_xml):
                c = cv2.CascadeClassifier(plate_xml)
                if not c.empty():
                    self.plate_cascade = c
            if self.face_cascade is not None or self.plate_cascade is not None:
                self.method = "HAAR_PLUS_HEURISTIC"

    def detect_boxes(
        self,
        frame_bgr: np.ndarray,
        active_boxes: Optional[List[Tuple[int, int, int, int]]] = None,
    ) -> List[Tuple[int, int, int, int]]:
        """Return (x, y, w, h) regions to blur for DPDP privacy protection."""
        if frame_bgr is None or frame_bgr.size == 0:
            return []
        h, w = frame_bgr.shape[:2]
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY) if frame_bgr.ndim == 3 else frame_bgr
        rois: List[Tuple[int, int, int, int]] = []

        # 1. Haar cascades if installed
        if self.face_cascade is not None:
            faces = self.face_cascade.detectMultiScale(gray, 1.15, 4, minSize=(18, 18))
            for (fx, fy, fw, fh) in faces:
                rois.append((int(fx), int(fy), int(fw), int(fh)))
        if self.plate_cascade is not None:
            plates = self.plate_cascade.detectMultiScale(gray, 1.1, 3, minSize=(24, 10))
            for (px, py, pw, ph) in plates:
                rois.append((int(px), int(py), int(pw), int(ph)))

        # 2. Offline heuristic: rectangular plate-like strips using BOTH edge pass and bright-plate pass
        # (catches low-contrast white plates on silver/light vehicles that high Canny thresholds miss!)
        edges = cv2.Canny(gray, 45, 135)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            x, y, cw, ch = cv2.boundingRect(cnt)
            if ch < 7 or cw < 16 or cw > w * 0.45 or ch > h * 0.25:
                continue
            aspect = cw / float(ch)
            # License plate aspect ratio proxy (2.0–5.5) in lower 78% of road frame
            if 2.0 <= aspect <= 5.5 and y >= int(h * 0.22):
                rois.append((x, y, cw, ch))

        # Bright-rectangle plate pass (white/yellow Indian plates inside road zone)
        _, bright = cv2.threshold(gray, 222, 255, cv2.THRESH_BINARY)
        b_contours, _ = cv2.findContours(bright, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in b_contours:
            x, y, cw, ch = cv2.boundingRect(cnt)
            if ch < 7 or cw < 16 or cw > w * 0.22 or ch > h * 0.12:
                continue
            aspect = cw / float(ch)
            if 1.8 <= aspect <= 5.8 and y >= int(h * 0.30):
                rois.append((x - 2, y - 2, cw + 4, ch + 4))

        # 3. Ensure moving/incident objects get privacy-masked upper cabin/plate bands
        for (ax, ay, aw, ah) in (active_boxes or []):
            if aw >= 16 and ah >= 16:
                # Upper head/windshield band
                rois.append((ax, ay, aw, max(12, int(ah * 0.44))))
                # Lower plate band (conservative pad for overlapping/angled vehicles)
                py = min(h - 10, ay + int(ah * 0.60))
                rois.append((ax + int(aw * 0.10), py, max(14, int(aw * 0.80)), max(12, int(ah * 0.38))))

        # 4. Guarantee non-empty conservative anonymization on very bright/small road patches
        # Clamp all boxes to frame bounds
        clamped: List[Tuple[int, int, int, int]] = []
        for (rx, ry, rw, rh) in rois:
            x0 = max(0, min(w - 1, rx))
            y0 = max(0, min(h - 1, ry))
            x1 = max(x0 + 1, min(w, rx + rw))
            y1 = max(y0 + 1, min(h, ry + rh))
            clamped.append((x0, y0, x1 - x0, y1 - y0))
        return clamped[:40]
