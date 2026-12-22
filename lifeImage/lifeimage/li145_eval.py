"""LI.145 deterministic held-out evaluation harness & per-failure-type scorecard.

Splits `data/library/li144/bank_events_enriched.jsonl` deterministically (70% train / 30% held_out,
stratified by primary coarse upstream domain, zero statement overlap between splits) and evaluates
any extractor candidate on the exact LI.144/LI.145 failure types:
- leaf_recall_at_1, leaf_recall_at_5, leaf_recall_at_30, leaf_miss_rate
- wrong_coarse_rate
- second_domain_recall
- agency_accuracy
- wrong_subject_error_rate (false positives on wrong_subject hard negatives)
- trivial_word_sense_error_rate (false positives firing excluded domain on homonym hard negatives)
- deterministic_share
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENRICHED_PATH = ROOT / "data/library/li144/bank_events_enriched.jsonl"
DEFAULT_CANDIDATES_PATH = ROOT / "data/library/local_loop/candidate_events_local.jsonl"
DEFAULT_HARD_NEG_PATH = ROOT / "data/library/li144/leaf_hard_negatives.jsonl"
DEFAULT_SEED = "li145-bank-split-v1"


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def _norm_stmt(text: str) -> str:
    return " ".join((text or "").strip().lower().split())


def load_enriched_bank(
    *,
    enriched_path: Path = DEFAULT_ENRICHED_PATH,
    candidates_path: Path = DEFAULT_CANDIDATES_PATH,
) -> list[dict[str, Any]]:
    """Load enriched events joined with coarse `upstream` keys from `candidate_events_local.jsonl`."""
    cand_by_id = {str(r.get("id")): r for r in _read_jsonl(candidates_path)}
    out: list[dict[str, Any]] = []
    for row in _read_jsonl(enriched_path):
        eid = str(row.get("id") or "")
        cand = cand_by_id.get(eid) or {}
        upstream = cand.get("upstream") or {}
        primary_coarse = ""
        if isinstance(upstream, dict) and upstream:
            primary_coarse = max(upstream.items(), key=lambda kv: float(kv[1]))[0]
        elif str(row.get("domain_id") or "").startswith("c."):
            primary_coarse = str(row["domain_id"])
        rec = dict(row)
        rec["upstream"] = upstream if isinstance(upstream, dict) else {}
        rec["primary_coarse"] = primary_coarse or "c.unknown"
        out.append(rec)
    return out


def make_stratified_split(
    events: list[dict[str, Any]],
    *,
    seed: str = DEFAULT_SEED,
    held_out_frac: float = 0.30,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministic stratified train/held_out split with zero normalized-statement leakage."""
    by_coarse: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ev in events:
        by_coarse[str(ev.get("primary_coarse") or "c.unknown")].append(ev)

    train: list[dict[str, Any]] = []
    held_out: list[dict[str, Any]] = []

    def _hash_key(ev: dict[str, Any]) -> str:
        raw = f"{seed}|{ev.get('id')}|{ev.get('statement')}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    for coarse_id in sorted(by_coarse):
        group = sorted(by_coarse[coarse_id], key=_hash_key)
        if len(group) == 1:
            train.extend(group)
            continue
        n_held = max(1, int(round(len(group) * held_out_frac)))
        if n_held >= len(group):
            n_held = len(group) - 1
        held_out.extend(group[:n_held])
        train.extend(group[n_held:])

    # Enforce zero normalized-statement overlap (move colliding held_out items to train).
    train_stmts = {_norm_stmt(str(e.get("statement") or "")) for e in train}
    clean_held: list[dict[str, Any]] = []
    for ev in held_out:
        ns = _norm_stmt(str(ev.get("statement") or ""))
        if ns in train_stmts:
            train.append(ev)
        else:
            clean_held.append(ev)
    return train, clean_held


