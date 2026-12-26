# EchoNet-X v2 — Multimodal Crash Detection & Golden-Hour Triage PoC

> **Hackathon Theme:** **Theme 3 — *Emergency Care that Saves Crash Victims***
> **Event:** Road Safety Innovation Challenge & Hackathon 2027 (PanIIT Odisha Summit 2027, Mayfair Sanctuary, Bhubaneswar)
> **Scope:** Retrofitting **non-ATMS State Highways, rural district blackspots & legacy village/panchayat DVRs** — feeding existing **`108 / 112 / NHAI-1033 / iRAD/eDAR`** workflows (NOT duplicating NHAI ATMS Policy Circular `11.53/2023`).
> **Original August 2026 Proposal Preserved Untouched:** `EchoNet_X_Proposal.pdf` and `EchoNet_X_Proposal.docx` remain unmodified in this folder.

---

## 1. Why EchoNet-X v2 Exists (Flaws Fixed from the August 2026 Proposal)

Our August 2026 proposal (*"ECHONET X: A Network That Listens and Responds"*, Team Tech_Doomz) targeted general urban public safety. Auditing it honestly against Indian rural highway engineering, WPC RF law, medical triage, and DPDP compliance surfaced **8 critical flaws** — every one addressed in v2:

| # | August 2026 Proposal Flaw | EchoNet-X v2 Fix (Implemented in This Repo) |
|---|---|---|
| 1 | **Wrong Theme / Acoustic Targets** (screams, calls for help, sobbing, robbery) | Road-crash acoustics: **tire screech, impact thud, glass shatter, air horn (hard negative), post-crash silence drop** + **120 dB SPL `INMP441` clipping guard** (`echonet_x/audio.py`). |
| 2 | **Fatal AND-Fusion Blind Spot** (pitch-black night, glare, fog, or frozen CCTV kills Vision → zero alerts!) | **Camera Health & 0–100% Visibility Score** dynamically reweights Vision vs. Audio/IMU (`AUDIO_IMU_RESCUE`, `VISION_LED_CLIPPED_AUDIO`) (`echonet_x/camera_health.py`, `echonet_x/fusion.py`). |
| 3 | **Medical-Unsafe `Green/Yellow/Red/Black` Labels** (**BLACK** = deceased/expectant in START triage!) | Actionable dispatch tiers: **`NORMAL`, `VERIFY`, `DISPATCH_108`, `MULTI_UNIT_CRITICAL`** (`echonet_x/models.py`, `echonet_x/triage.py`). |
| 4 | **Illegal 433 MHz `SX1278` LoRa Module in India** | **WPC IN865 (`865–868 MHz`, Table II 500 mW e.r.p. w/ APC) `SX1262`** exact 24-byte compact packet w/ CRC-16-CCITT + offline store-and-forward queue (`echonet_x/triage.py`, `docs/HARDWARE_BOM.md`). |
| 5 | **Wasteful Fixed-Pole GPS Module** | **Static flash-stored chainage + WGS84 lat/lon** for fixed poles (saves ₹400–₹700 + power/cold-start failure). |
| 6 | **No Continuous-Recording Privacy Controls** (DPDP Rules 2025 deadline: **May 13, 2027**; PPP concessionaires lack automatic Sec. 7 exemption) | **RAM-only 10s ring buffer (`5s pre + 5s post`)**, edge face/plate blurring on exported incident clips only, **SHA-256 tamper-evident manifest**, TTL metadata, and **Rule 6 append-only 1-year hash-chained JSONL audit log** (`echonet_x/privacy.py`, `docs/DPDP_COMPLIANCE.md`). |
| 7 | **No False-Positive Suppression for Horns / Potholes / Stopped Buses** | **Post-event stopped-wreckage dwell check** + hard-negative air-horn suppression + **Confirm / False-Alarm operator feedback loop** (`echonet_x/vision.py`, `echonet_x/fusion.py`, `echonet_x/triage.py`). |
| 8 | **No Golden-Hour Destination Context** | **Nearest Trauma Center vs. PHC Readiness Card** (offline Odisha/Khurda seed with Haversine × tortuosity ETA under clear/night/rain — **zero fabricated live bed counts**) (`echonet_x/trauma.py`). |

