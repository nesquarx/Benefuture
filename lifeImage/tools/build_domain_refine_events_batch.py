#!/usr/bin/env python3
"""Build, extract or check joint `domain_refine_events` batches (domain refinement + relation-typed events).

Default: the LI.130 pilot of 10 and wave of 4 x 25, weighted to the six high-value fields (`refine.li130_share`).
`--check BATCH ANSWERS` validates a runner's answers (and flags, without failing, an alias whose upstream omits its target); `--legacy-out` keeps the earlier unweighted selection."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import domain_refine_events as dre  # noqa: E402
from lifeimage import li130  # noqa: E402
from lifeimage.governed import governed  # noqa: E402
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


PILOT20 = ROOT / "data/library/li119/domain_refine_events/pilot_20_batch.jsonl"
CONCEPTS = ROOT / "data/library/li130/credential_standards_concepts.json"
STANDARD_DIAGNOSTIC = ("keyword_parents", "near_existing", "proposed_parents")
STANDARDS = ROOT / "data/library/li130/standard_candidates.jsonl"  # tools/build_standard_candidates.py: entries of published international classifications
REFINEMENT = ROOT / "data/library/li119/domain_refinement_r1_r6/fine_v1_refinement_proposals.json"
SIZES = [10, 25, 25, 25, 25]
THIN_MAX_FINE = 2
GAP_NOTE = ("This coarse domain has few fine children: propose the most important missing fine domain under it "
            "(verdict accept_new_fine, `upstream` including this coarse id).")


def thin_coarse_candidates(cards: list[dict]) -> list[dict]:
    """Coarse domains with at most THIN_MAX_FINE fine children (upstream), as gap-filling candidates."""
    kids: dict[str, int] = {}
    for c in cards:
        if c["id"].startswith("f."):
            for l in c.get("links") or []:
                if l["id"].startswith("c.") and l["rel"] == "upstream":
                    kids[l["id"]] = kids.get(l["id"], 0) + 1
    return [
        {"id": c["id"], "label": c["label"], "kind": "thin_coarse_gap", "fine_children": kids.get(c["id"], 0),
         "description": c.get("description") or "", "task_note": GAP_NOTE}
        for c in sorted((c for c in cards if c["id"].startswith("c.")), key=lambda c: c["id"])
        if kids.get(c["id"], 0) <= THIN_MAX_FINE
    ]


def candidate_pools(triage_path: Path, net_path: Path, cards: list[dict], exclude_ids: set[str]):
    """All candidate sources, deduplicated by id and label, each a list in deterministic order."""
    cards_by_id = {c["id"]: c for c in cards}
    triage = json.loads(triage_path.read_text(encoding="utf-8"))
    refinement = json.loads(REFINEMENT.read_text(encoding="utf-8"))
    seen_ids, seen_labels = set(exclude_ids), set()
    pools: dict[str, list[dict]] = {}

    def add(kind: str, cand: dict) -> None:
        if cand["id"] in seen_ids or cand["label"].lower() in seen_labels:
            return
        seen_ids.add(cand["id"])
        seen_labels.add(cand["label"].lower())
        pools.setdefault(kind, []).append(cand)

    for c in json.loads(CONCEPTS.read_text(encoding="utf-8"))["concepts"]:
        add("credential", dict(c))
    if STANDARDS.exists():
        for line in STANDARDS.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = {"kind": "li130_standard_candidate", **json.loads(line)}
                for k in STANDARD_DIAGNOSTIC:  # keyword guesses from our cards would anchor the runner's choice of parents
                    row.pop(k, None)
                add("standard", row)
    for c in thin_coarse_candidates(cards):
        add("thin", c)
    for p in (json.loads(l) for l in net_path.read_text(encoding="utf-8").splitlines() if l.strip()):
        card = cards_by_id.get(p["id"], {})
        add("sector_only", {"id": p["id"], "label": card.get("label", p["label"]), "kind": "sector_only_fine",
                            "original_sectors": p["original_sectors"], "description": card.get("description") or ""})
    for u in refinement.get("unparented_fine_proposals") or []:
        card = cards_by_id.get(u["id"], {})
        add("unparented", {"id": u["id"], "label": u["label"], "kind": "unparented_fine",
                           "proposed_parents": [x["id"] for x in u.get("candidate_coarse_parents") or []][:3],
                           "description": card.get("description") or ""})
    for row in triage.get("fine_v2_triage") or []:
        add("fine_v2", {"id": row["id"], "label": row["label"], "kind": "fine_v2_candidate",
                        "existing_links": row.get("proposed_upstream") or [], "hint_action": row["action"], "description": ""})
    for lf in triage.get("li76_leaf_triage") or []:
        if lf["action"] in ("promote_as_new_fine", "promote_as_cross_link", "promote_as_alias"):
            add("li76", {"id": f"new.{lf['norm'].replace(' ', '_')[:40]}", "label": lf["label"], "kind": "li76_leaf_candidate",
                         "primary_facet": lf["primary_facet"], "items_seen": lf["items"],
                         "hint_parents": lf.get("multi_parent_candidates") or [], "description": ""})
    return pools


def select_li130_batches(pools: dict[str, list[dict]], cards_by_id: dict[str, dict], sizes=SIZES) -> list[list[dict]]:
    """Deal candidates into batches, each at least ceil(refine.li130_share * size) in the six high-value fields.

    In-field candidates are interleaved across sources (credentials, thin coarse gaps, sector-only fines, unparented fines,
    fine_v2, LI.76 leaves) and then across the six fields; the rest fill from the same sources in the same order.
    """
    order = ("credential", "thin", "sector_only", "unparented", "fine_v2", "li76")
    in_pools, out_pools = [], []
    for k in order:
        flagged = [(c, li130.field_of(c, cards_by_id)) for c in pools.get(k, [])]
        in_pools.append([c for c, f in flagged if f])
        out_pools.append([c for c, f in flagged if not f])
    in_pool = li130._round_robin(in_pools)
    out_pool = li130._round_robin(out_pools)
    return li130.split_weighted(in_pool, out_pool, list(sizes), cards_by_id)


WAVE2_TASKS = 500
WAVE2_BATCH = 25


def wave2_names(n_batches: int, wave: int = 2) -> list[str]:
    return [f"domain_refine_events.v3.wave{wave}.part{i:02d}.jsonl" for i in range(n_batches)]


def balanced_sizes(n: int, batch: int = WAVE2_BATCH) -> list[int]:
    """`n` tasks in ceil(n / batch) near-equal parts (never one short remainder part)."""
    parts = -(-n // batch)
    q, r = divmod(n, parts)
    return [q + 1] * r + [q] * (parts - r)


def earlier_candidate_ids(extra: list[Path] = ()) -> set[str]:
    """Every candidate already put to a runner: the local pilot, the wave 1 pilot, wave 1 and its variants (v2 batch files), plus `extra`."""
    paths = [PILOT20, *sorted(p for p in (ROOT / "data/batches").glob("domain_refine_events.v2.*.jsonl") if not p.name.endswith(".answers.jsonl")), *extra]
    ids: set[str] = set()
    for p in paths:
        if Path(p).exists():
            ids |= {json.loads(l)["input"]["candidate"]["id"] for l in Path(p).read_text(encoding="utf-8").splitlines()[1:] if l.strip()}
    return ids


def build_wave2(pools, cards, cards_by_id, coarse_cards, out_dir: Path, *, total=WAVE2_TASKS, batch=WAVE2_BATCH, prompt_version=dre.NEXT_WAVE_VERSION,
                wave: int = 2, balanced: bool = False, share: float | None = None) -> dict:
    """Up to `total` tasks in batches of `batch`, each weighted to the seven fields (`refine.li130_share`, arts at `refine.arts_weight`).

    The share is never diluted: when the in-field candidates run out, fewer tasks are built (the largest number whose every batch still meets the share) and the
    mix says so. Returns the field mix."""
    order = ("credential", "standard", "thin", "sector_only", "unparented", "fine_v2", "li76")
    in_pools, out_pools = [], []
    for k in order:
        flagged = [(c, li130.field_of(c, cards_by_id)) for c in pools.get(k, [])]
        in_pools.append([c for c, f in flagged if f])
        out_pools.append([c for c, f in flagged if not f])
    in_pool, out_pool = li130._round_robin(in_pools), li130._round_robin(out_pools)
    n_in_avail, n_out_avail = len(in_pool), len(out_pool)
    batches: list[list[dict]] = []
    for n in range(min(total, n_in_avail + n_out_avail), 0, -1):
        sizes = balanced_sizes(n, batch) if balanced else [batch] * (n // batch) + ([n % batch] if n % batch else [])
        try:
            batches = li130.split_weighted(in_pool, out_pool, sizes, cards_by_id, share)
            break
        except ValueError:
            continue
    out_dir.mkdir(parents=True, exist_ok=True)
    fields: dict[str, int] = {}
    outside = 0
    for name, cands in zip(wave2_names(len(batches), wave), batches):
        (out_dir / name).write_text("\n".join(dre.build_batch(cands, coarse_cards, prompt_version=prompt_version)) + "\n", encoding="utf-8")
        for c in cands:
            f = li130.field_of(c, cards_by_id)
            if f:
                fields[f] = fields.get(f, 0) + 1
            else:
                outside += 1
    n = sum(len(b) for b in batches)
    mix = {"tasks": n, "batches": len(batches), "fields": dict(sorted(fields.items())), "outside": outside,
           "in_field_left": n_in_avail - sum(fields.values()), "out_of_field_left": n_out_avail - outside,
           "eligible": n_in_avail + n_out_avail, "note": ""}
    if n < total:
        mix["note"] = (f"built {n} of {total}: only {n_in_avail} eligible candidates lie in the seven fields, and the share "
                       f"({governed('refine.li130_share')}) is not diluted to reach {total}; {n_out_avail - outside} out-of-field candidates remain")
    return mix


def batch_names() -> list[str]:
    return ["domain_refine_events.v2.pilot10.jsonl"] + [f"domain_refine_events.v2.wave1.part{i}.jsonl" for i in range(4)]


def default_prompt_version() -> int:
    """The prompt version the next wave is built on (wave 1 and its variants stay on 2)."""
    return dre.NEXT_WAVE_VERSION


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--triage", type=Path, default=ROOT / "data/library/li119/domain_network_refinement/leaf_and_draft_triage.json")
    ap.add_argument("--net-proposals", type=Path, default=ROOT / "data/library/li119/domain_network_refinement/network_parent_proposals.jsonl")
    ap.add_argument("--out-dir", type=Path, default=None,
                    help="build the LI.130 pilot (10) and wave (4 x 25) batches here (default mode)")
    ap.add_argument("--wave2-out-dir", type=Path, default=None,
                    help="build refinement wave 2 here: up to 500 tasks in 25-task batches (names ...v3.wave2.partNN.jsonl) on the next-wave prompt, "
                         "none already in the pilot or wave 1; the field mix is printed and returned")
    ap.add_argument("--wave3-out-dir", type=Path, default=None,
                    help="build refinement wave 3 here: every eligible candidate of the sourced standards pool (`standard_candidates.jsonl`, never already in an earlier "
                         "wave: pass wave 2's batch files with --exclude-batch) in near-equal parts of about 25 (names ...v3.wave3.partNN.jsonl) on the next-wave prompt")
    ap.add_argument("--check", nargs=2, metavar=("BATCH", "ANSWERS"), type=Path, default=None,
                    help="validate an answers file against its batch and exit")
    ap.add_argument("--legacy-out", dest="out", type=Path, default=None)
    ap.add_argument("--variant-of", nargs="+", type=Path, default=None, metavar="ANSWERS",
                    help="build blind second-variant batches (--variant, default 1) of the non-reject tasks of these variant 0 answers "
                         "(each beside its batch file NAME.jsonl); 4 parts into --out-dir")
    ap.add_argument("--mirror-of", nargs="+", type=Path, default=None, metavar="BATCH",
                    help="build blind variant batches (--variant, default 1) of EVERY task of these variant 0 batch files, before their answers exist")
    ap.add_argument("--variant", type=int, default=1)
    ap.add_argument("--only-disagreements", type=Path, default=None,
                    help="with --variant-of: keep only the tasks named by this promotion_disagreements.jsonl")
    ap.add_argument("--parts", type=int, default=4)
    ap.add_argument("--prompt-version", type=int, default=dre.NEXT_WAVE_VERSION,
                    help="prompt version for the new waves (default: the next-wave version; wave 1 was built on 2)")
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

    if args.check is not None:
        errs = dre.check_answers(args.check[0].read_text(encoding="utf-8").splitlines(),
                                 args.check[1].read_text(encoding="utf-8").splitlines(),
                                 coarse_ids=coarse_ids, fine_ids=fine_ids)
        flags = dre.check_flags(args.check[0].read_text(encoding="utf-8").splitlines(), args.check[1].read_text(encoding="utf-8").splitlines(), cards_by_id)
        print("\n".join(errs) or "ok")
        print("\n".join(f"flag {f}" for f in flags))  # flags never fail the check: promotion takes an alias's parents from its target
        raise SystemExit(1 if errs else 0)

    if args.wave2_out_dir is not None:
        excl = earlier_candidate_ids([p for p in args.exclude_batch])
        pools = candidate_pools(args.triage, args.net_proposals, cards, excl)
        mix = build_wave2(pools, cards, cards_by_id, coarse_cards, args.wave2_out_dir, prompt_version=args.prompt_version)
        print(json.dumps(mix, indent=1))
        return mix

    if args.wave3_out_dir is not None:
        excl = earlier_candidate_ids([p for p in args.exclude_batch])
        pools = {"standard": candidate_pools(args.triage, args.net_proposals, cards, excl).get("standard", [])}
        mix = build_wave2(pools, cards, cards_by_id, coarse_cards, args.wave3_out_dir, total=len(pools["standard"]), prompt_version=args.prompt_version, wave=3, balanced=True, share=1.0)  # the pool is in the seven fields throughout: nothing to dilute
        print(json.dumps(mix, indent=1))
        return mix

    if args.mirror_of is not None:
        out_dir = args.out_dir or ROOT / "data/batches"
        for name, lines in dre.build_variant_batches(args.mirror_of, None, args.variant, args.parts):
            (out_dir / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
            print(f"Wrote {len(lines) - 1} tasks -> {out_dir / name}")
        return

    if args.variant_of is not None:
        out_dir = args.out_dir or ROOT / "data/batches"
        out_dir.mkdir(parents=True, exist_ok=True)
        base = [p.with_name(p.name.replace(".answers.jsonl", ".jsonl")) for p in args.variant_of]
        only = None
        if args.only_disagreements is not None:
            only = {json.loads(l)["source_task_ids"][0][:-3] for l in args.only_disagreements.read_text(encoding="utf-8").splitlines() if l.strip()}
        for name, lines in dre.build_variant_batches(base, args.variant_of, args.variant, args.parts, only):
            (out_dir / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
            print(f"Wrote {len(lines) - 1} tasks -> {out_dir / name}")
        return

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

    if args.out_dir is not None or args.out is None:
        out_dir = args.out_dir or ROOT / "data/batches"
        excl = set(excl)
        if PILOT20.exists():
            for line in PILOT20.read_text(encoding="utf-8").splitlines()[1:]:
                if line.strip():
                    excl.add(json.loads(line)["input"]["candidate"]["id"])
        pools = candidate_pools(args.triage, args.net_proposals, cards, excl)
        batches = select_li130_batches(pools, cards_by_id)
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, cands in zip(batch_names(), batches):
            lines = dre.build_batch(cands, coarse_cards, prompt_version=args.prompt_version)
            (out_dir / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
            n_in = sum(li130.field_of(c, cards_by_id) is not None for c in cands)
            print(f"Wrote {len(cands)} tasks ({n_in} in the six fields) -> {out_dir / name}")
        return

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