def load_hard_negatives(path: Path = DEFAULT_HARD_NEG_PATH) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return `(trivial_word_sense_rows, wrong_subject_rows)` from `leaf_hard_negatives.jsonl`."""
    tws: list[dict[str, Any]] = []
    ws: list[dict[str, Any]] = []
    for row in _read_jsonl(path):
        did = str(row.get("domain_id") or "")
        for neg in row.get("negatives") or []:
            if not isinstance(neg, dict):
                continue
            item = dict(neg)
            item.setdefault("excluded_domain", did)
            if item.get("hard_negative_type") == "trivial_word_sense":
                tws.append(item)
            elif item.get("hard_negative_type") == "wrong_subject":
                ws.append(item)
    return tws, ws


def score_predictions(
    held_out_events: list[dict[str, Any]],
    preds_by_id: dict[str, dict[str, Any]],
    *,
    domain_to_coarse: dict[str, str] | None = None,
    tws_negs: list[dict[str, Any]] | None = None,
    tws_preds: list[dict[str, Any]] | None = None,
    ws_negs: list[dict[str, Any]] | None = None,
    ws_preds: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute per-failure-type LI.144/LI.145 scorecard."""
    d2c = domain_to_coarse or {}
    n = len(held_out_events)
    if n == 0:
        return {"n_held_out": 0}

    hit1 = hit5 = hit30 = 0
    wrong_coarse = 0
    sec_total = sec_hit = 0
    ag_hit = 0
    det_count = 0

    for ev in held_out_events:
        eid = str(ev.get("id") or "")
        gold_dom = str(ev.get("domain_id") or "")
        gold_coarse = str(ev.get("primary_coarse") or d2c.get(gold_dom) or "")
        gold_sec = str(ev.get("second_domain") or "").strip()
        gold_ag = str(ev.get("agency") or "").strip().lower()

        pred = preds_by_id.get(eid) or {}
        ranked = [str(x) for x in (pred.get("ranked_domains") or [])]
        if ranked and ranked[0] == gold_dom:
            hit1 += 1
        if gold_dom in ranked[:5]:
            hit5 += 1
        if gold_dom in ranked[:30]:
            hit30 += 1

        pred_coarse = str(pred.get("predicted_coarse") or "")
        if not pred_coarse and ranked:
            pred_coarse = d2c.get(ranked[0], ranked[0] if ranked[0].startswith("c.") else "")
        if gold_coarse and pred_coarse != gold_coarse:
            wrong_coarse += 1

        if gold_sec:
            sec_total += 1
            cand_coarse = {d2c.get(d, d) for d in ranked[:30]}
            if gold_sec in cand_coarse or gold_sec in (pred.get("secondary_domains") or []):
                sec_hit += 1

        pred_ag = str(pred.get("agency") or "").strip().lower()
        if pred_ag == gold_ag:
            ag_hit += 1
        if pred.get("deterministic", True):
            det_count += 1

    tws_err = None
    if tws_negs and tws_preds and len(tws_negs) == len(tws_preds):
        bad = 0
        for neg, pr in zip(tws_negs, tws_preds):
            excl = str(neg.get("excluded_domain") or "")
            top1 = (pr.get("ranked_domains") or [""])[0]
            if top1 == excl:
                bad += 1
        tws_err = round(bad / len(tws_negs), 4)

    ws_err = None
    if ws_negs and ws_preds and len(ws_negs) == len(ws_preds):
        bad = 0
        for _neg, pr in zip(ws_negs, ws_preds):
            # False positive if predictor did not discard for target_subject
            if not bool(pr.get("discarded_for_target", False)):
                bad += 1
        ws_err = round(bad / len(ws_negs), 4)

    r1 = hit1 / n
    return {
        "n_held_out": n,
        "leaf_recall_at_1": round(r1, 4),
        "leaf_recall_at_5": round(hit5 / n, 4),
        "leaf_recall_at_30": round(hit30 / n, 4),
        "leaf_miss_rate": round(1.0 - r1, 4),
        "wrong_coarse_rate": round(wrong_coarse / n, 4),
        "second_domain_recall": round(sec_hit / sec_total, 4) if sec_total else None,
        "second_domain_n": sec_total,
        "agency_accuracy": round(ag_hit / n, 4),
        "trivial_word_sense_error_rate": tws_err,
        "wrong_subject_error_rate": ws_err,
        "deterministic_share": round(det_count / n, 4),
    }


