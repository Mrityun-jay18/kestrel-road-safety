# 2-Minute Demo Video & Pitch Runbook

## Pre-Demo Setup (Zero Internet Needed)
```bash
cd c:\Users\surij\Downloads\IIT_M
python -m echonet_x.cli web --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` in your browser.

## Recommended 2-Minute Demo Flow
| Time | Action on Dashboard | Talking Point |
|---|---|---|
| **0:00–0:20** | Show title bar & Odisha context | "In 2024 Odisha suffered 49.6 deaths per 100 crashes (national 36.3). NHAI ATMS covers major toll corridors — rural SHs & legacy village DVRs remain blind. EchoNet-X v2 turns them into DPDP-safe crash sensors for under ₹5,000." |
| **0:20–0:45** | Load **`clean_daylight_crash`** → click **Play** | Watch Tire Screech → Impact Thud → Glass Shatter → Silence Drop + Stopped-Wreckage Dwell trigger `DISPATCH_108` / `MULTI_UNIT_CRITICAL`. Point to the **Golden-Hour Trauma Readiness Card**, **24-byte IN865 LoRa hex packet**, and **DPDP-blurred evidence contact sheet** with SHA-256 seal. |
| **0:45–1:10** | Load **`pitch_black_night_crash`** or **`frozen_camera_crash`** → click **Play** | Show how the **0–100% Camera Health Gauge** collapses to `0–12%` (`BLACKOUT` / `FROZEN_FEED`), **automatically shifting Fusion Weights** from Vision to `AUDIO_IMU_RESCUE` — fixing the August 2026 PDF's fatal AND-fusion blind spot! |
| **1:10–1:30** | Load **`clipped_audio_crash`** → **Play**; then **`hard_neg_air_horn`** → **Play** | Highlight the **INMP441 120 dB SPL Clipping Guard** badge (`CLIPPED`). Then show how the loud passing air horn is suppressed by the stopped-wreckage dwell gate (`NORMAL`). |
| **1:30–1:50** | Click **`False Alarm`** feedback button + **`Verify SHA-256 Chain`** | Show the DPDP Rule 6 append-only 1-year hash-chained audit log verifying `CHAIN OK`, and toggle `Link: DOWN (Queue)` to demonstrate offline store-and-forward resilience. |
| **1:50–2:00** | Mention `docs/FAILURE_MATRIX.md` & test results | End honestly: "All numbers in our failure matrix come directly from our runnable benchmark script, and we clearly flag where hardware radio is simulated and where real MIVIA/IDD fine-tuning is needed next." |
