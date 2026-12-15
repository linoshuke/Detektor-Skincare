"""Ingredient coverage and OOV evaluation.

Metrics:
- exact KB coverage (canonical name found in KB/synonym map)
- token coverage (fraction of tokens known to the lexicon)
- parser fragmentation (mean pieces produced by greedy segmentation)
- model function coverage, split into KB hits vs OOV misses
- full-list parser sanity checks on real cached OBF ingredient strings
"""

from __future__ import annotations

import csv
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.tools.ingredients import IngredientClassifier, normalize_name

CORPUS = Path("eval/inci_corpus.csv")
CACHE = Path("data/cache/http_cache.db")
OUT = Path("eval/reports/ingredient_coverage.json")


def _metrics(rows: list[dict], clf: IngredientClassifier, token_lexicon: set[str]) -> dict:
    n = len(rows)
    if not n:
        return {"n": 0}
    exact = 0
    token_covs: list[float] = []
    pieces: list[int] = []
    model_known = 0
    any_signal = 0
    low_conf = 0
    oov_n = 0
    oov_model_known = 0
    oov_low_conf = 0
    source_counts: dict[str, int] = {}
    model_label_counts: Counter[str] = Counter()
    oov_model_label_counts: Counter[str] = Counter()
    unknown_names: list[str] = []

    for row in rows:
        name = normalize_name(row["ingredient"])
        kb_hit = clf.kb.lookup(name) is not None
        exact += int(kb_hit)
        tokens = [t for t in name.split() if t]
        if tokens:
            token_covs.append(sum(1 for t in tokens if t in token_lexicon) / len(tokens))
        seg = clf.kb.segment(name)
        pieces.append(len(seg))
        funcs, _conf, source = clf.predict_functions(name)
        source_counts[source] = source_counts.get(source, 0) + 1
        if funcs and source == "model":
            model_label_counts[funcs[0]] += 1
            if not kb_hit:
                oov_model_label_counts[funcs[0]] += 1
        if source in ("kb", "model") and funcs:
            model_known += 1
        if source != "unknown" and funcs:
            any_signal += 1
        if source == "model_low_confidence":
            low_conf += 1
        if source in ("unknown", "model_low_confidence") or not funcs:
            unknown_names.append(name)
        if not kb_hit:
            oov_n += 1
            if source in ("kb", "model") and funcs:
                oov_model_known += 1
            if source == "model_low_confidence":
                oov_low_conf += 1

    top_label, top_count = (model_label_counts.most_common(1) or [(None, 0)])[0]
    oov_top_label, oov_top_count = (
        oov_model_label_counts.most_common(1) or [(None, 0)]
    )[0]
    model_pred_n = sum(model_label_counts.values())
    oov_model_pred_n = sum(oov_model_label_counts.values())

    return {
        "n": n,
        "exact_kb_coverage": round(exact / n, 3),
        "token_coverage_mean": round(sum(token_covs) / len(token_covs), 3) if token_covs else 0.0,
        "parser_pieces_mean": round(sum(pieces) / len(pieces), 2),
        "parser_single_piece_rate": round(sum(1 for p in pieces if p == 1) / n, 3),
        "model_function_coverage": round(model_known / n, 3),
        "any_function_signal_rate": round(any_signal / n, 3),
        "low_confidence_share": round(low_conf / n, 3),
        "source_counts": source_counts,
        "model_prediction_n": model_pred_n,
        "model_top_label": top_label,
        "model_top_label_share": round(top_count / model_pred_n, 3) if model_pred_n else None,
        "model_label_counts": dict(model_label_counts.most_common(6)),
        "oov_n": oov_n,
        "oov_model_function_coverage": round(oov_model_known / oov_n, 3) if oov_n else None,
        "oov_low_confidence_share": round(oov_low_conf / oov_n, 3) if oov_n else None,
        "oov_model_prediction_n": oov_model_pred_n,
        "oov_model_top_label": oov_top_label,
        "oov_model_top_label_share": (
            round(oov_top_count / oov_model_pred_n, 3) if oov_model_pred_n else None
        ),
        "unknown_names_sample": unknown_names[:25],
    }


def _token_lexicon(clf: IngredientClassifier) -> set[str]:
    tokens: set[str] = set()
    for name in list(clf.kb.by_name) + list(clf.kb.comedogenic) + list(clf.kb.synonyms):
        tokens.update(t for t in name.split() if t)
    return tokens


