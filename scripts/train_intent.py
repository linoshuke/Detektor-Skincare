"""Train the small multi-label intent classifier (TF-IDF char n-grams + logistic).

Two models are fitted on the same split:

* ``pipeline`` — uncalibrated OvR logistic regression. Decisions keep the
  existing rule+ML behaviour (raw sigmoid scores and the 0.5/0.55 gates).
* ``calibrated_pipeline`` — OvR wrapping ``CalibratedClassifierCV(sigmoid)``.
  Only the confidence field and the ECE report use it, so calibration cannot
  silently change which intents are selected.

``models/intent_metrics.json`` records micro/macro F1, per-label precision and
recall, and expected calibration error (ECE) over all label probabilities.

Run: uv run python scripts/train_intent.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import train_test_split
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MultiLabelBinarizer

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/intent_dataset.csv"
MODEL_OUT = ROOT / "models/intent_clf.joblib"
METRICS_OUT = ROOT / "models/intent_metrics.json"


def _ovr_probabilities(pipe, X) -> np.ndarray:
    """Per-label P(y=1) without OneVsRest's cross-class normalisation."""
    if hasattr(pipe, "estimators_"):
        cols = []
        for est in pipe.estimators_:
            proba = est.predict_proba(X)
            cols.append(proba[:, 1] if proba.ndim == 2 else proba)
        return np.column_stack(cols)
    return pipe.predict_proba(X)


def expected_calibration_error(
    y_true: np.ndarray, y_prob: np.ndarray, bins: int = 10
) -> tuple[float, list[dict]]:
    """ECE over every (sample, label) pair, plus the reliability bins."""
    y_true = np.asarray(y_true).ravel()
    y_prob = np.asarray(y_prob).ravel()
    edges = np.linspace(0.0, 1.0, bins + 1)
    ece = 0.0
    table: list[dict] = []
    for i in range(bins):
        lo, hi = edges[i], edges[i + 1]
        mask = (y_prob >= lo) & (y_prob < hi if i < bins - 1 else y_prob <= hi)
        n = int(mask.sum())
        if not n:
            continue
        acc = float(y_true[mask].mean())
        conf = float(y_prob[mask].mean())
        ece += (n / y_true.size) * abs(acc - conf)
        table.append({"lo": round(float(lo), 2), "hi": round(float(hi), 2), "n": n,
                      "accuracy": round(acc, 4), "confidence": round(conf, 4)})
    return float(ece), table


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--model-out", type=Path, default=MODEL_OUT)
    ap.add_argument("--metrics-out", type=Path, default=METRICS_OUT)
    ap.add_argument("--no-calibration", action="store_true")
    args = ap.parse_args()

    df = pd.read_csv(args.data)
    df = df.dropna(subset=["text", "labels"])
    df["labels"] = df["labels"].apply(lambda s: [x for x in str(s).split("|") if x])

    mlb = MultiLabelBinarizer()
    Y = mlb.fit_transform(df["labels"])
    X = df["text"].astype(str)

    X_train, X_test, Y_train, Y_test = train_test_split(
        X, Y, test_size=0.2, random_state=42
    )

    def base_pipeline() -> Pipeline:
        return Pipeline(
            [
                ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2)),
                (
                    "clf",
                    OneVsRestClassifier(
                        LogisticRegression(max_iter=400, class_weight="balanced")
                    ),
                ),
            ]
        )

    pipe = base_pipeline()
    pipe.fit(X_train, Y_train)
    pred = pipe.predict(X_test)

    calibrated = None
    calibration = {"enabled": False}
    if not args.no_calibration:
        calibrated = Pipeline(
            [
                ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2)),
                (
                    "clf",
                    OneVsRestClassifier(
                        CalibratedClassifierCV(
                            LogisticRegression(max_iter=400, class_weight="balanced"),
                            method="sigmoid",
                            cv=3,
                        )
                    ),
                ),
            ]
        )
        calibrated.fit(X_train, Y_train)
        proba = _ovr_probabilities(calibrated, X_test)
        ece, table = expected_calibration_error(Y_test, proba)
        # Uncalibrated sigmoid scores for comparison.
        raw = pipe.decision_function(X_test)
        raw_proba = 1.0 / (1.0 + np.exp(-np.asarray(raw)))
        raw_ece, _ = expected_calibration_error(Y_test, raw_proba)
        calibration = {
            "enabled": True,
            "method": "sigmoid",
            "cv": 3,
            "ece": round(ece, 4),
            "ece_uncalibrated_sigmoid": round(raw_ece, 4),
            "bins": table,
        }

    label_report = classification_report(
        Y_test, pred, target_names=list(mlb.classes_), zero_division=0, output_dict=True
    )
    metrics = {
        "rows": int(len(df)),
        "labels": list(mlb.classes_),
        "samples": int(len(X_test)),
        "micro_f1": float(f1_score(Y_test, pred, average="micro", zero_division=0)),
        "macro_f1": float(f1_score(Y_test, pred, average="macro", zero_division=0)),
        "report": label_report,
        "calibration": calibration,
        "note": (
            "Model is trained on synthetic templates. Dev/test golden scores are "
            "reported by scripts/eval_intent.py; they are not a generalisation claim."
        ),
    }
    print(
        json.dumps(
            {
                "rows": metrics["rows"],
                "samples": metrics["samples"],
                "micro_f1": round(metrics["micro_f1"], 4),
                "macro_f1": round(metrics["macro_f1"], 4),
                "ece": calibration.get("ece"),
                "ece_uncalibrated": calibration.get("ece_uncalibrated_sigmoid"),
            },
            indent=2,
        )
    )

    args.model_out.parent.mkdir(parents=True, exist_ok=True)
    artifact = {
        "pipeline": pipe,
        "labels": list(mlb.classes_),
        "calibration": calibration,
    }
    if calibrated is not None:
        artifact["calibrated_pipeline"] = calibrated
    joblib.dump(artifact, args.model_out)
    args.metrics_out.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"Saved -> {args.model_out}")


if __name__ == "__main__":
    main()
