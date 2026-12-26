"""Unified Input Adapter for EchoNet-X v2.

Supports:
- Synthetic procedural scenario generator (zero copyrighted media)
- Local MP4 video (+ optional WAV audio replay)
- USB / laptop webcam index (e.g., 0, 1)
- RTSP CCTV URL (legacy DVR via HDMI-to-USB dongle or IP CCTV)
"""

from __future__ import annotations

import wave
from pathlib import Path
from typing import Iterator, Optional

import cv2
import numpy as np

from .models import FrameInput
from .synthetic import generate_scenario


def _load_wav_mono_float32(wav_path: Path, target_sr: int = 16000) -> tuple[np.ndarray, int]:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
    if sampwidth == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth} bytes")
    if n_channels > 1:
        data = data.reshape(-1, n_channels).mean(axis=1)
    if sr != target_sr and data.size > 0:
        new_len = max(1, int(round(data.size * (target_sr / float(sr)))))
        old_idx = np.linspace(0.0, 1.0, data.size)
        new_idx = np.linspace(0.0, 1.0, new_len)
        data = np.interp(new_idx, old_idx, data).astype(np.float32)
        sr = target_sr
    return data, sr


def iter_synthetic(
    scenario_name: str,
    width: int = 480,
    height: int = 270,
    fps: int = 10,
    sample_rate: int = 16000,
    seed: int = 42,
) -> Iterator[FrameInput]:
    return generate_scenario(
        scenario_name, width=width, height=height, fps=fps, sample_rate=sample_rate, seed=seed
    )


def iter_video_source(
    source: str | int,
    *,
    wav_path: Optional[str | Path] = None,
    width: int = 480,
    height: int = 270,
    target_fps: int = 10,
    sample_rate: int = 16000,
    max_frames: Optional[int] = None,
    source_label: Optional[str] = None,
) -> Iterator[FrameInput]:
    """Stream frames from an RTSP URL, USB webcam index, or local MP4 file."""
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        raise RuntimeError(f"Unable to open video source: {source}")

    audio_data: Optional[np.ndarray] = None
    if wav_path:
        audio_data, sample_rate = _load_wav_mono_float32(Path(wav_path), target_sr=sample_rate)

    src_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    if src_fps <= 1.0 or src_fps > 120.0:
        src_fps = float(target_fps)
    step_sec = 1.0 / float(max(1, target_fps))
    chunk_len = int(round(sample_rate * step_sec))

    label = source_label or (
        f"WEBCAM:{source}" if isinstance(source, int) else (
            "RTSP_CCTV" if str(source).lower().startswith("rtsp://") else f"VIDEO:{Path(str(source)).name}"
        )
    )

    raw_idx = 0
    out_idx = 0
    next_emit_t = 0.0
    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                break
            raw_t = raw_idx / src_fps
            raw_idx += 1
            if raw_t + 1e-6 < next_emit_t:
                continue
            next_emit_t += step_sec

            resized = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
            t_sec = raw_t
            if audio_data is not None:
                start = int(round(t_sec * sample_rate))
                end = start + chunk_len
                if start < audio_data.size:
                    chunk = audio_data[start:end]
                    if chunk.size < chunk_len:
                        chunk = np.pad(chunk, (0, chunk_len - chunk.size))
                else:
                    chunk = np.zeros(chunk_len, dtype=np.float32)
            else:
                # Silence placeholder when live camera stream has no attached audio mic feed
                chunk = np.zeros(chunk_len, dtype=np.float32)

            yield FrameInput(
                frame_index=out_idx,
                timestamp_sec=t_sec,
                frame_bgr=resized,
                audio_chunk=chunk,
                sample_rate=sample_rate,
                source_label=label,
                weather_condition="clear",
            )
            out_idx += 1
            if max_frames is not None and out_idx >= max_frames:
                break
    finally:
        cap.release()
