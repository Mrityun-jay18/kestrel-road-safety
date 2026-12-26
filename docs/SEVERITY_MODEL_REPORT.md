# Kestrel — ML Crash-Severity Classifier Report

> **Generated:** `2026-12-25T18:04:59Z` | **Model:** `Multinomial Logistic Regression (Softmax + L2, NumPy/SciPy)`
> **Training Data Provenance:** **`SYNTHETIC_DEMO_ONLY_NOT_REAL_IRAD`** (`2400` rows, 5-fold stratified CV)

> **Honesty Notice:** When trained on synthetic data (`SYNTHETIC_DEMO_ONLY_NOT_REAL_IRAD`), these numbers demonstrate that the end-to-end training, calibration, CV evaluation, and edge-inference pipeline works cleanly. **They are NOT real-world Odisha highway accuracy.** Retrain using `--csv <real_irad_labeled.csv>` once licensed crash records are obtained.

## 5-Fold Stratified Cross-Validation Results
- **Out-of-Fold Accuracy:** **`89.33%`** (vs. majority-class baseline **`25.25%`**)
- **Macro F1-Score:** **`0.8929`**

| Class | Precision | Recall | F1-Score | Support |
|---|---:|---:|---:|---:|
| `NO_CRASH` | 0.886 | 0.943 | 0.914 | 601 |
| `MINOR` | 0.873 | 0.832 | 0.852 | 602 |
| `MODERATE` | 0.898 | 0.853 | 0.875 | 606 |
| `CRITICAL` | 0.916 | 0.946 | 0.931 | 591 |

## Confusion Matrix (Rows = Actual, Cols = Predicted)

| Actual \ Pred | NO_CRASH | MINOR | MODERATE | CRITICAL |
|---|---:|---:|---:|---:|
| **`NO_CRASH`** | 567 | 34 | 0 | 0 |
| **`MINOR`** | 73 | 501 | 27 | 1 |
| **`MODERATE`** | 0 | 39 | 517 | 50 |
| **`CRITICAL`** | 0 | 0 | 32 | 559 |
