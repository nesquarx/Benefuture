"""LI.146: agreement between two labellings (two reference passes, or the pipeline against the reference).

Acts are paired by the overlap of their words; on the pairs each failure type is measured on its own: who (actor), agency, the finest domain (exactly, or
as family: the same domain or a shared parent) and, for domains both name, whether they sit under the same relation."""
from __future__ import annotations

import re

RELATIONS = ("form", "content", "outcome", "setting")
MIN_OVERLAP = 0.4  # governed: share of the smaller span's words two spans need to be the same act


def _words(a: dict) -> set[str]:
    return set(re.findall(r"\w+", a["span"].lower()))


def _pairs(x: list[dict], y: list[dict]) -> list[tuple[dict, dict]]:
    scored = []
    for i, a in enumerate(x):
        for j, b in enumerate(y):
            u, v = _words(a), _words(b)
            share = len(u & v) / max(1, min(len(u), len(v)))
            if share >= MIN_OVERLAP:
                scored.append((-(share + len(u & v) / len(u | v) + (a["verb"].lower() == b["verb"].lower())), i, j))
    used_i, used_j, out = set(), set(), []
    for _, i, j in sorted(scored):
        if i not in used_i and j not in used_j:
            used_i.add(i)
            used_j.add(j)
            out.append((x[i], y[j]))
    return out


def _placed(a: dict, id_map: dict[str, str] | None = None) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for r in RELATIONS:
        for d in a["relations"].get(r, []):
            canon = id_map.get(d, d) if id_map else d
            out.setdefault(canon, set()).add(r)
    return out


def compare(a: list[dict], b: list[dict], graph: dict, *, id_map: dict[str, str] | None = None) -> dict:
    parents: dict[str, set[str]] = {}
    for e in graph["edges"]:
        if e["rel"] == "upstream":
            src = id_map.get(e["source"], e["source"]) if id_map else e["source"]
            dst = id_map.get(e["target"], e["target"]) if id_map else e["target"]
            parents.setdefault(src, set()).add(dst)

    def family(d: str, others: set[str]) -> bool:
        mine = parents.get(d, set()) | {d}
        return any(mine & (parents.get(o, set()) | {o}) for o in others)

    other = {r["id"]: r for r in b}
    n_a = n_b = matched = 0
    hits = {k: [0, 0] for k in ("actor", "agency", "status", "leaf_exact", "leaf_family", "relation")}

    def count(k: str, ok: bool) -> None:
        hits[k][0] += ok
        hits[k][1] += 1

    for row in a:
        x, y = row["acts"], other.get(row["id"], {}).get("acts", [])
        n_a, n_b = n_a + len(x), n_b + len(y)
        for p, q in _pairs(x, y):
            matched += 1
            count("actor", p["actor"] == q["actor"])
            if not (p["actor"] == q["actor"] == "focus"):
                continue
            count("agency", p["agency"] == q["agency"])
            count("status", p["status"] == q["status"])
            u, v = _placed(p, id_map), _placed(q, id_map)
            for d in u:
                count("leaf_exact", d in v)
                count("leaf_family", family(d, set(v)))
                if d in v:
                    for r in u[d] | v[d]:
                        count("relation", r in u[d] and r in v[d])
            for d in v:
                count("leaf_exact", d in u)
                count("leaf_family", family(d, set(u)))
    return {"acts": {"a": n_a, "b": n_b, "matched": matched}, "act_f1": round(2 * matched / max(1, n_a + n_b), 3),
            **{k: round(h / n, 3) if n else None for k, (h, n) in hits.items()}, "n": {k: n for k, (_, n) in hits.items()}}
