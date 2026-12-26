# KESTREL

**Sees When It Can. Hears When It Can't.**

A low-cost add-on box for existing roadside cameras and legacy DVRs that detects a possible crash, verifies sensor reliability, blurs exported snapshots, and notifies a human operator who can dispatch emergency services (`108 / 112 / 1033`).

- **Event:** Road Safety Innovation Challenge & Hackathon 2027 (CoERS, IIT Madras | PanIIT Odisha Summit 2027)
- **Theme:** Theme 3 — *Emergency Care that Saves Crash Victims*
- **Live Web Simulation:** https://kestrel-web-app-build.vercel.app/
- **Pitch Deck:** [`docs/Kestrel_Pitch_Deck.pdf`](docs/Kestrel_Pitch_Deck.pdf) *(9 slides)*
- **Idea Document:** [`Kestrel_Idea_Submission_2027.pdf`](Kestrel_Idea_Submission_2027.pdf)

> **Prior Work Note:** Our team previously participated in the *Coimbatore Innovation Hackathon (August 2026)* with an earlier urban public-safety concept archived briefly in [`prior_work_echonet_x/`](prior_work_echonet_x/). **Kestrel** applies those general multimodal lessons specifically to Indian roadside crash detection, health-gated fusion, privacy, and emergency dispatch support.

---

## 1. Problem

On isolated roads—especially at night, in rain, or in fog—crashes can go unnoticed until a passer-by calls for help. Existing roadside CCTVs and village DVRs often record footage passively without raising an alert.

- **India (2025, MoRTH):** `1,84,769` road deaths (`71.5%` in rural areas).
- **Target gap:** Non-ATMS State Highways, rural blackspots, and legacy DVRs outside NHAI's ATMS corridors (Circular `11.53/2023`).
- **Role:** Kestrel flags possible incidents for an **authorised operator**. It does not dial or dispatch `108 / 112 / 1033` autonomously.

---

## 2. How It Works

1. **Sense:** Camera frames (RTSP / webcam / DVR HDMI-to-USB / test clips), road audio, pole shock/tilt (`MPU6050`), and near-zone presence (`HLK-LD2410`).
2. **Check Health (`0–100%`):** Flags blur, headlight glare, rain/fog haze, blackout, frozen feed, and audio clipping (`INMP441` 120 dB SPL limit).
3. **Health-Gated Fusion:** Weights Vision, Audio, and IMU by current reliability rather than assuming the camera is always clear.
   - Example healthy mode: `Vision 48% | Audio 34% | IMU 18%`
   - Example degraded/blackout mode: `Vision 0% | Audio 65% | IMU 35%`
4. **Verify:** Checks for post-event stopped-wreckage dwell inside a rolling 10 s RAM buffer (`5s pre + 5s post`) to reduce horn/bump false alarms.
5. **Alert & Review:** Produces an escalated tier (`Normal`, `Verify`, `Dispatch 108`, `Multi-unit`), blurred snapshot, SHA-256 seal, 1-year hash-chained audit log, incident JSON, and optional 24-byte `IN865` LoRa packet (`865–868 MHz`) for operator confirmation.

---

## 3. Current Stage (Honest Status)

| Implemented (Software PoC) | Simulated (No Physical Device Yet) | In Development | Planned (Hardware & Pilot) |
|---|---|---|---|
| Camera health score (`0–100%`) | `MPU6050` IMU shock & tilt | Object detection & tracking (`YOLOv8n`, ByteTrack) | Bench sensor node (`Dec 28 – Jan 9`) |
| Motion / dwell logic | `HLK-LD2410` radar presence | Trained road-audio model (`MIVIA` / `AudioSet`) | Field RTSP / DVR tap |
| Health-gated fusion | `ESP32-S3` node | Stronger ONNX face/plate blur | LoRa gateway link |
| Heuristic audio + clipping guard | LoRa (`IN865`) / 4G TX | Evaluation on real road clips | Weatherproof enclosure & power |
| 10 s RAM buffer, basic blur, hash-chained log | Trauma-centre list (offline sample) | `Raspberry Pi 4` speed & thermal profiling | Authorised response workflow |
| Dijkstra offline hospital routing | | | |
| ML severity model (synthetic demo data) | | | |
| Incident JSON, 24-byte packet & web dashboard | | | |

No live connection exists to `108`, `112`, `1033`, `iRAD/eDAR`, or hospital bed systems.

---

## 4. Synthetic Test Summary

