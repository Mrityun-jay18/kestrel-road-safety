# KESTREL

**Sees When It Can. Hears When It Can't.**

A low-cost add-on box for existing roadside cameras and legacy DVRs that detects a possible crash, verifies sensor reliability, blurs exported snapshots, and notifies an authorised operator who can dispatch emergency services (`108 / 112 / 1033`).

- **Repository:** https://github.com/Mrityun-jay18/kestrel-road-safety
- **Live Web Simulation:** https://kestrel-web-app-build.vercel.app/
- **Team:** **Battleworld Tetras** (Team Leader: **Mrityun Jay G**)

> **Prior Work Note:** Our team previously participated in the *Coimbatore Innovation Hackathon (August 2026)* with an earlier urban public-safety concept archived briefly in [`prior_work_echonet_x/`](prior_work_echonet_x/). **Kestrel** is a separate road-safety system developed for Theme 3, informed by lessons from that earlier work.

---

## 1. Theme and Problem

- **Theme:** **Theme 3 — *Emergency Care that Saves Crash Victims*** (Road Safety Innovation Challenge & Hackathon 2027, CoERS, IIT Madras | PanIIT Odisha Summit 2027).
- **Problem:** On isolated roads—especially at night, in rain, or in fog—a crash can go unnoticed until a passer-by calls for help. Existing roadside CCTVs and village DVRs often record footage passively without raising an alert.
- **Context:** India recorded **`1,84,769` road deaths in 2025** (`71.5%` in rural areas; source: MoRTH *Road Accidents in India 2025*).
- **Target gap:** Non-ATMS State Highways, rural blackspots, and legacy village/panchayat DVRs outside NHAI's ATMS corridors (Policy Circular `11.53/2023`).

---

## 2. Solution Overview

**What it does:** Kestrel sits beside an existing CCTV camera or legacy DVR, evaluates camera health, fuses vision + road audio + pole shock/tilt cues, checks for post-event stopped-wreckage dwell, blurs faces/number plates on exported incident snapshots, logs a SHA-256 hash-chained audit entry, and presents an escalated alert to a human operator.

**Who uses it:**
- **Control-room operators (`108 / 112 / 1033`):** Review blurred evidence, confirm or reject alerts, and dispatch responders.
- **Road / highway operators & District Road Safety Committees:** Monitor camera health and corridor incidents.
- **Field responders:** Receive confirmed location, tier, and context.

**Boundary:** Kestrel does **not** dial or dispatch emergency services autonomously, and no live link currently exists to `108`, `112`, `1033`, `iRAD/eDAR`, or hospital bed systems.

---

## 3. How It Works

### Approach & Pipeline
1. **Sense:** Camera frames (RTSP / webcam / DVR HDMI-to-USB / test clips), road audio, pole shock/tilt (`MPU6050`), and near-zone presence (`HLK-LD2410`).
2. **Check Health (`0–100%`):** Scores blur, headlight glare, rain/fog haze, blackout, frozen feed, and audio clipping (`INMP441` ~120 dB SPL limit).
3. **Health-Gated Fusion:** Weights each modality by current reliability instead of assuming the camera is always clear:
   - Healthy camera example: `Vision 48% | Audio 34% | IMU 18%`
   - Degraded / blackout example: `Vision 0% | Audio 65% | IMU 35%`
4. **Verify:** Checks for post-event stopped-wreckage dwell in a rolling `10 s` RAM buffer (`5 s pre + 5 s post`) to reduce horn/bump false alarms.
5. **Alert & Route:** Assigns escalation tier (`Normal`, `Verify`, `Dispatch 108`, `Multi-unit`), exports a blurred snapshot + SHA-256 seal + 1-year hash-chained log + incident JSON + 24-byte `IN865` LoRa packet encoding, and computes offline Dijkstra shortest-path hospital routes.

