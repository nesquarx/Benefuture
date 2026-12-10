#!/usr/bin/env python3
"""Build or extract joint `domain_refine_events` batches (domain refinement + relation-typed events)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import domain_refine_events as dre  # noqa: E402
from lifeimage.render.basemap import load_all_cards  # noqa: E402


def select_pilot_candidates(
    triage_path: Path,
    net_proposals_path: Path,
    cards_by_id: dict[str, dict],
    *,
    n_triage: int = 10,
    n_sector_only: int = 10,
    exclude_ids: set[str] | None = None,
) -> list[dict]:
    """Select balanced candidate domains across fine_v2, actionable LI.76 leaves, and sector-only fines."""
    triage = json.loads(triage_path.read_text(encoding="utf-8"))
    excl = exclude_ids or set()
    picked: list[dict] = []
    seen_ids: set[str] = set(excl)
    seen_labels: set[str] = set()

    # For large waves (e.g. n_triage == 70 for 40 fine_v2 + 30 li76), allocate roughly 57% fine_v2 / 43% li76
    n_v2_target = max(5, round(n_triage * 0.57))

    for row in triage.get("fine_v2_triage") or []:
        if len(picked) >= n_v2_target:
            break
        fid = row["id"]
        lbl = row["label"]
        if fid in seen_ids or lbl.lower() in seen_labels:
            continue
        picked.append({
            "id": fid,
            "label": lbl,
            "kind": "fine_v2_candidate",
            "existing_links": row.get("proposed_upstream") or [],
            "hint_action": row["action"],
            "description": "",
        })
        seen_ids.add(fid)
        seen_labels.add(lbl.lower())

    for lf in triage.get("li76_leaf_triage") or []:
        if len(picked) >= n_triage:
            break
        cid = f"new.{lf['norm'].replace(' ', '_')[:40]}"
        if cid in seen_ids or lf["label"].lower() in seen_labels:
            continue
        if lf["action"] in ("promote_as_new_fine", "promote_as_cross_link", "promote_as_alias"):
            picked.append({
                "id": cid,
                "label": lf["label"],
                "kind": "li76_leaf_candidate",
                "primary_facet": lf["primary_facet"],
                "items_seen": lf["items"],
                "hint_parents": lf.get("multi_parent_candidates") or [],
                "description": "",
            })
            seen_ids.add(cid)
            seen_labels.add(lf["label"].lower())

    net_props = [json.loads(l) for l in net_proposals_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    added_sec = 0
    for p in net_props:
        if added_sec >= n_sector_only:
            break
        fid = p["id"]
        if fid in seen_ids:
            continue
        c = cards_by_id.get(fid, {})
        picked.append({
            "id": fid,
            "label": c.get("label", p["label"]),
            "kind": "sector_only_fine",
            "original_sectors": p["original_sectors"],
            "description": c.get("description") or "",
        })
        seen_ids.add(fid)
        added_sec += 1
    return picked[: n_triage + n_sector_only]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--triage", type=Path, default=ROOT / "data/library/li119/domain_network_refinement/leaf_and_draft_triage.json")
    ap.add_argument("--net-proposals", type=Path, default=ROOT / "data/library/li119/domain_network_refinement/network_parent_proposals.jsonl")
    ap.add_argument("--out", type=Path, default=ROOT / "data/library/li119/domain_refine_events/wave1_100_batch.jsonl")
    ap.add_argument("--prompt-version", type=int, default=2)
    ap.add_argument("--n-triage", type=int, default=70)
    ap.add_argument("--n-sector-only", type=int, default=30)
    ap.add_argument("--exclude-batch", type=Path, action="append", default=[])
    ap.add_argument("--extract-answers", type=Path, default=None)
    ap.add_argument("--queue-out", type=Path, default=None)
    ap.add_argument("--summary-out", type=Path, default=None)
    args = ap.parse_args(argv)

    cards = load_all_cards(ROOT)
    coarse_cards = [c for c in cards if c["id"].startswith(("s.", "c."))]
    coarse_ids = {c["id"] for c in cards if c["id"].startswith("c.")}
    fine_ids = {c["id"] for c in cards if c["id"].startswith("f.")}
    cards_by_id = {c["id"]: c for c in cards}

    if args.extract_answers is not None:
        queue, summary = dre.extract_bank_event_queue(args.out, args.extract_answers, coarse_ids=coarse_ids, fine_ids=fine_ids)
        if args.queue_out:
            args.queue_out.parent.mkdir(parents=True, exist_ok=True)
            args.queue_out.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in queue) + "\n", encoding="utf-8")
        if args.summary_out:
            args.summary_out.parent.mkdir(parents=True, exist_ok=True)
            args.summary_out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return

    excl: set[str] = set()
    for ep in args.exclude_batch:
        if ep.exists():
            for line in ep.read_text(encoding="utf-8").splitlines()[1:]:
                if line.strip():
                    excl.add(json.loads(line)["input"]["candidate"]["id"])

    cands = select_pilot_candidates(
        args.triage,
        args.net_proposals,
        cards_by_id,
        n_triage=args.n_triage,
        n_sector_only=args.n_sector_only,
        exclude_ids=excl,
    )
    lines = dre.build_batch(cands, coarse_cards, prompt_version=args.prompt_version)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {len(lines) - 1} tasks (v{args.prompt_version}) -> {args.out}")


if __name__ == "__main__":
    main()
