"""Test-first unit tests for LI.146 Task 2 Pre-step (sentences, coreference, PERSON/ORG spans)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import li146_prestep as pre


def test_split_sentences_preserves_verbatim_and_abbreviations():
    text = "Dr. Marie Curie moved to Paris. She taught at the U.S. pavilion."
    sents = pre.split_sentences(text)
    assert len(sents) == 2
    assert sents[0]["text"] == "Dr. Marie Curie moved to Paris."
    assert sents[1]["text"] == "She taught at the U.S. pavilion."
    for s in sents:
        assert text[s["start"] : s["end"]] == s["text"]


def test_person_and_org_span_detection():
    text = (
        "Marie Curie studied at the University of Paris and collaborated with Pierre Curie "
        "before addressing the World Health Organization."
    )
    ents = pre.extract_person_org_spans(text, focus="Marie Curie")
    by_text = {e["text"]: e for e in ents}
    assert "Marie Curie" in by_text
    assert by_text["Marie Curie"]["type"] == "PERSON"
    assert by_text["Marie Curie"]["is_focus"] is True
    assert 0.0 < by_text["Marie Curie"]["confidence"] <= 1.0

    assert any(e["text"] == "Pierre Curie" and e["type"] == "PERSON" and e["is_focus"] is False for e in ents)
    assert any("University of Paris" in e["text"] and e["type"] == "ORG" and e["is_focus"] is False for e in ents)
    assert any("World Health Organization" in e["text"] and e["type"] == "ORG" for e in ents)


def test_focus_coreference_tracks_salience_and_other_person():
    t1 = "Ada Lovelace wrote notes on the engine. She published them in 1843."
    a1 = pre.annotate_paragraph(t1, focus="Ada Lovelace")
    she = [c for c in a1["coref"] if c["mention"].lower() == "she"]
    assert she and she[0]["is_focus"] is True and she[0]["resolved_to"] == "Ada Lovelace"
    assert she[0]["confidence"] >= 0.85

    t2 = "Marie worked with Pierre Curie. He measured the crystal."
    a2 = pre.annotate_paragraph(t2, focus="Marie Curie")
    he = [c for c in a2["coref"] if c["mention"].lower() == "he"]
    assert he and he[0]["is_focus"] is False and he[0]["resolved_to"] == "Pierre Curie"

    t3 = "I trained as a baker in Portland. My shift started before dawn."
    a3 = pre.annotate_paragraph(t3, focus="Jordan")
    first_p = [c for c in a3["coref"] if c["mention"].lower() in ("i", "my")]
    assert len(first_p) >= 2
    assert all(c["is_focus"] is True and c["resolved_to"] == "Jordan" and c["confidence"] >= 0.9 for c in first_p)


def test_prestep_prompt_context_formatting():
    ann = pre.annotate_paragraph(
        "Ada Lovelace wrote notes at the Royal Society. She revised the algorithm.",
        focus="Ada Lovelace",
    )
    ctx = pre.format_prestep_context(ann)
    assert "[S0]" in ctx and "[S1]" in ctx
    assert "Ada Lovelace" in ctx
    assert "Royal Society" in ctx
    assert "She -> Ada Lovelace" in ctx


def test_org_coreference_resolves_it_and_they():
    text = "Doctors Without Borders opened a clinic in Syria. It trained local nurses and they published reports."
    ann = pre.annotate_paragraph(text, focus="Doctors Without Borders", entity_kind="organisation")
    assert ann["entity_kind"] == "organisation"
    resolved = {(c["mention"].lower(), c["resolved_to"], c["is_focus"]) for c in ann["coref"]}
    assert ("it", "Doctors Without Borders", True) in resolved
    assert ("they", "Doctors Without Borders", True) in resolved
