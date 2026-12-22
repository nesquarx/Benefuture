"""Test-first unit tests for LI.146 Task 3 Domain Graph Hygiene."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import li146_score
from tools import li146_graph_hygiene as gh


def test_merge_duplicates_and_redirect_edges():
    graph = {
        "nodes": [
            {"id": "c.health", "label": "Health", "level": "coarse", "description": "Medical care and health services", "aliases": []},
            {"id": "f.family_and_general_practice_medicine", "label": "Family and general practice medicine", "level": "fine", "description": "Generalist Medical Practitioners", "aliases": []},
            {"id": "f.family_practice", "label": "Family Practice", "level": "fine", "description": "medical specialty", "aliases": ["GP"]},
            {"id": "f.dental_studies", "label": "Dental studies", "level": "fine", "description": "Dental studies", "aliases": []},
            {"id": "f.studying_dentistry", "label": "Studying dentistry", "level": "fine", "description": "Dental studies", "aliases": ["dentistry student"]},
        ],
        "edges": [
            {"source": "f.family_and_general_practice_medicine", "target": "c.health", "rel": "upstream"},
            {"source": "f.family_practice", "target": "c.health", "rel": "upstream"},
            {"source": "f.family_practice", "target": "f.family_and_general_practice_medicine", "rel": "upstream"},
            {"source": "f.studying_dentistry", "target": "c.health", "rel": "upstream"},
        ],
    }
    clean, id_map, stats = gh.hygienize_graph(graph)
    node_ids = {n["id"] for n in clean["nodes"]}
    assert "f.family_practice" not in node_ids
    assert "f.studying_dentistry" not in node_ids
    assert "f.family_and_general_practice_medicine" in node_ids
    assert "f.dental_studies" in node_ids
    assert id_map["f.family_practice"] == "f.family_and_general_practice_medicine"
    assert id_map["f.studying_dentistry"] == "f.dental_studies"
    assert stats["merged_nodes"] == 2
    # Self-loops and duplicate edges removed
    for e in clean["edges"]:
        assert e["source"] != e["target"]
    edge_keys = [(e["source"], e["target"], e["rel"]) for e in clean["edges"]]
    assert len(edge_keys) == len(set(edge_keys))
    # Aliases preserved on canonical nodes
    by_id = {n["id"]: n for n in clean["nodes"]}
    fp_aliases = {a.lower() for a in by_id["f.family_and_general_practice_medicine"]["aliases"]}
    assert "gp" in fp_aliases and "family practice" in fp_aliases
    # Fragment description enriched
    assert len(by_id["f.dental_studies"]["description"].split()) > 5


def test_li146_score_applies_id_map():
    graph = {"nodes": [], "edges": [{"source": "f.dental_studies", "target": "c.health", "rel": "upstream"}]}
    a = [{"id": "1", "acts": [{"verb": "studied", "span": "studied dentistry", "actor": "focus", "status": "occurred", "agency": "participant", "relations": {"form": ["f.dental_studies"], "content": [], "outcome": [], "setting": []}}]}]
    b = [{"id": "1", "acts": [{"verb": "studied", "span": "studied dentistry", "actor": "focus", "status": "occurred", "agency": "participant", "relations": {"form": ["f.studying_dentistry"], "content": [], "outcome": [], "setting": []}}]}]
    sc_raw = li146_score.compare(a, b, graph)
    assert sc_raw["leaf_exact"] == 0.0
    sc_mapped = li146_score.compare(a, b, graph, id_map={"f.studying_dentistry": "f.dental_studies"})
    assert sc_mapped["leaf_exact"] == 1.0
