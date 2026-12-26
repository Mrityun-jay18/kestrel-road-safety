"""Lightweight ML Crash-Severity Classifier (Pure NumPy, Zero Pickle).

Trains/loads a regularized Multinomial Logistic Regression (Softmax + L2)
model stored in human-readable JSON (`echonet_x/data/severity_model.json`).
Runs in <0.1 ms on CPU / Raspberry Pi 4 with calibrated probabilities,
feature-level explanations, and honest uncertainty flags.

IMPORTANT: The bundled weights are trained on SYNTHETIC_DEMO data only
until retrained on real labeled iRAD/eDAR or field crash records via
`scripts/train_severity_model.py --csv <real_data.csv>`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from .config import REPO_ROOT

CLASSES: List[str] = ["NO_CRASH", "MINOR", "MODERATE", "CRITICAL"]

FEATURE_NAMES: List[str] = [
    "est_impact_speed_kmh",
    "decel_drop_ratio",
    "imu_peak_g",
    "audio_impact_prob",
    "audio_glass_prob",
    "audio_screech_prob",
    "dwell_duration_sec",
    "vehicles_involved",
    "vulnerable_road_user",
    "visibility_pct",
    "is_night_or_rain",
]

ACTION_MAP: Dict[str, Dict[str, Any]] = {
    "NO_CRASH": {
        "dispatch_tier": "NORMAL",
        "recommend_trauma_bypass": False,
        "response_note": "No crash dispatch needed; continue passive monitoring.",
    },
    "MINOR": {
        "dispatch_tier": "VERIFY",
        "recommend_trauma_bypass": False,
        "response_note": "Low-severity event: operator review before dispatching unit.",
    },
    "MODERATE": {
        "dispatch_tier": "DISPATCH_108",
        "recommend_trauma_bypass": False,
        "response_note": "Dispatch 108 ambulance + nearest stabilization PHC/CHC or hospital.",
    },
    "CRITICAL": {
        "dispatch_tier": "MULTI_UNIT_CRITICAL",
        "recommend_trauma_bypass": True,
        "response_note": "Multi-unit 108 + police dispatch; prefer direct Trauma Center (L1/L2) bypass.",
    },
}

DEFAULT_MODEL_PATH = REPO_ROOT / "echonet_x" / "data" / "severity_model.json"


def softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits, axis=-1, keepdims=True)
    exps = np.exp(shifted)
    return exps / np.sum(exps, axis=-1, keepdims=True)


@dataclass
class SeverityPrediction:
    predicted_severity: str
    confidence: float
    probabilities: Dict[str, float]
    dispatch_tier: str
    recommend_trauma_bypass: bool
    response_note: str
    uncertainty_flag: Optional[str]
    top_factors: List[Dict[str, Any]]
    model_provenance: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "predicted_severity": self.predicted_severity,
            "confidence": round(self.confidence, 4),
            "probabilities": {k: round(float(v), 4) for k, v in self.probabilities.items()},
            "dispatch_tier": self.dispatch_tier,
            "recommend_trauma_bypass": self.recommend_trauma_bypass,
            "response_note": self.response_note,
            "uncertainty_flag": self.uncertainty_flag,
            "top_factors": self.top_factors,
            "model_provenance": self.model_provenance,
        }


class CrashSeverityClassifier:
    """Fast, explainable Multinomial Logistic Regression severity classifier."""

    def __init__(self, model_path: Optional[Path] = None) -> None:
        self.model_path = Path(model_path) if model_path is not None else DEFAULT_MODEL_PATH
        with self.model_path.open("r", encoding="utf-8") as fh:
            meta = json.load(fh)
        self.metadata: Dict[str, Any] = meta
        self.classes: List[str] = list(meta["classes"])
        self.feature_names: List[str] = list(meta["feature_names"])
        self.mean = np.asarray(meta["scaler_mean"], dtype=np.float64)
        self.std = np.asarray(meta["scaler_std"], dtype=np.float64)
        self.std = np.where(self.std < 1e-8, 1.0, self.std)
        self.weights = np.asarray(meta["weights"], dtype=np.float64)  # shape (F, C)
        self.bias = np.asarray(meta["bias"], dtype=np.float64)  # shape (C,)
        self.provenance: str = str(meta.get("training_provenance", "UNKNOWN"))

    def _vectorize(self, features: Dict[str, Any]) -> np.ndarray:
        vec = np.zeros(len(self.feature_names), dtype=np.float64)
        for idx, name in enumerate(self.feature_names):
            if name not in features:
                raise ValueError(f"Missing required feature: {name}")
            vec[idx] = float(features[name])
        return vec

    def predict(self, features: Dict[str, Any]) -> SeverityPrediction:
        x_raw = self._vectorize(features)
        x_std = (x_raw - self.mean) / self.std
        logits = x_std @ self.weights + self.bias
        probs = softmax(logits)
        pred_idx = int(np.argmax(probs))
        pred_cls = self.classes[pred_idx]
        conf = float(probs[pred_idx])

        # Feature contribution breakdown for the predicted class
        contribs = x_std * self.weights[:, pred_idx]
        order = np.argsort(np.abs(contribs))[::-1][:4]
        top_factors = [
            {
                "feature": self.feature_names[i],
                "value": round(float(x_raw[i]), 3),
                "contribution": round(float(contribs[i]), 3),
                "direction": "increases_risk" if contribs[i] > 0 else "reduces_risk",
            }
            for i in order
        ]

        vis_pct = float(features.get("visibility_pct", 100.0))
        uncertainty_flag: Optional[str] = None
        if conf < 0.60:
            uncertainty_flag = "LOW_CONFIDENCE_HUMAN_VERIFY"
        elif vis_pct < 35.0:
            uncertainty_flag = "DEGRADED_VISION_INPUT_CHECK_SENSORS"

        act = ACTION_MAP[pred_cls]
        return SeverityPrediction(
            predicted_severity=pred_cls,
            confidence=conf,
            probabilities={cls: float(probs[i]) for i, cls in enumerate(self.classes)},
            dispatch_tier=act["dispatch_tier"],
            recommend_trauma_bypass=bool(act["recommend_trauma_bypass"]),
            response_note=act["response_note"],
            uncertainty_flag=uncertainty_flag,
            top_factors=top_factors,
            model_provenance=self.provenance,
        )

    def predict_batch(self, rows: Sequence[Dict[str, Any]]) -> List[SeverityPrediction]:
        return [self.predict(r) for r in rows]