def _baseline_tfidf_predict(
    train_events: list[dict[str, Any]],
    held_out_events: list[dict[str, Any]],
    tws_negs: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
    """Train-only TF-IDF centroid baseline (zero held-out leakage) for LI.145 floor measurement."""
    from lifeimage.neurosymbolic_extract import infer_agency_mix

    docs_by_dom: dict[str, list[str]] = defaultdict(list)
    dom_to_coarse: dict[str, str] = {}
    dom_names: dict[str, str] = {}
    for ev in train_events:
        did = str(ev.get("domain_id") or "")
        if not did:
            continue
        docs_by_dom[did].append(str(ev.get("statement") or ""))
        if ev.get("primary_coarse"):
            dom_to_coarse[did] = str(ev["primary_coarse"])
        if ev.get("domain_name"):
            dom_names[did] = str(ev["domain_name"])

    dom_ids = sorted(docs_by_dom)
    dom_texts = [f"{dom_names.get(d, d)} " + " ".join(docs_by_dom[d]) for d in dom_ids]
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True, max_features=30000)
    X_dom = vec.fit_transform(dom_texts)

    def _rank(texts: list[str]) -> list[list[str]]:
        if not texts:
            return []
        X_q = vec.transform(texts)
        sims = cosine_similarity(X_q, X_dom)
        out: list[list[str]] = []
        for row in sims:
            top_idx = np.argsort(-row)[:30]
            out.append([dom_ids[i] for i in top_idx])
        return out

    held_ranked = _rank([str(e.get("statement") or "") for e in held_out_events])
    preds_by_id: dict[str, dict[str, Any]] = {}
    for ev, ranked in zip(held_out_events, held_ranked):
        mix = infer_agency_mix(str(ev.get("statement") or ""), focus=str(ev.get("focus") or "the person"))
        ag = str(mix[0]["agency"]) if mix else "participant"
        preds_by_id[str(ev["id"])] = {
            "ranked_domains": ranked,
            "predicted_coarse": dom_to_coarse.get(ranked[0], "") if ranked else "",
            "agency": ag,
            "deterministic": True,
        }

    tws_ranked = _rank([str(n.get("statement") or "") for n in tws_negs])
    tws_preds = [{"ranked_domains": r} for r in tws_ranked]
    return preds_by_id, tws_preds, dom_to_coarse


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--baseline", action="store_true", help="Run train-only TF-IDF baseline on held-out split.")
    ap.add_argument("--seed", default=DEFAULT_SEED)
    args = ap.parse_args(argv)

    events = load_enriched_bank()
    train, held = make_stratified_split(events, seed=args.seed)
    tws_negs, ws_negs = load_hard_negatives()
    summary: dict[str, Any] = {
        "seed": args.seed,
        "total_events": len(events),
        "train_events": len(train),
        "held_out_events": len(held),
        "trivial_word_sense_negs": len(tws_negs),
        "wrong_subject_negs": len(ws_negs),
    }
    if args.baseline:
        preds, tws_preds, d2c = _baseline_tfidf_predict(train, held, tws_negs)
        # Baseline TF-IDF has no subject filter, so every wrong_subject negative is not discarded.
        ws_preds = [{"discarded_for_target": False} for _ in ws_negs]
        summary["baseline_tfidf"] = score_predictions(
            held,
            preds,
            domain_to_coarse=d2c,
            tws_negs=tws_negs,
            tws_preds=tws_preds,
            ws_negs=ws_negs,
            ws_preds=ws_preds,
        )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
