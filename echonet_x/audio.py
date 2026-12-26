"""Road-Specific Acoustic AI + INMP441 Clipping Guard.

Replaces the August 2026 PDF's screams/crying vocalization targets with
road-crash acoustics:
  - tire_screech (sustained narrowband 1.8–4.8 kHz harmonic energy)
  - impact_thud  (sharp low-frequency 40–280 Hz broadband impulse)
  - glass_shatter (high-frequency 4.5–7.8 kHz transient crackle bursts)
  - air_horn     (strong sustained tonal 300–950 Hz burst, high crest regularity)
  - silence_drop (abrupt dB drop relative to rolling ambient floor post-impact)
  - ambient_rain (broadband elevated stationary noise floor)

Also implements an explicit amplitude/saturation clipping guard modeling
INMP441's ~120 dB SPL acoustic overload point (AOP).

NOTE ON MODEL HONESTY:
The built-in backend is `"DSP_HEURISTIC"` — a lightweight NumPy/SciPy
spectral feature classifier runnable on laptops and Raspberry Pi 4 without
GPU downloads. A fine-tuned neural checkpoint (e.g., trained on
MIVIA-AED-ROAD / AudioSet) plugs directly into `AudioClassifierProtocol` via
`config.audio.checkpoint_path`.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Protocol

import numpy as np

from .models import AudioResult


class AudioClassifierProtocol(Protocol):
    """Plugin interface for optional fine-tuned neural audio checkpoints."""

    def predict(self, waveform: np.ndarray, sample_rate: int) -> Dict[str, float]:
        ...


def _sigmoid(x: float) -> float:
    x = max(-20.0, min(20.0, x))
    return 1.0 / (1.0 + float(np.exp(-x)))


def _max_consecutive_true(mask: np.ndarray) -> int:
    if mask.size == 0:
        return 0
    best = 0
    run = 0
    for val in mask:
        if val:
            run += 1
            if run > best:
                best = run
        else:
            run = 0
    return best


class RoadAudioAnalyzer:
    """Lightweight spectral DSP classifier with explicit clipping guard."""

    def __init__(
        self,
        cfg: Optional[Dict[str, Any]] = None,
        neural_model: Optional[AudioClassifierProtocol] = None,
    ) -> None:
        cfg = cfg or {}
        self.sample_rate = int(cfg.get("sample_rate", 16000))
        self.clip_threshold = float(cfg.get("clip_threshold", 0.96))
        self.clip_fraction_flag = float(cfg.get("clip_fraction_flag", 0.015))
        self.clip_consecutive_flag = int(cfg.get("clip_consecutive_flag", 6))
        self.checkpoint_path = cfg.get("checkpoint_path")
        self.neural_model = neural_model

        self._rms_history: Deque[float] = deque(maxlen=30)
        self._recent_impact_frames: int = 0
        self._recent_screech_frames: int = 0
        self._recent_glass_frames: int = 0
        self._latched_audio_score: float = 0.0

        self.backend = "DSP_HEURISTIC"
        self.backend_note = (
            "Built-in lightweight NumPy spectral DSP heuristic (zero external weights). "
            "Set audio.checkpoint_path to plug in a MIVIA-AED-ROAD / AudioSet fine-tuned model."
        )
        if self.neural_model is not None:
            self.backend = "NEURAL_CHECKPOINT"
            self.backend_note = "Using injected AudioClassifierProtocol neural checkpoint."
        elif self.checkpoint_path and Path(str(self.checkpoint_path)).exists():
            # Checkpoint hook recognized; users supply loader matching their framework (ONNX/TFLite/PyTorch)
            self.backend_note = (
                f"Checkpoint path '{self.checkpoint_path}' found; custom loader not attached, "
                "falling back honestly to DSP_HEURISTIC."
            )

    def reset(self) -> None:
        self._rms_history.clear()
        self._recent_impact_frames = 0
        self._recent_screech_frames = 0
        self._recent_glass_frames = 0
        self._latched_audio_score = 0.0

    def analyze(self, audio_chunk: np.ndarray, sample_rate: Optional[int] = None) -> AudioResult:
        sr = int(sample_rate or self.sample_rate)
        if audio_chunk is None or len(audio_chunk) == 0:
            return AudioResult(
                audio_score=0.0,
                backend=self.backend,
                rms_db=-96.0,
                peak_abs=0.0,
                clipped=False,
                clipped_fraction=0.0,
                max_consecutive_clipped=0,
                class_probs={
                    "tire_screech": 0.0,
                    "impact_thud": 0.0,
                    "glass_shatter": 0.0,
                    "air_horn": 0.0,
                    "silence_drop": 0.0,
                    "ambient_rain": 0.0,
                },
                dominant_event="silence",
                spectrogram_bins=[0.0] * 32,
                notes="Empty audio chunk received.",
            )

        x = np.asarray(audio_chunk, dtype=np.float32)
        if x.ndim > 1:
            x = np.mean(x, axis=1)
        x = np.nan_to_num(x, nan=0.0, posinf=1.0, neginf=-1.0)

        # 1. Explicit INMP441 120 dB SPL Clipping Guard
        peak_abs = float(np.max(np.abs(x)))
        clip_mask = np.abs(x) >= self.clip_threshold
        clipped_fraction = float(np.mean(clip_mask))
        max_consec = _max_consecutive_true(clip_mask)
        clipped = bool(
            clipped_fraction >= self.clip_fraction_flag
            or max_consec >= self.clip_consecutive_flag
        )

        # 2. Time-domain energy & crest factor
        rms = float(np.sqrt(np.mean(x * x) + 1e-12))
        rms_db = float(20.0 * np.log10(max(rms, 1e-5)))
        crest = peak_abs / max(rms, 1e-5)

        # 3. FFT Spectrum (windowed)
        n = len(x)
        win = np.hanning(n).astype(np.float32)
        spec = np.abs(np.fft.rfft(x * win)) / max(1.0, n / 2.0)
        freqs = np.fft.rfftfreq(n, d=1.0 / sr)
        power = spec * spec + 1e-12
        total_power = float(np.sum(power))

        def band_power(f_lo: float, f_hi: float) -> float:
            mask = (freqs >= f_lo) & (freqs < f_hi)
            if not np.any(mask):
                return 0.0
            return float(np.sum(power[mask]))

        def band_ratio(f_lo: float, f_hi: float) -> float:
            return band_power(f_lo, f_hi) / total_power

        def band_flatness(f_lo: float, f_hi: float) -> float:
            mask = (freqs >= f_lo) & (freqs < f_hi)
            vals = power[mask]
            if vals.size < 2:
                return 1.0
            gmean = float(np.exp(np.mean(np.log(vals + 1e-12))))
            amean = float(np.mean(vals))
            return gmean / max(amean, 1e-12)

        def band_peak_ratio(f_lo: float, f_hi: float) -> float:
            mask = (freqs >= f_lo) & (freqs < f_hi)
            vals = power[mask]
            if vals.size == 0:
                return 0.0
            return float(np.max(vals) / max(float(np.mean(vals)), 1e-12))

        low_r = band_ratio(35.0, 280.0)
        horn_r = band_ratio(280.0, 980.0)
        screech_r = band_ratio(1750.0, 4600.0)
        glass_r = band_ratio(4600.0, min(7900.0, sr * 0.49))

        horn_peak = band_peak_ratio(280.0, 980.0)
        screech_peak = band_peak_ratio(1750.0, 4600.0)
        glass_peak = band_peak_ratio(4600.0, min(7900.0, sr * 0.49))
        glass_flatness = band_flatness(4600.0, min(7900.0, sr * 0.49))
        full_flatness = band_flatness(200.0, min(7000.0, sr * 0.45))

        # 4. Event heuristics (calibrated to distinguish screech/thud/glass vs horn/rain/hiss)
        # Impact thud: sharp low-freq spike + high energy + impulse crest (or heavy broadband hit)
        # Do NOT let a clipped tonal air-horn masquerade as an impact thud.
        horn_like_tone = horn_r > 0.45 and horn_peak > 12.0
        impact_raw = (
            low_r * 1.4
            + (0.35 if rms_db > -22.0 else 0.0)
            + (0.28 if crest > 3.2 else 0.0)
            + (0.22 if (clipped and not horn_like_tone) else 0.0)
        )
        p_impact = _sigmoid((impact_raw - 1.08) * 6.0) if (rms_db > -30.0 and low_r > 0.25) else 0.02

        # Tire screech: strong tonal peaky energy in 1.75-4.6 kHz (suppress flat white/rain noise)
        screech_raw = (
            screech_r * 1.9
            + min(0.65, screech_peak / 32.0)
            + (0.15 if rms_db > -28.0 else 0.0)
            - (0.35 if (full_flatness > 0.42 and screech_peak < 10.0) else 0.0)
        )
        p_screech = (
            _sigmoid((screech_raw - 1.22) * 6.0)
            if (rms_db > -30.0 and screech_r > 0.24 and screech_peak > 6.5)
            else 0.02
        )

        # Glass shatter: high-freq crackle energy (4.6-7.9 kHz) WITH spectral peakiness/transients.
        # Broadband white noise / road hiss naturally puts ~41% of power in 4.6-7.9 kHz with
        # high flatness (~0.55), so requiring peakiness & low flatness prevents false shatter alerts.
        glass_raw = (
            glass_r * 1.65
            + min(0.75, glass_peak / 18.0)
            + (0.20 if crest > 3.0 else 0.0)
            + (0.15 if rms_db > -26.0 else 0.0)
            - (0.55 if (glass_flatness > 0.42 and glass_peak < 10.0) else 0.0)
        )
        p_glass = (
            _sigmoid((glass_raw - 1.18) * 6.0)
            if (rms_db > -28.0 and glass_r > 0.20 and (glass_peak > 6.5 or glass_flatness < 0.36))
            else 0.02
        )

        # Air horn / honk burst: loud sustained tonal 280-980 Hz with low crest factor
        horn_raw = horn_r * 1.9 + min(0.6, horn_peak / 35.0) + (0.20 if crest < 2.6 else -0.15)
        p_horn = _sigmoid((horn_raw - 1.25) * 6.0) if (rms_db > -26.0 and horn_r > 0.42) else 0.02

        # Ambient rain noise: broadband high spectral flatness, moderate RMS, low crest
        rain_raw = full_flatness * 1.5 + (0.25 if -36.0 < rms_db < -14.0 else 0.0) + (0.20 if crest < 3.4 else -0.1)
        p_rain = _sigmoid((rain_raw - 1.02) * 5.0) if full_flatness > 0.35 else 0.04

        # Post-crash sudden silence drop: sharp drop relative to rolling baseline after an impact/screech
        prev_baseline = float(np.median(list(self._rms_history))) if len(self._rms_history) >= 6 else rms_db
        drop_db = prev_baseline - rms_db
        had_acute = (self._recent_impact_frames > 0 or self._recent_screech_frames > 0 or self._recent_glass_frames > 0)
        if had_acute and drop_db >= 9.0 and rms_db < -28.0:
            p_silence_drop = _sigmoid((drop_db - 10.0) * 0.45)
        else:
            p_silence_drop = 0.01

        self._rms_history.append(rms_db)

        probs: Dict[str, float] = {
            "tire_screech": round(p_screech, 3),
            "impact_thud": round(p_impact, 3),
            "glass_shatter": round(p_glass, 3),
            "air_horn": round(p_horn, 3),
            "silence_drop": round(p_silence_drop, 3),
            "ambient_rain": round(p_rain, 3),
        }

        if self.neural_model is not None:
            neural_probs = self.neural_model.predict(x, sr)
            probs.update({k: round(float(v), 3) for k, v in neural_probs.items() if k in probs})

        # Update short event-memory counters AFTER neural override so both DSP and neural checkpoints
        # properly drive sequence corroboration (screech -> thud -> glass -> silence).
        self._recent_impact_frames = 25 if probs["impact_thud"] >= 0.48 else max(0, self._recent_impact_frames - 1)
        self._recent_screech_frames = 25 if probs["tire_screech"] >= 0.48 else max(0, self._recent_screech_frames - 1)
        self._recent_glass_frames = 25 if probs["glass_shatter"] >= 0.48 else max(0, self._recent_glass_frames - 1)
        had_acute = (
            self._recent_impact_frames > 0
            or self._recent_screech_frames > 0
            or self._recent_glass_frames > 0
        )

        # Compute overall acoustic crash score (air horn and rain are hard negatives, NOT crashes)
        crash_peak = max(
            probs["impact_thud"] * 0.92,
            probs["glass_shatter"] * 0.85,
            probs["tire_screech"] * 0.62,
        )
        # Sequence bonus when multiple crash signatures co-occur within ~2.5s
        combo_count = int(self._recent_impact_frames > 0) + int(self._recent_screech_frames > 0) + int(self._recent_glass_frames > 0)
        seq_bonus = 0.14 if combo_count >= 2 else 0.0
        if combo_count >= 3:
            seq_bonus += 0.10
        if probs["silence_drop"] >= 0.45 and had_acute:
            seq_bonus += 0.12

        # Hard-negative damping when pure air horn dominates without impact/glass
        horn_penalty = 0.25 if (probs["air_horn"] > 0.60 and probs["impact_thud"] < 0.45 and probs["glass_shatter"] < 0.40) else 0.0
        # Clipping uncertainty note: reduce audio confidence slightly when saturated (120 dB SPL AOP)
        clip_penalty = 0.15 if clipped else 0.0

        instant_score = max(0.0, min(1.0, crash_peak + seq_bonus - horn_penalty - clip_penalty))
        if instant_score > self._latched_audio_score:
            self._latched_audio_score = instant_score
        else:
            # Decay slowly so fusion can corroborate with stopped-wreckage dwell
            decay = 0.955 if combo_count >= 2 else 0.90
            self._latched_audio_score *= decay

        audio_score = max(0.0, min(1.0, max(instant_score, self._latched_audio_score)))

        dominant_event = max(probs.items(), key=lambda kv: kv[1])[0]
        if max(probs.values()) < 0.22:
            dominant_event = "ambient_quiet" if rms_db < -34.0 else "ambient_traffic"

        # 32-bin normalized log-magnitude spectrum for dashboard canvas
        bins = self._make_spectrogram_bins(spec, freqs, n_bins=32)

        notes = self.backend_note
        if clipped:
            notes = (
                f"AUDIO_CLIPPED: {clipped_fraction * 100:.1f}% saturated samples "
                f"(max run {max_consec}) — exceeds INMP441 ~120 dB SPL AOP proxy."
            )

        return AudioResult(
            audio_score=round(audio_score, 3),
            backend=self.backend,
            rms_db=round(rms_db, 1),
            peak_abs=round(peak_abs, 3),
            clipped=clipped,
            clipped_fraction=round(clipped_fraction, 4),
            max_consecutive_clipped=max_consec,
            class_probs=probs,
            dominant_event=dominant_event,
            spectrogram_bins=bins,
            notes=notes,
        )

    @staticmethod
    def _make_spectrogram_bins(spec: np.ndarray, freqs: np.ndarray, n_bins: int = 32) -> List[float]:
        max_f = min(8000.0, float(freqs[-1])) if freqs.size > 0 else 8000.0
        edges = np.linspace(0.0, max_f, n_bins + 1)
        out: List[float] = []
        for i in range(n_bins):
            mask = (freqs >= edges[i]) & (freqs < edges[i + 1])
            val = float(np.mean(spec[mask])) if np.any(mask) else 0.0
            db = 20.0 * np.log10(max(val, 1e-5))
            norm = max(0.0, min(1.0, (db + 70.0) / 65.0))
            out.append(round(norm, 3))
        return out