---

## 2. Theme 3 Problem Evidence & Post-Pilot Ownership

- **India (MoRTH 2024, per Hackathon Brief):** Crash severity reached **36.3 deaths per 100 accidents** (up from 21.6 in 2005); rural areas accounted for **70.8%** of road deaths.
- **Odisha 2024 Context:** **12,375 accidents, 6,142 deaths (~49.6% severity)** vs. 36.3 national; **Khurda district: 1,189 accidents / 374 deaths**. Anchored to the **CoERS (IIT Madras) – Government of Odisha MoU (23 Dec 2024)**.
- **Dual-Track Post-Pilot Owner:**
  1. **Public Track:** District Road Safety Committee / Odisha Police outposts retrofitting non-ATMS SH blackspots & legacy panchayat DVRs.
  2. **Private / PPP Track:** Highway & toll concessionaires requiring DPDP Rules 2025 privacy-by-default compliance ahead of **May 13, 2027** enforcement.

---

## 3. Honesty Boundary: What Is LIVE vs. SIMULATED

| Component | Dec 26 PoC Status | Notes |
|---|---|---|
| Camera Health (`0–100%` visibility, blur, glare, haze, blackout, frozen hash, tilt flag) | **LIVE** | `echonet_x/camera_health.py` |
| Motion / Deceleration / Stopped-Wreckage Dwell Analyzer | **LIVE** | `echonet_x/vision.py` (lightweight OpenCV CPU) |
| Road Audio AI + `INMP441` Clipping Guard | **LIVE (`DSP_HEURISTIC`)** | Built-in NumPy spectral classifier; neural checkpoint hook (`MIVIA-AED-ROAD`/`AudioSet`) documented in `docs/DATASETS.md` |
| RAM-Only 10s Rolling Ring Buffer (`5s pre + 5s post`) | **LIVE** | `echonet_x/buffer.py` (`raw_disk_writes == 0`) |
| Health-Gated Dynamic Fusion Engine | **LIVE** | `echonet_x/fusion.py` (auto + manual sliders) |
| DPDP Edge Blurring + SHA-256 Evidence + Rule 6 Hash-Chained Audit Log | **LIVE** | `echonet_x/privacy.py` (`OFFLINE_HEURISTIC` blur fallback when OpenCV 5.0 omits Haar XMLs) |
| `iRAD/eDAR` Draft JSON + 24-Byte `IN865` Packet Serializer + Queue | **LIVE Logic / `SIMULATED_TRANSPORT`** | Packet bytes & CRC-16 are real; **RF radio TX, `ESP32-S3`, `SX1262`, `A7670C`, `MPU6050`, `HLK-LD2410` hardware are SIMULATED** |
| Golden-Hour Trauma Center vs. PHC Readiness Card | **LIVE Ranking / `ILLUSTRATIVE_OFFLINE_SEED`** | Live bed/ICU/OT counts are **NOT connected** and flagged `NOT_CONNECTED_VERIFY_VIA_108` |

---

## 4. Quick-Start (Windows Laptop & Raspberry Pi 4)

### Install Dependencies
```bash
pip install -r requirements.txt
```
*(No GPU, no PyTorch, no external CDN, no copyrighted media downloads required.)*

### 1. Launch the Live Web Dashboard
```bash
python -m echonet_x.cli web --host 127.0.0.1 --port 8000
```
Open **`http://127.0.0.1:8000`** — includes live annotated feed, scenario selector (12 scenarios), camera health gauge, audio spectrogram + clipping badge, fusion weight sliders, triage tier banner, DPDP-blurred evidence preview + SHA-256 seal, Rule 6 audit chain verifier, Golden-Hour trauma card, `Confirm / False-Alarm` buttons, and simulated 24-byte `IN865` LoRa packet inspector.

