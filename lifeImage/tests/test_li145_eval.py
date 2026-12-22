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
