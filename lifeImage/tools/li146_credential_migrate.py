#!/usr/bin/env python3
"""LI.146(e) migration: credentials leave the domain slots of bank acts and become `credential` entries on the act.

A credential-like node (classified level, test, licence or status in `credential_node_map.jsonl`) placed in an act's relations is
removed there and, where the credential bank has its record, attached as `credential` {record, patch, scores, score_source,
migrated_from}. A degree named in the act's span or outcome with no node is matched by its words. Scores are never invented: a
scorecard migrates as `assumed_min_pass` (author: withholding a score gains nothing). What has no record yet stays and is listed.

Usage: li146_credential_migrate.py [--apply] FILE.jsonl ...  (without --apply: report only)"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import li146_credential_attach as attach  # noqa: E402
from tools import li146_bank_build as bb  # noqa: E402

def migrate_act(act: dict, not_domains=None, bank=None, entity_kind=None) -> str:
    return attach.attach_credential(act, entity_kind)


def run(paths: list[Path], apply: bool) -> dict:
    not_domains, bank, _ = attach.credential_context()
    tally: collections.Counter = collections.Counter()
    gaps: collections.Counter = collections.Counter()
    for p in paths:
        rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        for r in rows:
            for a in r.get("acts") or []:
                how = migrate_act(a, not_domains, bank, r.get("entity_kind"))
                if how:
                    tally[how] += 1
                if how == "no_record":
                    for d in [d for s in (a.get("relations") or {}).values() for d in s or [] if d in not_domains] or ["words"]:
                        gaps[d] += 1
        if apply:
            p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return {"tally": dict(tally), "no_record_yet": dict(gaps.most_common())}


if __name__ == "__main__":
    args = sys.argv[1:]
    print(json.dumps(run([Path(a) for a in args if a != "--apply"], "--apply" in args), indent=1))
