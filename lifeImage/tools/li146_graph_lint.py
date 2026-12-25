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
    "taxonomy_header": re.compile(
        r",\s*level completed|with access to (?:upper secondary|tertiary)|cultural statistics domain"
        r"|or equivalent level,\s*academic|\(field of research and development\)|The focus of this group is on",
        re.I,
    ),
    "wiki_homonym": re.compile(
        r"\b(?:sitcom|television series|television season|TV series|American film|British film"
        r"|album by|song by|video game developed|is a fictional character|An academic discipline or academic field"
        r"|is a word with two different senses)\b",
        re.I,
    ),
}
_PERSON = re.compile(r"\b(workers|operators|clerks|technicians|assistants|professionals|labourers|supervisors|officials)\b", re.I)  # plural: a group of people; singular forms qualify activities ("professional photography")
ABBREVIATION = re.compile(r"[A-Z0-9&.-]{2,8}s?")  # an abbreviation keeps its case: ACT is not act
_SURVEY_LABEL_JARGON = re.compile(
    r"\b(?:nonhh|hh)\b|\(as a (?:primary|secondary) activity\)|\(by self\)|\(not done by self\)"
    r"|\(other than sports\)|\(except [^)]+\)|\bMaint\.\s*&",
    re.I,
)
_DANGLING_STOPWORD = re.compile(
    r"\b(?:and|or|the|a|an|of|for|with|by|from|that|which|is|are)\.\s*$",
    re.I,
)
_ETYM_PRON_ARTIFACT = re.compile(r"\(\s*[A-Z]{2,}-[a-z]+|\(\s*;\s*from\s")
_SURVEY_DESC_OR_ALIAS_JARGON = re.compile(
    r"\b(?:nonhh|hh)\b|\(except [^)]+\)|\(to or from\)"
    r"|Oxford English Dictionary defines|Merriam-Webster defines|\[\.\.\.\]",
    re.I,
)
_JUNK_ALIAS_EXACT = frozenset({"hw", "bt", "id", "ms", "pr"})


def _words(s: str) -> set[str]:
    return {w for w in _WORDS.findall(s.lower()) if w not in _STOP}


def _has_junk_alias(alias: str) -> bool:
    t = alias.strip()
    if not t:
        return True
    if t.lower() in _JUNK_ALIAS_EXACT:
        return True
    # Flag emoji / non-alphanumeric symbol aliases
    if not any(ch.isalnum() for ch in t):
        return True
    return False


def lint(graph: dict) -> dict:
    nodes = graph["nodes"]
    by_id = {n["id"]: n for n in nodes}
    has_parent = {e["source"] for e in graph["edges"] if e.get("rel") == "upstream"}
    parent_ids: dict[str, set[str]] = collections.defaultdict(set)
    parent_labels: dict[str, set[str]] = collections.defaultdict(set)
    for e in graph["edges"]:
        if e.get("rel") == "upstream" and e.get("target") in by_id:
            parent_ids[e["source"]].add(e["target"])
            pl = str(by_id[e["target"]].get("label") or "").strip().lower()
            if pl:
                parent_labels[e["source"]].add(pl)
    found: dict[str, list[str]] = collections.defaultdict(list)
    aliases: dict[str, set[str]] = collections.defaultdict(set)
    for n in nodes:
        i, label, desc = n["id"], str(n.get("label") or ""), str(n.get("description") or "").strip()
        for a in n.get("aliases") or []:
            t = str(a.get("text") if isinstance(a, dict) else a).strip()
            if t:
                aliases[t if ABBREVIATION.fullmatch(t) else t.lower()].add(i)
            if i.startswith("f.") and _has_junk_alias(t):
                found["junk_alias"].append(i)
            if i.startswith("f.") and t and t.lower() == label.strip().lower():
                found["self_dup_alias"].append(i)
            if i.startswith("f.") and _SURVEY_DESC_OR_ALIAS_JARGON.search(t):
                found["survey_desc_or_alias_jargon"].append(i)
        if not i.startswith("f."):
            continue
        for kind, rx in RULES.items():
            if rx.search(desc) and not (kind == "journal" and "journal" in label.lower()):
                found[kind].append(i)
        if _SURVEY_DESC_OR_ALIAS_JARGON.search(desc):
            found["survey_desc_or_alias_jargon"].append(i)
        if desc and desc.lower() == label.lower():
            found["repeats_label"].append(i)
        if desc and desc.lower() in parent_labels.get(i, ()):
            found["parent_label_echo"].append(i)
        if len(desc.split()) <= 3:
            found["short"].append(i)
            if desc.lower() != label.lower() and not (_words(desc) & _words(label)):
                found["fragment"].append(i)
        if "Tasks performed usually include" in desc and not desc.endswith("."):
            found["cut_off"].append(i)
        if (len(desc) >= 150 and not desc.endswith((".", "!", "?"))) or _DANGLING_STOPWORD.search(desc):
            found["dangling_cutoff"].append(i)
        if desc.count("(") > desc.count(")"):
            found["unclosed_paren_desc"].append(i)
        if "without direct access to tertiary" in desc.lower() and "c.higher_education" in parent_ids.get(i, ()):
            found["higher_ed_contradiction"].append(i)
        if _ETYM_PRON_ARTIFACT.search(desc) or (
            re.search(r"['\"][^'\"]+['\"]\)", desc) and "(" not in desc[: desc.find(")")]
        ):
            found["etym_pron_artifact"].append(i)
        if _PERSON.search(label):
            found["person_noun_label"].append(i)
        if _SURVEY_LABEL_JARGON.search(label):
            found["survey_label_jargon"].append(i)
        if ABBREVIATION.fullmatch(label.strip()):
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
