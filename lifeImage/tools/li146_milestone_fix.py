#!/usr/bin/env python3
"""LI.146 milestone review (2026-12-27): the mechanical fixes to the training bank. No domain is relabelled.

- A paragraph labelled twice for one being is kept once: the original batch row over a multi-subject row, the Neon-checked
  row over the extractor's draft in `bank_li146.jsonl`. Identical rows are dropped; other rows sharing an id get distinct ids.
- Reference-list entries are not acts: they are removed, and a row left with no act is dropped.
- A focus act of graduating or receiving a credential labelled `producer` becomes `beneficiary`.

Credentials are then attached by `li146_credential_migrate.py`.
Usage: li146_milestone_fix.py [--apply] FILE.jsonl ...  (without --apply: report only)"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import li146_bank_build as bb  # noqa: E402


def _keep_rank(path: Path) -> int:
    """Lower is kept first."""
    if "multisubject" in path.name:
        return 2
    return 1 if path.name == "bank_li146.jsonl" else 0


def fix_corpus(paths: list[Path], apply: bool = False) -> dict[str, Any]:
    for p in paths:
        bb.guard_not_sealed_test(p)
    data = {p: [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] for p in paths}
    tally: collections.Counter[str] = collections.Counter()
    dropped: list[str] = []
    seen: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    ids: set[str] = set()
    for p in sorted(paths, key=_keep_rank):
        kept = []
        for row in data[p]:
            where = f"{p.name}:{row.get('id')}"
            text = str(row.get("text") or "").strip()
            acts = row.get("acts") or []
            left = [a for a in acts if not (bb.is_reference_entry(a.get("span")) or bb.is_reference_entry(text))]
            tally["bibliography_acts"] += len(acts) - len(left)
            if acts and not left:
                tally["bibliography_rows"] += 1
                dropped.append(f"{where} (reference entry)")
                continue
            if any(bb.same_focus_row(row, other) for other in seen[text]):
                tally["repeat_rows"] += 1
                tally["repeat_acts"] += len(acts)
                dropped.append(f"{where} (same being as an earlier row)")
                continue
            row["acts"] = left
            for a in left:
                if bb.is_graduate_as_producer(a):
                    a["agency"] = "beneficiary"
                    tally["agency_fixed"] += 1
            rid, n = str(row.get("id") or ""), 1
            while rid in ids:
                n += 1
                rid = f"{row.get('id')}.{n}"
            if n > 1:
                row["id"] = rid
                tally["renamed_ids"] += 1
            ids.add(rid)
            seen[text].append(row)
            kept.append(row)
        if apply and kept != [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]:
            p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8")
    return {"tally": dict(tally), "dropped": dropped}


if __name__ == "__main__":
    args = sys.argv[1:]
    print(json.dumps(fix_corpus([Path(a) for a in args if a != "--apply"], "--apply" in args), indent=1, ensure_ascii=False))
