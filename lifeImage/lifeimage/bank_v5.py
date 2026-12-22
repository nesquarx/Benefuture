"""The training bank's v5 format: chains from the domain graph and the faults code can see (`data/library/bank_v5/AUDIT.md`).

The labeller names only the most specific domain per relation; `chain` adds the parents, so order and ancestry cannot be wrong."""
from __future__ import annotations

import collections
import hashlib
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
        if a.get("verb") and not _said(a["verb"], e["statement"]):
            faults.append("verb_unstated")
        if re.match(r"\s*(to|in order to|so that)\s", a.get("span") or "", re.I):
            faults.append("purpose_as_act")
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


_IRREGULAR = {"took": "take", "taught": "teach", "made": "make", "went": "go", "gave": "give", "got": "get", "held": "hold", "found": "find", "built": "build", "wrote": "write",
              "ran": "run", "sat": "sit", "won": "win", "lost": "lose", "broke": "break", "fell": "fall", "bought": "buy", "sold": "sell", "kept": "keep", "led": "lead", "grew": "grow",
              "began": "begin", "drew": "draw", "sang": "sing", "swam": "swim", "drove": "drive", "flew": "fly", "spoke": "speak", "chose": "choose", "wore": "wear", "left": "leave",
              "met": "meet", "paid": "pay", "told": "tell", "said": "say", "saw": "see", "came": "come", "became": "become", "sent": "send", "spent": "spend", "stood": "stand",
              "understood": "understand", "brought": "bring", "caught": "catch", "thought": "think", "fought": "fight", "sought": "seek", "slept": "sleep", "felt": "feel", "read": "read"}


def _said(verb: str, statement: str) -> bool:
    """Whether the statement holds the verb, in any inflection."""
    w = _words(statement)
    forms = {x for x in w} | {_IRREGULAR.get(x, x) for x in w}
    head = _words(verb)[:1]
    if not head:
        return False
    v = _IRREGULAR.get(head[0], head[0])
    stem = v[: max(3, len(v) - 2)]
    return v in forms or any(x.startswith(stem) for x in forms)


_PICKS = {"voice": (("I", 60), ("name", 40)), "agency": (("did it", 50), ("took part in it", 20), ("it happened to them", 15), ("received or gained something", 15)),
          "status": (("it happened", 62), ("it is still going on", 12), ("it is only planned", 10), ("someone claims it, unconfirmed", 8), ("they did not do it or it did not happen", 8)),
          "life_stage": (("childhood", 10), ("youth", 12), ("adult", 63), ("elder", 15)), "opening": (("start with the person", 30), ("start with when it happened", 25),
          ("start with the circumstance that led to it", 25), ("start with the thing involved", 20)), "length": (("8 to 14 words", 35), ("15 to 22 words", 45), ("23 to 32 words", 20))}
_SHARES = {"purpose": 12, "place": 10, "other_actor": 15}  # governed: percent of statements that carry a purpose, a place, another's act


def _roll(*key) -> int:
    return int.from_bytes(hashlib.sha256("|".join(map(str, key)).encode()).digest()[:8], "big")


def spec(leaf: str, k: int) -> dict:
    """What the writer is told to vary, fixed by code so the bank's balance does not rest on the model's habits."""
    out = {}
    for field, options in _PICKS.items():
        x = _roll(leaf, k, field) % sum(w for _, w in options)
        for value, w in options:
            if x < w:
                out[field] = value
                break
            x -= w
    out.update({f: _roll(leaf, k, f) % 100 < p for f, p in _SHARES.items()})
    return out


def _stems(label: str) -> set[str]:
    return {x[:6] for x in _words(label) if x not in _STOP and len(x) > 4}


def lint_statement(statement: str, spec_: dict, label: str) -> list[str]:
    faults = []
    if _stems(label) & {x[:6] for x in _words(statement)}:
        faults.append("names_domain")
    if not spec_.get("purpose") and re.search(r"\b(in order to|so that|so as to)\b|\bto (?!the\b|a\b|an\b|my\b|our\b|his\b|her\b|their\b)[a-z]+ (the|a|an|my|our|their|his|her)\b", statement, re.I):
        faults.append("purpose")
    if re.search(r"\bthe (same|resulting|aforementioned)\b|\bsuch (a|an)? ?[a-z]+s\b", statement, re.I):
        faults.append("needs_context")
    if not 8 <= len(statement.split()) <= 34:
        faults.append("length")
    return faults


class Shortlist:
    """Candidate domains for a statement: the nearest by words, plus the seed's family so that it is always on offer, listed by id so that nothing marks the seed."""

    def __init__(self, graph: Graph, fine: int = 25, coarse: int = 10):
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.graph, self.n = graph, {"f.": fine, "c.": coarse}
        self.ids = sorted(graph.nodes)
        docs = [" ".join([str(graph.nodes[i].get("label") or ""), str(graph.nodes[i].get("description") or ""), " ".join(x if isinstance(x, str) else str(x.get("text") or "") for x in graph.nodes[i].get("aliases") or [])]) for i in self.ids]
        self.vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(4, 5), sublinear_tf=True)
        self.matrix = self.vec.fit_transform(docs)
        self.children: dict[str, list[str]] = collections.defaultdict(list)
        for child, parents in graph.up.items():
            for p, _ in parents:
                self.children[p].append(child)

    def candidates(self, statement: str, seed: str) -> list[dict]:
        score = (self.matrix @ self.vec.transform([statement]).T).toarray().ravel()
        order = sorted(range(len(self.ids)), key=lambda j: (-score[j], self.ids[j]))
        picked = {seed} | {p for p, _ in self.graph.up.get(seed, [])}
        siblings = sorted({c for p, _ in self.graph.up.get(seed, []) for c in self.children[p] if c != seed}, key=lambda c: _roll(seed, c))
        picked |= set(siblings[:8])
        for prefix, n in self.n.items():
            picked |= set([self.ids[j] for j in order if self.ids[j].startswith(prefix)][:n])
        out = []
        for i in sorted(picked):
            d = str(self.graph.nodes[i].get("description") or "")
            out.append({"id": i, "name": self.graph.nodes[i].get("label"), **({"about": d} if len(d.split()) > 3 else {})})
        return out
