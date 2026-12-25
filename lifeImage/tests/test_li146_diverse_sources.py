"""Offline unit tests for LI.146 real first-person + resume/CV source bank builder."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import li146_diverse_sources as ds


def test_guard_blocks_sealed_test():
    with pytest.raises(ValueError, match="sealed"):
        ds.guard_not_sealed_test(Path("lifeImage/data/library/li146/paragraphs_test.jsonl"))


def test_mask_contacts():
    text = "Reach me at alice.smith@example.org or +1 (415) 555-0199 for details."
    masked, n = ds.mask_contacts(text)
    assert n == 2
    assert "alice.smith@example.org" not in masked
    assert "555-0199" not in masked
    assert "[EMAIL]" in masked and "[PHONE]" in masked


def test_is_strong_first_person():
    good = (
        "I moved to Accra in 2019 to teach secondary school mathematics. "
        "During my first year I built a weekend study club with my colleagues, "
        "and I helped me grow far more patient in the classroom than I expected."
    )
    assert ds.is_strong_first_person(good)
    assert not ds.is_strong_first_person("Maya studied dentistry at university and worked in a clinic for many years.")
    assert not ds.is_strong_first_person("I like tea.")


def test_format_orcid_cv_block_named_and_headless():
    rec = {
        "orcid-identifier": {"path": "0000-0001-2345-6789"},
        "person": {
            "name": {
                "given-names": {"value": "Elena"},
                "family-name": {"value": "Rostova"},
            },
            "biography": {"content": "Applied marine ecologist studying coral recovery. Contact elena@uni.edu."},
        },
        "activities-summary": {
            "employments": {
                "affiliation-group": [
                    {
                        "summaries": [
                            {
                                "employment-summary": {
                                    "role-title": "Senior Marine Biologist",
                                    "organization": {"name": "Pacific Reef Institute"},
                                    "start-date": {"year": {"value": "2018"}},
                                    "end-date": None,
                                }
                            }
                        ]
                    }
                ]
            },
            "educations": {
                "affiliation-group": [
                    {
                        "summaries": [
                            {
                                "education-summary": {
                                    "role-title": "PhD in Marine Biology",
                                    "organization": {"name": "University of Otago"},
                                    "start-date": {"year": {"value": "2012"}},
                                    "end-date": {"year": {"value": "2016"}},
                                }
                            }
                        ]
                    }
                ]
            },
        },
    }
    named = ds.format_orcid_cv_block(rec, headless=False)
    assert named is not None
    assert named["style"] == "resume_cv"
    assert named["focus"] == "Elena Rostova"
    assert "elena@uni.edu" not in named["text"]
    assert "[EMAIL]" in named["text"]
    assert "Senior Marine Biologist" in named["text"]
    assert "PhD in Marine Biology" in named["text"]
    assert named["licence"] == "CC0 1.0 (ORCID Public Data)"
    assert named["url"] == "https://orcid.org/0000-0001-2345-6789"

    headless = ds.format_orcid_cv_block(rec, headless=True)
    assert headless is not None
    assert headless["focus"] == "I"
    assert headless["text"].startswith("- ")