def _list_eval(clf: IngredientClassifier, limit: int = 12) -> dict:
    if not CACHE.exists():
        return {"n_lists": 0}
    con = sqlite3.connect(CACHE)
    try:
        rows = con.execute("select value from cache").fetchall()
    finally:
        con.close()
    texts: list[tuple[str, str]] = []
    seen: set[str] = set()
    import json as _json

    for (value,) in rows:
        try:
            data = _json.loads(value)
        except Exception:
            continue
        for product in data.get("products", []) or []:
            text = product.get("ingredients_text") or product.get("ingredients_text_en") or ""
            if not text or text in seen:
                continue
            if len(text.split(",")) < 5:
                continue
            seen.add(text)
            texts.append((product.get("product_name") or "unknown", text))
            if len(texts) >= limit:
                break
        if len(texts) >= limit:
            break

    per_list = []
    model_items = 0
    kb_items = 0
    unknown_items = 0
    fragment_model_predictions = 0
    model_labels: Counter[str] = Counter()
    for name, text in texts:
        parsed = clf.split_ingredients(text)
        unknown = 0
        wide = 0
        for item in parsed:
            funcs, _c, source = clf.predict_functions(item)
            if source == "kb":
                kb_items += 1
            elif source == "model":
                model_items += 1
                if funcs:
                    model_labels[funcs[0]] += 1
                if len(item.split()) == 1:
                    # Single fragments (e.g. "methylene") are parser debris;
                    # a confident prediction here is a red flag, not coverage.
                    fragment_model_predictions += 1
            else:
                unknown_items += 1
            if source in ("unknown", "model_low_confidence") or not funcs:
                unknown += 1
            if len(item.split()) > 6:
                wide += 1
        per_list.append(
            {
                "product": name,
                "n_ingredients": len(parsed),
                "unknown": unknown,
                "unknown_rate": round(unknown / len(parsed), 3) if parsed else None,
                "over_wide_names": wide,
                "sample": parsed[:12],
            }
        )
    top_label, top_count = (model_labels.most_common(1) or [(None, 0)])[0]
    total_items = kb_items + model_items + unknown_items
    return {
        "n_lists": len(per_list),
        "mean_ingredients": round(sum(x["n_ingredients"] for x in per_list) / len(per_list), 2)
        if per_list
        else 0,
        "mean_unknown_rate": round(
            sum((x["unknown_rate"] or 0) for x in per_list) / len(per_list), 3
        )
        if per_list
        else 0,
        "items": total_items,
        "kb_share": round(kb_items / total_items, 3) if total_items else None,
        "model_share": round(model_items / total_items, 3) if total_items else None,
        "unknown_share": round(unknown_items / total_items, 3) if total_items else None,
        "model_top_label": top_label,
        "model_top_label_share": round(top_count / model_items, 3) if model_items else None,
        "fragment_model_predictions": fragment_model_predictions,
        "lists": per_list,
    }


def main() -> None:
    clf = IngredientClassifier()
    rows: list[dict] = []
    with CORPUS.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("ingredient"):
                rows.append(row)

    token_lexicon = _token_lexicon(clf)
    by_stratum: dict[str, list[dict]] = {}
    for row in rows:
        by_stratum.setdefault(row.get("stratum") or "unknown", []).append(row)

    report = {
        "n": len(rows),
        "corpus": str(CORPUS),
        "all": _metrics(rows, clf, token_lexicon),
        "by_stratum": {
            stratum: _metrics(sub, clf, token_lexicon) for stratum, sub in sorted(by_stratum.items())
        },
        "token_lexicon_size": len(token_lexicon),
        "kb_size": len(clf.kb.by_name),
        "list_eval": _list_eval(clf),
        "note": (
            "Exact KB coverage is measured against the local KB built from the OBF taxonomy. "
            "The obf_cache stratum is deliberately messy; a low score there is expected and is "
            "the reason the agent must degrade honestly instead of guessing. "
            "Model function coverage on OOV names is NOT accuracy: the char n-gram model is "
            "overconfident and often predicts its majority label. Risk flags therefore use "
            "KB functions only; model output is a weak hint, not evidence."
        ),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {k: v for k, v in report.items() if k not in ("list_eval",)}
    summary["list_eval"] = {k: v for k, v in report["list_eval"].items() if k != "lists"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
