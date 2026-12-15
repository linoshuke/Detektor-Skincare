from __future__ import annotations

import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MultiLabelBinarizer

DATA = Path("data/ingredients_dataset.csv")
MODEL_OUT = Path("models/ingredient_clf.joblib")
METRICS_OUT = Path("models/metrics.json")


def main() -> None:
    if not DATA.exists():
        raise SystemExit("Dataset belum ada. Jalankan: uv run python scripts/build_ingredient_dataset.py")

    df = pd.read_csv(DATA)
    df = df.dropna(subset=["name", "functions"])
    df["labels"] = df["functions"].apply(lambda s: [x for x in str(s).split("|") if x])

    # Keep labels with enough support for a stable demo model.
    from collections import Counter
    counts = Counter(lbl for labels in df["labels"] for lbl in labels)
    keep = {lbl for lbl, c in counts.items() if c >= 50}
    df["labels"] = df["labels"].apply(lambda xs: [x for x in xs if x in keep])
    df = df[df["labels"].map(len) > 0]
    print(f"Rows: {len(df)}  Labels kept: {len(keep)}")

    mlb = MultiLabelBinarizer()
    Y = mlb.fit_transform(df["labels"])
    X = df["name"].astype(str)

    X_train, X_test, Y_train, Y_test = train_test_split(X, Y, test_size=0.15, random_state=42)

    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2)),
        ("clf", OneVsRestClassifier(LogisticRegression(max_iter=300, class_weight="balanced"))),
    ])

    print("Training ingredient classifier...")
    pipe.fit(X_train, Y_train)
    pred = pipe.predict(X_test)

    metrics = {
        "rows": int(len(df)),
        "labels": list(mlb.classes_),
        "n_labels": int(len(mlb.classes_)),
        "micro_f1": float(f1_score(Y_test, pred, average="micro", zero_division=0)),
        "macro_f1": float(f1_score(Y_test, pred, average="macro", zero_division=0)),
        "samples": int(len(X_test)),
    }
    print(json.dumps(metrics, indent=2))

    MODEL_OUT.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": pipe, "labels": list(mlb.classes_)}, MODEL_OUT)
    METRICS_OUT.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"Saved model -> {MODEL_OUT}")


if __name__ == "__main__":
    main()
