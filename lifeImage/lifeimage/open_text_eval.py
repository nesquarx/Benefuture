"""Open-text extraction quality harness for resumes, biographies, prospectuses & web prose."""
from __future__ import annotations

import json
import random
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import bf_bts_export as bts
from . import canonical as can
from . import neurosymbolic_extract as nx

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SENTENCES = ROOT / "data" / "library" / "local_loop" / "open_text_eval_sentences.jsonl"
DEFAULT_RETIRED = ROOT / "data" / "library" / "local_loop" / "open_text_eval_retired.jsonl"
DEFAULT_HARD_CASES = ROOT / "data" / "library" / "local_loop" / "open_text_hard_cases.jsonl"
DEFAULT_OPEN_POOL = ROOT / "data" / "library" / "local_loop" / "open_internet_pool.jsonl"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(can.canonical_json(r) + "\n" for r in rows), encoding="utf-8")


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


def _extract_top_coarse(rec: dict[str, Any], limit: int = 3) -> list[str]:
    seen: list[str] = []
    for d in rec.get("domains") or []:
        did = str(d.get("domain") or d.get("domain_id") or "")
        if did.startswith("c.") and did not in seen:
            seen.append(did)
            if len(seen) >= limit:
                break
    return seen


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
        return {
            "total": 0,
            "coverage": 0.0,
            "sector_hit_rate": 0.0,
            "coarse_top3_hit_rate": 0.0,
            "agency_match_rate": 0.0,
            "bts_invalid": 0,
            "by_genre": {},
            "per_sentence": [],
        }

    items = [{"id": r["id"], "statement": r["text"], "focus": r["focus"]} for r in rows]
    extracted, ext_summary = nx.extract_profile(items, classifier, backend=backend, use_llm=use_llm, raw_prose=True)
    by_id = {r["id"]: r for r in extracted}

    total = len(rows)
    mappable_total = 0
    non_abstain = 0
    sector_hits = 0
    coarse_hits = 0
    agency_hits = 0
    bts_invalid = 0
    non_mappable_total = 0
    non_mappable_correct = 0
    by_genre: dict[str, dict[str, Any]] = {}
    misses: list[dict[str, Any]] = []
    per_sentence: list[dict[str, Any]] = []

    for ref in rows:
        genre = ref["genre"]
        g = by_genre.setdefault(
            genre,
            {
                "total": 0,
                "mappable_total": 0,
                "non_abstain": 0,
                "sector_hits": 0,
                "coarse_top3_hits": 0,
                "agency_hits": 0,
                "non_mappable_total": 0,
                "non_mappable_correct": 0,
            },
        )
        g["total"] += 1
        rec = by_id.get(ref["id"], {})
        exp_mappable = ref.get("expected_mappable") is not False

        if not exp_mappable:
            non_mappable_total += 1
            g["non_mappable_total"] += 1
            mappable_ok = rec.get("mappable") is False and rec.get("band") == "abstain"
            if mappable_ok:
                non_mappable_correct += 1
                g["non_mappable_correct"] += 1
            else:
                misses.append({
                    "id": ref["id"],
                    "genre": genre,
                    "expected_mappable": False,
                    "predicted_mappable": rec.get("mappable"),
                    "predicted_top3": _extract_top_coarse(rec, limit=3),
                })
            per_sentence.append({
                "id": ref["id"],
                "genre": genre,
                "expected_mappable": False,
                "mappable_ok": bool(mappable_ok),
                "passed_all": bool(mappable_ok and not rec.get("verification_errors")),
                "band": rec.get("band"),
                "confidence": rec.get("confidence"),
                "abstain_reason": rec.get("abstain_reason"),
                "predicted_top3": _extract_top_coarse(rec, limit=3),
                "predicted_agency": rec.get("agency"),
            })
            continue

        mappable_total += 1
        g["mappable_total"] += 1
        non_abstain_i = rec.get("band") != "abstain" and rec.get("mappable") is not False
        bts_ok = True
        if non_abstain_i:
            non_abstain += 1
            g["non_abstain"] += 1
            b_rec = bts.event_to_bts_record(rec)
            if bts.validate_bts_record(b_rec):
                bts_invalid += 1
                bts_ok = False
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

        per_sentence.append({
            "id": ref["id"],
            "genre": genre,
            "expected_mappable": True,
            "mappable_ok": rec.get("mappable") is not False,
            "passed_all": bool(non_abstain_i and bts_ok and sec_ok and crs_ok and ag_ok),
            "non_abstain": bool(non_abstain_i),
            "bts_ok": bool(bts_ok),
            "sec_ok": bool(sec_ok),
            "crs_ok": bool(crs_ok),
            "ag_ok": bool(ag_ok),
            "band": rec.get("band"),
            "confidence": rec.get("confidence"),
            "predicted_top3": top_coarse,
            "predicted_agency": rec.get("agency"),
        })

    for g in by_genre.values():
        mn = max(1, g["mappable_total"])
        g["coverage"] = round(g["non_abstain"] / mn, 4) if g["mappable_total"] else 0.0
        g["sector_hit_rate"] = round(g["sector_hits"] / mn, 4) if g["mappable_total"] else 0.0
        g["coarse_top3_hit_rate"] = round(g["coarse_top3_hits"] / mn, 4) if g["mappable_total"] else 0.0
        g["agency_match_rate"] = round(g["agency_hits"] / mn, 4) if g["mappable_total"] else 0.0
        if g["non_mappable_total"]:
            g["non_mappable_accuracy"] = round(g["non_mappable_correct"] / g["non_mappable_total"], 4)

    mn_all = max(1, mappable_total)
    out = {
        "total": total,
        "mappable_total": mappable_total,
        "coverage": round(non_abstain / mn_all, 4) if mappable_total else 0.0,
        "sector_hit_rate": round(sector_hits / mn_all, 4) if mappable_total else 0.0,
        "coarse_top3_hit_rate": round(coarse_hits / mn_all, 4) if mappable_total else 0.0,
        "agency_match_rate": round(agency_hits / mn_all, 4) if mappable_total else 0.0,
        "non_mappable_total": non_mappable_total,
        "non_mappable_correct": non_mappable_correct,
        "non_mappable_accuracy": round(non_mappable_correct / non_mappable_total, 4) if non_mappable_total else 1.0,
        "bts_invalid": bts_invalid,
        "confidence_bands": ext_summary.get("band_counts", {}),
        "by_genre": by_genre,
        "sample_misses": misses[:6],
        "per_sentence": per_sentence,
    }
    return out


