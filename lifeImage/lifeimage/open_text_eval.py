"""Open-text extraction quality harness for resumes, biographies, prospectuses & web prose."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import bf_bts_export as bts
from . import neurosymbolic_extract as nx

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SENTENCES = ROOT / "data" / "library" / "local_loop" / "open_text_eval_sentences.jsonl"


def load_eval_sentences(path: Path = DEFAULT_SENTENCES) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def _sectors_for_coarse(coarse_ids: list[str], cards_by_id: dict[str, dict[str, Any]]) -> set[str]:
    sectors: set[str] = set()
    for cid in coarse_ids:
        if cid.startswith("s."):
            sectors.add(cid)
            continue
        card = cards_by_id.get(cid)
        if not card:
            continue
        for lnk in card.get("links") or []:
            tgt = lnk.get("id") or lnk.get("target") or ""
            if str(tgt).startswith("s."):
                sectors.add(str(tgt))
    return sectors


def evaluate_open_text(
    classifier: nx.NeurosymbolicClassifier,
    *,
    sentences_path: Path = DEFAULT_SENTENCES,
    backend: Any = None,
    use_llm: bool = False,
) -> dict[str, Any]:
    """Evaluate extractor fidelity across diverse non-gold resume/biography/prospectus/internet prose."""
    rows = load_eval_sentences(sentences_path)
    if not rows:
        return {"total": 0, "coverage": 0.0, "sector_hit_rate": 0.0, "coarse_top3_hit_rate": 0.0, "agency_match_rate": 0.0, "bts_invalid": 0, "by_genre": {}}

    items = [{"id": r["id"], "statement": r["text"], "focus": r["focus"]} for r in rows]
    extracted, ext_summary = nx.extract_profile(items, classifier, backend=backend, use_llm=use_llm)
    by_id = {r["id"]: r for r in extracted}

    total = len(rows)
    non_abstain = 0
    sector_hits = 0
    coarse_hits = 0
    agency_hits = 0
    bts_invalid = 0
    by_genre: dict[str, dict[str, Any]] = {}
    misses: list[dict[str, Any]] = []

    for ref in rows:
        genre = ref["genre"]
        g = by_genre.setdefault(genre, {"total": 0, "non_abstain": 0, "sector_hits": 0, "coarse_top3_hits": 0, "agency_hits": 0})
        g["total"] += 1
        rec = by_id.get(ref["id"], {})
        if rec.get("band") != "abstain":
            non_abstain += 1
            g["non_abstain"] += 1
            b_rec = bts.event_to_bts_record(rec)
            if bts.validate_bts_record(b_rec):
                bts_invalid += 1
        top_coarse = [
            str(d.get("domain") or d.get("domain_id") or "")
            for d in rec.get("domains", [])
            if str(d.get("domain") or d.get("domain_id") or "").startswith("c.")
        ][:3]
        pred_sectors = _sectors_for_coarse(top_coarse, classifier.cards_by_id)
        sec_ok = bool(set(ref.get("expected_sectors", [])) & pred_sectors)
        crs_ok = bool(set(ref.get("expected_coarse_any", [])) & set(top_coarse))
        ag_ok = rec.get("agency") == ref.get("expected_agency")
        if sec_ok:
            sector_hits += 1
            g["sector_hits"] += 1
        if crs_ok:
            coarse_hits += 1
            g["coarse_top3_hits"] += 1
        else:
            misses.append({"id": ref["id"], "genre": genre, "predicted_top3": top_coarse, "expected_any": ref.get("expected_coarse_any")})
        if ag_ok:
            agency_hits += 1
            g["agency_hits"] += 1

    for g in by_genre.values():
        n = max(1, g["total"])
        g["coverage"] = round(g["non_abstain"] / n, 4)
        g["sector_hit_rate"] = round(g["sector_hits"] / n, 4)
        g["coarse_top3_hit_rate"] = round(g["coarse_top3_hits"] / n, 4)
        g["agency_match_rate"] = round(g["agency_hits"] / n, 4)

    return {
        "total": total,
        "coverage": round(non_abstain / total, 4),
        "sector_hit_rate": round(sector_hits / total, 4),
        "coarse_top3_hit_rate": round(coarse_hits / total, 4),
        "agency_match_rate": round(agency_hits / total, 4),
        "bts_invalid": bts_invalid,
        "confidence_bands": ext_summary.get("bands", {}),
        "by_genre": by_genre,
        "sample_misses": misses[:6],
    }
