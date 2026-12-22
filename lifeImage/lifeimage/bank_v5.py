"""The training bank's v5 format: chains from the domain graph and the faults code can see (`data/library/bank_v5/AUDIT.md`).

The labeller names only the most specific domain per relation; `chain` adds the parents, so order and ancestry cannot be wrong."""
from __future__ import annotations

import collections
import re

RELATIONS = ("form", "content", "outcome", "setting")
AGENCIES = ("producer", "participant", "subject", "beneficiary", "affected")
STATUSES = ("occurred", "ongoing", "planned", "claimed", "denied")
LIFE_STAGES = ("birth", "childhood", "youth", "adult", "elder", "unspecified")
DECAY = 0.7  # governed: each step up the chain weighs this much of the step below
OPENING_LIMIT = 0.02  # governed: largest share of the bank that may open with the same two words
_STOP = {"and", "of", "the", "in", "for", "a", "to", "or", "study", "studies", "work", "services", "other", "related", "general"}


class Graph:
    def __init__(self, raw: dict):
        self.nodes = {n["id"]: n for n in raw["nodes"]}
        self.up: dict[str, list[tuple[str, float]]] = collections.defaultdict(list)
        for e in raw["edges"]:
            if e["rel"] == "upstream" and e["target"] in self.nodes:
                self.up[e["source"]].append((e["target"], float(e.get("weight") or 0.0)))

    def specific(self, did: str) -> bool:
        return did.startswith("f.")


def chain(did: str, graph: Graph) -> list[tuple[str, float]]:
    """The domain, then its parents level by level (strongest first), each level weighing less."""
    out, seen, level, w = [(did, 1.0)], {did}, [did], 1.0
    while level:
        parents = sorted((p for d in level for p in graph.up.get(d, [])), key=lambda p: (-p[1], p[0]))
        level = []
        for p, share in parents:
            if p not in seen:
                seen.add(p)
                level.append(p)
                out.append((p, round(w * DECAY * max(share, 0.05), 6)))
        w *= DECAY
    for i in range(1, len(out)):  # level order stands; a weight never rises along the chain
        out[i] = (out[i][0], min(out[i][1], out[i - 1][1]))
    return out


def lint_entry(e: dict, graph: Graph) -> list[str]:
    faults: list[str] = []
    if e.get("life_stage") not in LIFE_STAGES:
        faults.append("life_stage")
    mine = 0
    for a in e.get("acts") or []:
        if a.get("span") not in e["statement"]:
            faults.append("span")
        if a.get("status") not in STATUSES:
            faults.append("status")
        named = [d for r in RELATIONS for d in (a.get("relations") or {}).get(r, [])]
        if a.get("actor") != "focus":
            if named:
                faults.append("other_credited")
            continue
        mine += 1
        if a.get("agency") not in AGENCIES:
            faults.append("agency")
        if any(d not in graph.nodes for d in named):
            faults.append("domain")
        elif not named:
            faults.append("no_domain")
        elif not any(graph.specific(d) for d in named) and not a.get("no_leaf_fits"):
            faults.append("coarse_only")
        if a.get("relations", {}).get("outcome") and not a.get("outcome_text"):
            faults.append("outcome_unstated")
    if not mine:
        faults.append("no_act")
    return faults


def _words(s: str) -> list[str]:
    return re.findall(r"[a-z]+", s.lower())


def lint_bank(rows: list[dict]) -> dict:
    """Faults only the whole set shows: repeats, templated openings, statements that name their own domain."""
    openings: collections.Counter = collections.Counter()
    leaf_named = []
    for r in rows:
        w = _words(r["statement"])
        openings[" ".join(w[:2])] += 1
        stems = {x[:6] for x in _words(r.get("leaf_label") or "") if x not in _STOP and len(x) > 4}
        if stems & {x[:6] for x in w}:
            leaf_named.append(r["id"])
    numbered: dict[str, list[str]] = collections.defaultdict(list)
    for r in rows:
        numbered[r["statement"].strip().lower()].append(r["id"])
    limit = max(3, int(OPENING_LIMIT * len(rows)))
    return {"n": len(rows), "duplicates": [v for v in numbered.values() if len(v) > 1], "openings_over_limit": {k: n for k, n in openings.items() if n > limit}, "leaf_named": leaf_named}
