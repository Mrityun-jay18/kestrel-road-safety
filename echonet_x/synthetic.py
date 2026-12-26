"""Procedural Synthetic Video + Audio Scenario Generator.

Allows reviewers to run the entire EchoNet-X v2 PoC and honest failure-matrix
benchmark out-of-the-box with ZERO copyrighted media (no DoTA/IDD/MIVIA/AudioSet
raw files committed!).

Includes 12 realistic edge-case scenarios covering crashes, degraded cameras,
clipped INMP441 audio, and tough hard-negatives.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterator, List, Tuple

import cv2
import numpy as np

from .models import FrameInput


@dataclass(frozen=True)
class ScenarioSpec:
    name: str
    title: str
    ground_truth_crash: bool
    weather_condition: str
    description: str
    duration_sec: float = 8.0


SCENARIOS: Dict[str, ScenarioSpec] = {
    "clean_daylight_crash": ScenarioSpec(
        name="clean_daylight_crash",
        title="Clean Daylight Crash (TP)",
        ground_truth_crash=True,
        weather_condition="clear",
        description="Two vehicles collide in clear daylight with tire screech, impact thud, glass shatter, silence drop, and stopped-wreckage dwell.",
    ),
    "pitch_black_night_crash": ScenarioSpec(
        name="pitch_black_night_crash",
        title="Pitch-Black Rural Night Crash (TP)",
        ground_truth_crash=True,
        weather_condition="night",
        description="Near-zero luminance rural SH feed causing BLACKOUT vision; health-gated fusion boosts audio + IMU rescue.",
    ),
    "headlight_glare_crash": ScenarioSpec(
        name="headlight_glare_crash",
        title="High-Beam Headlight Glare Crash (TP)",
        ground_truth_crash=True,
        weather_condition="night",
        description="Incoming truck high-beam blooms >25% saturated pixels; DEGRADED_VISION triggers audio/IMU rescue.",
    ),
    "monsoon_rain_fog_crash": ScenarioSpec(
        name="monsoon_rain_fog_crash",
        title="Heavy Monsoon Rain & Fog Crash (TP)",
        ground_truth_crash=True,
        weather_condition="rain_fog",
        description="Severe blur, fog haze, rain streaks, and elevated broadband rain noise floor during a crash.",
    ),
    "frozen_camera_crash": ScenarioSpec(
        name="frozen_camera_crash",
        title="Frozen Legacy DVR/RTSP Feed Crash (TP)",
        ground_truth_crash=True,
        weather_condition="clear",
        description="RTSP camera stream freezes mid-scene; frame-hash detector sets vision weight to 0 and rescues via audio + IMU.",
    ),
    "clipped_audio_crash": ScenarioSpec(
        name="clipped_audio_crash",
        title="Clipped 120 dB SPL Audio Crash (TP)",
        ground_truth_crash=True,
        weather_condition="clear",
        description="Severe INMP441 microphone clipping during close-range collision; clipping guard flags AUDIO_CLIPPED while vision + dwell + IMU confirm.",
    ),
    "hard_neg_air_horn": ScenarioSpec(
        name="hard_neg_air_horn",
        title="Hard Negative: Passing Air Horn (TN)",
        ground_truth_crash=False,
        weather_condition="clear",
        description="Loud sustained highway truck air-horn burst while traffic continues smoothly with no dwell.",
    ),
    "hard_neg_pothole_bump": ScenarioSpec(
        name="hard_neg_pothole_bump",
        title="Hard Negative: Pothole / Speed-Bump Thud (TN)",
        ground_truth_crash=False,
        weather_condition="clear",
        description="Brief low-frequency bump + transient IMU jolt; vehicle continues driving without wreckage dwell.",
    ),
    "hard_neg_hard_brake": ScenarioSpec(
        name="hard_neg_hard_brake",
        title="Hard Negative: Hard Braking Near-Miss (TN)",
        ground_truth_crash=False,
        weather_condition="clear",
        description="Tire screech & deceleration near-miss; vehicle avoids collision and resumes moving.",
    ),
    "normal_traffic_day": ScenarioSpec(
        name="normal_traffic_day",
        title="Normal Clear Daylight Traffic (TN)",
        ground_truth_crash=False,
        weather_condition="clear",
        description="Steady baseline traffic flow on Odisha SH/NH feeder road with ambient engine noise.",
    ),
    "clipped_non_crash_horn": ScenarioSpec(
        name="clipped_non_crash_horn",
        title="Hard Edge Case: Clipped Horn/Backfire (TN)",
        ground_truth_crash=False,
        weather_condition="clear",
        description="Extremely loud clipped horn + exhaust backfire close to the mic while traffic keeps moving.",
    ),
    "stopped_bus_no_crash": ScenarioSpec(
        name="stopped_bus_no_crash",
        title="Hard Negative: Stopped Bus at Stand (TN)",
        ground_truth_crash=False,
        weather_condition="clear",
        description="Bus stops cleanly at roadside shelter and dwells stationary with zero crash audio or impact.",
    ),
}


def list_scenarios() -> List[Dict[str, object]]:
    return [
        {
            "name": s.name,
            "title": s.title,
            "ground_truth_crash": s.ground_truth_crash,
            "weather_condition": s.weather_condition,
            "description": s.description,
            "duration_sec": s.duration_sec,
        }
        for s in SCENARIOS.values()
    ]


def _draw_road_background(width: int, height: int, dark: bool = False) -> np.ndarray:
    """Render a crisp synthetic rural Indian highway scene with rich texture for blur/contrast metrics."""
    bg = np.zeros((height, width, 3), dtype=np.uint8)
    horizon = int(height * 0.34)
    # Sky & roadside greenery
    bg[:horizon, :] = (22, 24, 28) if dark else (205, 195, 175)
    bg[horizon:, :] = (16, 22, 16) if dark else (68, 92, 62)

    # Roadside trees/poles for realistic Laplacian edge detail
    for x in range(25, width, 62):
        cv2.rectangle(bg, (x, horizon - 38), (x + 10, horizon + 12), (20, 26, 20) if dark else (54, 72, 48), -1)
        cv2.circle(bg, (x + 5, horizon - 38), 18, (18, 28, 18) if dark else (44, 86, 44), -1)
        # White delineator marker post
        cv2.rectangle(bg, (x + 28, horizon + 14), (x + 32, horizon + 36), (70, 70, 70) if dark else (230, 230, 230), -1)

    # Asphalt trapezoid road
    pts = np.array(
        [
            [int(width * 0.34), horizon],
            [int(width * 0.66), horizon],
            [int(width * 0.96), height],
            [int(width * 0.04), height],
        ],
        dtype=np.int32,
    )
    road_col = (26, 26, 26) if dark else (78, 80, 82)
    cv2.fillPoly(bg, [pts], road_col)
    # Dashed lane dividers + edge lines
    edge_col = (85, 85, 85) if dark else (235, 235, 235)
    cv2.line(bg, (int(width * 0.34), horizon), (int(width * 0.04), height), edge_col, 2)
    cv2.line(bg, (int(width * 0.66), horizon), (int(width * 0.96), height), edge_col, 2)
    for y in range(horizon + 12, height, 30):
        cv2.line(bg, (width // 2, y), (width // 2, min(height, y + 16)), (90, 90, 30) if dark else (240, 220, 70), 2)

    # Small roadside billboard/signage for contrast
    cv2.rectangle(bg, (14, horizon - 28), (92, horizon + 4), (35, 35, 40) if dark else (30, 90, 175), -1)
    cv2.putText(bg, "NH-16", (22, horizon - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (110, 110, 110) if dark else (245, 245, 245), 2)
    return bg


def _draw_vehicle(
    frame: np.ndarray,
    cx: int,
    cy: int,
    w: int,
    h: int,
    color: Tuple[int, int, int],
    label: str = "OD02",
    angle_deg: float = 0.0,
) -> None:
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    if angle_deg == 0.0:
        cv2.rectangle(frame, (x0, y0), (x0 + w, y0 + h), color, -1)
        cv2.rectangle(frame, (x0, y0), (x0 + w, y0 + h), (20, 20, 20), 2)
        # Windshield
        cv2.rectangle(frame, (x0 + 6, y0 + 6), (x0 + w - 6, y0 + int(h * 0.42)), (190, 210, 225), -1)
        # Number plate strip (triggers offline DPDP plate blur)
        px0, py0 = x0 + int(w * 0.2), y0 + int(h * 0.72)
        cv2.rectangle(frame, (px0, py0), (px0 + int(w * 0.6), py0 + max(8, int(h * 0.2))), (245, 245, 245), -1)
        cv2.putText(frame, label, (px0 + 2, py0 + max(7, int(h * 0.16))), cv2.FONT_HERSHEY_SIMPLEX, 0.28, (20, 20, 20), 1)
    else:
        rect = ((float(cx), float(cy)), (float(w), float(h)), float(angle_deg))
        box = np.int32(cv2.boxPoints(rect))
        cv2.fillPoly(frame, [box], color)
        cv2.polylines(frame, [box], True, (20, 20, 20), 2)


def _synth_audio_chunk(
    t_start: float,
    chunk_sec: float,
    sr: int,
    rng: np.random.Generator,
    *,
    ambient_amp: float = 0.03,
    rain_amp: float = 0.0,
    screech_amp: float = 0.0,
    impact_amp: float = 0.0,
    glass_amp: float = 0.0,
    horn_amp: float = 0.0,
    clip_gain: float = 1.0,
) -> np.ndarray:
    n = int(round(chunk_sec * sr))
    t = t_start + np.arange(n, dtype=np.float32) / float(sr)
    sig = rng.normal(0.0, ambient_amp, size=n).astype(np.float32)
    # Mild engine hum
    sig += 0.015 * np.sin(2.0 * np.pi * 88.0 * t).astype(np.float32)

    if rain_amp > 0.0:
        sig += rng.normal(0.0, rain_amp, size=n).astype(np.float32)

    if screech_amp > 0.0:
        f_mod = 2550.0 + 380.0 * np.sin(2.0 * np.pi * 7.0 * t)
        phase = np.cumsum(2.0 * np.pi * f_mod / sr)
        sig += screech_amp * (0.65 * np.sin(phase) + 0.35 * np.sin(1.42 * phase)).astype(np.float32)

    if impact_amp > 0.0:
        rel = np.arange(n, dtype=np.float32) / float(n)
        env = np.exp(-rel * 7.5)
        thud = np.sin(2.0 * np.pi * 92.0 * t) + 0.55 * np.sin(2.0 * np.pi * 155.0 * t)
        sig += impact_amp * env * (thud + 0.65 * rng.normal(0.0, 1.0, size=n)).astype(np.float32)

    if glass_amp > 0.0:
        hf = (
            np.sin(2.0 * np.pi * 5300.0 * t)
            + np.sin(2.0 * np.pi * 6450.0 * t)
            + np.sin(2.0 * np.pi * 7120.0 * t)
        )
        bursts = (rng.random(n) > 0.72).astype(np.float32)
        sig += glass_amp * bursts * hf.astype(np.float32) * 0.45

    if horn_amp > 0.0:
        # Dual-tone highway truck air horn (440 Hz + 554 Hz)
        sig += horn_amp * (0.55 * np.sin(2.0 * np.pi * 440.0 * t) + 0.45 * np.sin(2.0 * np.pi * 554.0 * t)).astype(np.float32)

    sig = sig * float(clip_gain)
    return np.clip(sig, -1.0, 1.0).astype(np.float32)


def generate_scenario(
    scenario_name: str,
    *,
    width: int = 480,
    height: int = 270,
    fps: int = 10,
    sample_rate: int = 16000,
    seed: int = 42,
) -> Iterator[FrameInput]:
    """Yield synchronized FrameInput samples for a synthetic scenario."""
    if scenario_name not in SCENARIOS:
        raise ValueError(f"Unknown scenario '{scenario_name}'. Valid: {list(SCENARIOS.keys())}")
    spec = SCENARIOS[scenario_name]
    rng = np.random.default_rng(seed)

    total_frames = int(round(spec.duration_sec * fps))
    chunk_sec = 1.0 / float(fps)
    is_dark = scenario_name == "pitch_black_night_crash"
    base_bg = _draw_road_background(width, height, dark=is_dark)

    crash_t = 2.6  # Impact happens around 2.6s; wreckage dwells from 2.8s to 8.0s
    frozen_frame_cache = None

    for idx in range(total_frames):
        t = idx * chunk_sec
        frame = base_bg.copy()

        # Subtle texture grain so sharp clear daylight frames have realistic edge energy
        noise = rng.integers(-6, 7, size=frame.shape, dtype=np.int16)
        frame = np.clip(frame.astype(np.int16) + noise, 0, 255).astype(np.uint8)

        imu_peak_g = float(rng.uniform(0.05, 0.25))
        imu_tilt_deg = float(rng.uniform(0.2, 1.8))
        radar_presence = False

        screech_amp = 0.0
        impact_amp = 0.0
        glass_amp = 0.0
        horn_amp = 0.0
        rain_amp = 0.0
        ambient_amp = 0.03
        clip_gain = 1.0

        # Vehicle kinematics per scenario
        if spec.ground_truth_crash:
            if t < crash_t - 0.5:
                prog = t / (crash_t - 0.5)
                x1 = int(width * (0.14 + 0.30 * prog))
                x2 = int(width * (0.86 - 0.30 * prog))
                y1, y2 = int(height * 0.64), int(height * 0.62)
                _draw_vehicle(frame, x1, y1, 76, 42, (35, 95, 220), "OD02A")
                _draw_vehicle(frame, x2, y2, 82, 46, (215, 210, 200), "OD05B")
            elif t < crash_t:
                # Rapid approach + tire screech
                prog = (t - (crash_t - 0.5)) / 0.5
                x1 = int(width * (0.44 + 0.04 * prog))
                x2 = int(width * (0.56 - 0.04 * prog))
                _draw_vehicle(frame, x1, int(height * 0.64), 78, 44, (35, 95, 220), "OD02A")
                _draw_vehicle(frame, x2, int(height * 0.62), 82, 46, (215, 210, 200), "OD05B")
                screech_amp = 0.42
                radar_presence = True
            elif t < crash_t + 0.25:
                # Collision moment! Flash/debris + high IMU + impact thud + glass shatter
                cx, cy = width // 2, int(height * 0.63)
                _draw_vehicle(frame, cx - 22, cy + 4, 80, 44, (35, 95, 220), "OD02A", angle_deg=24)
                _draw_vehicle(frame, cx + 22, cy - 2, 82, 46, (215, 210, 200), "OD05B", angle_deg=-31)
                # Debris burst
                for _ in range(18):
                    dx = int(rng.integers(-65, 65))
                    dy = int(rng.integers(-40, 40))
                    cv2.circle(frame, (cx + dx, cy + dy), int(rng.integers(3, 9)), (180, 220, 255), -1)
                impact_amp = 0.56 if scenario_name != "clipped_audio_crash" else 0.88
                glass_amp = 0.34 if scenario_name != "clipped_audio_crash" else 0.55
                imu_peak_g = float(rng.uniform(3.4, 5.2))
                radar_presence = True
            elif t < crash_t + 0.65:
                # Secondary glass crackle + wreckage settling
                cx, cy = width // 2, int(height * 0.63)
                _draw_vehicle(frame, cx - 24, cy + 5, 80, 44, (35, 95, 220), "OD02A", angle_deg=28)
                _draw_vehicle(frame, cx + 24, cy - 2, 82, 46, (215, 210, 200), "OD05B", angle_deg=-34)
                glass_amp = 0.44
                imu_peak_g = float(rng.uniform(1.6, 2.5))
                radar_presence = True
            else:
                # Stationary wreckage dwelling + abrupt post-crash silence drop!
                cx, cy = width // 2, int(height * 0.63)
                _draw_vehicle(frame, cx - 24, cy + 5, 80, 44, (35, 95, 220), "OD02A", angle_deg=28)
                _draw_vehicle(frame, cx + 24, cy - 2, 82, 46, (215, 210, 200), "OD05B", angle_deg=-34)
                ambient_amp = 0.004  # Sudden post-crash silence
                radar_presence = True

            # Scenario-specific degradation overlays
            if scenario_name == "pitch_black_night_crash":
                frame = (frame * 0.07).astype(np.uint8)
                if t >= crash_t and t < crash_t + 0.4:
                    imu_peak_g = float(rng.uniform(3.8, 5.4))
            elif scenario_name == "headlight_glare_crash":
                frame = (frame * 0.30).astype(np.uint8)
                # Large saturated high-beam bloom blinding the camera
                cv2.circle(frame, (int(width * 0.50), int(height * 0.55)), int(height * 0.48), (255, 255, 255), -1)
                frame = cv2.GaussianBlur(frame, (31, 31), 0)
                cv2.circle(frame, (int(width * 0.50), int(height * 0.55)), int(height * 0.30), (255, 255, 255), -1)
            elif scenario_name == "monsoon_rain_fog_crash":
                # Heavy fog veil + soft rain streaks + blur + broadband rain noise
                rain_layer = frame.copy()
                for _ in range(45):
                    rx = int(rng.integers(0, width))
                    ry = int(rng.integers(0, height))
                    cv2.line(rain_layer, (rx, ry), (rx - 8, ry + 20), (205, 210, 215), 1)
                frame = cv2.addWeighted(frame, 0.72, rain_layer, 0.28, 0)
                fog = np.full_like(frame, 185)
                frame = cv2.addWeighted(frame, 0.26, fog, 0.74, 0)
                frame = cv2.GaussianBlur(frame, (17, 17), 0)
                rain_amp = 0.14
            elif scenario_name == "frozen_camera_crash":
                if idx == 4:
                    frozen_frame_cache = frame.copy()
                elif frozen_frame_cache is not None:
                    frame = frozen_frame_cache.copy()
            elif scenario_name == "clipped_audio_crash":
                if crash_t - 0.1 <= t <= crash_t + 0.5:
                    clip_gain = 4.2  # Forces severe digital clipping >120 dB SPL AOP proxy

        elif scenario_name == "normal_traffic_day":
            x1 = int((width * 0.08 + t * 95) % (width + 90)) - 45
            x2 = int(width - ((t * 78) % (width + 90)) + 45)
            _draw_vehicle(frame, x1, int(height * 0.68), 66, 38, (40, 140, 70), "OD02C")
            _draw_vehicle(frame, x2, int(height * 0.56), 54, 30, (190, 90, 45), "OD33D")

        elif scenario_name == "hard_neg_air_horn":
            x1 = int((width * 0.05 + t * 105) % (width + 100)) - 50
            _draw_vehicle(frame, x1, int(height * 0.66), 88, 48, (30, 120, 200), "OD02H")
            if 2.2 <= t <= 3.6:
                horn_amp = 0.72

        elif scenario_name == "clipped_non_crash_horn":
            x1 = int((width * 0.05 + t * 105) % (width + 100)) - 50
            _draw_vehicle(frame, x1, int(height * 0.66), 88, 48, (30, 120, 200), "OD02K")
            if 2.2 <= t <= 3.1:
                horn_amp = 0.90
                clip_gain = 3.8  # Deliberate tough false-alarm stress case!

        elif scenario_name == "hard_neg_pothole_bump":
            x1 = int((width * 0.06 + t * 100) % (width + 100)) - 50
            bounce = -10 if 2.4 <= t <= 2.6 else 0
            _draw_vehicle(frame, x1, int(height * 0.66) + bounce, 74, 42, (120, 120, 180), "OD02P")
            if 2.4 <= t <= 2.55:
                impact_amp = 0.52
                imu_peak_g = float(rng.uniform(1.6, 2.3))

        elif scenario_name == "hard_neg_hard_brake":
            if t < 2.2:
                x1 = int(width * (0.10 + 0.16 * t))
            elif t < 3.4:
                x1 = int(width * 0.45 + (t - 2.2) * 14)
                screech_amp = 0.45
            else:
                x1 = int(width * 0.48 + (t - 3.4) * 95) % (width + 80)
            _draw_vehicle(frame, x1, int(height * 0.66), 74, 42, (50, 80, 210), "OD02B")

        elif scenario_name == "stopped_bus_no_crash":
            if t < 1.8:
                x1 = int(width * (0.10 + 0.20 * t))
            else:
                x1 = int(width * 0.46)
            _draw_vehicle(frame, x1, int(height * 0.65), 110, 52, (40, 165, 220), "OSRTC")
            # Background car keeps moving occasionally
            x2 = int(width - ((t * 60) % (width + 80)) + 40)
            _draw_vehicle(frame, x2, int(height * 0.52), 48, 26, (160, 160, 160), "OD02S")

        audio_chunk = _synth_audio_chunk(
            t_start=t,
            chunk_sec=chunk_sec,
            sr=sample_rate,
            rng=rng,
            ambient_amp=ambient_amp,
            rain_amp=rain_amp,
            screech_amp=screech_amp,
            impact_amp=impact_amp,
            glass_amp=glass_amp,
            horn_amp=horn_amp,
            clip_gain=clip_gain,
        )

        yield FrameInput(
            frame_index=idx,
            timestamp_sec=t,
            frame_bgr=frame,
            audio_chunk=audio_chunk,
            sample_rate=sample_rate,
            imu_peak_g=imu_peak_g,
            imu_tilt_deg=imu_tilt_deg,
            radar_presence=radar_presence,
            source_label=f"SYNTHETIC:{scenario_name}",
            ground_truth_crash=spec.ground_truth_crash,
            scenario_name=scenario_name,
            weather_condition=spec.weather_condition,
        )
