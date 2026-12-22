#!/usr/bin/env python3
"""LI.146 Task 3: Domain graph hygiene — merge near-duplicates as aliases & enrich fragment descriptions.

Non-destructive: reads `data/library/local_loop/bf_domain_graph_v1.json` and writes:
- `data/library/li146/domain_id_map.json` (old_id -> new_id map applied by `li146_score.compare`)
- `data/library/li146/bf_domain_graph_v1_clean.json` (cleaned graph with merged aliases,
  redirected deduplicated edges, zero self-loops, and enriched fragment descriptions)
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GRAPH_PATH = ROOT / "data/library/local_loop/bf_domain_graph_v1.json"
DEFAULT_OUT_GRAPH = ROOT / "data/library/li146/bf_domain_graph_v1_clean.json"
DEFAULT_OUT_MAP = ROOT / "data/library/li146/domain_id_map.json"

# Explicit near-duplicate merges named in LI.146 Task 3.
DEFAULT_MERGE_MAP: dict[str, str] = {
    "f.family_practice": "f.family_and_general_practice_medicine",
    "f.studying_dentistry": "f.dental_studies",
    "f.negotiation": "f.negotiating",
    "f.doctoral_degree_completion": "f.doctorate",
}


def _alias_text(a: Any) -> str:
    return str(a.get("text") if isinstance(a, dict) else a).strip()


def hygienize_graph(
    graph: dict[str, Any],
    *,
    merge_map: dict[str, str] = DEFAULT_MERGE_MAP,
    min_desc_words: int = 6,
) -> tuple[dict[str, Any], dict[str, str], dict[str, int]]:
    """Merge duplicate nodes as aliases, redirect edges, and enrich fragment descriptions."""
    raw_nodes = graph.get("nodes") or []
    raw_edges = graph.get("edges") or []
    present_ids = {str(n["id"]) for n in raw_nodes if isinstance(n, dict) and n.get("id")}

    # Only keep merge entries where both source and target exist in the graph.
    active_map: dict[str, str] = {
        old: new for old, new in merge_map.items() if old in present_ids and new in present_ids and old != new
    }

    by_id: dict[str, dict[str, Any]] = {}
    for n in raw_nodes:
        nid = str(n["id"])
        if nid in active_map:
            continue
        by_id[nid] = {
            **n,
            "aliases": list(n.get("aliases") or []),
            "description": str(n.get("description") or "").strip(),
        }

    # Fold merged nodes' labels, aliases, and richer descriptions into canonical targets.
    for n in raw_nodes:
        old_id = str(n["id"])
        if old_id not in active_map:
            continue
        tgt = by_id[active_map[old_id]]
        existing_lower = {_alias_text(a).lower() for a in tgt["aliases"] if _alias_text(a)}
        existing_lower.add(str(tgt.get("label") or "").strip().lower())
        cand_aliases = [str(n.get("label") or "").strip()] + [_alias_text(a) for a in (n.get("aliases") or [])]
        for al in cand_aliases:
            if al and al.lower() not in existing_lower:
                tgt["aliases"].append(al)
                existing_lower.add(al.lower())
        old_desc = str(n.get("description") or "").strip()
        if len(old_desc) > len(tgt["description"]):
            tgt["description"] = old_desc

    # Redirect, deduplicate, and remove self-loops from edges.
    seen_edges: set[tuple[str, str, str]] = set()
    clean_edges: list[dict[str, Any]] = []
    parents_by_id: dict[str, list[str]] = defaultdict(list)
    for e in raw_edges:
        src = active_map.get(str(e.get("source") or ""), str(e.get("source") or ""))
        dst = active_map.get(str(e.get("target") or ""), str(e.get("target") or ""))
        rel = str(e.get("rel") or "upstream")
        if not src or not dst or src == dst:
            continue
        key = (src, dst, rel)
        if key in seen_edges:
            continue
        seen_edges.add(key)
        clean_edges.append({**e, "source": src, "target": dst, "rel": rel})
        if rel == "upstream" and dst in by_id:
            parents_by_id[src].append(str(by_id[dst].get("label") or dst).strip())

    # Enrich fragment/empty descriptions deterministically using label + parents + aliases.
    enriched_count = 0
    for nid, node in by_id.items():
        desc = str(node.get("description") or "").strip()
        if len(desc.split()) >= min_desc_words:
            continue
        label = str(node.get("label") or nid).strip()
        parts: list[str] = []
        if desc and desc.lower() != label.lower():
            parts.append(f"{label} ({desc})")
        else:
            parts.append(label)
        p_labels = list(dict.fromkeys(p for p in parents_by_id.get(nid, []) if p and p.lower() != label.lower()))[:3]
        if p_labels:
            parts.append(f"is an activity, practice, or domain under {', '.join(p_labels)}")
        else:
            parts.append("is a life activity, practice, or knowledge domain")
        al_texts = list(dict.fromkeys(_alias_text(a) for a in (node.get("aliases") or []) if _alias_text(a) and _alias_text(a).lower() != label.lower()))[:4]
        out_desc = " ".join(parts).rstrip(".") + "."
        if al_texts:
            out_desc += f" Also known as: {', '.join(al_texts)}."
        node["description"] = out_desc
        enriched_count += 1

    clean_nodes = [by_id[k] for k in sorted(by_id)]
    clean_graph = {
        **graph,
        "nodes": clean_nodes,
        "edges": clean_edges,
    }
    stats = {
        "nodes_before": len(raw_nodes),
        "nodes_after": len(clean_nodes),
        "merged_nodes": len(active_map),
        "edges_before": len(raw_edges),
        "edges_after": len(clean_edges),
        "descriptions_enriched": enriched_count,
    }
    return clean_graph, active_map, stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--graph", type=Path, default=DEFAULT_GRAPH_PATH)
    ap.add_argument("--out-graph", type=Path, default=DEFAULT_OUT_GRAPH)
    ap.add_argument("--out-map", type=Path, default=DEFAULT_OUT_MAP)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)

    graph = json.loads(args.graph.read_text(encoding="utf-8"))
    clean, id_map, stats = hygienize_graph(graph)
    print(json.dumps({"stats": stats, "id_map": id_map}, indent=2, sort_keys=True))
    if args.apply:
        args.out_graph.parent.mkdir(parents=True, exist_ok=True)
        args.out_graph.write_text(json.dumps(clean, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        args.out_map.write_text(json.dumps(id_map, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
