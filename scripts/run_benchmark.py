"""Honest Multi-Seed Failure-Matrix Benchmark for EchoNet-X v2.

Runs all 12 procedural scenarios across multiple seeds (default 5 seeds = 60 runs),
records REAL measured metrics (no invented/inflated numbers!), and writes:
  - docs/BENCHMARK_RESULTS.json
  - docs/FAILURE_MATRIX.md
"""

from __future__ import annotations

import argparse
import json
import sys
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from echonet_x.config import load_config
from echonet_x.inputs import iter_synthetic
from echonet_x.pipeline import EchoNetXPipeline
from echonet_x.synthetic import SCENARIOS

ALERT_TIERS = {"DISPATCH_108", "MULTI_UNIT_CRITICAL"}
TIER_ORDER = {"NORMAL": 0, "VERIFY": 1, "DISPATCH_108": 2, "MULTI_UNIT_CRITICAL": 3}


def run_benchmark(seeds: List[int] | None = None) -> Dict[str, Any]:
    seeds = seeds or [11, 22, 33, 44, 55]
    cfg = load_config()

    all_latencies_ms: List[float] = []
    per_scenario: Dict[str, Dict[str, Any]] = {}
    peak_mem_bytes = 0

    tp_dispatch = fp_dispatch = fn_dispatch = tn_dispatch = 0
    tp_verify_inc = fp_verify_inc = fn_verify_inc = tn_verify_inc = 0
    total_neg_hours = 0.0
    total_fp_events_dispatch = 0
    total_fp_events_verify = 0

    for name, spec in SCENARIOS.items():
        runs: List[Dict[str, Any]] = []
        for seed in seeds:
            pipe = EchoNetXPipeline(cfg=cfg, persist_artifacts=False)
            peak_conf = 0.0
            peak_tier = "NORMAL"
            min_vis = 100.0
            any_clipped = False
            any_frozen = False
            any_degraded = False
            any_dwell = False
            fusion_modes = set()
            run_alerts_dispatch = 0
            run_alerts_verify = 0

            if name == "clean_daylight_crash" and seed == seeds[0]:
                tracemalloc.start()
            for inp in iter_synthetic(
                name,
                width=int(cfg["video"]["width"]),
                height=int(cfg["video"]["height"]),
                fps=int(cfg["video"]["fps"]),
                sample_rate=int(cfg["audio"]["sample_rate"]),
                seed=seed,
            ):
                out = pipe.process_step(inp)
                all_latencies_ms.append(out.latency_ms)
                if out.fusion.confidence > peak_conf:
                    peak_conf = out.fusion.confidence
                if TIER_ORDER[out.fusion.tier.value] > TIER_ORDER[peak_tier]:
                    peak_tier = out.fusion.tier.value
                min_vis = min(min_vis, out.camera_health.visibility_score)
                any_clipped = any_clipped or out.audio.clipped
                any_frozen = any_frozen or out.camera_health.frozen_feed
                any_degraded = any_degraded or out.camera_health.degraded_vision
                any_dwell = any_dwell or out.vision.dwell_confirmed
                fusion_modes.add(out.fusion.fusion_mode)
                if out.alert_emitted:
                    if out.fusion.tier.value in ALERT_TIERS:
                        run_alerts_dispatch += 1
                    elif out.fusion.tier.value == "VERIFY":
                        run_alerts_verify += 1
            if name == "clean_daylight_crash" and seed == seeds[0]:
                _, peak_mem_bytes = tracemalloc.get_traced_memory()
                tracemalloc.stop()

            pred_dispatch = peak_tier in ALERT_TIERS
            pred_verify_or_above = peak_tier != "NORMAL"
            gt = spec.ground_truth_crash

            if gt:
                if pred_dispatch:
                    tp_dispatch += 1
                else:
                    fn_dispatch += 1
                if pred_verify_or_above:
                    tp_verify_inc += 1
                else:
                    fn_verify_inc += 1
            else:
                total_neg_hours += spec.duration_sec / 3600.0
                if pred_dispatch:
                    fp_dispatch += 1
                    total_fp_events_dispatch += max(1, run_alerts_dispatch)
                else:
                    tn_dispatch += 1
                if pred_verify_or_above:
                    fp_verify_inc += 1
                    total_fp_events_verify += max(1, run_alerts_verify)
                else:
                    tn_verify_inc += 1

            runs.append(
                {
                    "seed": seed,
                    "peak_conf": round(peak_conf, 3),
                    "peak_tier": peak_tier,
                    "pred_dispatch": pred_dispatch,
                    "pred_verify_or_above": pred_verify_or_above,
                    "min_vis_score": round(min_vis, 1),
                    "clipped": any_clipped,
                    "frozen": any_frozen,
                    "degraded": any_degraded,
                    "dwell_confirmed": any_dwell,
                    "fusion_modes": sorted(fusion_modes),
                }
            )

        correct_dispatch = sum(1 for r in runs if r["pred_dispatch"] == spec.ground_truth_crash)
        correct_verify = sum(1 for r in runs if r["pred_verify_or_above"] == spec.ground_truth_crash)
        per_scenario[name] = {
            "title": spec.title,
            "ground_truth_crash": spec.ground_truth_crash,
            "weather_condition": spec.weather_condition,
            "n_runs": len(runs),
            "dispatch_accuracy": round(correct_dispatch / len(runs), 3),
            "verify_or_above_accuracy": round(correct_verify / len(runs), 3),
            "mean_peak_conf": round(float(np.mean([r["peak_conf"] for r in runs])), 3),
            "min_vis_score_mean": round(float(np.mean([r["min_vis_score"] for r in runs])), 1),
            "peak_tiers": [r["peak_tier"] for r in runs],
            "any_clipped": any(r["clipped"] for r in runs),
            "any_frozen": any(r["frozen"] for r in runs),
            "any_degraded": any(r["degraded"] for r in runs),
            "any_dwell": any(r["dwell_confirmed"] for r in runs),
            "fusion_modes": sorted({m for r in runs for m in r["fusion_modes"]}),
        }

    def _prf(tp: int, fp: int, fn: int) -> Dict[str, float]:
        prec = tp / max(1, tp + fp)
        rec = tp / max(1, tp + fn)
        f1 = (2 * prec * rec) / max(1e-9, prec + rec)
        return {"precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3)}

    results: Dict[str, Any] = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "note": (
            "Measured strictly on EchoNet-X v2 procedural synthetic scenarios (NOT real-world DoTA/IDD/MIVIA "
            "footage). Real-world night, monsoon, and mixed Indian traffic accuracy WILL be lower and must be "
            "re-evaluated with licensed local field clips before deployment."
        ),
        "seeds": seeds,
        "total_runs": len(SCENARIOS) * len(seeds),
        "total_frames_processed": len(all_latencies_ms),
        "latency_ms": {
            "mean": round(float(np.mean(all_latencies_ms)), 2),
            "p95": round(float(np.percentile(all_latencies_ms, 95)), 2),
            "max": round(float(np.max(all_latencies_ms)), 2),
        },
        "peak_python_tracemalloc_mb": round(peak_mem_bytes / (1024 * 1024), 2),
        "dispatch_tier_metrics": {
            "tp": tp_dispatch,
            "fp": fp_dispatch,
            "fn": fn_dispatch,
            "tn": tn_dispatch,
            **_prf(tp_dispatch, fp_dispatch, fn_dispatch),
            "false_alarms_per_hr_equiv": round(total_fp_events_dispatch / max(1e-6, total_neg_hours), 1),
        },
        "verify_or_above_metrics": {
            "tp": tp_verify_inc,
            "fp": fp_verify_inc,
            "fn": fn_verify_inc,
            "tn": tn_verify_inc,
            **_prf(tp_verify_inc, fp_verify_inc, fn_verify_inc),
            "false_alarms_per_hr_equiv": round(total_fp_events_verify / max(1e-6, total_neg_hours), 1),
        },
        "per_scenario": per_scenario,
    }
    return results


