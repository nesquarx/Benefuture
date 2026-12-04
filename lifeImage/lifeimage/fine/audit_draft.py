"""The proposed v2 draft and the v0 -> v2 migration table of the fine audit (LI.84). v0 is never touched: a removal is a migration row with its reason, and
every v0 id has exactly one row (`keep`, `pruned` or `merged_into`).

Applied mechanically: prunes (a class rule with no life-event support), merges of fine domains with identical label words, parents resolved from strong evidence,
house-style labels (the old label stays as an alias when it differs by more than case). Left pending (the card stays in the draft, flagged in its `audit` key): every
borderline item, until the runners' verdicts are ingested (`apply_audit(..., decisions)`). Decision keys are `(kind, domain)` for prune and reparent, `("merge", "a|b")` for a pair.
"""
import json
from collections import defaultdict

from .audit import label_v2

CLASS_OF_PRUNE = ("historical", "fictional", "honorific", "title", "meta", "irrelevant")


def _alias_texts(card):
    return [a["text"] if isinstance(a, dict) else a for a in card.get("aliases", [])]


def _link_upstream(card, field):
    """Links with `field` as the single upstream (weight 1): an upstream to a sector is replaced, overlap links stay."""
    return [{"id": field, "rel": "upstream", "weight": 1.0}] + [l for l in card["links"] if l["rel"] == "overlap" and l["id"] != field]


def _add_alias(card, text):
    low = {a.lower() for a in _alias_texts(card)} | {card["label"].lower()}
    if text.lower() not in low:
        card["aliases"] = card.get("aliases", []) + [{"lang": "en", "text": text}]


def mechanical_outcomes(audit):
    """({id: reason} pruned, {absorbed: kept} merged, {id: resolution} reparented, {absorbed: reason}) before any runner verdict."""
    dom = audit["domains"]
    pruned = {i: "; ".join(f["evidence"] for f in d["flags"] if f["severity"] == "prune" and f["rule"] != "dup.near_name") for i, d in dom.items() if d["verdict"] == "prune"}
    merged, why = {}, {}
    for r in audit["duplicates"]["fine_pairs"]:
        if r["identical"] and r["keep"] not in pruned and r["absorb"] not in pruned:
            merged[r["absorb"]] = r["keep"]
            why[r["absorb"]] = f"identical label words as {r['keep']} under {r['field']}"
    reparent = {i: d["resolution"] for i, d in dom.items() if d["resolution"] and i not in pruned}
    return pruned, merged, reparent, why


def apply_audit(cards, audit, decisions=None):
    """(draft cards, migration rows) with the mechanical outcomes and, when given, the runners' `decisions` ({(kind, key): verdict}). A merge into a pruned domain is not applied."""
    dom = audit["domains"]
    by = {c["id"]: c for c in cards}
    pruned, merged, reparent, why = mechanical_outcomes(audit)
    reviewed = set()
    for (kind, key), verdict in sorted((decisions or {}).items()):
        reviewed.add((kind, key))
        if kind in ("prune", "reparent"):
            if verdict == "prune":
                pruned[key] = f"runner verdict ({kind} question)"
                reparent.pop(key, None)
            elif verdict.startswith("reparent:"):
                reparent[key] = {"kind": "reviewed", "field": verdict.split(":", 1)[1], "basis": "runner", "evidence": {}}
        elif kind == "merge" and verdict.startswith("merge_into:"):
            a, b = key.split("|")
            target = verdict.split(":", 1)[1]
            absorbed = a if target == b else b
            if target not in by:  # a coarse field (a fine domain restating it): the fine domain goes, the field stays
                absorbed = a
            if absorbed in by and target not in pruned and absorbed not in pruned and absorbed != target:
                merged[absorbed] = target
                why[absorbed] = f"runner verdict: merge into {target}"
    final = {}
    for a in sorted(merged):
        t, hops = merged[a], 0
        while t in merged and hops < 10:
            t, hops = merged[t], hops + 1
        final[a] = t
    draft, rows = [], []
    for c in cards:
        i = c["id"]
        d = dom[i]
        row = {"old": i, "new": i, "action": "keep", "merged_into": None, "reason": [], "changes": [], "pending": [], "status": "applied"}
        if i in pruned:
            row.update(new=None, action="pruned", reason=[pruned[i]])
        elif i in final and final[i] not in pruned:
            row.update(new=None, action="merged_into", merged_into=final[i], reason=[why.get(i, "merge chain")])
        else:
            card = json.loads(json.dumps(c))
            v2 = label_v2(c["label"])
            if v2 != c["label"]:
                if v2.lower() != c["label"].lower():
                    _add_alias(card, c["label"])
                card["label"] = v2
                row["changes"].append(f"label: {c['label']} -> {v2}")
            if i in reparent:
                card["links"] = _link_upstream(card, reparent[i]["field"])
                row["changes"].append(f"parent: upstream {reparent[i]['field']} ({reparent[i]['basis']})")
            for src in sorted(a for a, t in final.items() if t == i):
                _add_alias(card, by[src]["label"])
                row["changes"].append(f"absorbs {src}")
            pend = []
            if d["verdict"] == "review":
                if any(f["rule"].startswith("parent.") for f in d["flags"]) and i not in reparent and ("reparent", i) not in reviewed:
                    pend.append("reparent")
                if any(f["severity"] == "review" and f["class"] in CLASS_OF_PRUNE for f in d["flags"]) and ("prune", i) not in reviewed:
                    pend.append("prune")
                if any(f["rule"].startswith("dup.") and f["severity"] == "review" for f in d["flags"]) and not any(k == "merge" and i in key.split("|") for k, key in reviewed):
                    pend.append("merge")
            row["pending"] = pend
            if pend:
                row["status"] = "pending_review"
                row["reason"] = [f["evidence"] for f in d["flags"] if f["severity"] == "review"][:4]
            card["audit"] = {"label_v0": c["label"], "changes": row["changes"], "pending": pend,
                             "parent_status": "upstream" if any(l["rel"] == "upstream" for l in card["links"]) else "provisional_overlap"}
            draft.append(card)
        rows.append(row)
    return draft, rows


def graph_problems(draft, rows, coarse):
    """Structural problems of a draft and its migration (empty when sound): a v0 id with no row or two, a merge that does not reach a kept domain or a coarse field,
    a draft domain with no parent to place it under, or a parent that does not exist."""
    problems = []
    seen = defaultdict(int)
    for r in rows:
        seen[r["old"]] += 1
    problems += [f"{i}: {n} migration rows" for i, n in sorted(seen.items()) if n != 1]
    kept = {c["id"] for c in draft}
    for r in rows:
        if r["action"] == "keep" and r["old"] not in kept:
            problems.append(f"{r['old']}: kept but not in the draft")
        if r["action"] == "merged_into" and r["merged_into"] not in kept and r["merged_into"] not in coarse:
            problems.append(f"{r['old']}: merged into {r['merged_into']}, which is neither kept nor a coarse field")
        if r["action"] != "keep" and r["old"] in kept:
            problems.append(f"{r['old']}: {r['action']} but still in the draft")
    for c in draft:
        parents = [l["id"] for l in c["links"] if l["rel"] == "upstream"] or [l["id"] for l in c["links"] if l["rel"] == "overlap"]
        if not parents:
            problems.append(f"{c['id']}: no parent")
        problems += [f"{c['id']}: parent {p} does not exist" for p in parents if p not in coarse]
    return problems
