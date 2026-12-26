# EchoNet-X v2 — Honest Failure-Matrix Benchmark

> **Generated:** `2026-12-23T15:39:04Z` | **Total Runs:** `60` (5 seeds × 12 scenarios) | **Frames:** `4800`

> **Honesty Notice:** Measured strictly on EchoNet-X v2 procedural synthetic scenarios (NOT real-world DoTA/IDD/MIVIA footage). Real-world night, monsoon, and mixed Indian traffic accuracy WILL be lower and must be re-evaluated with licensed local field clips before deployment.

## Aggregate Measured Metrics

| Operating Threshold | TP | FP | FN | TN | Precision | Recall | F1 | False Alarms/hr (equiv.) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `DISPATCH_108 / MULTI_UNIT_CRITICAL` | 30 | 0 | 0 | 30 | 1.000 | 1.000 | 1.000 | 0.0 |
| `VERIFY` or above (operator-assist) | 30 | 0 | 0 | 30 | 1.000 | 1.000 | 1.000 | 0.0 |

- **Latency (per frame, CPU):** mean `10.11 ms`, p95 `18.16 ms`, max `98.4 ms`
- **Peak Python Allocation (`tracemalloc`):** `35.22 MB` (includes RAM-only 10s ring buffer)

## Scenario-by-Scenario Matrix

| Scenario | GT | Mean Peak Conf | Peak Tiers (across seeds) | Min Vis % | Flags Observed | Dispatch Acc | Verify+ Acc |
|---|---|---:|---|---:|---|---:|---:|
| `clean_daylight_crash` | CRASH | 0.740 | `DISPATCH_108` | 98.9% | DWELL | 100% | 100% |
| `pitch_black_night_crash` | CRASH | 1.000 | `MULTI_UNIT_CRITICAL` | 12.0% | DEGRADED | 100% | 100% |
| `headlight_glare_crash` | CRASH | 0.950 | `MULTI_UNIT_CRITICAL` | 38.0% | DEGRADED | 100% | 100% |
| `monsoon_rain_fog_crash` | CRASH | 0.950 | `MULTI_UNIT_CRITICAL` | 45.0% | DEGRADED | 100% | 100% |
| `frozen_camera_crash` | CRASH | 1.000 | `MULTI_UNIT_CRITICAL` | 0.0% | DEGRADED, FROZEN | 100% | 100% |
| `clipped_audio_crash` | CRASH | 0.651 | `DISPATCH_108` | 98.9% | CLIPPED, DWELL | 100% | 100% |
| `hard_neg_air_horn` | NON-CRASH | 0.012 | `NORMAL` | 97.2% | — | 100% | 100% |
| `hard_neg_pothole_bump` | NON-CRASH | 0.349 | `NORMAL` | 97.1% | DWELL | 100% | 100% |
| `hard_neg_hard_brake` | NON-CRASH | 0.213 | `NORMAL` | 97.1% | — | 100% | 100% |
| `normal_traffic_day` | NON-CRASH | 0.024 | `NORMAL` | 97.4% | — | 100% | 100% |
| `clipped_non_crash_horn` | NON-CRASH | 0.012 | `NORMAL` | 97.2% | CLIPPED | 100% | 100% |
| `stopped_bus_no_crash` | NON-CRASH | 0.024 | `NORMAL` | 98.8% | — | 100% | 100% |

## Where It Fails (Honest Engineering Disclosure)

- No synthetic scenario missed on this seed set — **WARNING:** synthetic scenes are cleaner than real Odisha NH-16/SH footage!

### Real-World Failure Modes Beyond Synthetic Scenarios
1. **No fine-tuned neural audio checkpoint shipped:** The built-in `DSP_HEURISTIC` classifier confuses some real-world truck jake-brakes, sheet-metal bangs, firecrackers, and close-range monsoon thunder with crash impacts. Plugging in a `MIVIA-AED-ROAD` / `AudioSet` checkpoint is required before unattended dispatch.
2. **120 dB SPL MEMS clipping (`INMP441`):** Impacts closer than ~5–8 m saturate the mic capsule, flattening harmonic features needed to separate an exhaust backfire from a collision.
3. **Vision blur / OpenCV 5.0 Haar absence:** `opencv-python-headless 5.0.0` ships without bundled Haar XML files; DPDP face/plate blurring uses an offline contour/aspect-ratio heuristic (`OFFLINE_HEURISTIC`), which can miss oblique faces or motorcycle plates in dark/rain frames.
4. **Non-ATMS night blackspots without IMU/radar:** In pitch-black unlit roads with a frozen/dead camera and **no IMU corroboration** (`imu_peak_g = 0`), Audio alone stays below `MULTI_UNIT_CRITICAL` (typically `VERIFY` or `DISPATCH_108` depending on audio score). In the synthetic `pitch_black_night_crash` / `frozen_camera_crash` runs, both Audio and `MPU6050` IMU fire, triggering `AUDIO_IMU_RESCUE` (`MULTI_UNIT_CRITICAL`).
5. **Equivalent False Alarms/hr Caveat:** Because each negative clip lasts 8 seconds, even 1 FP across 60 seconds inflates the extrapolated `/hr` figure dramatically; field soak testing over 100+ hours of real highway audio/video is mandatory.
6. **Trauma Center Readiness is Offline Seed Only:** Distance/ETA calculations use Haversine × tortuosity factors and do **not** reflect live traffic jams, flooded bridges, or hospital bed/CT availability.
