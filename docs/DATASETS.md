# Datasets, Credits & Evaluation Adapter Guide

> **License Boundary:** Zero copyrighted raw audio or video files from `DoTA`, `IDD`, `MIVIA-AED-ROAD`, or `AudioSet` are committed to this repository. All out-of-the-box demos and benchmarks use our procedural synthetic generator (`echonet_x/synthetic.py`).

## Recommended Real-World Datasets for Training & Field Evaluation

| Dataset | Modality | Intended Role in EchoNet-X v2 | Access / Licensing Note |
|---|---|---|---|
| **DoTA** (*Detection of Traffic Anomaly*) | Dashcam / Road Video | Benchmark crash onset, deceleration & stopped-wreckage dwell recall | Academic research license — download independently from official authors |
| **IDD** (*India Driving Dataset*, IIIT Hyderabad) | Indian Road Video/Images | Domain adaptation for Indian traffic mix (2-wheelers, autos, cattle, trucks, night glare, unpaved shoulders) | Research license — credit IIIT Hyderabad |
| **MIVIA-AED-ROAD** (MIVIA Audio Events Dataset — Road) | Road Audio (tire skids, crashes, background traffic) | Fine-tune a neural audio checkpoint replacing built-in `DSP_HEURISTIC` | Research license — request from MIVIA Lab |
| **AudioSet** (Google) | Weakly-labeled Audio | Pre-training / hard-negative mining (air horns, jake brakes, thunder, fireworks, rain, glass) | CC BY 4.0 annotations; YouTube audio clips subject to source terms |

## Plugging Real Datasets into EchoNet-X v2
1. **Replay Adapter (`echonet_x/inputs.py`):**
   ```bash
   python -m echonet_x.cli replay --video /path/to/clip.mp4 --audio /path/to/clip_16k.wav
   ```
2. **Neural Audio Checkpoint Hook (`echonet_x/audio.py`):**
   Implement `AudioClassifierProtocol`:
   ```python
   class MyMiviaAudioModel:
       def predict(self, waveform: np.ndarray, sample_rate: int) -> dict[str, float]:
           # Return probabilities in [0.0, 1.0] for:
           # tire_screech, impact_thud, glass_shatter, air_horn, silence_drop, ambient_rain
           ...
   ```
   Pass it into `RoadAudioAnalyzer(cfg, neural_model=MyMiviaAudioModel())`.
3. **Hard-Negative Feedback Loop:**
   Operator clicks on `False Alarm` in the dashboard append labeled JSONL entries to `runtime/feedback.jsonl` for iterative threshold calibration and retraining.

## Public Statistics & Policy Credits
- **MoRTH Road Accidents in India 2024** (referenced in Hackathon brief): national crash severity `36.3` deaths per 100 accidents (up from `21.6` in 2005); rural deaths `70.8%`; over-speeding `~70%`; NH deaths `36.6%`.
- **Odisha 2024 Road Crash Context:** `12,375` accidents, `6,142` deaths (`~49.6%` severity); Khurda district `1,189` accidents / `374` deaths.
- **CoERS (IIT Madras) – Government of Odisha MoU:** signed **23 December 2024**.
- **NHAI ATMS Policy Circular `11.53/2023`:** defines scope boundaries so EchoNet-X focuses on **non-ATMS State Highways, rural district blackspots & legacy village/panchayat DVRs**.
- **DPDP Act 2023 / DPDP Rules 2025:** enforcement timeline **May 13, 2027** (private/PPP concessionaires do not receive automatic Section 7 sovereign exemption).
