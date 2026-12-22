"""Offline unit tests for LI.145 held-out split invariance and per-failure-type scorecard."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import li145_eval as ev


def test_stratified_split_deterministic_and_disjoint():
    events = ev.load_enriched_bank()
    assert len(events) >= 1700
    t1, h1 = ev.make_stratified_split(events, seed="li145-test")
    t2, h2 = ev.make_stratified_split(events, seed="li145-test")
    assert [e["id"] for e in t1] == [e["id"] for e in t2]
    assert [e["id"] for e in h1] == [e["id"] for e in h2]
    t_stmts = {ev._norm_stmt(e["statement"]) for e in t1}
    h_stmts = {ev._norm_stmt(e["statement"]) for e in h1}
    assert t_stmts.isdisjoint(h_stmts)
    assert 0.20 <= len(h1) / len(events) <= 0.35


def test_score_predictions_math():
    held = [
        {"id": "1", "domain_id": "f.a", "primary_coarse": "c.x", "second_domain": "c.y", "agency": "producer"},
        {"id": "2", "domain_id": "f.b", "primary_coarse": "c.z", "second_domain": None, "agency": "consumer"},
    ]
    preds = {
        "1": {"ranked_domains": ["f.a", "f.y"], "predicted_coarse": "c.x", "agency": "producer", "deterministic": True},
        "2": {"ranked_domains": ["f.a", "f.b"], "predicted_coarse": "c.x", "agency": "producer", "deterministic": False},
    }
    d2c = {"f.a": "c.x", "f.b": "c.z", "f.y": "c.y"}
    sc = ev.score_predictions(
        held,
        preds,
        domain_to_coarse=d2c,
        tws_negs=[{"excluded_domain": "f.a"}, {"excluded_domain": "f.b"}],
        tws_preds=[{"ranked_domains": ["f.a"]}, {"ranked_domains": ["f.a"]}],
        ws_negs=[{"excluded_domain": "f.a"}, {"excluded_domain": "f.b"}],
        ws_preds=[{"discarded_for_target": True}, {"discarded_for_target": False}],
    )
    assert sc["leaf_recall_at_1"] == 0.5
    assert sc["leaf_recall_at_5"] == 1.0
    assert sc["leaf_miss_rate"] == 0.5
    assert sc["wrong_coarse_rate"] == 0.5
    assert sc["second_domain_recall"] == 1.0
    assert sc["agency_accuracy"] == 0.5
    assert sc["trivial_word_sense_error_rate"] == 0.5
    assert sc["wrong_subject_error_rate"] == 0.5
    assert sc["deterministic_share"] == 0.5


def test_step2_exact_search_cache_and_lexicon(tmp_path):
    import numpy as np
    from lifeimage import li145_step2_bakeoff as b2

    calls = {"n": 0}

    def fake_enc(texts):
        calls["n"] += 1
        return np.array([[1.0, 0.0] if "bread" in t.lower() else [0.0, 1.0] for t in texts], dtype=np.float32)

    m1, hit1 = b2.encode_with_cache(["baking bread", "dental hygiene"], model_name="mock/emb", encode_fn=fake_enc, cache_dir=tmp_path)
    m2, hit2 = b2.encode_with_cache(["baking bread", "dental hygiene"], model_name="mock/emb", encode_fn=fake_enc, cache_dir=tmp_path)
    assert hit1 is False
    assert hit2 is True
    assert calls["n"] == 1
    assert np.allclose(m1, m2)

    # Exact tie-break sorts deterministically by domain_id
    ties = np.array([[0.5, 0.5, 0.5]], dtype=np.float32)
    ranked = b2.rank_deterministic(ties, ["f.zeta", "f.alpha", "f.mid"], top_k=3)
    assert ranked == [["f.alpha", "f.mid", "f.zeta"]]

    # Exact cosine search matches identical embedding vector
    cos = b2.exact_cosine_scores(np.array([[1.0, 0.0]], dtype=np.float32), m1)
    assert cos[0, 0] > cos[0, 1]


def test_step3_fine_to_coarse_chain_placement_order():
    from lifeimage import li145_step3_bakeoff as b3

    parents_of = {
        "f.sourdough_baking": {"c.cooking"},
        "c.cooking": {"c.food_and_drink"},
    }
    res = b3.build_fine_to_coarse_chain(
        [("f.sourdough_baking", 0.92), ("c.cooking", 0.80), ("c.unrelated", 0.40)],
        parents_of,
        facet="content",
    )
    assert res["trivial_word_flag"] is False
    assert res["chain"][0]["level"] == "fine"
    assert res["chain"][0]["domain_id"] == "f.sourdough_baking"
    assert res["chain"][1]["level"] == "coarse"
    assert res["chain"][1]["domain_id"] == "c.cooking"
    assert res["chain"][1]["graph_verified"] is True
    assert res["chain"][1]["graph_verified_confidence"] == 0.95
    assert 0.0 <= res["chain"][0]["confidence"] <= 1.0
    assert 0.0 <= res["facet_confidence"] <= 1.0
    assert res["chain"][0]["weight"] > res["chain"][1]["weight"] > res["chain"][2]["weight"]
    assert len(res["proposed_links"]) == 1
    pl = res["proposed_links"][0]
    assert pl["child"] == "f.sourdough_baking"
    assert pl["parent"] == "c.unrelated"
    assert pl["facet"] == "content"
    assert pl["status"] == "proposed"
    assert 0.0 < pl["weight"] <= 1.0
    assert 0.0 < pl["confidence"] <= 1.0

    orphan = b3.build_fine_to_coarse_chain([("c.cooking", 0.70)], parents_of, facet="content")
    assert orphan["trivial_word_flag"] is True
    assert 0.0 < orphan["trivial_word_confidence"] <= 1.0


def test_isotonic_calibrator_and_ece():
    from lifeimage import li145_step3_bakeoff as b3

    iso = b3.fit_isotonic_calibrator([-2.0, -1.0, 0.0, 1.0, 2.0, 3.0], [0, 0, 0, 1, 1, 1])
    p_lo = b3.calibrate_score(-1.5, iso)
    p_hi = b3.calibrate_score(2.5, iso)
    assert 0.01 <= p_lo <= p_hi <= 0.99
    ece = b3.expected_calibration_error([p_lo, p_hi], [0, 1])
    assert 0.0 <= ece <= 1.0


def test_neon_train_extractions_invariants():
    from tools import build_li145_neon_training_batch as nb

    p = ROOT / "data/library/li145/neon_train_extractions_v1.jsonl"
    assert p.exists()
    rc = nb.validate_file(p, root=ROOT)
    assert rc == 0
    rows = nb._read_jsonl(p)
    assert len(rows) >= 50
    held_keys = nb.load_held_out_keys(ROOT)
    for r in rows:
        assert r["split"] == "train"
        for k in ("title", "slug", "pin_id"):
            v = str(r.get(k) or "").strip().lower()
            assert v not in held_keys


def test_fix_li144_bank_staged_schema_and_no_investigator():
    from tools import fix_li144_bank_staged as fx

    def fake_llm(sys_p, user_p, temp, max_tok):
        if "independent agency judge" in sys_p:
            return {"agency": "producer", "confidence": 0.92, "reason": "produces research output"}
        return {
            "agency": "investigator",
            "agency_ruled": "producer",
            "agency_confidence": 0.9,
            "agency_reason": "research with output",
            "life_stage": "adulthood",
            "life_stage_confidence": 0.88,
            "sense_ok": True,
            "sense_note": "ok",
            "proposed_leaf": None,
            "proposed_leaf_confidence": 0.0,
            "propositions": [
                {
                    "subject": "Tariq",
                    "verb": "analyzed",
                    "content": "coastal erosion to model sea-level rise",
                    "span": "Tariq analyzed coastal erosion to model sea-level rise.",
                    "about_focus": True,
                    "status": "occurred",
                    "is_purpose": False,
                    "agency": "investigator",
                    "agency_confidence": 0.85,
                }
            ],
            "facets": [
                {
                    "facet": "form",
                    "facet_confidence": 0.9,
                    "chain": [
                        {"domain_id": "f.geomorphological_field_survey", "level": "fine", "weight": 0.9, "confidence": 0.86},
                        {"domain_id": "c.earth_sciences", "level": "coarse", "weight": 0.9, "confidence": 0.8},
                    ],
                }
            ],
            "second_domain": "c.computer_science",
            "second_domain_relation": "content",
            "second_domain_confidence": 0.72,
        }

    rec = fx.fix_single_event(
        {
            "id": "ev.test.fx1",
            "domain_id": "f.geomorphological_field_survey",
            "domain_name": "Geomorphological field survey",
            "focus": "Tariq",
            "agency": "investigator",
            "statement": "Tariq analyzed coastal erosion to model sea-level rise.",
        },
        coarse_known={"c.earth_sciences": "Earth sciences", "c.computer_science": "Computer science"},
        coarse_catalog="c.computer_science, c.earth_sciences",
        llm_call=fake_llm,
    )
    assert rec["agency"] == "producer"
    assert rec["agency_ruled"] == "producer"
    assert rec["agency_agreed"] is True
    assert rec["propositions"][0]["agency"] == "producer"
    assert rec["propositions"][0]["about_focus"] is True
    assert rec["propositions"][0]["status"] == "occurred"
    assert rec["life_stage"] == "adulthood"
    chain = rec["facets"][0]["chain"]
    assert chain[0]["weight"] > chain[1]["weight"]
    assert 0.01 <= chain[0]["confidence"] <= 0.99
