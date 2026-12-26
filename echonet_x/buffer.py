"""RAM-Only Rolling 10-Second Ring Buffer (5s pre + 5s post).

Strict DPDP privacy design: continuous raw frames and audio PCM chunks stay
solely in bounded volatile memory (collections.deque). Only when a verified
alert triggers and completes its post-event window is the 10s snapshot handed
to the privacy blurring exporter.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Deque, Dict, List, Optional

import numpy as np


@dataclass
class BufferedSample:
    frame_index: int
    timestamp_sec: float
    frame_bgr: np.ndarray
    audio_chunk: np.ndarray
    active_boxes: List[Any]
    motion_ratio: float
    visibility_score: float
    audio_score: float
    imu_peak_g: float


@dataclass
class FinalizedEventWindow:
    event_id: str
    trigger_timestamp_sec: float
    pre_sec: float
    post_sec: float
    samples: List[BufferedSample]
    dwell_ratio_after_trigger: float
    dwell_confirmed: bool


class RollingRingBuffer:
    """Bounded RAM-only circular buffer managing pre/post-event capture."""

    def __init__(self, pre_sec: float = 5.0, post_sec: float = 5.0, fps: int = 10) -> None:
        self.pre_sec = float(pre_sec)
        self.post_sec = float(post_sec)
        self.fps = max(1, int(fps))
        self.max_frames = max(10, int(round((self.pre_sec + self.post_sec) * self.fps)) + 2)
        self._buf: Deque[BufferedSample] = deque(maxlen=self.max_frames)

        self._active_event_id: Optional[str] = None
        self._trigger_ts: Optional[float] = None
        self._post_samples: List[BufferedSample] = []
        self._pre_snapshot: List[BufferedSample] = []

    def reset(self) -> None:
        self._buf.clear()
        self._active_event_id = None
        self._trigger_ts = None
        self._post_samples = []
        self._pre_snapshot = []

    @property
    def frame_count(self) -> int:
        return len(self._buf)

    @property
    def span_sec(self) -> float:
        if len(self._buf) < 2:
            return 0.0
        return max(0.0, self._buf[-1].timestamp_sec - self._buf[0].timestamp_sec)

    @property
    def is_collecting_post(self) -> bool:
        return self._active_event_id is not None

    def push(self, sample: BufferedSample) -> Optional[FinalizedEventWindow]:
        """Push one frame+audio sample into RAM ring buffer.

        Returns a FinalizedEventWindow if an active post-event capture has completed.
        """
        self._buf.append(sample)
        if self._active_event_id is None or self._trigger_ts is None:
            return None

        self._post_samples.append(sample)
        elapsed_post = sample.timestamp_sec - self._trigger_ts
        if elapsed_post >= self.post_sec:
            return self.finalize_active()
        return None

    def trigger_event(self, event_id: str, trigger_timestamp_sec: float) -> None:
        """Start collecting the post-event window without blocking real-time processing."""
        if self._active_event_id is not None:
            return
        self._active_event_id = event_id
        self._trigger_ts = trigger_timestamp_sec
        cutoff = trigger_timestamp_sec - self.pre_sec
        self._pre_snapshot = [s for s in self._buf if s.timestamp_sec >= cutoff]
        self._post_samples = []

    def finalize_active(self, stationary_motion_ratio: float = 0.012) -> Optional[FinalizedEventWindow]:
        """Finalize and return the active event window immediately (used at end-of-stream or post timeout)."""
        if self._active_event_id is None or self._trigger_ts is None:
            return None
        combined = self._pre_snapshot + self._post_samples
        if self._post_samples:
            stationary_count = sum(1 for s in self._post_samples if s.motion_ratio <= stationary_motion_ratio)
            dwell_ratio = stationary_count / float(len(self._post_samples))
        else:
            dwell_ratio = 0.0
        dwell_ok = dwell_ratio >= 0.45

        win = FinalizedEventWindow(
            event_id=self._active_event_id,
            trigger_timestamp_sec=self._trigger_ts,
            pre_sec=self.pre_sec,
            post_sec=self.post_sec,
            samples=combined,
            dwell_ratio_after_trigger=round(dwell_ratio, 3),
            dwell_confirmed=dwell_ok,
        )
        self._active_event_id = None
        self._trigger_ts = None
        self._pre_snapshot = []
        self._post_samples = []
        return win

    def get_recent_window(self, max_frames: int = 20) -> List[BufferedSample]:
        """Read-only slice from RAM ring buffer for dashboard previews."""
        items = list(self._buf)
        return items[-max_frames:]

    def summary(self) -> Dict[str, Any]:
        return {
            "frames": self.frame_count,
            "max_frames": self.max_frames,
            "span_sec": round(self.span_sec, 2),
            "pre_sec": self.pre_sec,
            "post_sec": self.post_sec,
            "collecting_post": self.is_collecting_post,
            "active_event_id": self._active_event_id,
        }
