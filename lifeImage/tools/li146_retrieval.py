#!/usr/bin/env python3
"""LI.146 step 2 measure: rank every domain of the graph against each reference act's words with untrained embedders; report where the reference domain lands.

Family: the reference domain or one sharing a parent with it."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("ibm-granite/granite-embedding-english-r2", "Qwen/Qwen3-Embedding-0.6B", "BAAI/bge-m3")
FILES = ("dev10.opus_a", "dev11_20.opus_a")
RELATIONS = ("form", "content", "outcome", "setting")


def gold(
    rows: list[dict],
    *,
    query_mode: str = "span",
    paras_by_id: dict[str, dict] | None = None,
    id_map: dict[str, str] | None = None,
) -> list[tuple[str, str]]:
    out = []
    for r in rows:
        pinfo = (paras_by_id or {}).get(str(r.get("id") or "")) or {}
        focus = str(pinfo.get("focus") or pinfo.get("person") or "").strip()
        full_text = str(pinfo.get("text") or "").strip()
        for a in r["acts"]:
            if a["actor"] == "focus":
                q = a["span"]
                if query_mode == "sentence_focus" and focus:
                    q = f"{focus}: {a['span']}"
                elif query_mode == "paragraph_focus" and full_text:
                    q = f"{focus}: {full_text[:320]}"
                doms = dict.fromkeys(
                    (id_map.get(d, d) if id_map else d)
                    for rel in RELATIONS
                    for d in a["relations"].get(rel, [])
                )
                out += [(q, d) for d in doms]
    return out


def recall(ranked: list[list[str]], golds: list[str], parents: dict[str, set[str]], ks=(1, 5, 30)) -> dict:
    def fam(d):
        return parents.get(d, set()) | {d}

    out = {"n": len(golds)}
    for name, hit in (("recall", lambda d, g: d == g), ("family", lambda d, g: bool(fam(d) & fam(g)))):
        for k in ks:
            out[f"{name}@{k}"] = round(sum(any(hit(d, g) for d in r[:k]) for r, g in zip(ranked, golds)) / max(1, len(golds)), 3)
    return out


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pos_models", nargs="*", help="Optional positional model IDs")
    ap.add_argument("--graph", type=Path, default=ROOT / "data/library/local_loop/bf_domain_graph_v1.json")
    ap.add_argument("--id-map", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=ROOT / "data/library/li146/retrieval_baseline.json")
    ap.add_argument("--query-mode", choices=("span", "sentence_focus", "paragraph_focus"), default="span")
    ap.add_argument("--models", default=None, help="Comma-separated model IDs")
    args = ap.parse_args(argv)
    if args.pos_models:
        args.model_list = tuple(m.strip() for m in args.pos_models if m.strip())
    elif args.models:
        args.model_list = tuple(m.strip() for m in args.models.split(",") if m.strip())
    else:
        args.model_list = MODELS
    return args


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)

    import numpy as np
    from sentence_transformers import SentenceTransformer

    g = json.loads(args.graph.read_text(encoding="utf-8"))
    id_map = json.loads(args.id_map.read_text(encoding="utf-8")) if (args.id_map and args.id_map.exists()) else None
    paras_by_id = {
        str(r["id"]): r
        for r in (
            json.loads(x)
            for x in (ROOT / "data/library/li146/paragraphs_dev.jsonl").read_text(encoding="utf-8").splitlines()
            if x.strip()
        )
    }

    ids = sorted(n["id"] for n in g["nodes"])
    nodes = {n["id"]: n for n in g["nodes"]}
    docs = [
        ". ".join(
            filter(
                None,
                [
                    nodes[i].get("label"),
                    ", ".join(str(a.get("text") if isinstance(a, dict) else a) for a in (nodes[i].get("aliases") or [])[:6]),
                    str(nodes[i].get("description") or "")[:240],
                ],
            )
        )
        for i in ids
    ]
    parents: dict[str, set[str]] = {}
    for e in g["edges"]:
        if e["rel"] == "upstream":
            parents.setdefault(e["source"], set()).add(e["target"])
    pairs = gold(
        [json.loads(x) for f in FILES for x in (ROOT / f"data/library/li146/{f}.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()],
        query_mode=args.query_mode,
        paras_by_id=paras_by_id,
        id_map=id_map,
    )
    golds = [d for _, d in pairs]
    model_list = args.model_list
    report = {
        "files": list(FILES),
        "domains": len(ids),
        "graph": str(args.graph.name),
        "query_mode": args.query_mode,
        "models": {},
    }
    for name in model_list:
        t = time.time()
        try:
            m = SentenceTransformer(name, device="cpu")
            kw = {"prompt_name": "query"} if "query" in (m.prompts or {}) else {}
            d_chunks = []
            t_last = time.time()
            for i in range(0, len(docs), 64):
                d_chunks.append(m.encode(docs[i : i + 64], normalize_embeddings=True, batch_size=32, show_progress_bar=False))
                now = time.time()
                done = min(len(docs), i + 64)
                if done < len(docs) and (now - t_last) >= 60.0:
                    print(f"[PROGRESS] {name} docs: {done}/{len(docs)} ({100*done/len(docs):.1f}%)", flush=True)
                    t_last = now
            d = np.vstack(d_chunks)
            q = m.encode([s for s, _ in pairs], normalize_embeddings=True, batch_size=32, show_progress_bar=False, **kw)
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
    args.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    if all("error" in v for v in report["models"].values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
