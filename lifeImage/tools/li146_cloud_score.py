#!/usr/bin/env python3
"""Score LI.146 extractor predictions against reference labels (used by the cloud extraction workflow; runs anywhere).

Each reference file is scored on the predictions sharing its paragraph ids. References labelled before LI.146(e) get their
credentials attached first (`li146_credential_attach.migrate_rows`), so they score like-for-like with today's extractor.

Usage: li146_cloud_score.py --pred P.jsonl [P2.jsonl ...] --ref R.jsonl [R2.jsonl ...] [--graph G.json] [--id-map M.json]
       [--out score.json] [--markdown summary.md]"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import li146_credential_attach as attach  # noqa: E402
from lifeimage import li146_extractor as ext  # noqa: E402
from lifeimage import li146_score  # noqa: E402
from lifeimage import li146_step1_parse as step1  # noqa: E402

METRICS = ("act_f1", "actor", "agency", "status", "leaf_exact", "leaf_family", "relation")


def _rows(paths: list[Path]) -> list[dict]:
    return [json.loads(l) for p in paths for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def score(preds: list[dict], refs: dict[str, list[dict]], graph: dict, id_map: dict | None) -> dict:
    by_id = {str(r.get("id")): r for r in preds}
    out = {}
    for name, ref in refs.items():
        ref = [r for r in ref if str(r.get("id")) in by_id]
        pred = [by_id[str(r.get("id"))] for r in ref]
        out[name] = {"paragraphs": len(ref), **li146_score.compare(pred, attach.migrate_rows(ref), graph, id_map=id_map)} if ref else {"paragraphs": 0}
    return out


def markdown(result: dict, header: str = "") -> str:
    lines = [header, "", "| reference | paragraphs | " + " | ".join(METRICS) + " |", "|---|---|" + "---|" * len(METRICS)]
    for name, s in result.items():
        cells = [f"{s[m]:.3f}" if isinstance(s.get(m), (int, float)) else "–" for m in METRICS]
        lines.append(f"| {name} | {s.get('paragraphs', 0)} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pred", type=Path, nargs="+", required=True)
    ap.add_argument("--ref", type=Path, nargs="+", required=True)
    ap.add_argument("--graph", type=Path, default=ext.DEFAULT_GRAPH_PATH)
    ap.add_argument("--id-map", type=Path, default=ext.DEFAULT_ID_MAP_PATH)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--markdown", type=Path, default=None)
    ap.add_argument("--title", default="LI.146 extractor score")
    a = ap.parse_args(argv)
    for p in a.ref:
        ext.guard_not_sealed_test(p)
    graph = step1.load_domain_graph(a.graph if a.graph.exists() else ext.DEFAULT_FALLBACK_GRAPH)
    id_map = json.loads(a.id_map.read_text(encoding="utf-8")) if a.id_map and a.id_map.exists() else None
    result = score(_rows(a.pred), {p.stem: _rows([p]) for p in a.ref}, graph, id_map)
    text = json.dumps(result, indent=1)
    if a.out:
        a.out.write_text(text + "\n", encoding="utf-8")
    if a.markdown:
        a.markdown.write_text(markdown(result, f"### {a.title}"), encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
