# EchoNet-X v2 — Field-Node Hardware BOM (Under ₹5,000 INR)

> **Honesty Boundary:** In the December 26, 2026 PoC repository, ALL radio, GSM, IMU, and mmWave radar modules are **SIMULATED** (`SIMULATED_TRANSPORT`). The software pipeline runs LIVE on a Windows laptop and a team-owned Raspberry Pi 4 (existing hardware, secondary vision node). Zero fake hardware claims.

## Primary Target: Non-ATMS State Highways & Rural District Blackspots

This node retrofits **existing legacy village/panchayat DVRs and non-ATMS district poles** rather than duplicating NHAI's ATMS Policy Circular `11.53/2023` corridor deployments.

## Under-₹5,000 INR Stage-1 Field Node BOM

| Component | Role | Est. INR (2026 India retail) | Engineering Note / Caveat |
|---|---|---:|---|
| **ESP32-S3 (N8R8 or N16R8)** | Primary Stage-1 trigger MCU (low-power audio/IMU/radar gating + LoRa) | ₹550–₹850 | 8 MB/16 MB flash + 8 MB PSRAM handles audio DSP ring buffer & TLS |
| **INMP441 I2S MEMS Microphone** | Ambient road-crash audio bench proxy | ₹180–₹300 | **AOP ≈ 120 dB SPL:** clips hard on close-range crashes/air horns! Use outdoor windscreen foam & software clipping guard (implemented in `echonet_x/audio.py`). Field upgrade: higher-AOP analog MEMS + limiter/AGC |
| **MPU6050 6-axis IMU** | Pole impact shock & tilt angle (>15° tamper/knockdown alert) | ₹120–₹200 | Mount rigidly to pole bracket; pole vibration damping needed against passing heavy trucks |
| **HLK-LD2410 (24 GHz mmWave)** | Near-zone stopped-object / vehicle presence proxy in blackout/fog | ₹350–₹500 | Short-range proxy (~5–6 m); field upgrade to longer-range radar needed for wide 4-lane NH |
| **SX1262 LoRa Module (IN865)** | Long-range alert telemetry (**replaces illegal 433 MHz SX1278 from Aug 2026 PDF**) | ₹550–₹800 bare / ₹650–₹1,100 breakout | **India Compliance:** WPC **`G.S.R. 853(E)`** `IN865 (865–868 MHz)` **Table II** limit **500 mW e.r.p. with APC**, `≤200 kHz` channel BW (duty-cycle / LBT best practice, Saral Sanchar ETA self-declaration). Verify exact module RF certification before field sale |
| **A7670C 4G Cat-1 LTE *(Optional)*** | Cellular fallback for direct `iRAD`/control-room JSON & blurred clip upload | ₹500–₹700 bare / ₹1,500–₹2,200 dev board | **CRITICAL WIRING:** Mandatory dedicated **3A buck converter** + **1000 µF low-ESR bulk capacitor** right at `VBAT`/`GND` to survive **2A–2.8A TX bursts** (otherwise resets/brownouts on Jio LTE!). **`A7670C-LANS`** typically omits dedicated GNSS — verify exact datasheet suffix before ordering if GPS is ever required |
| **HDMI-to-USB Video Capture Dongle *(Optional)*** | Tap legacy panchayat/village DVR HDMI output into secondary vision node | ₹300–₹600 | Avoids replacing existing CCTV/DVR cameras |
| **Enclosure, Buck, Caps, IP65 Windscreen, Mount** | Weatherproofing & power regulation | ₹650–₹950 | Use TVS diode protection on rural 12V solar/mains rails |
| **Estimated Stage-1 Total (w/o optional RPi/A7670C)** | | **₹2,500–₹3,900** | Well under **₹5,000 INR** |
| **Estimated Stage-1 Total (with A7670C dev board + Dongle)** | | **₹4,300–₹5,900** | Stays **≤₹5,000 INR** if skipping optional radar/dongle or sourcing bare `A7670C` + `SX1262` modules carefully |

## Why We Removed the Fixed-Pole GPS Module
In the August 2026 PDF, every pole carried a dedicated GPS module. On a **fixed highway pole**, continuously powering a GPS receiver wastes BOM cost, enclosure space, and power budget for coordinates that never move. **EchoNet-X v2 stores static chainage + WGS84 lat/lon in flash at installation** (e.g., `NH-16 km 391.4, 20.182500, 85.616400`), saving ₹400–₹700 and eliminating GPS cold-start lock failures during outages.

## Secondary Vision Node (Stage-2 Verification)
- **PoC:** Team-owned **Raspberry Pi 4** (existing hardware, Rs. 0 incremental cost) running the full Python PoC + FastAPI dashboard + OpenCV motion/dwell/blur pipeline.
- **Standalone Field Swap:** **Raspberry Pi Zero 2 W (~₹1,999 INR)** for low-cost Stage-2 clip capture triggered over GPIO/UART by the ESP32-S3 only when an anomaly crosses Stage-1 gating.

## Power & Wiring Checklist (A7670C + ESP32-S3)
1. **Do NOT power `A7670C` from ESP32-S3's 3.3V/5V pin.** Use a dedicated **5V/4V 3A buck converter** feeding the modem directly.
2. Solder a **1000 µF (10V or 16V) electrolytic + 100 nF ceramic decoupling cap** directly across `A7670C` `VBAT`/`GND` (<1 cm leads).
3. Common ground between buck converter, `ESP32-S3`, `A7670C`, `MPU6050`, and `INMP441`.
4. Use **3.3V logic level shifting** where required by the specific `A7670C` breakout board.
5. `SX1262` antenna MUST be tuned for **865–868 MHz** (never power TX without antenna connected — damages PA!).

## 24-Byte IN865 LoRa Packet Format (`echonet_x/triage.py`)
Big-endian binary frame (`>BHHIiiBBBBBH`, exact 24 bytes):
- Byte 0: `version_flags` (bits 7..4 = v2, bit3 = degraded_vis, bit2 = audio_clipped, bit1 = dwell_ok, bit0 = simulated)
- Bytes 1–2: `node_id` (`uint16`)
- Bytes 3–4: `seq_id` (`uint16`)
- Bytes 5–8: `epoch_sec` (`uint32` UTC)
- Bytes 9–12: `lat_e6` (`int32`, 0.11 m resolution)
- Bytes 13–16: `lon_e6` (`int32`, 0.11 m resolution)
- Byte 17: `tier_conf` (bits 7..6 = `NORMAL/VERIFY/DISPATCH_108/MULTI_UNIT_CRITICAL`, bits 5..0 = confidence 0..63)
- Byte 18: `vis_score` (`0–100%`)
- Byte 19: `anom_health_bits` (screech, impact, glass, horn, silence, frozen, glare, rain/fog)
- Byte 20: `imu_peak_dg` (`peak g × 10`)
- Byte 21: `dwell_ds` (`dwell sec × 10`)
- Bytes 22–23: `crc16_ccitt` (over bytes 0–21)
