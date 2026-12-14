"""Tests for universal cross-cutting domain inference, regional geography seeds, and DRE v4 (LI.133)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import bf_bts_export as bts
from lifeimage import cross_cutting_inference as cci
from lifeimage import domain_refine_events as dre
from lifeimage import regional_geography as rg
from lifeimage.render.basemap import load_cards, load_fine


def _sample_dre_v4_answer(task: dict, *, typed_parents: list[dict], implied_domains: list[str] | None = None) -> dict:
    ev0 = {
        "relation_type": "content",
        "agency": "participant",
        "focus": "Tenzin",
        "statement": "Tenzin transcribed Classical Tibetan monastery letters in Dharamshala to document endangered dialect shifts.",
        "cadence_hint": "month",
        "track": "high_value",
        "suggested_source_hint": "university linguistic fieldwork archive",
        "confidences": {"relation_type": 0.9, "agency": 0.89, "cadence": 0.85, "track": 0.87, "naturalness": 0.92},
    }
    if implied_domains is not None:
        ev0["implied_domains"] = implied_domains
    return {
        "task_id": task["task_id"],
        "input_hash": task["input_hash"],
        "variant": task["variant"],
        "prompt_version": 4,
        "task_type": "domain_refine_events",
        "model": "test-model",
        "verdict": "accept_new_fine",
        "verdict_confidence": 0.9,
        "name": "Tibetology",
        "name_confidence": 0.91,
        "alias_target": None,
        "aliases": [{"text": "Tibetan language and cultural studies", "confidence": 0.88}],
        "upstream": {"c.arts_humanities_studies": 0.6, "c.cultural_identity": 0.4},
        "upstream_confidences": {"c.arts_humanities_studies": 0.89, "c.cultural_identity": 0.82},
        "typed_parents": typed_parents,
        "reason": "Academic study of Tibetan language, culture, and regional history.",
        "candidate_events": [
            ev0,
            {
                "relation_type": "competence",
                "agency": "producer",
                "focus": "Pema",
                "statement": "Pema compiled a bilingual Tibetan phonology glossary for graduate researchers.",
                "cadence_hint": "year",
                "track": "high_value",
                "suggested_source_hint": "academic humanities faculty directory",
                "confidences": {"relation_type": 0.89, "agency": 0.88, "cadence": 0.84, "track": 0.86, "naturalness": 0.91},
            },
            {
                "relation_type": "outcome",
                "agency": "beneficiary",
                "focus": "Dolma",
                "statement": "Dolma received a fellowship grant for preserving oral Himalayan epics in Lhasa.",
                "cadence_hint": "year",
                "track": "high_value",
                "suggested_source_hint": "national humanities fellowship ledger",
                "confidences": {"relation_type": 0.88, "agency": 0.87, "cadence": 0.83, "track": 0.86, "naturalness": 0.9},
            },
        ],
    }


def test_regional_geography_seed_and_non_spatial_graph_export(tmp_path):
    proposals, added = rg.seed_regional_proposals([])
    assert added == len(rg.REGIONAL_GEOGRAPHY_DOMAINS) and added >= 30
    proposals2, added2 = rg.seed_regional_proposals(proposals)
    assert added2 == 0 and len(proposals2) == len(proposals)

    ids = {p["domain_id"] for p in proposals}
    assert "f.regional_socio_ethno_political_geography" in ids
    assert "f.region_tibet" in ids
    assert "f.region_china" in ids and "f.region_india" in ids and "f.region_japan" in ids

    # Place f.tibetology BEFORE f.region_tibet to test two-pass provisional registration
    tibetology_prop = {
        "id": "local_promo.tibetology_test",
        "kind": "fine_domain",
        "domain_id": "f.tibetology",
        "name": "Tibetology",
        "aliases": ["Tibetan language and cultural studies"],
        "field": "humanities",
        "track": "high_value",
        "upstream": {"c.arts_humanities_studies": 0.6, "c.linguistics_literature": 0.4},
        "typed_parents": [
            {"id": "f.region_tibet", "rel": "via_content", "weight": 0.75, "confidence": 0.91},
            {"id": "c.geography_science", "rel": "via_setting", "weight": 0.52, "confidence": 0.86},
        ],
        "verdict": "accept_new_fine",
        "verdict_confidence": 0.9,
        "status": "proposed",
    }
    prop_file = tmp_path / "props.jsonl"
    prop_file.write_text(
        "\n".join(json.dumps(x) for x in [tibetology_prop, *proposals]) + "\n",
        encoding="utf-8",
    )

    graph = bts.export_domain_graph(
        ROOT,
        include_provisional=True,
        local_proposals_path=prop_file,
        event_implication_edges=[{
            "source": "c.eldercare",
            "target": "c.personal_finance",
            "weight": 0.45,
            "confidence": 0.82,
            "support_count": 4,
            "conditional_prob": 0.45,
            "lift": 2.1,
        }],
    )
    assert graph["stats"]["upstream_acyclic"] is True
    assert graph["stats"]["non_spatial_edges"] > 0
    assert graph["stats"]["event_inferred_edges"] == 1

    edge_map = {(e["source"], e["target"], e["rel"]): e for e in graph["edges"]}
    assert ("f.tibetology", "f.region_tibet", "via_content") in edge_map
    assert edge_map[("f.tibetology", "f.region_tibet", "via_content")]["spatial_layout"] is False
    assert edge_map[("f.tibetology", "c.arts_humanities_studies", "upstream")]["spatial_layout"] is True
    assert edge_map[("c.eldercare", "c.personal_finance", "implies_experience")]["spatial_layout"] is False


def test_dre_v4_requires_non_redundant_sidelinks_and_keeps_v3_compat():
    coarse = load_cards(ROOT / "data/coarse/seed_v3.jsonl")
    coarse_ids = {c["id"] for c in coarse}
    cand = {"id": "disc.tibetology", "label": "Tibetology", "kind": "discipline_suffix_audit"}
    nbrs = [{"id": "f.region_tibet", "label": "Tibet and Himalayan region", "aliases": ["Tibet"]}]
    batch_v4 = dre.build_batch(
        [cand],
        coarse,
        model="test-model",
        prompt_version=4,
        fine_neighbors_by_cand={"disc.tibetology": nbrs},
    )
    task_v4 = json.loads(batch_v4[1])
    assert task_v4["input"]["fine_neighbors"] == nbrs

    redundant_only = _sample_dre_v4_answer(
        task_v4,
        typed_parents=[{"id": "c.arts_humanities_studies", "rel": "via_content", "weight": 0.6, "confidence": 0.88}],
    )
    with pytest.raises(dre.ValidationError, match="NOT already in upstream"):
        dre.validate_answer(redundant_only, task_v4, coarse_ids=coarse_ids, fine_ids={"f.region_tibet", "f.language_linguistics"})

    valid_v4 = _sample_dre_v4_answer(
        task_v4,
        typed_parents=[
            {"id": "f.region_tibet", "rel": "via_content", "weight": 0.75, "confidence": 0.9},
            {"id": "f.language_linguistics", "rel": "via_content", "weight": 0.6, "confidence": 0.87},
        ],
        implied_domains=["c.geography_science", "f.region_tibet", "c.linguistics_literature"],
    )
    dre.validate_answer(valid_v4, task_v4, coarse_ids=coarse_ids, fine_ids={"f.region_tibet", "f.language_linguistics"})

    # v3 backward compatibility with redundant typed_parents
    batch_v3 = dre.build_batch([cand], coarse, model="test-model", prompt_version=3)
    task_v3 = json.loads(batch_v3[1])
    ans_v3 = copy.deepcopy(redundant_only)
    ans_v3.update(task_id=task_v3["task_id"], input_hash=task_v3["input_hash"], prompt_version=3)
    dre.validate_answer(ans_v3, task_v3, coarse_ids=coarse_ids)


def test_universal_event_implication_mining_and_epistemic_guard():
    events = [
        {
            "id": "e1",
            "domain_id": "c.eldercare",
            "statement": "Sonia reviewed her father's medications and insurance bills.",
            "implied_domains": ["c.medical_care", "c.personal_finance"],
        },
        {
            "id": "e2",
            "domain_id": "c.eldercare",
            "statement": "Dev coordinated home nurse visits and Medicare claims.",
            "implied_domains": ["c.medical_care", "c.personal_finance"],
        },
        {
            "id": "e3",
            "domain_id": "c.food_preparation",
            "statement": "Lina ran a neighborhood bakery and passed municipal food safety audits.",
            "implied_domains": ["c.business_science", "c.public_health_science"],
        },
        {
            "id": "e4",
            "domain_id": "c.food_preparation",
            "statement": "Marco handled bakery payroll and kitchen hygiene inspections.",
            "implied_domains": ["c.business_science", "c.public_health_science"],
        },
        # Pseudoscience source attempting to imply c.physics must be blocked by epistemic guard
        {
            "id": "e5",
            "domain_id": "f.astrology",
            "statement": "Astrological star chart interpretation.",
            "implied_domains": ["c.physics", "c.folk_belief"],
        },
        {
            "id": "e6",
            "domain_id": "f.astrology",
            "statement": "Planetary horoscope casting.",
            "implied_domains": ["c.physics", "c.folk_belief"],
        },
    ]
    known = {
        "c.eldercare", "c.medical_care", "c.personal_finance",
        "c.food_preparation", "c.business_science", "c.public_health_science",
        "f.astrology", "c.physics", "c.folk_belief",
    }
    edges = cci.mine_event_implication_edges(
        events,
        known,
        min_support=2,
        min_cond_prob=0.5,
        min_lift=1.2,
    )
    pairs = {(e["source"], e["target"]): e for e in edges}
    assert ("c.eldercare", "c.medical_care") in pairs
    assert ("c.eldercare", "c.personal_finance") in pairs
    assert ("c.food_preparation", "c.business_science") in pairs
    assert ("c.food_preparation", "c.public_health_science") in pairs
    assert ("f.astrology", "c.physics") not in pairs
    assert all(e["spatial_layout"] is False for e in edges)

    fine_cards = load_fine(ROOT / "data/fine/fine_v1.jsonl")
    nbrs = cci.shortlist_cross_cutting_neighbors(
        {"id": "disc.tibetology", "label": "Tibetology", "description": "Tibetan language and culture"},
        fine_cards,
        rg.REGIONAL_GEOGRAPHY_DOMAINS,
        limit=8,
    )
    nbr_ids = [n["id"] for n in nbrs]
    assert "f.region_tibet" in nbr_ids
    assert "f.language_linguistics" in nbr_ids


def test_compositional_complexity_and_fine_to_coarse_rollup():
    from lifeimage import neurosymbolic_extract as nx

    cards = load_cards(ROOT / "data/coarse/seed_v3.jsonl") + load_fine(ROOT / "data/fine/fine_v1.jsonl")
    by_id = {c["id"]: c for c in cards}

    malala_stmt = (
        "Malala studies a particular strain of bacterial disease which affects the lifestyle of "
        "edinburgh pigeons depending upon which restaurant's cuisines they eat leftovers from."
    )
    fake_pred_trap = {
        "coarse": [("c.physical_health", 0.77), ("c.restaurants_dining", 0.73), ("c.hospitality_work", 0.71)],
        "fine": [("f.restaurant", 0.88)],
        "ranked": [
            {"id": "f.restaurant", "score": 0.88},
            {"id": "c.physical_health", "score": 0.77},
            {"id": "c.hospitality_work", "score": 0.73},
            {"id": "c.science_research_work", "score": 0.50},
        ],
    }
    comp = nx.assess_compositional_complexity(malala_stmt, fake_pred_trap, by_id)
    assert comp["is_complex"] is True
    assert "multi_clause_dependency" in comp["reasons"]
    assert "research_verb_object_mismatch" in comp["reasons"]
    assert "multi_sector_collision" in comp["reasons"]

    simple_stmt = "Dr. Marie Curie wrote her doctoral thesis on radioactivity."
    simple_pred = {
        "coarse": [("c.physics", 0.88), ("c.science_research_work", 0.84)],
        "fine": [],
        "ranked": [{"id": "c.physics", "score": 0.88}],
    }
    assert nx.assess_compositional_complexity(simple_stmt, simple_pred, by_id)["is_complex"] is False

    # Check fine-to-coarse rollup using an in-memory f.ornithology -> c.life_sciences node
    cards_ext = dict(by_id)
    cards_ext["f.ornithology_test"] = {
        "id": "f.ornithology_test",
        "label": "Ornithology",
        "level": "fine",
        "links": [{"id": "c.life_sciences", "rel": "upstream", "weight": 1.0}],
    }
    fine_to_parents = {"f.ornithology_test": [("c.life_sciences", 1.0)]}

    class MockCompositionalBackend:
        def generate_json(self, messages, *, temp, max_tokens, seed):
            return json.dumps({
                "role_split": {
                    "action_form": "scientific research / disease investigation",
                    "content_objects": ["bacterial disease", "Edinburgh pigeons lifestyle", "restaurant cuisines", "restaurant leftovers/waste"],
                    "settings": ["Edinburgh", "local restaurants"],
                },
                "agency": "investigator",
                "memberships": [
                    {"id": "c.science_research_work", "rel": "form", "hop": 0, "weight": 0.8, "confidence": 0.92},
                    {"id": "f.ornithology_test", "rel": "content", "hop": 1, "weight": 0.65, "confidence": 0.9},
                    {"id": "c.restaurants_dining", "rel": "setting", "hop": 2, "weight": 0.3, "confidence": 0.78},
                    {"id": "c.geography_science", "rel": "setting", "hop": 2, "weight": 0.25, "confidence": 0.75},
                ],
                "finer_specializations": [
                    {
                        "label": "Urban pigeon biology and foraging ecology",
                        "parent_id": "f.ornithology_test",
                        "chain": ["pigeons", "ornithology", "biology"],
                        "rel": "content",
                        "hop": 1,
                        "confidence": 0.88,
                    }
                ],
                "excluded_role_traps": ["c.hospitality_work", "c.physical_health"],
                "confidence": 0.89,
                "reason": "Fine-to-coarse rollup across bacteriology/ornithology and attenuated restaurant setting.",
            }), 80

    res = nx.extract_compositional_with_llm(
        {"id": "malala.0", "statement": malala_stmt, "focus": "Malala"},
        fake_pred_trap,
        MockCompositionalBackend(),
        cards_ext,
        fine_to_parents,
    )
    assert res is not None
    assert res["role_split"]["action_form"] == "scientific research / disease investigation"
    assert "restaurant leftovers/waste" in res["role_split"]["content_objects"]
    assert "Edinburgh" in res["role_split"]["settings"]
    assert res["agency_mix"][0]["agency"] == "investigator"
    assert ("c.life_sciences", "content") in {(m["domain"], m["rel"]) for m in res["memberships"]}
    assert ("f.ornithology_test", "content") in {(m["domain"], m["rel"]) for m in res["fine_memberships"]}
    assert res["finer_specializations"][0]["chain"] == ["pigeons", "ornithology", "biology"]
    assert "c.hospitality_work" in res["excluded_role_traps"]

    rec = {
        "id": "malala.0",
        "statement": malala_stmt,
        "focus": "Malala",
        "confidence": res["confidence"],
        "band": "high",
        "domains": res["memberships"],
        "agency_mix": res["agency_mix"],
        "mappable": True,
    }
    assert nx.verify_extracted_event(rec, set(cards_ext), raw_prose=True) == []

    # Name-agnostic headless & pronoun subject handling
    headless_stmt = (
        "Studied a particular strain of bacterial disease which affects the lifestyle of "
        "Edinburgh pigeons depending upon which restaurant cuisines they eat leftovers from."
    )
    assert nx.assess_mappability(headless_stmt, focus="the researcher")["mappable"] is True
    assert nx.infer_agency_mix(headless_stmt, focus="the researcher")[0]["agency"] == "investigator"
    headless_comp = nx.assess_compositional_complexity(headless_stmt, fake_pred_trap, by_id)
    assert headless_comp["is_complex"] is True
    assert "multi_clause_dependency" in headless_comp["reasons"]
    assert "research_verb_object_mismatch" in headless_comp["reasons"]

    # University attendance ("studied at") stays participant
    assert nx.infer_agency_mix("Marie studied at the University of Paris.", focus="Marie")[0]["agency"] == "participant"

    # Anti-gaming subject-focus separation (non-focus relative clause award must NOT elevate focus depth)
    gaming_stmt = "She provides pedicures for Navi Pillay who won the nobel peace prize for human rights."
    gaming_pred = {
        "coarse": [("c.personal_appearance", 0.72), ("c.human_rights", 0.65)],
        "fine": [],
        "ranked": [{"id": "c.personal_appearance", "score": 0.72}, {"id": "c.human_rights", "score": 0.65}],
    }
    gaming_comp = nx.assess_compositional_complexity(gaming_stmt, gaming_pred, by_id)
    assert gaming_comp["is_complex"] is True
    assert "non_focus_relative_clause_trap" in gaming_comp["reasons"]
    depth_r, _ = nx.estimate_depth_from_event(
        {"statement": gaming_stmt, "focus": "She"},
        [{"domain": "c.personal_appearance", "rel": "form", "weight": 1.0}],
        by_id,
    )
    assert depth_r < 0.70

