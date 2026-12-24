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
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import credentials as creds  # noqa: E402
from tools import li146_bank_build as bb  # noqa: E402

NODE_TO_RECORD = {
    "f.bachelor_s_degree": "cred.isced.6_bachelors",
    "f.academic_bachelor_s_degree_programmes": "cred.isced.6_bachelors",
    "f.professional_bachelor_s_degree_programme": "cred.isced.6_bachelors",
    "f.three_to_four_year_first_degree": "cred.isced.6_bachelors",
    "f.fine_arts_design_and_performing_arts_deg": "cred.isced.6_bachelors",
    "f.master_s_degree": "cred.isced.7_masters",
    "f.academic_master_s_level_study": "cred.isced.7_masters",
    "f.professional_master_s_level_study": "cred.isced.7_masters",
    "f.long_first_degree_of_over_four_years": "cred.isced.7_masters",
    "f.doctorate": "cred.isced.8_doctorate",
    "f.upper_secondary_general_education_completion": "cred.isced.3_upper_secondary",
    "f.lower_secondary_general_education_completion": "cred.isced.2_lower_secondary",
    "f.medical_licence_to_practise": "cred.prof.medical_licence",
    "f.sat": "cred.sat.total",
    "f.act": "cred.act.composite_30_plus",
}
WORDS_TO_RECORD = [
    (re.compile(r"\b(ph\.?\s?d|doctorate|doctoral degree|d\.phil)\b", re.I), "cred.isced.8_doctorate"),
    (re.compile(r"\b(master'?s|m\.?a\.|m\.?sc|mba|m\.?phil)\b", re.I), "cred.isced.7_masters"),
    (re.compile(r"\b(bachelor'?s?|b\.?a\.|b\.?sc|undergraduate degree)\b", re.I), "cred.isced.6_bachelors"),
    (re.compile(r"\b(high school diploma|secondary school certificate)\b", re.I), "cred.isced.3_upper_secondary"),
]


def migrate_act(act: dict, not_domains: set[str], bank: dict) -> str:
    """Returns what happened: 'moved', 'matched', 'no_record', or ''."""
    if isinstance(act.get("credential"), dict) or act.get("actor") != "focus":
        return ""
    rels = act.get("relations") or {}
    found = [d for slot in list(rels) for d in (rels.get(slot) or []) if d in not_domains]
    record = next((NODE_TO_RECORD[d] for d in found if d in NODE_TO_RECORD), None)
    how = "moved"
    if record is None and found:
        return "no_record"
    if record is None:
        said = f"{act.get('span') or ''} {act.get('outcome_text') or ''}"
        if act.get("status") not in ("occurred", "claimed") or not bb._CRED_WORD_RX.search(said):
            return ""
        record = next((r for rx, r in WORDS_TO_RECORD if rx.search(said)), None)
        if record is None:
            return "no_record"
        how = "matched"
    for slot in list(rels):
        rels[slot] = [d for d in (rels.get(slot) or []) if d not in found or d not in NODE_TO_RECORD]
    scored = bank[record].get("kind") in creds.SCORECARD_KINDS
    act["credential"] = {"record": record, "patch": None, "scores": None,
                         "score_source": "assumed_min_pass" if scored else None,
                         "migrated_from": [d for d in found if d in NODE_TO_RECORD] or "words"}
    if not any(rels.get(s) for s in rels):
        act["no_leaf_fits"] = True
    return how


def run(paths: list[Path], apply: bool) -> dict:
    not_domains, bank, _ = bb._credential_context()
    assert all(r in bank for r in NODE_TO_RECORD.values()), "a mapped record is missing from the credential bank"
    tally: collections.Counter = collections.Counter()
    gaps: collections.Counter = collections.Counter()
    for p in paths:
        rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        for r in rows:
            for a in r.get("acts") or []:
                how = migrate_act(a, not_domains, bank)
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
