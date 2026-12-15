"""Intent evaluation with leakage audit, slices, and bootstrap confidence intervals.

Data splits
-----------
- ``eval/golden_intents_v2.csv`` is the development set: legacy seed rows plus
  the first analyst holdout. Rules were iterated on it, so its score is a
  regression check, not a readiness claim.
- ``eval/golden_intents_test.csv`` is the post-development test split. It was
  written after the rule work and was not used to change rules. It is still a
  single-analyst set, not a two-annotator study.

The headline readiness number is the test block; the development score is
reported next to it so the difference is visible.
"""

from __future__ import annotations

import csv
import difflib
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Iterable

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.tools.intent import IntentClassifier

DEV_GOLD = Path("eval/golden_intents_v2.csv")
TEST_GOLD = Path("eval/golden_intents_test.csv")
TRAIN = Path("data/intent_dataset.csv")
OUT = Path("eval/reports/intent_baseline.json")

NEAR_DUP_THRESHOLD = 0.90


def norm_text(text: str) -> str:
    t = str(text or "").lower()
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def norm_labels(raw: str) -> set[str]:
    return {x.strip() for x in str(raw or "").split("|") if x.strip()}


def load_training_texts() -> list[str]:
    if not TRAIN.exists():
        return []
    out: list[str] = []
    with TRAIN.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            text = norm_text(row.get("text") or "")
            if text:
                out.append(text)
    return out


def leakage_for(text: str, train: list[str]) -> tuple[str, int, float]:
    """Return (kind, index, ratio) for the best leakage match."""
    t = norm_text(text)
    if not t:
        return "none", -1, 0.0
    best_ratio = 0.0
    best_idx = -1
    for idx, candidate in enumerate(train):
        if t == candidate:
            return "exact", idx, 1.0
        if abs(len(t) - len(candidate)) > max(len(t), len(candidate)) * 0.35:
            continue
        ratio = difflib.SequenceMatcher(None, t, candidate).ratio()
        if ratio > best_ratio:
            best_ratio = ratio
            best_idx = idx
    if best_ratio >= NEAR_DUP_THRESHOLD:
        return "near", best_idx, best_ratio
    return "none", best_idx, best_ratio


def micro_f1(y_true: list[set[str]], y_pred: list[set[str]]) -> float:
    tp = sum(len(t & p) for t, p in zip(y_true, y_pred))
    fp = sum(len(p - t) for t, p in zip(y_true, y_pred))
    fn = sum(len(t - p) for t, p in zip(y_true, y_pred))
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    return 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0


def exact(y_true: list[set[str]], y_pred: list[set[str]]) -> float:
    if not y_true:
        return 0.0
    return sum(1 for t, p in zip(y_true, y_pred) if t == p) / len(y_true)


def macro_f1(y_true: list[set[str]], y_pred: list[set[str]], labels: Iterable[str]) -> float:
    scores: list[float] = []
    for lbl in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if lbl in t and lbl in p)
        fp = sum(1 for t, p in zip(y_true, y_pred) if lbl not in t and lbl in p)
        fn = sum(1 for t, p in zip(y_true, y_pred) if lbl in t and lbl not in p)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        scores.append(2 * prec * rec / (prec + rec) if (prec + rec) else 0.0)
    return sum(scores) / len(scores) if scores else 0.0


def per_label(y_true: list[set[str]], y_pred: list[set[str]]) -> dict:
    out = {}
    for lbl in sorted({l for t in y_true for l in t}):
        tp = sum(1 for t, p in zip(y_true, y_pred) if lbl in t and lbl in p)
        fp = sum(1 for t, p in zip(y_true, y_pred) if lbl not in t and lbl in p)
        fn = sum(1 for t, p in zip(y_true, y_pred) if lbl in t and lbl not in p)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        out[lbl] = {
            "precision": round(prec, 3),
            "recall": round(rec, 3),
            "f1": round(f1, 3),
            "support": tp + fn,
        }
    return out


def slice_metrics(rows: list[dict], y_true: list[set[str]], y_pred: list[set[str]]) -> dict:
    if not rows:
        return {"n": 0}
    labels = sorted({l for t in y_true for l in t})
    return {
        "n": len(rows),
        "exact_match": round(exact(y_true, y_pred), 3),
        "micro_f1": round(micro_f1(y_true, y_pred), 3),
        "macro_f1": round(macro_f1(y_true, y_pred, labels), 3),
    }


def bootstrap_ci(
    y_true: list[set[str]], y_pred: list[set[str]], n_iter: int = 1000, seed: int = 42
) -> dict:
    if not y_true:
        return {"exact_95ci": [0.0, 0.0], "micro_f1_95ci": [0.0, 0.0]}
    rng = random.Random(seed)
    exacts: list[float] = []
    micros: list[float] = []
    n = len(y_true)
    for _ in range(n_iter):
        idxs = [rng.randrange(n) for _ in range(n)]
        t = [y_true[i] for i in idxs]
        p = [y_pred[i] for i in idxs]
        exacts.append(exact(t, p))
        micros.append(micro_f1(t, p))
    exacts.sort()
    micros.sort()
    lo = int(0.025 * n_iter)
    hi = int(0.975 * n_iter) - 1
    return {
        "exact_95ci": [round(exacts[lo], 3), round(exacts[hi], 3)],
        "micro_f1_95ci": [round(micros[lo], 3), round(micros[hi], 3)],
    }


