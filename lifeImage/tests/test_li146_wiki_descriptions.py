"""Offline unit tests for the batched Wikipedia domain description & confirm-or-escalate runner."""
from __future__ import annotations

import io
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import li146_wiki_descriptions as wd


def test_clean_wiki_first_sentence_strips_ipa_and_caps():
    raw = "Spintronics (/spɪnˈtrɒnɪks/), also known as spin electronics, is the study of the intrinsic spin of the electron. It has applications in memory."
    out = wd.clean_wiki_first_sentence(raw)
    assert "(/" not in out
    assert "spin electronics" in out
    assert out.endswith("electron.")

    short_two = "Mixology is art. Bartenders prepare cocktails, bitters, and infusions using measured techniques."
    out2 = wd.clean_wiki_first_sentence(short_two)
    assert "Bartenders prepare cocktails" in out2


def test_score_wiki_match_exact_and_rejects_homonyms():
    ok, conf, reason = wd.score_wiki_match(
        "Spintronics",
        "Spintronics",
        "Spintronics is the study of the intrinsic spin of the electron.",
        parents=("Physics",),
    )
    assert ok and conf >= 0.90 and reason == "exact_title"

    bad, _, reason_b = wd.score_wiki_match(
        "Relevance",
        "Relevance",
        "Relevance is a 2014 film directed by Jane Doe.",
        parents=("Philosophy",),
    )
    assert not bad and "media_homonym" in reason_b

    bad2, _, reason_c = wd.score_wiki_match(
        "Geochronological field sampling",
        "Field hockey",
        "Field hockey is a team sport of the hockey family.",
        parents=("Earth science",),
    )
    assert not bad2 and "low_overlap" in reason_c

    # Reject journal homonyms unless label itself mentions journal
    bad_j, _, reason_j = wd.score_wiki_match(
        "Clinical biochemistry",
        "Clinical Biochemistry",
        "Clinical Biochemistry is a peer-reviewed scientific journal published by Elsevier.",
        parents=("Chemistry",),
    )
    assert not bad_j and reason_j == "journal_homonym"

    # Strip empty parentheses and /ˈ.../ wiki residue
    cleaned = wd.clean_wiki_first_sentence("Bioinformatics ( ; ) /ˌbaɪoʊ/ (listen) is an interdisciplinary field that develops methods for biological data.")
    assert "()" not in cleaned and "(listen)" not in cleaned and "/ˌ" not in cleaned
    assert "( ; )" not in cleaned


def test_fetch_wiki_batch_handles_redirects_and_disambiguation(monkeypatch):
    class _FakeResp(io.BytesIO):
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    def _fake_urlopen(req, timeout=10.0):
        body = {
            "query": {
                "normalized": [{"from": "spintronics", "to": "Spintronics"}],
                "redirects": [{"from": "Spin electronics", "to": "Spintronics"}],
                "pages": {
                    "10": {
                        "pageid": 10,
                        "title": "Spintronics",
                        "extract": "Spintronics is the study of the intrinsic spin of the electron.",
                        "fullurl": "https://en.wikipedia.org/wiki/Spintronics",
                    },
                    "20": {
                        "pageid": 20,
                        "title": "Mercury",
                        "extract": "Mercury may refer to several things.",
                        "pageprops": {"disambiguation": ""},
                        "fullurl": "https://en.wikipedia.org/wiki/Mercury",
                    },
                    "-1": {"title": "NoSuchThingXYZ", "missing": ""},
                },
            }
        }
        return _FakeResp(json.dumps(body).encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    out = wd.fetch_wiki_batch(["spintronics", "Spin electronics", "Mercury", "NoSuchThingXYZ"])
    assert out["spintronics"]["title"] == "Spintronics"
    assert out["Spin electronics"]["title"] == "Spintronics"
    assert "Mercury" not in out  # disambiguation filtered out
    assert "NoSuchThingXYZ" not in out


def test_confirm_and_miss_escalation_prompts():
    cp = wd.build_confirm_prompt("Dental studies", ("Health",), "Dentistry", "Dentistry is the branch of medicine dealing with teeth.")
    assert "confirmed" in cp
    assert "Dental studies" in cp

    mp = wd.build_miss_escalation_prompt("Conducting hiring interviews", ("Human resources",), "Interviews")
    assert "too_fine_compound" in mp
    assert "constituent_activity_skill" in mp
    assert "related_cross_cutting_skill" in mp
