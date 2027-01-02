#!/usr/bin/env python3
"""Applies the mechanical fixes of the LI.146 fault checks to bank files and queues what needs judgment.

Mechanical: drop a fragment act with no relations (never a row's last act), remove a degree read from a role, set the outcome
strength where the verb fixes it. Everything else goes to `relabel_queue.jsonl`, rewritten from the bank's current state, so a
second run changes nothing and leaves the queue the same. Domains are never relabelled here."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lifeimage import li146_extractor as ext
from lifeimage import li146_fault_checks as fc
from lifeimage import li146_sense
from lifeimage import li146_step1_parse as step1

QUEUE = Path(__file__).resolve().parents[1] / "data/library/li146/relabel_queue.jsonl"
REASONS = {
    "fragment_act": "the words state no deed; drop, or widen the span to the deed",
    "result_without_outcome": "the words state a result; add its outcome domain and text, or confirm there is none",
    "act_of_another": "the subject is not the focus; make it actor other, or confirm the focus did it",
    "role_outcome_unstated": "a role with no completion: its outcome is not stated in the words",
    "sense_suspect": "the domain sits far from the words; confirm the sense or replace it",
}


def apply_row(row: dict[str, Any], sense: Any | None, counts: Counter[str]) -> list[dict[str, Any]]:
    """Fixes one row in place and returns its queue entries (act indices are those after the drops)."""
    focus = str(row.get("focus") or "").strip()
    acts = row.get("acts") or []
    kept: list[dict[str, Any]] = []
    for i, act in enumerate(acts):
        if fc.is_fragment(act) and not fc._placed(act) and (kept or i + 1 < len(acts)):
            counts["acts_dropped"] += 1
            continue
        if fc.is_role_as_credential(act):
            del act["credential"]
            counts["credentials_removed"] += 1
        if fc.fix_result_strength(act):
            counts["strength_set"] += 1
        kept.append(act)
    row["acts"] = kept
    queue = []
    for i, act in enumerate(kept):
        found = fc.flags(act, focus)
        # a strength with no outcome domain (set here from the verb) still needs the domain
        if "result_without_outcome" not in found and fc.is_result_without_outcome({**act, "outcome_strength": None}) \
                and act.get("outcome_strength") == "strong" and not act.get("outcome_text") and not act.get("credential"):
            found.append("result_without_outcome")
        stated = str(act.get("outcome_text") or "")
        if stated and stated not in str(row.get("text") or "") and fc.role_without_completion(str(act.get("span") or "")):
            found.append("role_outcome_unstated")
        found = [(c, REASONS[c]) for c in found]
        for f in (sense.flags(act) if sense is not None else []):
            found.append(("sense_suspect", f"{REASONS['sense_suspect']}: {f['slot']} {f['domain']} cos {f['cos']} rank {f['rank']}"))
        queue += [{"row_id": row.get("id"), "act_index": i, "category": c, "span": act.get("span"), "reason": why}
                  for c, why in found]
    return queue


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--graph", type=Path, default=ext.DEFAULT_GRAPH_PATH)
    ap.add_argument("--queue", type=Path, default=QUEUE)
    ap.add_argument("--apply", action="store_true", help="Write the files and the queue (default: report only)")
    ap.add_argument("--no-sense", action="store_true")
    args = ap.parse_args(argv)
    for f in args.files:
        step1.guard_not_sealed_test(f)
    sense = None
    if not args.no_sense:
        # no degraded run here: a queue rewritten without the sense check would lose its entries
        sense = li146_sense.SenseScorer(step1.load_domain_graph(args.graph))
    counts: Counter[str] = Counter()
    queue: list[dict[str, Any]] = []
    for path in args.files:
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        if sense is not None:
            sense.prime(rows)
        before = json.dumps(rows, sort_keys=True)
        for row in rows:
            queue += apply_row(row, sense, counts)
        if args.apply and json.dumps(rows, sort_keys=True) != before:
            path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    if args.apply:
        args.queue.write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in queue), encoding="utf-8")
    print(json.dumps({**counts, "queue": dict(Counter(q["category"] for q in queue))}, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
