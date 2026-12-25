#!/usr/bin/env python3
"""Closed-loop LI.146 domain & bank refinement orchestrator.

Scans all LI.146 bank files (`neon_bank_li146_v1.jsonl`, `bank_li146.jsonl`, and any remote
drop-in `samples_*.jsonl`), separates verified training rows from `needs_review`, aggregates
recurring `new_domains` proposals (`>= 2` distinct paragraphs per LI.146(b)), and optionally
checks recurring proposals against the batched Wikipedia Action API before refreshing the clean graph.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from tools import li146_graph_hygiene as gh
from tools import li146_wiki_descriptions as wd

ROOT = Path(__file__).resolve().parents[1]
LI146_DIR = ROOT / "data/library/li146"
DEFAULT_PROPOSALS_OUT = LI146_DIR / "refinement_proposals.json"
VERIFIED_STATUSES = frozenset({"neon_verified", "opus_verified", "auto_high_conf"})


def discover_bank_files(li146_dir: Path = LI146_DIR) -> list[Path]:
    paths: list[Path] = []
    for fixed in ("neon_bank_li146_v1.jsonl", "bank_li146.jsonl"):
        p = li146_dir / fixed
        if p.exists():
            paths.append(p)
    for p in sorted(li146_dir.glob("samples_*.jsonl")):
        if p not in paths:
            paths.append(p)
    return paths


def _iter_rows(bank_paths: list[Path]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for p in bank_paths:
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            rid = str(r.get("id") or "")
            if rid and rid in seen:
                continue
            if rid:
                seen.add(rid)
            rows.append(r)
    return rows


def collect_recurring_proposals(
    bank_paths: list[Path],
    *,
    min_texts: int = 2,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Group `new_domains` suggestions across banks into recurring (`>= min_texts`) and singletons."""
    by_name: dict[str, dict[str, Any]] = {}
    for r in _iter_rows(bank_paths):
        pid = str(r.get("id") or "")
        for nd in r.get("new_domains") or []:
            if not isinstance(nd, dict):
                continue
            raw_name = str(nd.get("name") or "").strip()
            key = raw_name.lower()
            if not key:
                continue
            slot = by_name.setdefault(key, {
                "name": key,
                "display_name": raw_name,
                "paragraphs": set(),
                "descriptions": [],
                "spans": [],
                "parents": set(),
            })
            if pid:
                slot["paragraphs"].add(pid)
            desc = str(nd.get("description") or "").strip()
            if desc and desc not in slot["descriptions"]:
                slot["descriptions"].append(desc)
            sp = str(nd.get("span") or "").strip()
            if sp and sp not in slot["spans"]:
                slot["spans"].append(sp)
            for par in nd.get("parents") or []:
                slot["parents"].add(str(par))

    recurring: list[dict[str, Any]] = []
    singletons: list[dict[str, Any]] = []
    for slot in by_name.values():
        pids = sorted(slot["paragraphs"])
        entry = {
            "name": slot["name"],
            "display_name": slot["display_name"],
            "count": len(pids),
            "paragraphs": pids,
            "descriptions": slot["descriptions"][:3],
            "spans": slot["spans"][:3],
            "parents": sorted(slot["parents"]),
        }
        if len(pids) >= min_texts:
            recurring.append(entry)
        else:
            singletons.append(entry)
    recurring.sort(key=lambda x: (-x["count"], x["name"]))
    singletons.sort(key=lambda x: x["name"])
    return recurring, singletons


def partition_review_queue(bank_paths: list[Path]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Separate verified/trainable rows from `needs_review` rows (never train unchecked)."""
    verified: list[dict[str, Any]] = []
    review: list[dict[str, Any]] = []
    for r in _iter_rows(bank_paths):
        if str(r.get("review_status") or "") in VERIFIED_STATUSES:
            verified.append(r)
        else:
            review.append(r)
    return verified, review


def build_status_report(bank_paths: list[Path], *, min_texts: int = 2) -> dict[str, Any]:
    rows = _iter_rows(bank_paths)
    verified, review = partition_review_queue(bank_paths)
    recurring, singletons = collect_recurring_proposals(bank_paths, min_texts=min_texts)
    total_acts = sum(len(r.get("acts") or []) for r in rows)
    focus_acts = sum(sum(1 for a in (r.get("acts") or []) if a.get("actor") == "focus") for r in rows)
    return {
        "bank_files": [p.name for p in bank_paths],
        "paragraphs": len(rows),
        "total_acts": total_acts,
        "focus_acts": focus_acts,
        "verified_trainable": len(verified),
        "needs_review": len(review),
        "recurring_new_domains": recurring,
        "singleton_new_domains": len(singletons),
        "graph_refresh_recommended": bool(recurring),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--li146-dir", type=Path, default=LI146_DIR)
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--apply-proposals", action="store_true")
    ap.add_argument("--out", type=Path, default=DEFAULT_PROPOSALS_OUT)
    ap.add_argument("--min-texts", type=int, default=2)
    args = ap.parse_args(argv)

    bank_files = discover_bank_files(args.li146_dir)
    rep = build_status_report(bank_files, min_texts=args.min_texts)
    guard_state_path = args.li146_dir / "grow_guard_state.json"
    if guard_state_path.exists():
        from tools import li146_grow_guard as gg
        rep["grow_guard"] = gg.build_guard_summary(gg.GrowGuardConfig(li146_dir=args.li146_dir))

    if args.apply_proposals:
        recurring = rep["recurring_new_domains"]
        names = [r["display_name"] for r in recurring]
        wiki_hits = wd.fetch_wiki_batch(names) if names else {}
        for r in recurring:
            hit = wiki_hits.get(r["display_name"]) or wiki_hits.get(r["name"])
            r["wiki_title"] = hit["title"] if hit else None
            r["wiki_url"] = hit["url"] if hit else None
            r["wiki_definition"] = wd.clean_wiki_first_sentence(hit["extract"]) if hit else ""
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        # Rebuild clean graph with default overrides
        gh.main(["--apply"])

    print(json.dumps(rep, indent=2, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
