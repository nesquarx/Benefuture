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
) -> list[dict]:
    """Select a balanced, diverse candidate domain set spanning emerging LI.76/fine_v2 leaves and sector-only fines."""
    triage = json.loads(triage_path.read_text(encoding="utf-8"))
    picked: list[dict] = []
    seen_labels = set()

    # Diversity-first sample from fine_v2_expanded_draft + LI.76 leaves (including cross-link & negative utility)
    for row in triage.get("fine_v2_triage") or []:
        fid = row["id"]
        lbl = row["label"]
        if any(k in fid for k in ("aircraft", "anxiety", "apologis", "apprenticeship", "arbitrat", "arrest", "volunteer", "music", "care", "garden")):
            picked.append({
                "id": fid,
                "label": lbl,
                "kind": "fine_v2_candidate",
                "existing_links": row.get("proposed_upstream") or [],
                "hint_action": row["action"],
                "description": "",
            })
            seen_labels.add(lbl.lower())
        if len(picked) >= 5:
            break

    for lf in triage.get("li76_leaf_triage") or []:
        if len(picked) >= n_triage:
            break
        if lf["action"] in ("promote_as_new_fine", "promote_as_cross_link", "promote_as_alias") and lf["label"].lower() not in seen_labels:
            picked.append({
                "id": f"new.{lf['norm'].replace(' ', '_')[:40]}",
                "label": lf["label"],
                "kind": "li76_leaf_candidate",
                "primary_facet": lf["primary_facet"],
                "items_seen": lf["items"],
                "hint_parents": lf.get("multi_parent_candidates") or [],
                "description": "",
            })
            seen_labels.add(lf["label"].lower())

    # Diverse sector-only fine domains from network_parent_proposals
    net_props = [json.loads(l) for l in net_proposals_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    preferred_fids = [
        "f.class_taking",
        "f.artistic_associate_culinary_cultural_professional",
        "f.associate_legal_professional_religious_social",
        "f.assisting_caring",
        "f.admission_fee",
        "f.betrayal",
        "f.area_development_expertise_monitoring",
        "f.award_science",
        "f.civil_decoration",
        "f.acting_participating",
    ]
    by_id = {p["id"]: p for p in net_props}
    added_sec = 0
    for fid in preferred_fids:
        if fid in by_id and added_sec < n_sector_only:
            c = cards_by_id.get(fid, {})
            picked.append({
                "id": fid,
                "label": c.get("label", by_id[fid]["label"]),
                "kind": "sector_only_fine",
                "original_sectors": by_id[fid]["original_sectors"],
                "description": c.get("description") or "",
            })
            seen_labels.add(fid)
            added_sec += 1
    for p in net_props:
        if added_sec >= n_sector_only:
            break
        if p["id"] not in seen_labels:
            c = cards_by_id.get(p["id"], {})
            picked.append({
                "id": p["id"],
                "label": p["label"],
                "kind": "sector_only_fine",
                "original_sectors": p["original_sectors"],
                "description": c.get("description") or "",
            })
            added_sec += 1
    return picked[: n_triage + n_sector_only]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--triage", type=Path, default=ROOT / "data/library/li119/domain_network_refinement/leaf_and_draft_triage.json")
    ap.add_argument("--net-proposals", type=Path, default=ROOT / "data/library/li119/domain_network_refinement/network_parent_proposals.jsonl")
    ap.add_argument("--out", type=Path, default=ROOT / "data/library/li119/domain_refine_events/pilot_20_batch.jsonl")
    ap.add_argument("--n-triage", type=int, default=10)
    ap.add_argument("--n-sector-only", type=int, default=10)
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

    cands = select_pilot_candidates(args.triage, args.net_proposals, cards_by_id, n_triage=args.n_triage, n_sector_only=args.n_sector_only)
    lines = dre.build_batch(cands, coarse_cards)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {len(lines) - 1} tasks -> {args.out}")


if __name__ == "__main__":
    main()
