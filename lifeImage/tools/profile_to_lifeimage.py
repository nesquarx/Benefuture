"""Scour public biographical traces or CV text -> neurosymbolic extract -> Bf BTS -> PNG Life Image (LI.133)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import bf_bts_export as bts
from lifeimage import levels as lv
from lifeimage import neurosymbolic_extract as nx
from lifeimage.render import basemap as bm_mod
from lifeimage.render import shape as shape_mod

DEFAULT_TEN_PUBLIC = [
    "florence-nightingale",
    "frida-kahlo",
    "hedy-lamarr",
    "jesse-owens",
    "johann-sebastian-bach",
    "marie-curie",
    "nelson-mandela",
    "srinivasa-ramanujan",
    "toni-morrison",
    "wangari-maathai",
]
DEFAULT_FIVE_PUBLIC = DEFAULT_TEN_PUBLIC[:5]

_LEVELS_AGENCY_MAP = {
    "producer": "producer",
    "participant": "participant",
    "beneficiary": "beneficiary",
    "subject": "subject",
    "affected": "affected",
    "consumer": "beneficiary",
    "victim": "affected",
    "perpetrator": "affected",
    "investigator": "participant",
}


def _valid_time_str(v: str | None) -> str:
    if isinstance(v, str) and re.match(r"^\d{4}(?:-\d{2}(?:-\d{2})?)?$", v.strip()):
        return v.strip()
    return "2026-01-01"


def bts_to_evidence_row(bts_rec: dict, *, entity: str) -> dict | None:
    """Convert one 4-layer BTS record into a drawable `levels.event_points` evidence row."""
    dm = bts_rec.get("domain_memberships") or {}
    mems = []
    for rel, lst in dm.items():
        if rel not in ("form", "content", "outcome"):
            continue
        for item in lst:
            mems.append({
                "domain": item["domain_id"],
                "rel": rel,
                "weight": float(item["weight"]),
            })
    if not mems:
        return None
    parts = bts_rec.get("participants") or []
    raw_ag = parts[0].get("agency", "participant") if parts else "participant"
    ag = _LEVELS_AGENCY_MAP.get(raw_ag, "participant")
    rp = bts_rec.get("rarity_and_provenance") or {}
    links = bts_rec.get("event_links") or {}
    tier = rp.get("tier") if rp.get("tier") in ("measured", "attested", "claimed") else "attested"
    conf = float(rp.get("confidence") or 0.75)
    return {
        "entity": entity,
        "entity_kind": "person",
        "channel": "positive",
        "relation": "causal",
        "revoked": False,
        "tier": tier,
        "agency": ag,
        "production": "produced" if ag == "producer" else "consumed",
        "confidence": conf,
        "magnitude": round(max(0.2, min(1.0, 0.35 + 0.55 * conf)), 4),
        "depth": float(rp.get("depth")) if rp.get("depth") is not None else None,
        "valid_time": _valid_time_str(links.get("valid_time")),
        "record_time": "2026-12-13",
        "reason": bts_rec.get("statement", ""),
        "memberships": mems,
        "provenance": {
            "source": (rp.get("sources") or [{}])[0].get("name", "local_extractor"),
            "span": str(links.get("source_span") or bts_rec.get("id")),
        },
    }


def evaluate_against_public_rows(
    slug: str,
    extracted: list[dict],
    cards_by_id: dict[str, dict],
    *,
    public_dir: Path | None = None,
) -> dict:
    """Post-hoc read-only accuracy evaluation against `data/public/<slug>.rows.jsonl`."""
    pub = Path(public_dir) if public_dir is not None else (ROOT / "data/public")
    rows_path = pub / f"{slug}.rows.jsonl"
    if not rows_path.exists():
        return {"evaluated": 0, "coarse_top2_hits": 0, "coarse_top2_hit_rate": None, "sector_hits": 0, "sector_hit_rate": None}

    def _sectors_of(dom_id: str) -> set[str]:
        card = cards_by_id.get(dom_id) or {}
        return {lk["id"] for lk in card.get("links") or [] if lk.get("rel") == "upstream" and str(lk.get("id", "")).startswith("s.")}

    ref_by_span: dict[str, set[str]] = {}
    for l in rows_path.read_text(encoding="utf-8").splitlines():
        if not l.strip():
            continue
        r = json.loads(l)
        sp = (r.get("provenance") or {}).get("span")
        if sp:
            doms = {m["domain"] for m in r.get("memberships") or [] if m.get("domain")}
            ref_by_span.setdefault(sp, set()).update(doms)

    evaluated = 0
    coarse_hits = 0
    sector_hits = 0
    for rec in extracted:
        sp = rec.get("source_span")
        gold_doms = ref_by_span.get(sp or "")
        if not gold_doms:
            continue
        evaluated += 1
        pred_doms = {m["domain"] for m in rec.get("domains") or [] if m.get("domain")}
        if pred_doms & gold_doms:
            coarse_hits += 1
            sector_hits += 1
        else:
            pred_secs = {s for d in pred_doms for s in _sectors_of(d)}
            gold_secs = {s for d in gold_doms for s in _sectors_of(d)}
            if pred_secs & gold_secs:
                sector_hits += 1

    return {
        "evaluated": evaluated,
        "coarse_top2_hits": coarse_hits,
        "coarse_top2_hit_rate": round(coarse_hits / evaluated, 4) if evaluated else None,
        "sector_hits": sector_hits,
        "sector_hit_rate": round(sector_hits / evaluated, 4) if evaluated else None,
    }


def run_entity_pipeline(
    slug: str,
    items: list[dict],
    classifier: nx.NeurosymbolicClassifier,
    *,
    bm,
    cards: list[dict],
    out_dir: Path,
    backend=None,
    use_llm: bool = False,
    gaps_path: Path | None = None,
) -> dict:
    """Extract, export BTS + validate, render Life Image PNG, and measure `render.shape.stats`."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    extracted, ext_summary = nx.extract_profile(
        items,
        classifier,
        backend=backend,
        use_llm=use_llm,
        gaps_path=gaps_path,
    )

    bts_records: list[dict] = []
    bts_invalid = 0
    rows: list[dict] = []
    for rec in extracted:
        if rec["band"] == "abstain":
            continue
        b_rec = bts.event_to_bts_record(rec)
        if bts.validate_bts_record(b_rec):
            bts_invalid += 1
        bts_records.append(b_rec)
        ev_row = bts_to_evidence_row(b_rec, entity=slug)
        if ev_row is not None:
            rows.append(ev_row)

    (out_dir / f"{slug}_extracted_events.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in extracted),
        encoding="utf-8",
    )
    (out_dir / f"{slug}_bts_records.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in bts_records),
        encoding="utf-8",
    )

    png_path = out_dir / f"{slug}_lifeimage.png"
    shape_stats = {}
    pts_count = 0
    if rows:
        ep = lv.event_points(rows, cards, bm)
        pts_count = len(ep["points"])
        if pts_count > 0:
            grid, sigma = shape_mod.render(ep["points"], bm, size=400)
            shape_mod.to_png(grid, png_path)
            st = shape_mod.stats(grid, bm)
            st["sigma"] = round(float(sigma), 5)
            shape_stats = st

    cards_by_id = {c["id"]: c for c in cards}
    eval_stats = evaluate_against_public_rows(slug, extracted, cards_by_id)
    report = {
        "slug": slug,
        "extraction": ext_summary,
        "accuracy_vs_public_rows": eval_stats,
        "bts_count": len(bts_records),
        "bts_invalid": bts_invalid,
        "drawable_rows": len(rows),
        "rendered_points": pts_count,
        "png": str(png_path) if png_path.exists() else None,
        "shape_stats": shape_stats,
    }
    (out_dir / f"{slug}_report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def run_profiles(
    *,
    slugs: list[str] | None = None,
    input_text: Path | None = None,
    focus: str = "the person",
    classifier: nx.NeurosymbolicClassifier | None = None,
    model_path: Path | None = None,
    out_dir: Path = ROOT / "data/library/local_loop/public_profiles",
    use_llm: bool = False,
    model_id: str | None = None,
) -> dict:
    """Run extraction -> BTS -> Life Image render across public traces or custom profile text."""
    if classifier is None:
        if model_path is not None and Path(model_path).exists():
            classifier = nx.NeurosymbolicClassifier.load(Path(model_path))
        else:
            classifier = nx.NeurosymbolicClassifier(ROOT).fit()

    backend = None
    if use_llm:
        from tools import local_runner as lr

        mid = model_id or lr.DEFAULT_MODEL_ID
        if lr.model_cached_locally(mid):
            backend = lr.MlxBackend(mid, local_files_only=True)

    cards = bm_mod.load_all_cards(ROOT)
    bm = bm_mod.build_tessellation_v1(root=ROOT)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    gaps_path = out_dir / "extractor_gaps.jsonl"
    if gaps_path.exists():
        gaps_path.unlink()

    reports: list[dict] = []
    if input_text is not None:
        txt = Path(input_text).read_text(encoding="utf-8")
        slug = Path(input_text).stem
        items = nx.split_profile_text(txt, focus=focus, source=input_text.name)
        reports.append(
            run_entity_pipeline(slug, items, classifier, bm=bm, cards=cards, out_dir=out_dir, backend=backend, use_llm=use_llm, gaps_path=gaps_path)
        )
    else:
        for slug in slugs or DEFAULT_TEN_PUBLIC:
            items = nx.events_from_public_trace(slug, public_dir=ROOT / "data/public")
            reports.append(
                run_entity_pipeline(slug, items, classifier, bm=bm, cards=cards, out_dir=out_dir, backend=backend, use_llm=use_llm, gaps_path=gaps_path)
            )

    tot = sum(r["extraction"]["total_events"] for r in reports)
    non_abs = sum(r["extraction"]["non_abstain"] for r in reports)
    eval_n = sum(r["accuracy_vs_public_rows"]["evaluated"] for r in reports)
    eval_c = sum(r["accuracy_vs_public_rows"]["coarse_top2_hits"] for r in reports)
    eval_s = sum(r["accuracy_vs_public_rows"]["sector_hits"] for r in reports)
    bands = {"high": 0, "moderate": 0, "low": 0, "abstain": 0}
    for r in reports:
        for b, c in r["extraction"]["band_counts"].items():
            bands[b] += c

    agg = {
        "entities_count": len(reports),
        "total_events": tot,
        "non_abstain": non_abs,
        "overall_non_abstain_share": round(non_abs / tot, 4) if tot else 0.0,
        "band_counts": bands,
        "band_shares": {k: round(v / tot, 4) if tot else 0.0 for k, v in bands.items()},
        "evaluated_mapped_events": eval_n,
        "coarse_top2_hit_rate": round(eval_c / eval_n, 4) if eval_n else None,
        "sector_hit_rate": round(eval_s / eval_n, 4) if eval_n else None,
        "total_verification_errors": sum(r["extraction"]["verification_errors"] for r in reports),
        "total_bts_invalid": sum(r["bts_invalid"] for r in reports),
        "llm_backend_active": backend is not None,
        "entities": reports,
    }
    (out_dir / "profile_fidelity_report.json").write_text(json.dumps(agg, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return agg


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Convert public trace or profile text to BTS + PNG Life Image.")
    ap.add_argument("--public-slug", action="append", help="Public figure slug in data/public/ (repeatable)")
    ap.add_argument("--all-public-sample", type=int, default=0, help="Run first N public sample figures (default 10)")
    ap.add_argument("--input-text", type=Path, default=None, help="Biographical/CV plain-text file")
    ap.add_argument("--focus", default="the person", help="Focus person name when parsing --input-text")
    ap.add_argument("--use-llm", action="store_true", help="Enable Layer-3 MLX shortlist disambiguation when cached")
    ap.add_argument("--model-id", default=None, help="Optional MLX model ID")
    ap.add_argument("--model-path", type=Path, default=None, help="Optional pre-trained classifier joblib path")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "data/library/local_loop/public_profiles")
    args = ap.parse_args(argv)

    slugs = args.public_slug
    if not slugs and args.input_text is None:
        n = args.all_public_sample or len(DEFAULT_TEN_PUBLIC)
        slugs = DEFAULT_TEN_PUBLIC[:n]

    summary = run_profiles(
        slugs=slugs,
        input_text=args.input_text,
        focus=args.focus,
        model_path=args.model_path,
        out_dir=args.out_dir,
        use_llm=args.use_llm,
        model_id=args.model_id,
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "entities"}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
