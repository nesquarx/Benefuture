#!/usr/bin/env python3
"""LI.146 step 2 measure: rank every domain of the graph against each reference act's words with untrained embedders; report where the reference domain lands.

Family: the reference domain or one sharing a parent with it."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("ibm-granite/granite-embedding-english-r2", "Qwen/Qwen3-Embedding-0.6B", "BAAI/bge-m3")
FILES = ("dev10.opus_a", "dev11_20.opus_a")
RELATIONS = ("form", "content", "outcome", "setting")


def gold(rows: list[dict]) -> list[tuple[str, str]]:
    out = []
    for r in rows:
        for a in r["acts"]:
            if a["actor"] == "focus":
                out += [(a["span"], d) for d in dict.fromkeys(d for rel in RELATIONS for d in a["relations"].get(rel, []))]
    return out


def recall(ranked: list[list[str]], golds: list[str], parents: dict[str, set[str]], ks=(1, 5, 30)) -> dict:
    def fam(d):
        return parents.get(d, set()) | {d}

    out = {"n": len(golds)}
    for name, hit in (("recall", lambda d, g: d == g), ("family", lambda d, g: bool(fam(d) & fam(g)))):
        for k in ks:
            out[f"{name}@{k}"] = round(sum(any(hit(d, g) for d in r[:k]) for r, g in zip(ranked, golds)) / max(1, len(golds)), 3)
    return out


def main() -> None:
    from sentence_transformers import SentenceTransformer

    g = json.loads((ROOT / "data/library/local_loop/bf_domain_graph_v1.json").read_text(encoding="utf-8"))
    ids = sorted(n["id"] for n in g["nodes"])
    nodes = {n["id"]: n for n in g["nodes"]}
    docs = [". ".join(filter(None, [nodes[i].get("label"), ", ".join(str(a.get("text") if isinstance(a, dict) else a) for a in (nodes[i].get("aliases") or [])[:6]),
                                     str(nodes[i].get("description") or "")[:240]])) for i in ids]
    parents: dict[str, set[str]] = {}
    for e in g["edges"]:
        if e["rel"] == "upstream":
            parents.setdefault(e["source"], set()).add(e["target"])
    pairs = gold([json.loads(x) for f in FILES for x in (ROOT / f"data/library/li146/{f}.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()])
    golds = [d for _, d in pairs]
    report = {"files": FILES, "domains": len(ids), "models": {}}
    for name in sys.argv[1:] or MODELS:
        t = time.time()
        try:
            m = SentenceTransformer(name, device="cpu")
            kw = {"prompt_name": "query"} if "query" in (m.prompts or {}) else {}
            d = m.encode(docs, normalize_embeddings=True, batch_size=32)
            q = m.encode([s for s, _ in pairs], normalize_embeddings=True, batch_size=32, **kw)
            sim = q @ d.T
            ranked = [[ids[j] for j in sorted(range(len(ids)), key=lambda j: (-row[j], ids[j]))[:30]] for row in sim]
            res = {"all": recall(ranked, golds, parents), "seconds": round(time.time() - t)}
            for prefix in ("f.", "c."):
                keep = [i for i, x in enumerate(golds) if x.startswith(prefix)]
                res[prefix] = recall([ranked[i] for i in keep], [golds[i] for i in keep], parents)
            report["models"][name] = res
        except Exception as exc:  # one model failing must not lose the others
            report["models"][name] = {"error": f"{type(exc).__name__}: {exc}"[:300]}
        print(name, json.dumps(report["models"][name]), flush=True)
    (ROOT / "data/library/li146/retrieval_baseline.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    if all("error" in v for v in report["models"].values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
