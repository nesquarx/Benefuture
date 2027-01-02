#!/usr/bin/env python3
"""Applies the mechanical fixes of the LI.146 fault checks to bank files and queues what needs judgment.

Mechanical: drop a fragment act with no relations or a question (never a row's last act), then `fault_checks.fix_act`
(agency of receipts and injuries, status of claims, verbatim outcome words, `s.` nodes, honours into the outcome slot, role
degrees, outcome strength). Everything else goes to `relabel_queue.jsonl`, rewritten from the bank's current state, so a
second run changes nothing and leaves the queue the same; entries a rerun cannot find again (a cleared outcome text, and the
sense flags under `--no-sense`) are kept while their act exists. No domain is chosen or changed here."""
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
    "sense_suspect": "the domain sits far from the words; confirm the sense or replace it",
    "top_level_node": "a section node is placed with nothing finer; place the domain meant",
    "question_span": "a question or prompt is a row's only act; drop the row or widen the span to a deed",
    "opinion_act": "a held opinion, placed by its topic; confirm the domains or empty them",
    "invitation_not_done": "asked or invited; confirm whether it was done (status now planned)",
    "passive_learner": "the focus learned; place the subject learned rather than teaching",
    "empty_focus_act": "a focus act with no domain; place it fine to coarse, or propose a new domain",
    "outcome_slot_missing": "a result is stated; add its outcome domain, or confirm there is none",
    "honour_misplaced": "an honour confers no skill; confirm or remove the skill or topic domain",
    "outcome_text_not_in_text": "the outcome words were not the text's; quote the words that state the result",
}
_DERIVED = tuple(c for c in REASONS if c not in ("sense_suspect", "outcome_text_not_in_text"))


def apply_row(row: dict[str, Any], sense: Any | None, counts: Counter[str],
              parents: dict[str, set[str]] | None = None) -> list[dict[str, Any]]:
    """Fixes one row in place and returns its queue entries (act indices are those after the drops)."""
    focus = str(row.get("focus") or "").strip()
    text = str(row.get("text") or "")
    acts = row.get("acts") or []
    kept: list[dict[str, Any]] = []
    for i, act in enumerate(acts):
        why = fc.droppable(act, text)
        if why and (kept or i + 1 < len(acts)):
            counts["acts_dropped"] += 1
            counts[f"dropped_{why}"] += 1
            continue
        kept.append(act)
    row["acts"] = kept
    queue = []
    for i, act in enumerate(kept):
        said = str(act.get("outcome_text") or "")
        done = fc.fix_act(act, text, parents)
        counts.update(done)
        found = fc.review(act, focus, text)
        # a strength with no outcome domain (set here from the verb) still needs the domain
        if "result_without_outcome" not in found and fc.is_result_without_outcome({**act, "outcome_strength": None}) \
                and act.get("outcome_strength") == "strong" and not act.get("outcome_text") and not act.get("credential"):
            found.append("result_without_outcome")
        found = [(c, REASONS[c]) for c in found]
        if "outcome_text_cleared" in done:
            found.append(("outcome_text_not_in_text", f"{REASONS['outcome_text_not_in_text']}; was: {said}"))
        for f in (sense.flags(act) if sense is not None else []):
            found.append(("sense_suspect", f"{REASONS['sense_suspect']}: {f['slot']} {f['domain']} cos {f['cos']} rank {f['rank']}"))
        queue += [{"row_id": row.get("id"), "act_index": i, "category": c, "span": act.get("span"), "reason": why}
                  for c, why in found]
    return queue


def carried(old: list[dict[str, Any]], rows: list[dict[str, Any]], categories: set[str],
            have: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Old entries of categories this run cannot find again, moved to their act's present index; gone acts drop out."""
    at: dict[tuple[Any, Any], list[int]] = {}
    for r in rows:
        for i, a in enumerate(r.get("acts") or []):
            at.setdefault((r.get("id"), a.get("span")), []).append(i)
    seen = {(q["row_id"], q["span"], q["category"], q["reason"]) for q in have}
    out = []
    for q in old:
        here = at.get((q["row_id"], q["span"]))
        if q["category"] in categories and here and (q["row_id"], q["span"], q["category"], q["reason"]) not in seen:
            # two acts may share a span: keep the entry's own act where it still carries it
            out.append({**q, "act_index": q["act_index"] if q["act_index"] in here else here[0]})
    return out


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
    graph = step1.load_domain_graph(args.graph if args.graph.exists() else ext.DEFAULT_FALLBACK_GRAPH)
    parents = fc.graph_parents(graph)
    # no degraded run here: a scorer that fails to load stops the run rather than dropping its entries
    sense = None if args.no_sense else li146_sense.SenseScorer(graph)
    counts: Counter[str] = Counter()
    queue: list[dict[str, Any]] = []
    every: list[dict[str, Any]] = []
    for path in args.files:
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        if sense is not None:
            sense.prime(rows)
        before = json.dumps(rows, sort_keys=True)
        for row in rows:
            queue += apply_row(row, sense, counts, parents)
        every += rows
        if args.apply and json.dumps(rows, sort_keys=True) != before:
            path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    old = [json.loads(x) for x in args.queue.read_text(encoding="utf-8").splitlines() if x.strip()] if args.queue.exists() else []
    queue += carried(old, every, {"outcome_text_not_in_text"} | ({"sense_suspect"} if sense is None else set()), queue)
    if args.apply:
        args.queue.write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in queue), encoding="utf-8")
    print(json.dumps({**counts, "queue": dict(Counter(q["category"] for q in queue))}, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
