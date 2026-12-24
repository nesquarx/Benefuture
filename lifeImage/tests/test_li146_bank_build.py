"""Unit tests for LI.146 real-text bank builder & linter (CI-safe)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import li146_bank_build as bb


def test_guard_blocks_sealed_test():
    with pytest.raises(ValueError, match="sealed"):
        bb.guard_not_sealed_test(Path("lifeImage/data/library/li146/paragraphs_test.jsonl"))


def test_infer_focus_for_paragraph():
    # Named third-person paragraph
    f1 = bb.infer_focus_for_paragraph(
        "Nabeel Rajab led human rights campaigns in Bahrain. Nabeel Rajab later wrote letters from prison."
    )
    assert f1 == "Nabeel Rajab"

    # First-person narrative with no dominant third-party person
    f2 = bb.infer_focus_for_paragraph(
        "I moved to Lisbon last autumn and started my apprenticeship at a small bakery. I woke up at four every morning."
    )
    assert f2 == "I"

    # Newsletter boilerplate with no person focus -> None
    f3 = bb.infer_focus_for_paragraph(
        "This story is part of Undertones newsletter. Subscribe here. You can support this coverage by donating here."
    )
    assert f3 is None


def test_lint_bank_records_catches_faults_and_aggregates_new_domains():
    valid_ids = {"f.dental_studies", "c.health", "f.doctorate"}
    records = [
        {
            "id": "p1",
            "text": "Maya studied dentistry at university.",
            "review_status": "auto_high_conf",
            "acts": [
                {
                    "verb": "studied",
                    "span": "studied dentistry",
                    "actor": "focus",
                    "relations": {"form": ["f.dental_studies"], "content": [], "outcome": [], "setting": []},
                },
                {
                    "verb": "asked",
                    "span": "nonexistent phrase",
                    "actor": "other",
                    "relations": {"form": ["f.dental_studies"], "content": [], "outcome": [], "setting": []},
                },
            ],
            "new_domains": [{"name": "Honours and namings", "description": "Awards and namings"}],
        },
        {
            "id": "p2",
            "text": "Email me at foo@example.com about dentistry.",
            "review_status": "needs_review",
            "acts": [
                {
                    "verb": "studied",
                    "span": "about dentistry",
                    "actor": "focus",
                    "relations": {"form": ["f.fake_domain"], "content": [], "outcome": [], "setting": []},
                }
            ],
            "new_domains": [{"name": "honours and namings", "description": "Awards and namings"}],
        },
    ]
    report = bb.lint_bank_records(records, valid_ids)
    assert report["empty_text"] == 0
    assert report["invalid_domain_ids"] == 1
    assert report["non_verbatim_spans"] == 1
    assert report["other_acts_with_relations"] == 1
    assert report["contact_leaks"] == 1
    assert report["auto_high_conf"] == 1
    assert report["needs_review"] == 1
    # Recurring new domain suggested across >= 2 distinct texts
    assert report["recurring_new_domains"] == [{"name": "honours and namings", "count": 2, "paragraphs": ["p1", "p2"]}]


def test_lint_bank_records_flags_empty_text():
    valid_ids = {"f.dental_studies"}
    records = [
        {
            "id": "p_empty",
            "text": "   ",
            "review_status": "auto_high_conf",
            "acts": [
                {
                    "verb": "studied",
                    "span": "studied dentistry",
                    "actor": "focus",
                    "relations": {"form": ["f.dental_studies"], "content": [], "outcome": [], "setting": []},
                }
            ],
        }
    ]
    report = bb.lint_bank_records(records, valid_ids)
    assert report["empty_text"] == 1


def test_has_contact_leak_ignores_isbn_and_npi():
    assert not bb.has_contact_leak("Published in 2014 (ISBN 978-0-3164-2332-8).")
    assert not bb.has_contact_leak("NPI Number is #1184676843 in public registry.")
    assert not bb.has_contact_leak("See doi:10.1097/01.wcb.0000145666.68576.71 for data.")
    assert bb.has_contact_leak("Call +1 555-234-5678 for details.")
    assert bb.has_contact_leak("Write to alice@example.org.")


def test_lint_bank_records_catches_deep_audit_faults():
    valid_ids = {"f.dental_studies"}
    records = [
        {
            "id": "p_deep",
            "text": "Maya studied dentistry. Maya studied dentistry.",
            "review_status": "needs_review",
            "acts": [
                {
                    "verb": "studied",
                    "span": "studied dentistry",
                    "actor": "focus",
                    "relations": {"form": ["f.dental_studies"], "content": [], "outcome": [], "setting": []},
                    "confidence": 0.9,
                },
                {
                    "verb": "studied",
                    "span": "studied dentistry",
                    "actor": "focus",
                    "relations": {"form": [], "content": [], "outcome": [], "setting": []},
                },
            ],
        }
    ]
    rep = bb.lint_bank_records(records, valid_ids)
    assert rep["dup_act_in_para"] == 1
    assert rep["focus_empty_rels_without_no_leaf_fits"] == 1
    assert rep["missing_act_confidence"] == 1


def test_lint_bank_records_catches_prevention_guardrails():
    valid_ids = {"f.master_s_degree"}
    records = [
        {
            "id": "p_boiler",
            "focus": "John Smith interview conducted by Jane Doe, 2012-03-01",
            "text": "Recorded at the offices in Houston, Texas.",
            "review_status": "needs_review",
            "acts": [],
        },
        {
            "id": "p_verb_deg",
            "focus": "Baharuddin (ID)",
            "text": "Citation [E&N:10] and ongoing master's degree study.",
            "review_status": "needs_review",
            "acts": [
                {
                    "verb": "E&N:10",
                    "span": "E&N:10",
                    "actor": "focus",
                    "status": "ongoing",
                    "outcome_strength": "strong",
                    "relations": {"form": [], "content": [], "outcome": ["f.master_s_degree"], "setting": []},
                    "confidence": 0.9,
                }
            ],
        },
    ]
    rep = bb.lint_bank_records(records, valid_ids)
    assert rep["zero_act_para"] == 1
    assert rep["boilerplate_text"] == 1
    assert rep["bad_focus"] == 2
    assert rep["non_verb_token"] == 1
    assert rep["ongoing_conferred_degree"] == 1


def test_lint_bank_corpus_catches_dups_and_dev_overlap(tmp_path):
    import json

    b1 = tmp_path / "b1.jsonl"
    b2 = tmp_path / "b2.jsonl"
    dev = tmp_path / "paragraphs_dev.jsonl"
    row = {
        "id": "p1",
        "focus": "Maya Lin",
        "text": "Maya Lin designed a memorial in Washington DC after winning a competition.",
        "review_status": "needs_review",
        "acts": [
            {
                "verb": "designed",
                "span": "designed a memorial",
                "actor": "focus",
                "status": "occurred",
                "relations": {"form": ["f.architecture"], "content": [], "outcome": [], "setting": []},
                "confidence": 0.9,
            }
        ],
    }
    b1.write_text(json.dumps(row) + "\n")
    b2.write_text(json.dumps(row) + "\n")
    dev.write_text(json.dumps({"id": "dev1", "text": row["text"]}) + "\n")
    rep = bb.lint_bank_corpus([b1, b2], {"f.architecture"}, dev_path=dev)
    assert rep["dup_ids"] == 1
    assert rep["dup_texts"] == 1
    assert rep["dev_overlap"] == 2


def test_lint_bank_records_catches_r9_guardrails():
    valid_ids = {"c.higher_education"}
    records = [
        {
            "id": "p_r9",
            "focus": "Imad Fareeq Al Zangana Al Zangana",
            "life_stage": "adult",
            "text": "He studied here [citation needed ].",
            "review_status": "needs_review",
            "acts": [
                {
                    "verb": "studied",
                    "span": "studied here",
                    "actor": "focus",
                    "status": "occurred",
                    "life_stage": "youth",
                    "outcome_text": "accepted a position",
                    "outcome_strength": "strong",
                    "relations": {
                        "form": ["c.higher_education"],
                        "content": [],
                        "outcome": [],
                        "setting": ["c.higher_education"],
                    },
                    "confidence": 0.9,
                }
            ],
        }
    ]
    rep = bb.lint_bank_records(records, valid_ids)
    assert rep["dup_domain_across_slots"] == 1
    assert rep["outcome_text_without_outcome"] == 1
    assert rep["life_stage_mismatch"] == 1
    assert rep["wiki_citation_needed"] == 1
    assert rep["duplicated_focus_surname"] == 1


def test_lint_bank_records_catches_npi_and_condolence_boilerplate():
    records = [
        {
            "id": "p_npi",
            "focus": "Suyen Chong",
            "text": "Ms. Suyen Chong's NPI Number is #1184676843 and has been listed in the NPI registry for 12 years.",
            "review_status": "needs_review",
            "acts": [{"verb": "listed", "span": "listed", "actor": "other", "relations": {}, "confidence": 0.9}],
        },
        {
            "id": "p_condolence",
            "focus": "Moko Jumbies",
            "text": "My sincere condolences to his family, and all the wonderful Moko Jumbies.",
            "review_status": "needs_review",
            "acts": [{"verb": "condolences", "span": "condolences", "actor": "other", "relations": {}, "confidence": 0.9}],
        },
    ]
    rep = bb.lint_bank_records(records, set())
    assert rep["boilerplate_text"] == 2