### 2. Run Unified Input Adapter (Synthetic / MP4+WAV / Webcam / RTSP)
```bash
# Built-in procedural scenario (zero copyrighted media)
python -m echonet_x.cli replay --scenario clean_daylight_crash --seed 42
python -m echonet_x.cli replay --scenario pitch_black_night_crash --seed 42
python -m echonet_x.cli replay --scenario clipped_audio_crash --seed 42

# Local MP4 + optional 16 kHz WAV (e.g., licensed DoTA/IDD/MIVIA clips)
python -m echonet_x.cli replay --video path/to/clip.mp4 --audio path/to/clip.wav

# USB / laptop webcam or legacy DVR HDMI-to-USB dongle
python -m echonet_x.cli replay --webcam 0 --max-frames 120

# RTSP CCTV URL
python -m echonet_x.cli replay --rtsp rtsp://user:pass@192.168.1.10:554/stream1 --max-frames 120
```

### 3. Verify DPDP Rule 6 Audit Log Hash Chain
```bash
python -m echonet_x.cli verify-audit --audit-log runtime/audit_log.jsonl
```

### 4. Run Automated Tests & Honest Failure-Matrix Benchmark
```bash
python -m unittest discover -s tests -v
python scripts/run_benchmark.py --seeds 11 22 33 44 55
```

---

## 5. Honest Measured Accuracy & Failure Matrix

Measured directly by `python scripts/run_benchmark.py --seeds 11 22 33 44 55` (**60 runs = 5 seeds × 12 synthetic scenarios, 4,800 frames** — full table in [`docs/FAILURE_MATRIX.md`](docs/FAILURE_MATRIX.md) and [`docs/BENCHMARK_RESULTS.json`](docs/BENCHMARK_RESULTS.json)):

| Operating Threshold | TP | FP | FN | TN | Precision | Recall | F1 | False Alarms/hr (equiv.) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`DISPATCH_108 / MULTI_UNIT_CRITICAL`** | 30 | 0 | 0 | 30 | **1.000** | **1.000** | **1.000** | **0.0** |
| **`VERIFY` or above** (operator-assist) | 30 | 0 | 0 | 30 | **1.000** | **1.000** | **1.000** | **0.0** |

- **Per-frame CPU Latency:** mean **`10.11 ms`**, p95 **`18.16 ms`**, max **`98.4 ms`** (well inside 100 ms budget for 10 FPS!)
- **Peak Python Allocation (`tracemalloc`, single run incl. RAM ring buffer):** **`35.22 MB`**
- **Thin Margins & Honest Failure Notes:**
  - **`hard_neg_pothole_bump`** (`NON-CRASH`): now scores **`NORMAL`** (`mean peak conf 0.349` — only `0.011` below the `0.36` `VERIFY` threshold!) after fixing the broadband white-noise `glass_shatter` false positive in `echonet_x/audio.py`, **but `DWELL` still falsely triggers** once the single vehicle exits the frame and the quiet empty road looks stationary. Upgrading to a real object tracker (e.g. YOLOv8n + ByteTrack) is still required for real highways.
  - **`pitch_black_night_crash`** accurately classifies as **`BLACKOUT`** (`Min Vis 12.0%`, `DEGRADED`) rather than misreporting a frozen RTSP feed.
- **CRITICAL Caveat:** These numbers are measured on **procedural synthetic scenarios**, NOT real Odisha NH-16/SH footage. Real-world accuracy on monsoon rain, mixed Indian traffic (two-wheelers, autos, cattle), firecrackers, and jake-brakes **will be lower** until fine-tuned on licensed `DoTA` / `IDD` / `MIVIA-AED-ROAD` / `AudioSet` clips and soak-tested for 100+ hours.

---

## 6. Repository Structure

