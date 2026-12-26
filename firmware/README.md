# Firmware (Planned — Bench Prototype)

This directory is reserved for the Stage-1 pole-node firmware scheduled for bench assembly and testing (**December 28, 2026 – January 9, 2027**).

## Target Hardware
- **MCU:** `ESP32-S3` (N8R8 / N16R8)
- **Sensors:** `INMP441` I2S mic (with clipping detection flag), `MPU6050` IMU (impact/tilt), `HLK-LD2410` 24 GHz mmWave presence proxy
- **Radio:** `SX1262` LoRa (`IN865`, `865–868 MHz`, WPC `G.S.R. 853(E)` Table II)
- **Optional cellular:** `A7670C` Cat-1 LTE (dedicated 3A buck + `1000 µF` low-ESR bulk cap)

## Current Status
Hardware telemetry, IMU, radar, and radio transmission are currently **simulated** inside the Python PoC (`echonet_x/`). No production firmware is committed yet.
