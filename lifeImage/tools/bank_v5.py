#!/usr/bin/env python3
"""Report the faults code can see in a training bank; with --strict, exit 1 if any remain. Usage: bank_v5.py lint <bank.jsonl> [--strict]"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lifeimage import bank_v5 as b  # noqa: E402


def report(path: Path) -> dict:
    graph = b.Graph(json.loads((ROOT / "data/library/local_loop/bf_domain_graph_v1.json").read_text(encoding="utf-8")))
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    for r in rows:
        did = r.get("leaf_id") or r.get("domain_id")
        r.setdefault("leaf_label", (graph.nodes.get(did) or {}).get("label"))
    rep = b.lint_bank(rows)
    faults: collections.Counter = collections.Counter()
    if rows and "acts" in rows[0]:
        for r in rows:
            faults.update(set(b.lint_entry(r, graph)))
    rep["entry_faults"] = dict(faults)
    return rep


def main(argv: list[str]) -> int:
    rep = report(Path(argv[1]))
    bad = bool(rep["duplicates"] or rep["openings_over_limit"] or rep["entry_faults"])
    print(json.dumps({**rep, "duplicates": len(rep["duplicates"]), "leaf_named": len(rep["leaf_named"])}, indent=1, sort_keys=True))
    return 1 if bad and "--strict" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