def evaluate_hard_cases(
    classifier: nx.NeurosymbolicClassifier,
    *,
    hard_cases_path: Path = DEFAULT_HARD_CASES,
    backend: Any = None,
    use_llm: bool = False,
) -> dict[str, Any]:
    """Evaluate promoted hard-case sentences using the same labeled regression schema."""
    return evaluate_open_text(
        classifier,
        sentences_path=hard_cases_path,
        backend=backend,
        use_llm=use_llm,
    )


def classify_struggling(
    rec: dict[str, Any],
    bts_errors: list[str],
    ref: dict[str, Any] | None = None,
    cards_by_id: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
    """Identify signals that the extractor struggled on an unseen or labeled sentence."""
    if rec.get("mappable") is False:
        if ref is not None and ref.get("expected_mappable") is True:
            return ["false_non_mappable"]
        return []
    if ref is not None and ref.get("expected_mappable") is False:
        return ["missed_non_mappable"]

    reasons: list[str] = []
    band = rec.get("band")
    conf = float(rec.get("confidence") or 0.0)
    if band == "abstain":
        reasons.append("abstain")
    if band == "low" or conf < 0.55:
        reasons.append("low_confidence")
    if bts_errors:
        reasons.append("bts_invalid")
    if rec.get("verification_errors"):
        reasons.append("verification_errors")

    coarse_mems: list[tuple[str, float]] = []
    seen_coarse: set[str] = set()
    form_mems = [d for d in (rec.get("domains") or []) if d.get("rel") == "form"]
    source_mems = form_mems or list(rec.get("domains") or [])
    for d in source_mems:
        did = str(d.get("domain") or d.get("domain_id") or "")
        if did.startswith("c.") and did not in seen_coarse:
            seen_coarse.add(did)
            coarse_mems.append((did, float(d.get("weight") or 0.0)))

    if not coarse_mems:
        reasons.append("no_coarse_domain")
    elif band != "abstain" and len(coarse_mems) >= 2 and conf < 0.72:
        coarse_mems_sorted = sorted(coarse_mems, key=lambda x: x[1], reverse=True)
        if (coarse_mems_sorted[0][1] - coarse_mems_sorted[1][1]) <= 0.05:
            reasons.append("domain_tie_or_flat")

    mix = rec.get("agency_mix") or []
    if mix and float(mix[0].get("weight") or 0.0) < 0.55:
        reasons.append("agency_unclear")

    if ref:
        top_coarse = [c for c, _ in coarse_mems[:3]]
        if ref.get("expected_sectors") and cards_by_id is not None:
            pred_sectors = _sectors_for_coarse(top_coarse, cards_by_id)
            if not (set(ref["expected_sectors"]) & pred_sectors):
                reasons.append("sector_miss")
        if ref.get("expected_coarse_any"):
            if not (set(ref["expected_coarse_any"]) & set(top_coarse)):
                reasons.append("coarse_miss")
        if ref.get("expected_agency"):
            if rec.get("agency") != ref["expected_agency"]:
                reasons.append("agency_miss")

    return reasons


def evaluate_open_internet_milestone(
    classifier: nx.NeurosymbolicClassifier,
    *,
    loop_dir: Path,
    milestone: int,
    sample_size: int = 100,
    pool_path: Path = DEFAULT_OPEN_POOL,
    seen_ids: set[str] | None = None,
    seed: int | None = None,
    backend: Any = None,
    use_llm: bool = False,
) -> dict[str, Any]:
    """Draw `sample_size` unseen open-internet entries uniformly at random and audit extraction quality."""
    loop_dir = Path(loop_dir)
    pool_path = Path(pool_path)
    pool = load_eval_sentences(pool_path)
    seen = set(seen_ids or set())
    unseen = [r for r in pool if r.get("id") and r["id"] not in seen]

    if not unseen:
        return {
            "status": "pool_empty_or_exhausted",
            "milestone": int(milestone),
            "pool_total": len(pool),
            "pool_unseen_before": 0,
            "pool_unseen_after": 0,
            "sampled": 0,
            "sampled_ids": [],
            "low_pool_warning": True,
            "hint": "Run on host macOS Terminal: python3 tools/fetch_open_eval_corpus.py --count 600",
        }

    k = min(max(1, int(sample_size)), len(unseen))
    seed = secrets.randbits(64) if seed is None else int(seed)
    sample = random.Random(seed).sample(unseen, k)

    items = [
        {
            "id": r["id"],
            "statement": r["text"],
            "focus": r.get("focus") or "the person",
        }
        for r in sample
    ]
    extracted, ext_summary = nx.extract_profile(items, classifier, backend=backend, use_llm=use_llm, raw_prose=True)
    by_id = {r["id"]: r for r in extracted}

    eval_rows: list[dict[str, Any]] = []
    struggling_rows: list[dict[str, Any]] = []
    reason_counts: dict[str, int] = {}
    by_genre: dict[str, dict[str, Any]] = {}
    bts_invalid = 0
    ver_errors = 0
    non_abstain = 0

    for ref in sample:
        rid = ref["id"]
        genre = str(ref.get("genre") or "open_internet")
        g = by_genre.setdefault(genre, {"total": 0, "non_abstain": 0, "non_mappable": 0, "struggling": 0})
        g["total"] += 1

        rec = by_id.get(rid, {})
        if rec.get("mappable") is False:
            g["non_mappable"] += 1
        bts_errs: list[str] = []
        if rec.get("band") != "abstain":
            non_abstain += 1
            g["non_abstain"] += 1
            b_rec = bts.event_to_bts_record(rec)
            bts_errs = bts.validate_bts_record(b_rec)
            if bts_errs:
                bts_invalid += 1
        else:
            b_rec = bts.event_to_bts_record(rec) if rec else {}

        v_errs = list(rec.get("verification_errors") or [])
        if v_errs:
            ver_errors += 1

        top_coarse = _extract_top_coarse(rec, limit=3)
        pred_sectors = sorted(_sectors_for_coarse(top_coarse, classifier.cards_by_id))
        reasons = classify_struggling(rec, bts_errs, ref=ref, cards_by_id=classifier.cards_by_id)
        is_struggling = bool(reasons)
        if is_struggling:
            g["struggling"] += 1
            for r_code in reasons:
                reason_counts[r_code] = reason_counts.get(r_code, 0) + 1

        row_out = {
            "id": rid,
            "genre": genre,
            "text": ref.get("text"),
            "focus": ref.get("focus") or "the person",
            "source": ref.get("source"),
            "source_title": ref.get("source_title"),
            "source_url": ref.get("source_url"),
            "retrieved": ref.get("retrieved"),
            "mappable": rec.get("mappable", True),
            "abstain_reason": rec.get("abstain_reason"),
            "mappability_explanation": rec.get("mappability_explanation"),
            "band": rec.get("band"),
            "confidence": rec.get("confidence"),
            "predicted_top3_coarse": top_coarse,
            "predicted_sectors": pred_sectors,
            "predicted_agency": rec.get("agency"),
            "agency_mix": rec.get("agency_mix"),
            "bts_errors": bts_errs,
            "verification_errors": v_errs,
            "struggling": is_struggling,
            "struggle_reasons": reasons,
        }
        eval_rows.append(row_out)
        if is_struggling:
            struggling_rows.append(row_out)

    for g in by_genre.values():
        n = max(1, g["total"])
        g["coverage"] = round(g["non_abstain"] / n, 4)
        g["struggling_rate"] = round(g["struggling"] / n, 4)

    out_path = loop_dir / f"milestone_{milestone}_open_eval50.jsonl"
    struggling_path = loop_dir / f"milestone_{milestone}_open_eval50_struggling.jsonl"
    _write_jsonl(out_path, eval_rows)
    _write_jsonl(struggling_path, struggling_rows)

    unseen_after = len(unseen) - len(sample)
    top_struggling = [
        {
            "id": r["id"],
            "genre": r["genre"],
            "band": r["band"],
            "confidence": r["confidence"],
            "predicted_top3_coarse": r["predicted_top3_coarse"],
            "struggle_reasons": r["struggle_reasons"],
            "text": r["text"],
        }
        for r in struggling_rows[:15]
    ]

    return {
        "status": "ok",
        "milestone": int(milestone),
        "seed": seed,
        "pool_total": len(pool),
        "pool_unseen_before": len(unseen),
        "pool_unseen_after": unseen_after,
        "sampled": len(sample),
        "sampled_ids": [r["id"] for r in sample],
        "low_pool_warning": unseen_after < sample_size,
        "coverage": round(non_abstain / len(sample), 4),
        "non_mappable_count": ext_summary.get("non_mappable_count", 0),
        "non_mappable_reasons": ext_summary.get("non_mappable_reasons", {}),
        "band_counts": ext_summary.get("band_counts", {}),
        "bts_invalid": bts_invalid,
        "verification_errors": ver_errors,
        "struggling_count": len(struggling_rows),
        "struggling_rate": round(len(struggling_rows) / len(sample), 4),
        "struggle_reason_counts": reason_counts,
        "by_genre": by_genre,
        "out_path": str(out_path),
        "struggling_path": str(struggling_path),
        "top_struggling": top_struggling,
    }


def update_fixed_mastery(
    state: dict[str, Any],
    fixed_eval: dict[str, Any],
    *,
    retire_after_milestones: int = 2,
) -> dict[str, Any]:
    """Update per-sentence passing streaks across milestones and report mastered IDs."""
    streaks: dict[str, int] = dict(state.get("fixed_sentence_streaks") or {})
    per = fixed_eval.get("per_sentence") or []
    for item in per:
        sid = item.get("id")
        if not sid:
            continue
        if item.get("passed_all"):
            streaks[sid] = int(streaks.get(sid, 0)) + 1
        else:
            streaks[sid] = 0
    state["fixed_sentence_streaks"] = streaks

    active_ids = {item["id"] for item in per if item.get("id")}
    ready = sorted(sid for sid in active_ids if int(streaks.get(sid, 0)) >= retire_after_milestones)
    all_passing = bool(per) and all(bool(item.get("passed_all")) for item in per)
    return {
        "retire_after_milestones": int(retire_after_milestones),
        "active_count": len(per),
        "passing_now_count": sum(1 for item in per if item.get("passed_all")),
        "all_passing_now": all_passing,
        "ready_to_retire": ready,
        "streaks": streaks,
    }


def retire_mastered_sentences(
    ids_to_retire: list[str],
    *,
    sentences_path: Path = DEFAULT_SENTENCES,
    retired_path: Path = DEFAULT_RETIRED,
    milestone: int | None = None,
    reason: str = "mastered_across_milestones",
) -> dict[str, Any]:
    """Move mastered fixed sentences out of `sentences_path` into `retired_path`."""
    retire_set = {str(x) for x in ids_to_retire if x}
    active = load_eval_sentences(sentences_path)
    retired_existing = load_eval_sentences(retired_path)
    retired_seen = {str(r.get("id")) for r in retired_existing if r.get("id")}

    kept: list[dict[str, Any]] = []
    retired_now_ids: list[str] = []
    now = _utc_now()
    for row in active:
        rid = str(row.get("id") or "")
        if rid in retire_set:
            retired_now_ids.append(rid)
            if rid not in retired_seen:
                retired_seen.add(rid)
                rec = dict(row)
                rec["retired_at"] = now
                rec["retired_at_milestone"] = milestone
                rec["retired_reason"] = reason
                retired_existing.append(rec)
        else:
            kept.append(row)

    _write_jsonl(sentences_path, kept)
    _write_jsonl(retired_path, retired_existing)
    return {
        "retired_count": len(retired_now_ids),
        "retired_ids": retired_now_ids,
        "remaining_count": len(kept),
        "retired_total": len(retired_existing),
        "sentences_path": str(sentences_path),
        "retired_path": str(retired_path),
    }


def promote_hard_cases(
    rows: list[dict[str, Any]],
    *,
    hard_cases_path: Path = DEFAULT_HARD_CASES,
    milestone: int | None = None,
) -> dict[str, Any]:
    """Validate and append curated struggling open-eval rows as new labeled hard tests."""
    base_required = ("id", "genre", "text", "focus")
    pos_required = ("expected_sectors", "expected_coarse_any", "expected_agency")
    existing = load_eval_sentences(hard_cases_path)
    seen = {str(r.get("id")) for r in existing if r.get("id")}
    added = 0
    now = _utc_now()
    for row in rows:
        req = base_required if row.get("expected_mappable") is False else (base_required + pos_required)
        for k in req:
            val = row.get(k)
            if not val:
                raise ValueError(f"Hard-case row {row.get('id', '?')!r} missing required non-empty field {k!r}")
        rid = str(row["id"])
        if rid in seen:
            continue
        seen.add(rid)
        rec = dict(row)
        rec.setdefault("promoted_from_milestone", milestone)
        rec.setdefault("promoted_at", now)
        existing.append(rec)
        added += 1
    _write_jsonl(hard_cases_path, existing)
    return {
        "added_count": added,
        "total_hard_cases": len(existing),
        "path": str(hard_cases_path),
    }