- **Automated unit & integration tests:** `23/23` passing (`python -m unittest discover -s tests -v`).
- **Benchmark (`60` synthetic runs, `4,800` frames):** mean CPU latency `10.11 ms/frame` (p95 `18.16 ms`), peak Python allocation `35.22 MB`.
- **Known weak case:** `hard_neg_pothole_bump` scored `0.349` against the `0.36` `VERIFY` threshold.
- **Severity model (synthetic demo only):** `89.33%` 5-fold CV accuracy / `0.8929` Macro-F1 on `2,400` noisy synthetic rows (`--csv` supported for real labeled records).
- **Important:** All figures above are from synthetic tests, **not** field validation on real Indian roads. See [`docs/FAILURE_MATRIX.md`](docs/FAILURE_MATRIX.md) and [`docs/SEVERITY_MODEL_REPORT.md`](docs/SEVERITY_MODEL_REPORT.md).

---

## 5. Indicative Hardware Cost (Estimates, INR)

| Item | Est. Cost (INR) | Note |
|---|---:|---|
| `ESP32-S3` board | 550–850 | Stage-1 sensor trigger |
| Microphone (`INMP441`), IMU (`MPU6050`), radar (`HLK-LD2410`) | 650–1,000 | `INMP441` clips near 120 dB SPL; higher-AOP mic planned for field |
| `SX1262` LoRa module (`IN865`, `865–868 MHz`) | 650–1,100 | WPC `G.S.R. 853(E)` Table II (`500 mW e.r.p.` w/ APC, `≤200 kHz` BW) |
| Enclosure, power protection | 650–950 | Sealed IP65 box + surge protection |
| **Sensor node subtotal** | **2,500–3,900** | |
| Vision computer (`Pi Zero 2 W`, untested) | ~2,000 | PoC uses a **team-owned Raspberry Pi 4** (existing hardware) |
| **Core node total** | **4,500–5,900** | Excludes gateway, solar/mains, install, data & maintenance |
| Optional: 4G modem (`A7670C`) | 500–2,200 | Needs dedicated 3A buck + 1000 µF cap; `-LANS` omits GNSS |
| Optional: DVR HDMI-to-USB dongle | 300–600 | Bridges legacy DVR HDMI-out |

Prices are estimates and require vendor quotes. Full notes: [`docs/HARDWARE_BOM.md`](docs/HARDWARE_BOM.md).

---

## 6. Quick Start

```bash
pip install -r requirements.txt

# Launch local dashboard
python -m echonet_x.cli web --host 127.0.0.1 --port 8000

# Replay a test scenario or local file
python -m echonet_x.cli replay --scenario pitch_black_night_crash --seed 42
python -m echonet_x.cli replay --video path/to/clip.mp4 --audio path/to/clip.wav

# Verify audit log hash chain
python -m echonet_x.cli verify-audit --audit-log runtime/audit_log.jsonl

# Run tests, benchmark, and severity model training
python -m unittest discover -s tests -v
python scripts/run_benchmark.py --seeds 11 22 33 44 55
python scripts/train_severity_model.py
```

---

## 7. Team

| Member | Area |
|---|---|
| **Girish M** | Embedded & IoT (`ESP32-S3` firmware, sensors, power, LoRa) |
| **Arun Kumar PV** | Embedded & IoT (Hardware architecture, DVR integration, enclosure, field testing) |
| **Mrityun Jay G** | Embedded & IoT (Telemetry, Pi 4 setup, reliability, radio compliance, BOM) |
| **Abishek Mathivanan** | AI & Software (Fusion pipeline, evaluation, backend, dashboard, privacy design) |

---

## 8. Repository Layout

- `echonet_x/` — Core Python package (health, vision, audio, buffer, fusion, privacy, triage, trauma, Dijkstra routing, severity ML, FastAPI dashboard)
- `scripts/` — Benchmark, severity trainer, PDF/visual generators
- `tests/` — 23 automated unit & integration tests
- `docs/` — Hardware BOM, DPDP compliance note, dataset credits, failure matrix, severity report, demo runbook, visuals
- `prior_work_echonet_x/` — Archived August 2026 concept files (kept separate for provenance)
- `config/default.yaml` — Default node & threshold configuration

---

## 9. Credits & References

- **Data & policy:** MoRTH *Road Accidents in India* (2024/2025); Odisha Commerce & Transport Dept (2024); NHAI ATMS Circular `11.53/2023`; DPDP Act 2023 / Rules 2025; WPC `G.S.R. 853(E)`.
- **Prior literature cited:** Almaadeed et al., *Sensors* 2018 (road-audio crash detection).
- **Datasets referenced (no raw media bundled):** `DoTA`, `IDD` (IIIT Hyderabad), `MIVIA-AED-ROAD`, Google `AudioSet`.
- **Libraries:** `numpy`, `scipy`, `opencv-python-headless`, `fastapi`, `uvicorn`, `pydantic`, `PyYAML`, `pillow`, `reportlab`.
