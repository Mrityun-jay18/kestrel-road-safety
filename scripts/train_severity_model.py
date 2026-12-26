"""Train & Evaluate the Kestrel ML Crash-Severity Classifier.

Pure NumPy + SciPy (L-BFGS-B regularized Multinomial Logistic Regression).
Outputs:
- `echonet_x/data/severity_model.json` (zero-pickle weights + scaler + metrics)
- `docs/SEVERITY_MODEL_REPORT.md` (honest 5-fold stratified CV metrics & confusion matrix)

Usage:
  # Train on realistic overlapping synthetic dataset (for PoC demo)
  python scripts/train_severity_model.py

  # Retrain on real labeled iRAD/eDAR or field CSV (same 11 feature cols + `severity`)
  python scripts/train_severity_model.py --csv path/to/real_crashes.csv
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from echonet_x.severity_ml import CLASSES, DEFAULT_MODEL_PATH, FEATURE_NAMES, softmax  # noqa: E402

REPORT_PATH = ROOT / "docs" / "SEVERITY_MODEL_REPORT.md"


def generate_synthetic_dataset(n_samples: int = 2400, seed: int = 42) -> Tuple[np.ndarray, np.ndarray]:
    """Generate realistic, noisy, overlapping crash-severity events (NOT toy-separable)."""
    rng = np.random.default_rng(seed)
    n_per = n_samples // len(CLASSES)
    X_rows: List[List[float]] = []
    y_rows: List[int] = []

    for cls_idx, cls_name in enumerate(CLASSES):
        for _ in range(n_per):
            vis = float(np.clip(rng.normal(76, 26), 5, 100))
            night_rain = int(rng.random() < (0.62 if cls_name == "CRITICAL" else 0.36))

            if cls_name == "NO_CRASH":
                speed = np.clip(rng.normal(14, 15), 0, 75)
                decel = np.clip(rng.normal(0.18, 0.16), 0, 0.85)
                imu = np.clip(rng.normal(0.55, 0.65), 0, 3.2)
                impact = np.clip(rng.normal(0.16, 0.16), 0, 0.85)
                glass = np.clip(rng.normal(0.05, 0.08), 0, 0.50)
                screech = np.clip(rng.normal(0.18, 0.18), 0, 0.85)
                dwell = np.clip(rng.normal(1.2, 1.8), 0, 12.0)
                vehicles = int(np.clip(rng.poisson(1.1), 0, 4))
                vru = int(rng.random() < 0.25)
            elif cls_name == "MINOR":
                speed = np.clip(rng.normal(24, 11), 5, 65)
                decel = np.clip(rng.normal(0.45, 0.17), 0.05, 0.95)
                imu = np.clip(rng.normal(1.5, 0.75), 0.1, 4.0)
                impact = np.clip(rng.normal(0.44, 0.18), 0.05, 0.95)
                glass = np.clip(rng.normal(0.18, 0.15), 0.0, 0.75)
                screech = np.clip(rng.normal(0.38, 0.20), 0.0, 0.95)
                dwell = np.clip(rng.normal(4.8, 2.8), 0.0, 16.0)
                vehicles = int(np.clip(1 + rng.poisson(0.7), 1, 4))
                vru = int(rng.random() < 0.30)
            elif cls_name == "MODERATE":
                speed = np.clip(rng.normal(44, 14), 15, 90)
                decel = np.clip(rng.normal(0.68, 0.16), 0.2, 1.0)
                imu = np.clip(rng.normal(2.9, 0.95), 0.5, 6.0)
                impact = np.clip(rng.normal(0.68, 0.16), 0.2, 1.0)
                glass = np.clip(rng.normal(0.48, 0.21), 0.0, 1.0)
                screech = np.clip(rng.normal(0.58, 0.20), 0.05, 1.0)
                dwell = np.clip(rng.normal(9.5, 3.8), 1.5, 25.0)
                vehicles = int(np.clip(1 + rng.poisson(1.1), 1, 5))
                vru = int(rng.random() < 0.50)
            else:  # CRITICAL
                speed = np.clip(rng.normal(68, 17), 30, 125)
                decel = np.clip(rng.normal(0.86, 0.12), 0.4, 1.0)
                imu = np.clip(rng.normal(4.6, 1.2), 1.4, 8.5)
                impact = np.clip(rng.normal(0.86, 0.12), 0.35, 1.0)
                glass = np.clip(rng.normal(0.74, 0.18), 0.15, 1.0)
                screech = np.clip(rng.normal(0.74, 0.18), 0.1, 1.0)
                dwell = np.clip(rng.normal(16.0, 5.2), 4.0, 35.0)
                vehicles = int(np.clip(2 + rng.poisson(1.3), 1, 6))
                vru = int(rng.random() < 0.70)

            X_rows.append(
                [float(speed), float(decel), float(imu), float(impact), float(glass), float(screech), float(dwell), float(vehicles), float(vru), vis, float(night_rain)]
            )
            # Inject ~6% realistic ambiguous border noise (prevents fake 100% accuracy)
            if rng.random() < 0.06:
                shift = int(rng.choice([-1, 1]))
                noisy_cls = int(np.clip(cls_idx + shift, 0, len(CLASSES) - 1))
                y_rows.append(noisy_cls)
            else:
                y_rows.append(cls_idx)

    X = np.asarray(X_rows, dtype=np.float64)
    y = np.asarray(y_rows, dtype=np.int64)
    perm = rng.permutation(len(y))
    return X[perm], y[perm]


def load_csv_dataset(csv_path: Path) -> Tuple[np.ndarray, np.ndarray]:
    label_to_idx = {c: i for i, c in enumerate(CLASSES)}
    X_rows: List[List[float]] = []
    y_rows: List[int] = []
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            lbl = row["severity"].strip().upper()
            if lbl not in label_to_idx:
                raise ValueError(f"Invalid severity label '{lbl}' — expected one of {CLASSES}")
            X_rows.append([float(row[f]) for f in FEATURE_NAMES])
            y_rows.append(label_to_idx[lbl])
    return np.asarray(X_rows, dtype=np.float64), np.asarray(y_rows, dtype=np.int64)


def fit_softmax_logreg(
    X_train: np.ndarray,
    y_train: np.ndarray,
    n_classes: int,
    l2_reg: float = 0.05,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    mean = X_train.mean(axis=0)
    std = X_train.std(axis=0)
    std = np.where(std < 1e-8, 1.0, std)
    Xs = (X_train - mean) / std
    n, f = Xs.shape
    Y = np.eye(n_classes, dtype=np.float64)[y_train]

    def loss_and_grad(params: np.ndarray) -> Tuple[float, np.ndarray]:
        W = params[: f * n_classes].reshape(f, n_classes)
        b = params[f * n_classes :]
        P = softmax(Xs @ W + b)
        log_p = np.log(np.clip(P, 1e-12, 1.0))
        loss = -np.sum(Y * log_p) / n + 0.5 * l2_reg * np.sum(W * W)
        diff = (P - Y) / n
        gW = Xs.T @ diff + l2_reg * W
        gb = np.sum(diff, axis=0)
        return float(loss), np.concatenate([gW.ravel(), gb])

    init = np.zeros(f * n_classes + n_classes, dtype=np.float64)
    res = minimize(loss_and_grad, init, jac=True, method="L-BFGS-B", options={"maxiter": 400})
    W = res.x[: f * n_classes].reshape(f, n_classes)
    b = res.x[f * n_classes :]
    return mean, std, W, b


def stratified_k_fold(y: np.ndarray, k: int = 5, seed: int = 42) -> List[Tuple[np.ndarray, np.ndarray]]:
    rng = np.random.default_rng(seed)
    folds: List[List[int]] = [[] for _ in range(k)]
    for cls in np.unique(y):
        idxs = np.where(y == cls)[0]
        rng.shuffle(idxs)
        for i, idx in enumerate(idxs):
            folds[i % k].append(int(idx))
    splits: List[Tuple[np.ndarray, np.ndarray]] = []
    all_idx = set(range(len(y)))
    for i in range(k):
        val = np.asarray(sorted(folds[i]), dtype=np.int64)
        trn = np.asarray(sorted(all_idx - set(folds[i])), dtype=np.int64)
        splits.append((trn, val))
    return splits


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray, n_classes: int) -> Dict[str, object]:
    cm = np.zeros((n_classes, n_classes), dtype=np.int64)
    for t, p in zip(y_true, y_pred):
        cm[int(t), int(p)] += 1
    acc = float(np.mean(y_true == y_pred))
    per_class: Dict[str, Dict[str, float]] = {}
    f1s: List[float] = []
    for c in range(n_classes):
        tp = float(cm[c, c])
        fp = float(cm[:, c].sum() - tp)
        fn = float(cm[c, :].sum() - tp)
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        f1s.append(f1)
        per_class[CLASSES[c]] = {
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "support": int(cm[c, :].sum()),
        }
    return {
        "accuracy": round(acc, 4),
        "macro_f1": round(float(np.mean(f1s)), 4),
        "per_class": per_class,
        "confusion_matrix": cm.tolist(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Train Kestrel ML crash-severity classifier")
    parser.add_argument("--csv", type=Path, default=None, help="Optional real labeled CSV path")
    parser.add_argument("--samples", type=int, default=2400, help="Synthetic sample count if --csv omitted")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--l2", type=float, default=0.05)
    parser.add_argument("--out", type=Path, default=DEFAULT_MODEL_PATH)
    args = parser.parse_args()

    if args.csv is not None:
        X, y = load_csv_dataset(args.csv)
        provenance = f"REAL_CSV:{args.csv.name}"
    else:
        X, y = generate_synthetic_dataset(n_samples=args.samples, seed=args.seed)
        provenance = "SYNTHETIC_DEMO_ONLY_NOT_REAL_IRAD"

    # Honest 5-fold stratified CV
    oof_pred = np.zeros_like(y)
    splits = stratified_k_fold(y, k=5, seed=args.seed)
    for trn, val in splits:
        mean, std, W, b = fit_softmax_logreg(X[trn], y[trn], len(CLASSES), l2_reg=args.l2)
        probs = softmax(((X[val] - mean) / std) @ W + b)
        oof_pred[val] = np.argmax(probs, axis=1)

    metrics = compute_metrics(y, oof_pred, len(CLASSES))
    majority_acc = float(np.max(np.bincount(y)) / len(y))

    # Final model trained on all samples for inference deployment
    mean, std, W, b = fit_softmax_logreg(X, y, len(CLASSES), l2_reg=args.l2)

    artifact = {
        "model_type": "MultinomialLogisticRegression_L2_LBFGS",
        "training_provenance": provenance,
        "trained_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_samples": int(len(y)),
        "l2_reg": float(args.l2),
        "classes": CLASSES,
        "feature_names": FEATURE_NAMES,
        "scaler_mean": [round(float(v), 6) for v in mean],
        "scaler_std": [round(float(v), 6) for v in std],
        "weights": [[round(float(x), 6) for x in row] for row in W],
        "bias": [round(float(v), 6) for v in b],
        "cv_5fold_metrics": metrics,
        "majority_baseline_accuracy": round(majority_acc, 4),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(artifact, indent=2), encoding="utf-8")

    # Write honest markdown report
    lines = [
        "# Kestrel — ML Crash-Severity Classifier Report",
        "",
        f"> **Generated:** `{artifact['trained_at_utc']}` | **Model:** `Multinomial Logistic Regression (Softmax + L2, NumPy/SciPy)`",
        f"> **Training Data Provenance:** **`{provenance}`** (`{len(y)}` rows, 5-fold stratified CV)",
        "",
        "> **Honesty Notice:** When trained on synthetic data (`SYNTHETIC_DEMO_ONLY_NOT_REAL_IRAD`), these numbers demonstrate that the end-to-end training, calibration, CV evaluation, and edge-inference pipeline works cleanly. **They are NOT real-world Odisha highway accuracy.** Retrain using `--csv <real_irad_labeled.csv>` once licensed crash records are obtained.",
        "",
        "## 5-Fold Stratified Cross-Validation Results",
        f"- **Out-of-Fold Accuracy:** **`{metrics['accuracy']*100:.2f}%`** (vs. majority-class baseline **`{majority_acc*100:.2f}%`**)",
        f"- **Macro F1-Score:** **`{metrics['macro_f1']:.4f}`**",
        "",
        "| Class | Precision | Recall | F1-Score | Support |",
        "|---|---:|---:|---:|---:|",
    ]
    for cls in CLASSES:
        pc = metrics["per_class"][cls]
        lines.append(f"| `{cls}` | {pc['precision']:.3f} | {pc['recall']:.3f} | {pc['f1']:.3f} | {pc['support']} |")

    lines.extend(["", "## Confusion Matrix (Rows = Actual, Cols = Predicted)", "", "| Actual \\ Pred | " + " | ".join(CLASSES) + " |", "|---|" + "|".join(["---:"] * len(CLASSES)) + "|"])
    for idx, cls in enumerate(CLASSES):
        row = " | ".join(str(v) for v in metrics["confusion_matrix"][idx])
        lines.append(f"| **`{cls}`** | {row} |")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Saved model -> {args.out}")
    print(f"Saved report -> {REPORT_PATH}")
    print(f"5-fold CV Accuracy: {metrics['accuracy']:.4f} | Macro-F1: {metrics['macro_f1']:.4f} | Baseline: {majority_acc:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