def render_markdown(results: Dict[str, Any]) -> str:
    dm = results["dispatch_tier_metrics"]
    vm = results["verify_or_above_metrics"]
    lat = results["latency_ms"]

    lines = [
        "# EchoNet-X v2 — Honest Failure-Matrix Benchmark",
        "",
        f"> **Generated:** `{results['generated_utc']}` | **Total Runs:** `{results['total_runs']}` "
        f"({len(results['seeds'])} seeds × {len(results['per_scenario'])} scenarios) | "
        f"**Frames:** `{results['total_frames_processed']}`",
        "",
        "> **Honesty Notice:** " + results["note"],
        "",
        "## Aggregate Measured Metrics",
        "",
        "| Operating Threshold | TP | FP | FN | TN | Precision | Recall | F1 | False Alarms/hr (equiv.) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        f"| `DISPATCH_108 / MULTI_UNIT_CRITICAL` | {dm['tp']} | {dm['fp']} | {dm['fn']} | {dm['tn']} | {dm['precision']:.3f} | {dm['recall']:.3f} | {dm['f1']:.3f} | {dm['false_alarms_per_hr_equiv']:.1f} |",
        f"| `VERIFY` or above (operator-assist) | {vm['tp']} | {vm['fp']} | {vm['fn']} | {vm['tn']} | {vm['precision']:.3f} | {vm['recall']:.3f} | {vm['f1']:.3f} | {vm['false_alarms_per_hr_equiv']:.1f} |",
        "",
        f"- **Latency (per frame, CPU):** mean `{lat['mean']} ms`, p95 `{lat['p95']} ms`, max `{lat['max']} ms`",
        f"- **Peak Python Allocation (`tracemalloc`):** `{results['peak_python_tracemalloc_mb']} MB` (includes RAM-only 10s ring buffer)",
        "",
        "## Scenario-by-Scenario Matrix",
        "",
        "| Scenario | GT | Mean Peak Conf | Peak Tiers (across seeds) | Min Vis % | Flags Observed | Dispatch Acc | Verify+ Acc |",
        "|---|---|---:|---|---:|---|---:|---:|",
    ]

    failures: List[str] = []
    for name, s in results["per_scenario"].items():
        gt_lbl = "CRASH" if s["ground_truth_crash"] else "NON-CRASH"
        flags = []
        if s["any_degraded"]:
            flags.append("DEGRADED")
        if s["any_frozen"]:
            flags.append("FROZEN")
        if s["any_clipped"]:
            flags.append("CLIPPED")
        if s["any_dwell"]:
            flags.append("DWELL")
        flag_str = ", ".join(flags) if flags else "—"
        tier_summary = ", ".join(sorted(set(s["peak_tiers"])))
        lines.append(
            f"| `{name}` | {gt_lbl} | {s['mean_peak_conf']:.3f} | `{tier_summary}` | "
            f"{s['min_vis_score_mean']:.1f}% | {flag_str} | {s['dispatch_accuracy']*100:.0f}% | {s['verify_or_above_accuracy']*100:.0f}% |"
        )
        if s["dispatch_accuracy"] < 1.0 or s["verify_or_above_accuracy"] < 1.0:
            failures.append(
                f"- **`{name}`** (`{gt_lbl}`): dispatch acc `{s['dispatch_accuracy']*100:.0f}%`, "
                f"verify+ acc `{s['verify_or_above_accuracy']*100:.0f}%`, "
                f"mean peak conf `{s['mean_peak_conf']:.3f}`, tiers `{tier_summary}`."
            )

    lines.extend(
        [
            "",
            "## Where It Fails (Honest Engineering Disclosure)",
            "",
        ]
    )
    if failures:
        lines.extend(failures)
    else:
        lines.append("- No synthetic scenario missed on this seed set — **WARNING:** synthetic scenes are cleaner than real Odisha NH-16/SH footage!")

    lines.extend(
        [
            "",
            "### Real-World Failure Modes Beyond Synthetic Scenarios",
            "1. **No fine-tuned neural audio checkpoint shipped:** The built-in `DSP_HEURISTIC` classifier confuses some real-world truck jake-brakes, sheet-metal bangs, firecrackers, and close-range monsoon thunder with crash impacts. Plugging in a `MIVIA-AED-ROAD` / `AudioSet` checkpoint is required before unattended dispatch.",
            "2. **120 dB SPL MEMS clipping (`INMP441`):** Impacts closer than ~5–8 m saturate the mic capsule, flattening harmonic features needed to separate an exhaust backfire from a collision.",
            "3. **Vision blur / OpenCV 5.0 Haar absence:** `opencv-python-headless 5.0.0` ships without bundled Haar XML files; DPDP face/plate blurring uses an offline contour/aspect-ratio heuristic (`OFFLINE_HEURISTIC`), which can miss oblique faces or motorcycle plates in dark/rain frames.",
            "4. **Non-ATMS night blackspots without IMU/radar:** In pitch-black unlit roads with a frozen/dead camera and **no IMU corroboration** (`imu_peak_g = 0`), Audio alone stays below `MULTI_UNIT_CRITICAL` (typically `VERIFY` or `DISPATCH_108` depending on audio score). In the synthetic `pitch_black_night_crash` / `frozen_camera_crash` runs, both Audio and `MPU6050` IMU fire, triggering `AUDIO_IMU_RESCUE` (`MULTI_UNIT_CRITICAL`).",
            "5. **Equivalent False Alarms/hr Caveat:** Because each negative clip lasts 8 seconds, even 1 FP across 60 seconds inflates the extrapolated `/hr` figure dramatically; field soak testing over 100+ hours of real highway audio/video is mandatory.",
            "6. **Trauma Center Readiness is Offline Seed Only:** Distance/ETA calculations use Haversine × tortuosity factors and do **not** reflect live traffic jams, flooded bridges, or hospital bed/CT availability.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run EchoNet-X v2 honest failure-matrix benchmark")
    parser.add_argument("--seeds", type=int, nargs="+", default=[11, 22, 33, 44, 55])
    args = parser.parse_args()

    results = run_benchmark(seeds=args.seeds)
    docs_dir = REPO_ROOT / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    json_path = docs_dir / "BENCHMARK_RESULTS.json"
    md_path = docs_dir / "FAILURE_MATRIX.md"

    json_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(results), encoding="utf-8")

    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")
    print(json.dumps(results["dispatch_tier_metrics"], indent=2))
    print(json.dumps(results["verify_or_above_metrics"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