### Architecture Summary
- **Implemented (Software PoC):** Camera health score, motion/dwell logic, health-gated fusion, heuristic audio classifier + clipping guard, `10 s` RAM buffer, basic face/plate blur, hash-chained audit log, incident JSON, 24-byte `IN865` packet encoding, Dijkstra offline routing, ML severity model (synthetic demo data), and FastAPI web dashboard.
- **Simulated (No physical device yet):** `MPU6050` IMU, `HLK-LD2410` radar, `ESP32-S3` node, LoRa/4G RF transmission, and offline trauma-centre sample list.
- **Enclosure CAD & visuals:** [`docs/visuals/07_kestrel_cad_dimensions.png`](docs/visuals/07_kestrel_cad_dimensions.png) (`200 × 150 × 85 mm` IP65 box, `Ø60–110 mm` pole clamp) and [`docs/visuals/09_dijkstra_random_map.png`](docs/visuals/09_dijkstra_random_map.png).

---

## 4. Setup and Run

### Software PoC (Laptop or Team-Owned Raspberry Pi 4)
```bash
pip install -r requirements.txt

# 1. Start local FastAPI dashboard
python -m echonet_x.cli web --host 127.0.0.1 --port 8000

# 2. Replay a synthetic scenario or local MP4 + WAV
python -m echonet_x.cli replay --scenario pitch_black_night_crash --seed 42
python -m echonet_x.cli replay --video path/to/clip.mp4 --audio path/to/clip.wav

# 3. Verify DPDP Rule 6 audit log hash chain
python -m echonet_x.cli verify-audit --audit-log runtime/audit_log.jsonl

# 4. Run tests, benchmark, and severity model training
python -m unittest discover -s tests -v
python scripts/run_benchmark.py --seeds 11 22 33 44 55
python scripts/train_severity_model.py
```

### Hardware Bench Build (Planned: Dec 28, 2026 – Jan 9, 2027)
See [`docs/HARDWARE_BOM.md`](docs/HARDWARE_BOM.md) and [`firmware/README.md`](firmware/README.md) for wiring notes (including mandatory dedicated `3A` buck + `1000 µF` low-ESR cap for optional `A7670C`, tuned `865–868 MHz` antenna for `SX1262`, and `INMP441` windscreen).

---

## 5. Data or Components

### Indicative Hardware BOM (Estimates, INR — require vendor quotes)
| Component | Est. Cost (INR) | Note |
|---|---:|---|
| `ESP32-S3` board (`N8R8` / `N16R8`) | 550–850 | Stage-1 sensor trigger |
| `INMP441` mic, `MPU6050` IMU, `HLK-LD2410` radar | 650–1,000 | `INMP441` clips near 120 dB SPL; higher-AOP mic planned for field |
| `SX1262` LoRa module (`IN865`, `865–868 MHz`) | 650–1,100 | WPC `G.S.R. 853(E)` Table II (`500 mW e.r.p.` w/ APC, `≤200 kHz` BW) |
| IP65 enclosure, power protection | 650–950 | Sealed box + surge protection |
| **Sensor node subtotal** | **2,500–3,900** | |
| Vision computer (`Pi Zero 2 W`, untested) | ~2,000 | PoC uses a **team-owned Raspberry Pi 4** (existing hardware) |
| **Core node total** | **4,500–5,900** | Excludes gateway, solar/mains, install, data & maintenance |
| Optional: 4G modem (`A7670C`) | 500–2,200 | Needs 3A buck + `1000 µF` cap; `-LANS` omits GNSS |
| Optional: DVR HDMI-to-USB dongle | 300–600 | Taps legacy DVR HDMI-out |

### Datasets Referenced (No Raw Media Bundled)
- `DoTA` (*Detection of Traffic Anomaly*), `IDD` (*India Driving Dataset*, IIIT Hyderabad), `MIVIA-AED-ROAD`, Google `AudioSet` (CC BY 4.0 annotations). Full license notes: [`docs/DATASETS.md`](docs/DATASETS.md).
- Literature cited: Almaadeed et al., *Sensors* 2018.