```text
├── EchoNet_X_Proposal.pdf / .docx   # Preserved original Aug 2026 proposal (UNTOUCHED)
├── config/default.yaml              # Fixed-pole lat/lon, fusion, DPDP TTL, IN865 config
├── echonet_x/
│   ├── camera_health.py             # 0–100% visibility, blur, glare, haze, blackout, frozen hash, tilt
│   ├── vision.py                    # Motion, deceleration, stopped-wreckage dwell + offline privacy ROI detector
│   ├── audio.py                     # Road audio DSP classifier + INMP441 120 dB SPL clipping guard
│   ├── buffer.py                    # RAM-only 10s ring buffer (5s pre + 5s post)
│   ├── fusion.py                    # Health-gated dynamic reliability fusion engine
│   ├── privacy.py                   # DPDP Rules 2025 edge blur, SHA-256 seal, Rule 6 hash-chained JSONL log
│   ├── triage.py                    # Dispatch tiers, iRAD JSON, 24-byte IN865 packet + CRC-16, store-and-forward, feedback
│   ├── trauma.py                    # Golden-Hour trauma center vs. PHC readiness advisor
│   ├── data/odisha_khurda_facilities.json  # Illustrative offline Khurda/NH-16/SH seed
│   ├── synthetic.py                 # 12 procedural video+audio scenarios (zero copyrighted media)
│   ├── inputs.py                    # Unified RTSP / webcam / MP4+WAV / synthetic adapter
│   ├── pipeline.py                  # End-to-end orchestrator + HUD annotator
│   ├── cli.py                       # CLI entry point (web, replay, verify-audit)
│   └── web/                         # Standalone FastAPI + HTML/CSS/JS dashboard (zero external CDN)
├── scripts/run_benchmark.py         # Honest multi-seed failure-matrix benchmark
├── tests/test_echonet_x.py          # 20 automated unit & integration tests (unittest/pytest)
└── docs/
    ├── HARDWARE_BOM.md              # Under-₹5,000 INR BOM, wiring caveats (A7670C, INMP441, IN865, DVR dongle)
    ├── DATASETS.md                  # Dataset credits & eval-adapter guide (DoTA, IDD, MIVIA, AudioSet)
    ├── DPDP_COMPLIANCE.md           # DPDP Rules 2025 (May 13, 2027) controls & limitations
    ├── DEMO_RUNBOOK.md              # 2-minute demo video flow
    ├── FAILURE_MATRIX.md            # Auto-generated honest benchmark report
    └── BENCHMARK_RESULTS.json       # Raw measured benchmark JSON
```

---

## 7. Hardware BOM Summary (Under ₹5,000 INR)

See [`docs/HARDWARE_BOM.md`](docs/HARDWARE_BOM.md) for full wiring diagrams & caveats:
- **`ESP32-S3` (N8R8/N16R8)** primary Stage-1 trigger + **`INMP441`** (120 dB SPL AOP bench proxy w/ windscreen & clipping guard) + **`MPU6050`** impact/tilt + **`HLK-LD2410`** near-zone proxy + **`SX1262` IN865** (865–868 MHz Table II 500 mW e.r.p. w/ APC)
- Optional **`A7670C` 4G Cat-1 LTE** (**mandatory 3A buck converter + 1000 µF bulk cap** + check GNSS suffix!)
- Optional **₹300–₹600 HDMI-to-USB dongle** to tap legacy panchayat/village DVRs
- Team-owned **Raspberry Pi 4** as secondary Stage-2 vision node (`Pi Zero 2 W` ~₹1,999 standalone swap)

---

## 8. Credits & Licenses
- Original concept: **EchoNet-X** (Team Tech_Doomz, Aug 2026) evolved to **EchoNet-X v2** for Theme 3 Road Safety Innovation Challenge 2027.
- External datasets credited (no raw files bundled): **DoTA**, **IDD** (IIIT Hyderabad), **MIVIA-AED-ROAD**, **AudioSet** (Google).
- Core Python libraries: `numpy`, `scipy`, `opencv-python-headless`, `fastapi`, `uvicorn`, `pydantic`, `PyYAML`, `pillow`.