def load_rows(path: Path, group: str) -> list[dict]:
    if not path.exists():
        return []
    out: list[dict] = []
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("text"):
                row["_group"] = group
                out.append(row)
    return out


def report_block(rows: list[dict]) -> dict:
    if not rows:
        return {"n": 0}
    y_true = [r["_true"] for r in rows]
    y_pred = [r["_pred"] for r in rows]
    labels = sorted({l for t in y_true for l in t})
    return {
        "n": len(rows),
        "exact_match": round(exact(y_true, y_pred), 3),
        "micro_f1": round(micro_f1(y_true, y_pred), 3),
        "macro_f1": round(macro_f1(y_true, y_pred, labels), 3),
        "bootstrap": bootstrap_ci(y_true, y_pred),
        "per_label": per_label(y_true, y_pred),
        "error_count": sum(1 for t, p in zip(y_true, y_pred) if t != p),
    }


def main() -> None:
    clf = IntentClassifier()
    rows = load_rows(DEV_GOLD, "dev") + load_rows(TEST_GOLD, "test")
    train = load_training_texts()

    errors: list[dict] = []
    leaks: list[dict] = []
    for row in rows:
        text = row["text"]
        true = norm_labels(row["labels"])
        pred = set(clf.predict(text))
        row["_true"] = true
        row["_pred"] = pred
        kind, idx, ratio = leakage_for(text, train)
        row["_leak"] = kind
        row["_leak_ratio"] = round(ratio, 3)
        if kind != "none":
            leaks.append(
                {
                    "text": text,
                    "group": row["_group"],
                    "kind": kind,
                    "ratio": round(ratio, 3),
                    "train_index": idx,
                    "train_text": train[idx] if idx >= 0 else "",
                }
            )
        if pred != true:
            errors.append(
                {
                    "text": text,
                    "group": row["_group"],
                    "true": sorted(true),
                    "pred": sorted(pred),
                    "source": row.get("source", ""),
                    "split": row.get("split", ""),
                    "tags": row.get("tags", ""),
                }
            )

    dev_rows = [r for r in rows if r["_group"] == "dev"]
    test_rows = [r for r in rows if r["_group"] == "test"]
    clean_rows = [r for r in rows if r["_leak"] == "none"]

    slices: dict[str, dict] = {}
    for key, sub in (
        ("all", rows),
        ("dev", dev_rows),
        ("test", test_rows),
        ("clean", clean_rows),
    ):
        slices[key] = slice_metrics(sub, [r["_true"] for r in sub], [r["_pred"] for r in sub])
    for key in ("seed", "holdout", "test"):
        sub = [r for r in rows if r.get("split") == key]
        slices[f"split:{key}"] = slice_metrics(
            sub, [r["_true"] for r in sub], [r["_pred"] for r in sub]
        )
    for key in sorted({r.get("source", "") for r in rows}):
        sub = [r for r in rows if r.get("source") == key]
        slices[f"source:{key}"] = slice_metrics(
            sub, [r["_true"] for r in sub], [r["_pred"] for r in sub]
        )
    tags = sorted({t for r in rows for t in str(r.get("tags") or "").split("|") if t})
    for tag in tags:
        sub = [r for r in rows if tag in str(r.get("tags") or "").split("|")]
        slices[f"tag:{tag}"] = slice_metrics(
            sub, [r["_true"] for r in sub], [r["_pred"] for r in sub]
        )

    dev_block = report_block(dev_rows)
    test_block = report_block(test_rows)
    report = {
        "version": "v2",
        "label_spec": "docs/LABEL_SPEC.md",
        "dev_golden_file": str(DEV_GOLD),
        "test_golden_file": str(TEST_GOLD),
        "n": len(rows),
        "split_counts": dict(Counter(r.get("split", "") for r in rows)),
        "source_counts": dict(Counter(r.get("source", "") for r in rows)),
        "headline": "test",
        "test": test_block,
        "dev": dev_block,
        "all": report_block(rows),
        "slices": slices,
        "leakage": {
            "n": len(leaks),
            "rate": round(len(leaks) / len(rows), 3) if rows else 0.0,
            "exact": sum(1 for x in leaks if x["kind"] == "exact"),
            "near": sum(1 for x in leaks if x["kind"] == "near"),
            "examples": leaks[:30],
        },
        "errors": errors,
        "error_count": len(errors),
        "honesty": {
            "dev_used_for_rule_tuning": True,
            "test_written_after_rule_work": True,
            "test_is_blind": False,
            "annotators": 1,
            "note": (
                "The development set was used to tune cue rules, so its score is a "
                "regression check. The test split was written afterwards and no rule "
                "was changed based on its results, but it is still a single-analyst "
                "set. Do not present either number as human two-annotator evidence."
            ),
        },
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "n_total": report["n"],
                "dev": {k: v for k, v in dev_block.items() if k != "per_label"},
                "test": {k: v for k, v in test_block.items() if k != "per_label"},
                "leakage": report["leakage"]["n"],
                "errors": report["error_count"],
            },
            indent=2,
        )
    )
    print("test per_label:")
    for k, v in test_block.get("per_label", {}).items():
        print(k, v)
    if errors:
        print("errors:")
        for e in errors[:40]:
            print(e["group"], "|", e["text"], "| true", e["true"], "pred", e["pred"])


if __name__ == "__main__":
    main()