---

## 6. Results

All current metrics are from **synthetic tests only — not field validation on real Indian roads**.

- **Automated tests:** **`23/23` passing** (`python -m unittest discover -s tests -v`; CI workflow: `.github/workflows/tests.yml`).
- **Benchmark (`60` synthetic runs, `4,800` frames):** mean CPU latency **`10.11 ms/frame`** (p95 `18.16 ms`), peak Python allocation **`35.22 MB`**.
- **Severity model (synthetic demo only):** `89.33%` 5-fold stratified CV accuracy / `0.8929` Macro-F1 on `2,400` noisy synthetic rows (`--csv` supported for real labeled records).
- **Where it fails / known limits:**
  - `hard_neg_pothole_bump` scored **`0.349`** against the **`0.36`** `VERIFY` threshold (thin margin without `YOLOv8n` + ByteTrack tracking).
  - Built-in audio classifier is heuristic DSP until trained on `MIVIA-AED-ROAD` / `AudioSet`.
  - Basic face/plate blur uses offline contour heuristics (OpenCV 5.0 omits bundled Haar XMLs).
  - Offline trauma-centre list does not reflect live traffic or hospital bed counts.
  - Full disclosures: [`docs/FAILURE_MATRIX.md`](docs/FAILURE_MATRIX.md), [`docs/SEVERITY_MODEL_REPORT.md`](docs/SEVERITY_MODEL_REPORT.md), and [`docs/DPDP_COMPLIANCE.md`](docs/DPDP_COMPLIANCE.md).

---

## 7. Demo and Pitch Links

- **Live Web Simulation:** https://kestrel-web-app-build.vercel.app/
- **Pitch Deck (9 slides):** [`docs/Kestrel_Pitch_Deck.pdf`](docs/Kestrel_Pitch_Deck.pdf)
- **Idea Submission Document:** [`Kestrel_Idea_Submission_2027.pdf`](Kestrel_Idea_Submission_2027.pdf)
- **Demo Video (`≤ 2:00`):** [`docs/demo/Kestrel_Demo_Video.mp4`](docs/demo/Kestrel_Demo_Video.mp4)
- **Intro & Outro Assets:** [`docs/visuals/kestrel_5s_news_intro.mp4`](docs/visuals/kestrel_5s_news_intro.mp4) (`5 s`), [`docs/visuals/kestrel_6s_outro_whatsapp.mp4`](docs/visuals/kestrel_6s_outro_whatsapp.mp4) (`6 s`)

---

## 8. Team

**Team Battleworld Tetras**

| Member | Role | Responsibility |
|---|---|---|
| **Mrityun Jay G** | **Team Lead & Hardware Systems Engineer** | Hardware architecture, Pi 4 setup, telemetry, reliability, radio compliance, BOM |
| **Girish M** | **Firmware & RF Telemetry Developer** | `ESP32-S3` firmware, sensors, power, LoRa, DVR integration, enclosure |
| **Arun Kumar PV** | **Dashboard & Privacy Engineering Lead** | Web dashboard, operator review UI, DPDP privacy & audit-chain design |
| **Abishek Mathivanan** | **AI/ML & Backend Systems Engineer** | Fusion pipeline, ML severity, Dijkstra routing, backend, evaluation |

---

## Repository Layout

- `echonet_x/` — Core Python package (`camera_health`, `vision`, `audio`, `buffer`, `fusion`, `privacy`, `triage`, `trauma`, `routing`, `severity_ml`, `web`)
- `config/` — Default configuration (`default.yaml`)
- `scripts/` — Benchmark, severity trainer, PDF & visual generators
- `tests/` — 23 automated unit & integration tests
- `docs/` — Pitch deck, BOM, DPDP note, datasets, failure matrix, severity report, demo runbook, visuals
- `firmware/` — Reserved for `ESP32-S3` bench prototype firmware
- `prior_work_echonet_x/` — Archived August 2026 concept files (provenance only)
