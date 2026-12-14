"""Tests for CPU-first multi-event statement decomposition & separate context modifiers (c82fb409)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import bf_bts_export as bts
from lifeimage import multi_event_decompose as med
from lifeimage import neurosymbolic_extract as nx


def test_single_and_coupled_episodes_stay_atomic():
    s1 = "Marcus cooked and served vegetable soup for dinner."
    r1 = med.decompose_statement_cpu(s1, focus="Marcus")
    assert r1["is_multi_event"] is False
    assert len(r1["atomic_events"]) == 1
    assert r1["links"] == []

    s2 = "Priya tutored first-year undergraduate students in linear algebra."
    r2 = med.decompose_statement_cpu(s2, focus="Priya")
    assert r2["is_multi_event"] is False


def test_multi_event_splits_and_context_classification():
    # Causal trigger after job loss
    r_loss = med.decompose_statement_cpu(
        "After losing his retail warehouse job during the downturn, he attended evening welding classes to switch trades.",
        focus="he",
    )
    assert r_loss["is_multi_event"] is True
    assert len(r_loss["atomic_events"]) == 2
    assert r_loss["links"][0]["relation"] == "causal_trigger"
    assert "lost" in r_loss["atomic_events"][0]["statement"].lower()
    assert "welding classes" in r_loss["atomic_events"][1]["statement"].lower()

    # Privilege context
    r_priv = med.decompose_statement_cpu(
        "Born into a wealthy family of physicians in Boston, she graduated from medical school.",
        focus="she",
    )
    assert r_priv["is_multi_event"] is True
    assert r_priv["links"][0]["relation"] == "privilege_context"

    # Adversity context
    r_adv = med.decompose_statement_cpu(
        "Despite working night shifts, he completed his engineering degree.",
        focus="he",
    )
    assert r_adv["is_multi_event"] is True
    assert r_adv["links"][0]["relation"] == "adversity_context"

    # Temporal prior ("Having retired... caring for aging father")
    r_ret = med.decompose_statement_cpu(
        "Having retired from municipal teaching at sixty-two, he spent mornings caring for his aging father at home.",
        focus="he",
    )
    assert r_ret["is_multi_event"] is True
    assert len(r_ret["atomic_events"]) == 2
    assert r_ret["links"][0]["relation"] == "temporal_prior"


def test_cpu_first_escalation_only_when_confidence_below_threshold():
    calls = {"n": 0}

    class MockDecompBackend:
        def generate_json(self, messages, *, temp, max_tokens, seed):
            calls["n"] += 1
            return json.dumps({
                "is_multi_event": True,
                "confidence": 0.89,
                "atomic_events": [
                    {"index": 0, "statement": "She organized neighborhood volunteers in Osaka.", "focus": "she"},
                    {"index": 1, "statement": "She launched a municipal recycling cooperative.", "focus": "she"},
                ],
                "links": [
                    {"source_idx": 0, "target_idx": 1, "relation": "enabler_prerequisite", "confidence": 0.86, "cue_span": "and then"}
                ],
            }), 40

    backend = MockDecompBackend()
    # High-confidence CPU split should NOT call LLM
    hi = med.decompose_statement(
        "Born into a wealthy family of physicians in Boston, she graduated from medical school.",
        focus="she",
        backend=backend,
        use_llm=True,
    )
    assert hi["method"] == "cpu_rule"
    assert calls["n"] == 0

    # Ambiguous "and then" clause (conf=0.62) MUST escalate to LLM
    lo = med.decompose_statement(
        "She organized neighborhood volunteers in Osaka and then launched a municipal recycling cooperative.",
        focus="she",
        backend=backend,
        use_llm=True,
    )
    assert lo["method"] == "llm_fallback"
    assert calls["n"] == 1
    assert lo["links"][0]["relation"] == "enabler_prerequisite"


def test_extract_profile_decomposition_and_bts_validation():
    clf = nx.NeurosymbolicClassifier(ROOT).fit()
    items = [
        {
            "id": "dec.priv.01",
            "statement": "Born into a wealthy family of physicians in Boston, she graduated from medical school.",
            "focus": "she",
        },
        {
            "id": "dec.adv.02",
            "statement": "Despite working night shifts, he completed his engineering degree.",
            "focus": "he",
        },
    ]
    extracted, summary = nx.extract_profile(items, clf, use_llm=False, decompose_multi_event=True)
    assert summary["decomposed_inputs"] == 2
    assert summary["atomic_events_created"] == 4
    assert len(extracted) == 4
    assert summary["verification_errors"] == 0

    by_id = {r["id"]: r for r in extracted}
    priv_target = by_id["dec.priv.01.a1"]
    assert priv_target["context_modifiers"]["pure_depth"] == priv_target["depth"]
    assert priv_target["context_modifiers"]["privilege_shift"] < 0
    assert priv_target["context_modifiers"]["contextual_depth"] < priv_target["depth"]

    adv_target = by_id["dec.adv.02.a1"]
    assert adv_target["context_modifiers"]["pure_depth"] == adv_target["depth"]
    assert adv_target["context_modifiers"]["adversity_shift"] > 0
    assert adv_target["context_modifiers"]["contextual_depth"] > adv_target["depth"]

    for rec in extracted:
        if rec["band"] != "abstain":
            bts_rec = bts.event_to_bts_record(rec)
            assert bts.validate_bts_record(bts_rec) == []
            assert bts_rec["event_links"]["source_statement_id"] in ("dec.priv.01", "dec.adv.02")
            assert bts_rec["event_links"]["related_events"]
