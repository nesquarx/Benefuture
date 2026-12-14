#!/usr/bin/env python3
"""A/B Benchmark: Deterministic Splitter vs. LLM Subject/Context Splitter feeding the SAME existing extraction infra (LI.133)."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import document_ingest as di
from lifeimage import neurosymbolic_extract as nx
from lifeimage.render import basemap as bm_mod
from tools.local_runner import OpenAiCompatBackend

DEFAULT_SUITE = ROOT / "data/library/local_loop/document_challenge_suite.jsonl"
DEFAULT_OUT = ROOT / "data/library/local_loop/challenge_eval"


def score_document_result(doc: dict[str, Any], res: dict[str, Any]) -> dict[str, Any]:
    kept_blob = "\n".join(str(k.get("text") or "") for k in res["kept"]).lower()
    rej_blob = "\n".join(str(r.get("text") or "") for r in res["rejected"]).lower()

    exp_kept = doc.get("expected_kept_substrings") or []
    kept_hits = sum(1 for sub in exp_kept if sub.lower() in kept_blob)
    kept_misses = [sub for sub in exp_kept if sub.lower() not in kept_blob]

    exp_rej = doc.get("expected_rejected_substrings") or []
    rej_hits = sum(1 for sub in exp_rej if sub.lower() in rej_blob and sub.lower() not in kept_blob)
    rej_leaks = [sub for sub in exp_rej if sub.lower() in kept_blob or sub.lower() not in rej_blob]

    mapped_doms = {
        m["domain"]
        for rec in res["extracted"]
        if rec.get("band") != "abstain"
        for m in (rec.get("domains") or [])
    }
    for rec in res["extracted"]:
        for kd in rec.get("inferred_knowledge_domains") or []:
            if float(kd.get("score") or 0) >= 0.45:
                mapped_doms.add(str(kd.get("id")))

    core_want = doc.get("expected_core_coarse") or []
    core_hits = [c for c in core_want if c in mapped_doms]
    core_rate = round(len(core_hits) / len(core_want), 4) if core_want else 1.0

    forb = set(doc.get("forbidden_trap_coarse") or [])
    direct_doms = {
        m["domain"]
        for rec in res["extracted"]
        if rec.get("band") != "abstain"
        for m in (rec.get("domains") or [])
    }
    forb_hits = sorted(forb & direct_doms)

    max_depth = max((float(rec.get("depth") or 0.0) for rec in res["extracted"] if rec.get("band") != "abstain"), default=0.0)
    cap = doc.get("max_depth_cap")
    depth_ok = (max_depth <= float(cap)) if cap is not None else True

    verif_errs = int(res["extraction_summary"].get("verification_errors") or 0)
    bts_invalid = int(res["bts_invalid"] or 0)
    fstats = res.get("filter_stats") or {}
    return {
        "id": doc["id"],
        "doc_type": doc["doc_type"],
        "subject": doc["subject"],
        "splitter": res.get("splitter", "deterministic"),
        "fallback_used": bool(res.get("fallback_used", False)),
        "min_confidence": fstats.get("min_confidence"),
        "mean_confidence": fstats.get("mean_confidence"),
        "needs_llm_escalation": bool(fstats.get("needs_llm_escalation", False)),
        "escalated_to_llm_splitter": bool(fstats.get("escalated_to_llm_splitter", False)),
        "escalated_units_count": int(fstats.get("escalated_units_count") or 0),
        "escalation_reasons": list(fstats.get("escalation_reasons") or []),
        "kept_count": res["filter_stats"]["kept_count"],
        "rejected_count": res["filter_stats"]["rejected_count"],
        "stripped_clauses": res["filter_stats"]["stripped_clause_count"],
        "kept_recall": round(kept_hits / len(exp_kept), 4) if exp_kept else 1.0,
        "kept_misses": kept_misses,
        "trap_rejection_rate": round(rej_hits / len(exp_rej), 4) if exp_rej else 1.0,
        "trap_leaks": rej_leaks,
        "core_coarse_recall": core_rate,
        "core_hits": core_hits,
        "core_missing": [c for c in core_want if c not in mapped_doms],
        "forbidden_direct_hits": forb_hits,
        "max_depth": round(max_depth, 4),
        "depth_cap": cap,
        "depth_ok": depth_ok,
        "proposed_domains_count": int(res.get("proposed_domains_count") or 0),
        "fine_detail_failures": int(res.get("fine_detail_failures") or 0),
        "llm_escalated": int(res["extraction_summary"].get("llm_escalated") or 0),
        "verification_errors": verif_errs,
        "bts_invalid": bts_invalid,
        "rendered_points": res["rendered_points"],
        "png": res["png"],
    }


def evaluate_suite(
    suite_path: Path = DEFAULT_SUITE,
    *,
    out_dir: Path = DEFAULT_OUT,
    classifier: nx.NeurosymbolicClassifier | None = None,
    splitter: str = "deterministic",
    use_llm: bool = False,
    api_base: str = "http://127.0.0.1:8080/v1",
    doc_ids: set[str] | None = None,
    mode_subdir: str | None = None,
) -> dict[str, Any]:
    docs = [json.loads(l) for l in Path(suite_path).read_text(encoding="utf-8").splitlines() if l.strip()]
    if doc_ids is not None:
        docs = [d for d in docs if d.get("id") in doc_ids]
    if classifier is None:
        mp = ROOT / "data/library/local_loop/extractor_model.joblib"
        classifier = nx.NeurosymbolicClassifier.load(mp) if mp.exists() else nx.NeurosymbolicClassifier(ROOT).fit()
    backend = OpenAiCompatBackend(api_base) if (splitter in ("llm", "auto") or use_llm) else None
    cards = bm_mod.load_all_cards(ROOT)
    bm = bm_mod.build_tessellation_v1(root=ROOT)

    default_subdir = "llm_split" if splitter == "llm" else ("auto_split" if splitter == "auto" else "det_split")
    mode = mode_subdir or default_subdir
    mode_dir = Path(out_dir) / mode
    mode_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    doc_scores: list[dict[str, Any]] = []
    for doc in docs:
        res = di.ingest_document_to_lifeimage(
            doc["text"],
            doc["subject"],
            classifier,
            doc_type=doc["doc_type"],
            cohort_aliases=doc.get("cohort_aliases"),
            backend=backend,
            splitter=splitter,
            use_llm=use_llm,
            out_dir=mode_dir,
            slug=doc["id"],
            bm=bm,
            cards=cards,
        )
        doc_scores.append(score_document_result(doc, res))
    elapsed = round(time.perf_counter() - t0, 2)

    n = len(doc_scores) or 1
    agg = {
        "mode": mode,
        "splitter": splitter,
        "downstream_extract_use_llm": use_llm,
        "documents": len(doc_scores),
        "elapsed_seconds": elapsed,
        "mean_kept_recall": round(sum(d["kept_recall"] for d in doc_scores) / n, 4),
        "mean_trap_rejection_rate": round(sum(d["trap_rejection_rate"] for d in doc_scores) / n, 4),
        "mean_core_coarse_recall": round(sum(d["core_coarse_recall"] for d in doc_scores) / n, 4),
        "total_forbidden_direct_hits": sum(len(d["forbidden_direct_hits"]) for d in doc_scores),
        "depth_cap_passes": sum(1 for d in doc_scores if d["depth_ok"]),
        "total_proposed_domains": sum(d["proposed_domains_count"] for d in doc_scores),
        "total_fine_detail_failures": sum(d["fine_detail_failures"] for d in doc_scores),
        "total_fallback_used": sum(1 for d in doc_scores if d["fallback_used"]),
        "total_needs_llm_escalation": sum(1 for d in doc_scores if d.get("needs_llm_escalation")),
        "total_escalated_to_llm_splitter": sum(1 for d in doc_scores if d.get("escalated_to_llm_splitter")),
        "total_escalated_units": sum(int(d.get("escalated_units_count") or 0) for d in doc_scores),
        "total_verification_errors": sum(d["verification_errors"] for d in doc_scores),
        "total_bts_invalid": sum(d["bts_invalid"] for d in doc_scores),
        "total_llm_escalated": sum(d["llm_escalated"] for d in doc_scores),
        "pngs_rendered": sum(1 for d in doc_scores if d["png"]),
        "per_document": doc_scores,
    }
    (mode_dir / "summary.json").write_text(json.dumps(agg, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return agg


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Benchmark Deterministic vs. LLM Subject/Context Splitter (feeding existing extractor).")
    ap.add_argument("--suite", type=Path, default=DEFAULT_SUITE)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    ap.add_argument(
        "--splitter",
        choices=("deterministic", "llm", "auto", "compare", "compare-auto"),
        default="compare",
        help="Splitter mode to run (default: compare deterministic vs LLM splitter).",
    )
    ap.add_argument("--use-llm-extract", action="store_true", help="Also allow LLM inside downstream extractor (default False).")
    ap.add_argument("--doc-ids", default="", help="Optional comma-separated list of document IDs to evaluate.")
    ap.add_argument("--api-base", default="http://127.0.0.1:8080/v1")
    args = ap.parse_args(argv)

    doc_ids = {s.strip() for s in args.doc_ids.split(",") if s.strip()} if args.doc_ids else None
    mp = ROOT / "data/library/local_loop/extractor_model.joblib"
    clf = nx.NeurosymbolicClassifier.load(mp) if mp.exists() else nx.NeurosymbolicClassifier(ROOT).fit()

    out: dict[str, Any] = {}
    if args.splitter in ("deterministic", "compare", "compare-auto"):
        out["det_split"] = evaluate_suite(
            args.suite,
            out_dir=args.out_dir,
            classifier=clf,
            splitter="deterministic",
            use_llm=args.use_llm_extract,
            doc_ids=doc_ids,
        )
    if args.splitter in ("llm", "compare"):
        out["llm_split"] = evaluate_suite(
            args.suite,
            out_dir=args.out_dir,
            classifier=clf,
            splitter="llm",
            use_llm=args.use_llm_extract,
            api_base=args.api_base,
            doc_ids=doc_ids,
        )
    if args.splitter in ("auto", "compare-auto"):
        out["auto_split"] = evaluate_suite(
            args.suite,
            out_dir=args.out_dir,
            classifier=clf,
            splitter="auto",
            use_llm=args.use_llm_extract,
            api_base=args.api_base,
            doc_ids=doc_ids,
        )
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
