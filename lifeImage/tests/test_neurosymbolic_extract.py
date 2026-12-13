"""Tests for `lifeimage/neurosymbolic_extract.py` (strictly non-gold, no dense embeddings)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import neurosymbolic_extract as nx


class MockLlmBackend:
    def generate_json(self, messages, *, temp, max_tokens, seed):
        payload = json.loads(messages[-1]["content"])
        first = payload["shortlist"][0]["id"]
        return json.dumps({
            "domains": [{"id": first, "weight": 1.0, "channel": "doing", "confidence": 0.86}],
            "confidence": 0.86,
            "reason": "matched primary activity domain",
        }), 25


def test_split_and_agency_and_weight_conservation():
    events = nx.split_profile_text(
        "Dr. Marie Curie wrote her doctoral thesis on radioactivity. She bought laboratory glassware. She cared for her sister.",
        focus="Marie Curie",
    )
    assert len(events) == 3
    m1 = nx.infer_agency_mix(events[0]["statement"])
    assert m1[0]["agency"] == "producer" and abs(sum(x["weight"] for x in m1) - 1.0) < 1e-6

    m_ex = nx.infer_agency_mix("She bought a spectrometer at auction.")
    assert {x["agency"]: x["weight"] for x in m_ex} == {"participant": 0.8, "producer": 0.1, "beneficiary": 0.1}

    parts = nx.conserve_decomposition_weights(1.0, [{"year": 1, "weight": 1}, {"year": 2, "weight": 2}, {"year": 3, "weight": 1}])
    assert abs(sum(p["weight"] for p in parts) - 1.0) < 1e-6


def test_fit_predict_verify_and_public_trace(tmp_path):
    clf = nx.NeurosymbolicClassifier(ROOT).fit()
    # Save / reload round-trip
    model_path = tmp_path / "clf.joblib"
    clf.save(model_path)
    clf2 = nx.NeurosymbolicClassifier.load(model_path)

    trace_events = nx.events_from_public_trace("marie-curie")
    assert len(trace_events) >= 15
    assert all(e["tier"] == "attested" for e in trace_events)

    gaps_file = tmp_path / "gaps.jsonl"
    extracted, summary = nx.extract_profile(
        trace_events[:10],
        clf2,
        backend=MockLlmBackend(),
        use_llm=True,
        gaps_path=gaps_file,
    )
    assert summary["total_events"] == 10
    assert summary["verification_errors"] == 0
    assert summary["fidelity_non_abstain_share"] >= 0.8
    for rec in extracted:
        assert 0.0 < rec["confidence"] < 1.0
        assert nx.verify_extracted_event(rec, clf2.card_ids) == []

    # Regression: professor/position trace row must not misfire onto manufacturing or digital tools
    prof_rows = [r for r in trace_events if "professor" in (r.get("label_raw") or "").lower()]
    assert prof_rows
    prof_ext, _ = nx.extract_profile(prof_rows, clf2, use_llm=False)
    prof_doms = {m["domain"] for m in prof_ext[0]["domains"]}
    assert prof_doms & {"c.higher_education", "c.teaching_profession", "c.science_research_work", "c.research_training"}
    assert not (prof_doms & {"c.manufacturing", "c.digital_tool_use"})
