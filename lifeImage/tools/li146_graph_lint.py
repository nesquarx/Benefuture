#!/usr/bin/env python3
"""LI.146 domain graph lint: count the fault kinds the spot checks found (COORDINATION.md, 2026-12-23), so each fix is measured.

Usage: li146_graph_lint.py GRAPH.json [--max N] -> counts per kind and example ids; exit 1 if any kind exceeds --max (default 0).
Kinds code cannot see (a rename that changed the sense, a generic or wrong Wikipedia article, an implausible parent, an object rather than an activity) need a model or human review."""
from __future__ import annotations

import collections
import json
import re
import sys

_WORDS = re.compile(r"[a-z]{4,}")
_STOP = {"with", "from", "that", "this", "their", "other", "related", "general", "studies", "study", "work", "practice", "activities", "activity"}
RULES = {
    "metadata": re.compile(r"ATUS \d{4}|(?:second|third)-tier activity category|seen in public records|cached answer|\bQ\d{4,}\b"),
    "classification_text": re.compile(r"^R&D\b|non-durable goods|\bn\.e\.c\.|Executive and legislative organs"),
    "journal": re.compile(r"\b(peer-reviewed|scientific journal|academic journal)\b", re.I),
    "wiki_residue": re.compile(r"\(\s*[;,]?\s*\)|/ˈ|\(listen\)"),
    "ontology_jargon": re.compile(r"located_in|has_material_basis|material basis in|anatomical entity"),
}
_PERSON = re.compile(r"\b(workers|operators|clerks|technicians|assistants|professionals|labourers|supervisors|officials)\b", re.I)  # plural: a group of people; singular forms qualify activities ("professional photography")


def _words(s: str) -> set[str]:
    return {w for w in _WORDS.findall(s.lower()) if w not in _STOP}


def lint(graph: dict) -> dict:
    nodes = graph["nodes"]
    has_parent = {e["source"] for e in graph["edges"] if e.get("rel") == "upstream"}
    found: dict[str, list[str]] = collections.defaultdict(list)
    aliases: dict[str, set[str]] = collections.defaultdict(set)
    for n in nodes:
        i, label, desc = n["id"], str(n.get("label") or ""), str(n.get("description") or "").strip()
        for a in n.get("aliases") or []:
            t = str(a.get("text") if isinstance(a, dict) else a).strip()
            t = t if re.fullmatch(r"[A-Z0-9&.-]{2,8}s?", t) else t.lower()  # abbreviations keep their case: ACT is not act
            if t:
                aliases[t].add(i)
        if not i.startswith("f."):
            continue
        for kind, rx in RULES.items():
            if rx.search(desc) and not (kind == "journal" and "journal" in label.lower()):
                found[kind].append(i)
        if len(desc.split()) <= 3:
            found["short"].append(i)
            if desc.lower() == label.lower():
                found["repeats_label"].append(i)
            elif not (_words(desc) & _words(label)):
                found["fragment"].append(i)
        if "Tasks performed usually include" in desc and not desc.endswith("."):
            found["cut_off"].append(i)
        if _PERSON.search(label):
            found["person_noun_label"].append(i)
        if re.fullmatch(r"[A-Z0-9&.-]{2,8}s?", label.strip()):
            found["abbreviation_label"].append(i)
        if i not in has_parent:
            found["no_parent"].append(i)
    for ids in aliases.values():
        if len(ids) > 1:
            found["shared_alias"] += sorted(ids)
    found = {k: sorted(set(v)) for k, v in found.items()}
    return {"counts": {k: len(v) for k, v in sorted(found.items())}, "examples": {k: v[:8] for k, v in sorted(found.items())}}


def main(argv: list[str]) -> int:
    rep = lint(json.loads(open(argv[0], encoding="utf-8").read()))
    print(json.dumps(rep, indent=1))
    limit = int(argv[argv.index("--max") + 1]) if "--max" in argv else 0
    return 1 if any(n > limit for n in rep["counts"].values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
