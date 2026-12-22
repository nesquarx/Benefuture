"""Tests for `lifeimage/neurosymbolic_extract.py` (strictly non-gold, no dense embeddings)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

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


@pytest.mark.parametrize("text,scored", [
    ("Bayzo was a Maltese singer born in St. Paul's Bay.", "Bayzo was a Maltese singer."),
    ("She is an Indian-born chemist, born in Pune, who studies polymers.", "She is an Indian-born chemist, who studies polymers."),
    ("He was a farmer and politician born near Mt. Elgon.", "He was a farmer and politician."),
])
def test_a_describing_birthplace_is_not_scored_as_the_event(text, scored):
    assert nx._clean_query_text(text) == scored


@pytest.mark.parametrize("text", [
    "Ambedkar was born in Mhow.",
    "Their daughter was born in Lagos in May.",
    "It was a healthy baby born at home.",
    "The couple welcomed a son born in Kochi.",
    "She was born in Pune and became a chemist.",
])
def test_a_birth_that_is_the_event_is_kept(text):
    assert nx._clean_query_text(text) == text


def test_fit_predict_verify_and_public_trace(tmp_path, fitted_classifier):
    clf = fitted_classifier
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

    # Zero dead/zero-weight LR estimators after tol=1e-4 & English stopword filtering
    import numpy as np

    dead = [
        clf2.classes_[i]
        for i, est in enumerate(clf2.clf.estimators_)
        if float(np.linalg.norm(est.coef_)) <= 1e-6 or int(est.n_iter_[0]) == 0
    ]
    assert dead == []

    # Vectorized matrix expit must match sklearn OneVsRestClassifier.predict_proba to < 1e-10
    from scipy.special import expit

    X_chk = clf2.vectorizer.transform(["Coordinated weekly pediatric immunization outreach clinics."])
    fast_p = expit((X_chk @ clf2._coef_matrix.T).toarray()[0] + clf2._intercept_vec)
    slow_p = clf2.clf.predict_proba(X_chk)[0]
    assert float(np.max(np.abs(fast_p - slow_p))) < 1e-10

    # Stopword/polysemy regressions from 250-item saturation audit
    regression_cases = [
        ("bio.atkins", "Charles Atkins (1831–1898) was an American politician.", "Charles Atkins", {"c.political_participation", "c.public_administration"}, {"c.violence_assault"}),
        ("bio.bayzo", "Bayzo (3 April 1947 – 1 February 2018) was a Maltese singer born in St. Paul's Bay.", "Bayzo", {"c.music_making", "c.performing_arts"}, {"c.violence_assault"}),
        ("bio.smith", "He usually plays as a fullback, but can also play as a fly-half or winger.", "Rhyno Smith", {"c.sport_participation"}, {"c.music_making", "c.performing_arts"}),
        ("bio.logistics", "He held posts as the Head of the Logistics Department and as Minister of Cooperation in Indonesia.", "Bustanil Arifin", {"c.transport_logistics", "c.public_administration"}, {"c.personal_appearance"}),
        ("bio.chair", "He is the current Canada Research Chair in Child Well-Being.", "Michael J. MacKenzie", {"c.science_research_work", "c.higher_education"}, {"c.chemistry"}),
    ]
    reg_items = [{"id": cid, "statement": st, "focus": foc} for cid, st, foc, _, _ in regression_cases]
    reg_out, _ = nx.extract_profile(reg_items, clf2, use_llm=False, raw_prose=True)
    reg_by_id = {r["id"]: r for r in reg_out}
    for cid, _, _, want_any, forbid in regression_cases:
        rec = reg_by_id[cid]
        assert rec["mappable"] is True
        assert rec["verification_errors"] == []
        primary_dom = rec["domains"][0]["domain"]
        top_c = {d["domain"] for d in rec["domains"][:4]}
        assert top_c & want_any, f"{cid}: expected one of {want_any}, got {top_c}"
        assert primary_dom not in forbid, f"{cid}: unexpected primary {primary_dom} in {forbid}"


def test_non_mappable_events_explicitly_abstain(fitted_classifier):
    clf = fitted_classifier
    non_human_items = [
        {"id": "nm.geo", "statement": "Avery is an unincorporated community in Monroe County, Iowa, United States.", "focus": "Avery, Iowa"},
        {"id": "nm.lang", "statement": "Los experimentos se llevaron a cabo usando membranas con diferentes tamaños de poro.", "focus": "the researchers"},
        {"id": "nm.alloy", "statement": "Upon long term aging for 1100 h, the Cr containing Co-base alloy forms undesired intermetallic phases.", "focus": "the researchers"},
        {"id": "nm.fict", "statement": "Bucky O'Hare is a fictional character and the hero of comic books published by Continuity Comics.", "focus": "Bucky O'Hare"},
        {"id": "nm.ship", "statement": "HMS Berwick was a 74-gun third rate Vengeur-class ship of the line built for the Royal Navy.", "focus": "HMS Berwick"},
        {"id": "nm.dl", "statement": "Data from some individual datasets included in this download may be licensed under less restrictive terms.", "focus": "the researchers"},
    ]
    recs, summary = nx.extract_profile(non_human_items, clf, use_llm=False, raw_prose=True)
    assert summary["non_mappable_count"] == len(non_human_items)
    assert summary["verification_errors"] == 0
    for rec in recs:
        assert rec["mappable"] is False
        assert rec["band"] == "abstain"
        assert rec["domains"] == []
        assert str(rec.get("abstain_reason") or "").startswith("non_mappable:")
        assert rec.get("mappability_explanation")
