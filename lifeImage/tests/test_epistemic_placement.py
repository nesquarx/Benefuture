"""Tests for epistemic & angle-separation rules (`lifeimage.epistemic_placement`)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import bf_bts_export as bts
from lifeimage import epistemic_placement as ep


def test_pseudoscience_isolated_from_sciences():
    res = ep.enforce_epistemic_placement(
        "f.graphology_and_handwriting_analysis",
        "Graphology and handwriting analysis",
        {"c.psychology": 0.5, "c.folk_belief": 0.3, "c.legal_profession": 0.2},
        typed_parents=[
            {"id": "c.psychology", "rel": "via_content", "weight": 0.5},
            {"id": "c.folk_belief", "rel": "via_content", "weight": 0.3},
            {"id": "c.legal_profession", "rel": "via_competence", "weight": 0.2},
        ],
        field="science",
        track="high_value",
    )
    assert res["epistemic_class"] == "pseudoscience_cultural_belief"
    assert res["angle_group"] == "cultural_religious_belief"
    assert res["contributes_to_progress"] is False
    assert res["requires_experimental_rigor"] is False
    assert res["field"] == "culture_belief"
    assert res["track"] == "universal_floor"
    assert set(res["upstream"]).isdisjoint(ep.ALL_SCIENCE_SECTOR_COARSE_IDS)
    assert "c.legal_profession" not in res["upstream"]
    assert res["upstream"] == {"c.folk_belief": 1.0}
    assert all(tp["id"] not in ep.ALL_SCIENCE_SECTOR_COARSE_IDS for tp in res["typed_parents"])


def test_healing_adjacent_pseudoscience_anchors_to_alternative_medicine():
    res = ep.enforce_epistemic_placement(
        "f.reflexology",
        "Reflexology",
        {"c.alternative_medicine": 0.65, "c.care_of_ill_disabled": 0.2, "c.medical_care": 0.15},
        field="arts",
        track="universal_floor",
    )
    assert res["epistemic_class"] == "pseudoscience_cultural_belief"
    assert res["contributes_to_progress"] is False
    assert "c.medical_care" not in res["upstream"]
    assert "c.alternative_medicine" in res["upstream"]
    assert set(res["upstream"]).isdisjoint(ep.ALL_SCIENCE_SECTOR_COARSE_IDS)


def test_fictional_domain_isolated_to_fiction_media():
    res = ep.enforce_epistemic_placement(
        "f.xenobiology_fictional",
        "Fictional xenobiology",
        {"c.life_sciences": 0.7, "c.astronomy_space": 0.3},
        note="Speculative sci-fi worldbuilding discipline.",
        field="science",
        track="high_value",
    )
    assert res["epistemic_class"] == "fictional_speculative"
    assert res["angle_group"] == "fiction_creative_media"
    assert res["contributes_to_progress"] is False
    assert res["requires_experimental_rigor"] is False
    assert res["field"] == "fiction_media"
    assert res["track"] == "universal_floor"
    assert set(res["upstream"]).isdisjoint(ep.ALL_SCIENCE_SECTOR_COARSE_IDS)
    assert set(res["upstream"]) <= ep.FICTION_MEDIA_ANCHORS

    rd = ep.classify_epistemic_domain("c.reading", "Reading", ["s.leisure"])
    assert rd["epistemic_class"] == "creative_media_practice"
    assert rd["angle_group"] == "fiction_creative_media"


def test_religious_theology_separated_from_science():
    res = ep.enforce_epistemic_placement(
        "f.eschatology_and_afterlife_study",
        "Eschatology and afterlife study",
        {"c.life_purpose": 0.35, "c.religion_worship": 0.65, "c.science_research_work": 0.1},
        field="science",
        track="high_value",
    )
    assert res["epistemic_class"] == "cultural_religious_belief"
    assert res["angle_group"] == "cultural_religious_belief"
    assert res["contributes_to_progress"] is False
    assert res["field"] == "religion_culture"
    assert res["track"] == "universal_floor"
    assert "c.science_research_work" not in res["upstream"]


def test_experimental_vs_non_experimental_progress_angles():
    exp = ep.classify_epistemic_domain("f.bacteriology", "Bacteriology", {"c.life_sciences": 0.7, "c.medicine_science": 0.3})
    assert exp == {
        "epistemic_class": "empirical_science",
        "angle_group": "experimental_sciences",
        "contributes_to_progress": True,
        "requires_experimental_rigor": True,
    }

    math_cls = ep.classify_epistemic_domain("f.number_theory", "Number theory", {"c.mathematics": 1.0})
    eng_cls = ep.classify_epistemic_domain("f.civil_engineering", "Structural engineering", {"c.civil_engineering": 0.8, "c.urban_planning": 0.2})
    for c in (math_cls, eng_cls):
        assert c["epistemic_class"] == "non_experimental_progress"
        assert c["angle_group"] == "non_experimental_progress"
        assert c["contributes_to_progress"] is True
        assert c["requires_experimental_rigor"] is False


def test_export_domain_graph_attaches_epistemic_stats():
    graph = bts.export_domain_graph(ROOT, include_provisional=False)
    stats = graph["stats"]
    assert "epistemic_class_counts" in stats
    assert "angle_group_counts" in stats
    assert stats["epistemic_class_counts"].get("empirical_science", 0) > 0
    assert stats["epistemic_class_counts"].get("non_experimental_progress", 0) > 0
    for node in graph["nodes"]:
        assert "epistemic_class" in node
        assert "angle_group" in node
        assert isinstance(node.get("contributes_to_progress"), bool)
        assert isinstance(node.get("requires_experimental_rigor"), bool)
