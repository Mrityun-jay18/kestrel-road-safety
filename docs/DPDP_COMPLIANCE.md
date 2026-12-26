# DPDP Rules 2025 — Edge Privacy & Audit Compliance Note

> **Enforcement Deadline:** **May 13, 2027** (DPDP Rules 2025).
> **Why This Matters for EchoNet-X v2:** While public government agencies may evaluate Section 7 sovereign/statutory exemptions on a legal-counsel basis, **private and PPP highway/toll concessionaires do NOT receive automatic Section 7 exemption**. Designing privacy-by-default at the edge enables both deployment tracks.

## Implemented Controls in This PoC (`echonet_x/privacy.py`)

| Control | Implementation | Verification |
|---|---|---|
| **RAM-Only Continuous Processing** | Live video frames and 16 kHz PCM audio chunks are processed inside a bounded circular RAM buffer (`collections.deque`, 5s pre + 5s post). Raw streams are never written to disk (`raw_disk_writes == 0`). | Dashboard header pill + `test_ring_buffer_and_no_raw_disk_writes` |
| **Edge Face & License-Plate Blurring** | Gaussian blur applied inside detected face/plate/vehicle upper-cabin & plate-band ROIs **only** on exported incident snapshots. | Preview panel in dashboard + `runtime/evidence/*_blurred.jpg` |
| **SHA-256 Tamper-Evident Evidence Seal** | SHA-256 computed over exact JPEG bytes **plus** canonical manifest metadata (timestamp, purpose, TTL, dwell ratio, blurred ROI count). | `runtime/evidence/*_manifest.json` + unit test |
| **Purpose-Driven TTL Metadata** | Every exported artifact records `purpose_code="EMERGENCY_CRASH_DISPATCH_108_112"`, `retention_days=30`, and `auto_purge_after_iso`. | Manifest JSON + UI metadata |
| **Rule 6 Append-Only 1-Year Audit Log** | JSONL log (`runtime/audit_log.jsonl`) with monotonic `seq`, UTC timestamp, `retention_until_utc` (+365 days), `prev_hash`, and `entry_hash = sha256(canonical_body)`. | `python -m echonet_x.cli verify-audit` + dashboard button + tamper test |

## Honest Privacy Limitations (Disclosed)
1. **OpenCV 5.0 Headless Haar XMLs Absent:** `opencv-python-headless 5.0.0` does not bundle `haarcascade_frontalface_default.xml` or plate XMLs. The PoC therefore defaults to `OFFLINE_HEURISTIC` (aspect-ratio contour plate proxy + moving-object upper-cabin/plate bands). Before production rollout, deploy a quantized local face/plate detector (e.g., ONNX YOLOv8n-face/plate).
2. **Audio Redaction:** Raw ambient audio is never persisted to disk in this PoC; only scalar spectral features and class probabilities are logged.
3. **Automated TTL Deletion Daemon:** The PoC writes `auto_purge_after_iso` metadata into every manifest; production deployment must add a scheduled cron/systemd purge worker + WORM backup for the 1-year Rule 6 log.
4. **Legal Sign-Off:** This document describes technical safeguards, **not legal advice**. Operators must complete DPO/legal review prior to field deployment.
