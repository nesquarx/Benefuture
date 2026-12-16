"""Dry-run & spool tests for `tools/local_loop.py` (no LLM downloads required)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import local_loop as ll


class CycleMockBackend:
    """Produces valid `domain_refine_events` (agreed v0+v1) and `source_statement` answers."""

    def __init__(self, model_tag: str = "local-mlx:mock"):
        self.model_tag = model_tag
        self.load_seconds = 0.01

    def generate_json(self, messages, *, temp, max_tokens, seed):
        payload = json.loads(messages[-1]["content"].split("\n", 1)[1])
        tt = payload["task_type"]
        if tt == "candidate_event_rarity":
            anchor_id = payload["input"]["anchors"][0]["id"]
            return json.dumps({
                "verdict": "approximated",
                "reason": "The event is a narrower subset of the cited anchor population.",
                "picks": [{
                    "anchor": anchor_id,
                    "relation": "subset",
                    "factor": 0.4,
                    "low": 0.2,
                    "high": 0.8,
                    "reason": "Narrower activity within the anchor domain cohort.",
                }],
                "derivation": None,
            }), 30

        if tt == "candidate_event_relevance":
            return json.dumps({
                "verdict": "judged",
                "relevant": True,
                "better_domain_hint": None,
                "confidence": 0.87,
                "reason": "The described act directly matches the proposed domain.",
            }), 18

        if tt == "source_statement":
            item = payload["input"]["item"]
            ans = {
                "verdict": "written",
                "reason": "concrete individual act matching the table class",
                "statement": f"Nadia attended {item['what'].lower()[:40]} at the local centre in Lyon.",
                "focus": "Nadia",
            }
            return json.dumps(ans), 20

        cand = payload["input"]["candidate"]
        ans = {
            "verdict": "accept_new_fine",
            "verdict_confidence": 0.86,
            "name": f"{cand['label'][:35].strip()} practice",
            "name_confidence": 0.88,
            "alias_target": None,
            "aliases": [{"text": cand["label"].lower()[:40], "confidence": 0.82}],
            "upstream": {"c.early_childhood_education": 0.7, "c.school_education": 0.3},
            "upstream_confidences": {"c.early_childhood_education": 0.86, "c.school_education": 0.75},
            "typed_parents": [{"id": "c.teaching_profession", "rel": "via_content", "weight": 0.5, "confidence": 0.77}],
            "reason": "Concrete educational domain sub-activity.",
            "candidate_events": [
                {
                    "relation_type": "form",
                    "agency": "producer",
                    "focus": "Clara",
                    "statement": "Clara organised a structured morning storytelling circle for toddlers at the centre.",
                    "cadence_hint": "day",
                    "track": "high_value",
                    "suggested_source_hint": "national early childhood care registry",
                    "confidences": {"relation_type": 0.89, "agency": 0.87, "cadence": 0.84, "track": 0.86, "naturalness": 0.91},
                },
                {
                    "relation_type": "competence",
                    "agency": "participant",
                    "focus": "Samir",
                    "statement": "Samir practiced phonetic picture matching games during early years training.",
                    "cadence_hint": "week",
                    "track": "high_value",
                    "suggested_source_hint": "early educator training log",
                    "confidences": {"relation_type": 0.85, "agency": 0.84, "cadence": 0.81, "track": 0.85, "naturalness": 0.9},
                },
                {
                    "relation_type": "outcome",
                    "agency": "beneficiary",
                    "focus": "Mila",
                    "statement": "Mila received a preschool readiness progress report from her teacher in June.",
                    "cadence_hint": "year",
                    "track": "high_value",
                    "suggested_source_hint": "municipal preschool assessment statistics",
                    "confidences": {"relation_type": 0.86, "agency": 0.88, "cadence": 0.83, "track": 0.86, "naturalness": 0.9},
                },
            ],
        }
        return json.dumps(ans), 80

    def peak_gb(self):
        return 0.5


@pytest.mark.full
def test_full_cycle_with_mock_backend_and_spool(tmp_path):
    loop_dir = tmp_path / "loop"
    backend = CycleMockBackend()
    summary = ll.run_cycle_with_backend(
        backend,
        root=ROOT,
        loop_dir=loop_dir,
        domains_per_cycle=2,
        events_per_cycle=2,
        rarity_per_cycle=2,
        model_tag="local-mlx:mock",
        run_profiles=True,
        profile_slugs=["marie-curie"],
    )
    assert summary["cycle"] == 1
    assert summary["stage_a"]["agreed"] == 2
    assert summary["stage_a"]["candidate_events_added"] == 6
    assert summary["stage_b"]["drafted_added"] + summary["stage_b"]["relevance_judged"] == 2
    assert summary["stage_b"]["rarity_approximated"] == 2
    assert summary["stage_c_profiles"]["total_bts_invalid"] == 0
    assert summary["stage_c_profiles"]["coarse_top2_hit_rate"] is not None
    assert summary["stage_d_bf_export"]["bts"]["invalid_templates"] == 0
    assert (loop_dir / "state.json").exists()
    assert (loop_dir / "approximated_rarity_local.jsonl").exists()
    assert (loop_dir / "bf_domain_graph_v1.json").exists()
    assert (loop_dir / "bf_bts_templates_v1.jsonl").exists()
    assert (loop_dir / "public_profiles" / "marie-curie_lifeimage.png").exists()

    # Check cycle 2 prepares distinct unseen candidates & specs/rows in spool mode
    prep2 = ll.prepare_cycle(root=ROOT, loop_dir=loop_dir, domains_per_cycle=2, events_per_cycle=2, rarity_per_cycle=2)
    assert prep2["cycle"] == 2
    state = ll.load_state(loop_dir)
    assert set(prep2["manifest"]["domain_candidate_ids"]).isdisjoint(set(state["seen_domain_ids"]))
    b2_ids = set(prep2["manifest"]["source_first_spec_ids"]) | set(prep2["manifest"]["relevance_row_ids"])
    assert len(b2_ids) == 2
    assert b2_ids.isdisjoint(set(state["seen_spec_ids"]))
    assert set(prep2["manifest"]["rarity_event_ids"]).isdisjoint(set(state["seen_rarity_ids"]))


def test_canary49_post_fix_helpers():
    from tools import cleanup_and_reprocess_bank as crb

    # 1. Non-c.* upstream keys dropped & remaining c.* weights renormalized
    cleaned_up = ll.prune_nonsensical_upstreams(
        "f.aerodynamics_and_airflow_study",
        "Aerodynamics and airflow study",
        {"c.physics": 0.6, "c.mechanical_engineering": 0.173333, "s.technology": 0.226667},
    )
    assert set(cleaned_up) == {"c.physics", "c.mechanical_engineering"}
    assert abs(sum(cleaned_up.values()) - 1.0) <= 1e-5

    # 2. Field inference from canonical upstream IDs (earth_sciences plural -> science)
    assert ll.infer_field_from_upstream({"c.earth_sciences": 0.6, "c.geography_science": 0.4}) == "science"

    # 3. Active 'conducted field measurements' becomes producer, while passive/noun uses stay consumer
    assert (
        ll.normalize_event_agency(
            "Ramon conducted field measurements of river flow velocities to assess sediment transport patterns near the irrigation intake.",
            "Ramon",
            "consumer",
        )
        == "producer"
    )
    assert (
        ll.normalize_event_agency(
            "A reading was conducted for Varsha in Colombo, where the practitioner used a crystal ball.",
            "Varsha",
            "consumer",
        )
        == "consumer"
    )
    assert (
        ll.normalize_event_agency(
            "Mwangi visited a local elder in Mombasa who used his facial structure to advise him on his personal conduct and social standing.",
            "Mwangi",
            "consumer",
        )
        == "consumer"
    )

    # 4. Conflicting double global city stripped cleanly while preserving district/neighborhood names
    fixed_s, changed = crb._fix_conflicting_double_city(
        "Nawal Al-Qahtani in Dubai conducted a field survey to document glacial moraine formations in Toronto.",
        "Nawal",
    )
    assert changed is True
    assert fixed_s == "Nawal Al-Qahtani conducted a field survey to document glacial moraine formations in Toronto."

    kept_s, changed2 = crb._fix_conflicting_double_city(
        "Aoi Zhou in Tokyo watched a live jazz concert at a small venue in Shimokitazawa last Saturday.",
        "Aoi",
    )
    assert changed2 is False
    assert kept_s == "Aoi Zhou in Tokyo watched a live jazz concert at a small venue in Shimokitazawa last Saturday."

    # 5. Multi-word capitalized role & bare role opening & workshop/producer agency fixes
    s_mc, f_mc, ch_mc = crb._fix_role_opening(
        "An Evolutionary Biologist models speciation events using genomic data.",
        "Evolutionary Biologist",
    )
    assert ch_mc is True
    assert s_mc == "An evolutionary biologist models speciation events using genomic data."
    assert f_mc == "evolutionary biologist"

    s_br, f_br, ch_br = crb._fix_role_opening(
        "Philosopher evaluates the limits of human perception.",
        "Philosopher",
    )
    assert ch_br is True
    assert s_br == "A philosopher evaluates the limits of human perception."
    assert f_br == "philosopher"

    assert (
        ll.normalize_event_agency(
            "Aoife Andersson in Athens attended a clinical nutrition workshop where she learned how metabolomics can personalize dietary advice.",
            "Aoife",
            "consumer",
        )
        == "participant"
    )
    assert (
        ll.normalize_event_agency(
            "Christian set up the temporary broadband station in the remote valley to monitor the swarm of micro-tremors.",
            "Christian",
            "consumer",
        )
        == "producer"
    )
