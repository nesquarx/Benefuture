"""Unit tests for `tools/fetch_open_eval_corpus.py` using mocked HTTP responses."""
from __future__ import annotations

import json
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import fetch_open_eval_corpus as foec


class _FakeResp:
    def __init__(self, payload: dict, status: int = 200):
        self._bytes = json.dumps(payload).encode("utf-8")
        self.status = status
        self.headers = {"Content-Type": "application/json"}

    def read(self) -> bytes:
        return self._bytes

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_reconstruct_openalex_abstract():
    inv = {"We": [0], "trained": [1], "clinical": [2], "workers": [3], "across": [4], "twelve": [5], "districts.": [6]}
    assert foec.reconstruct_openalex_abstract(inv) == "We trained clinical workers across twelve districts."
    assert foec.reconstruct_openalex_abstract(None) == ""
    assert foec.reconstruct_openalex_abstract({}) == ""


def test_extract_clean_sentences_filters_abbreviations_citations_and_boilerplate():
    prose = (
        "Dr. A. P. J. Abdul Kalam graduated from Madras Institute of Technology in 1960 and studied aerospace engineering.[1] "
        "He later served as the eleventh president of India from 2002 to 2007.[2] "
        "This article is a stub. "
        "Visit https://example.com for more details. "
        "Short fragment."
    )
    sents = foec.extract_clean_sentences(prose)
    assert len(sents) == 2
    assert sents[0].startswith("Dr. A. P. J. Abdul Kalam graduated")
    assert "[1]" not in sents[0]
    assert "serving" in sents[1] or "served as" in sents[1]
    assert all("stub" not in s.lower() and "https://" not in s.lower() for s in sents)


def test_fetch_corpus_dry_run():
    res = foec.fetch_corpus(count=12, dry_run=True)
    assert res["dry_run"] is True
    assert res["quotas"] == {"wikipedia": 6, "openalex": 3, "wikinews": 3}


def test_fetch_corpus_and_deduplication_with_mock_opener(tmp_path):
    def fake_opener(req, timeout=20.0):
        u = req.full_url
        if "en.wikipedia.org" in u:
            return _FakeResp({
                "query": {
                    "pages": {
                        "1": {
                            "title": "Sunita Williams",
                            "extract": (
                                "Sunita Williams graduated from the United States Naval Academy and became a helicopter test pilot. "
                                "She completed seven spacewalks while serving aboard the International Space Station."
                            ),
                        },
                        "2": {
                            "title": "Wole Soyinka",
                            "extract": (
                                "Wole Soyinka wrote plays and poems examining civic life and political power in West Africa. "
                                "He taught comparative literature at several universities in Nigeria and abroad."
                            ),
                        },
                    }
                }
            })
        if "api.openalex.org" in u:
            return _FakeResp({
                "results": [
                    {
                        "id": "https://openalex.org/W123456",
                        "title": "Community Solar Microgrids in Rural Bihar",
                        "abstract_inverted_index": {
                            "Engineers": [0],
                            "installed": [1],
                            "solar": [2],
                            "microgrids": [3],
                            "across": [4],
                            "forty": [5],
                            "villages": [6],
                            "to": [7],
                            "power": [8],
                            "evening": [9],
                            "classrooms": [10],
                            "and": [11],
                            "clinics.": [12],
                        },
                    }
                ]
            })
        if "en.wikinews.org" in u:
            return _FakeResp({
                "query": {
                    "pages": {
                        "10": {
                            "title": "Volunteers restore coastal wetlands",
                            "extract": "Local residents planted three thousand mangrove saplings along the delta estuary during Saturday morning cleanup.",
                        }
                    }
                }
            })
        raise AssertionError(f"Unexpected URL: {u}")

    pool = tmp_path / "open_internet_pool.jsonl"
    res1 = foec.fetch_corpus(out_path=pool, count=10, opener=fake_opener)
    assert res1["added_count"] == 6
    assert res1["total_count"] == 6
    assert res1["by_source"]["wikipedia"] == 4
    assert res1["by_source"]["openalex"] == 1
    assert res1["by_source"]["wikinews"] == 1
    assert res1["by_genre"]["resume"] >= 1
    assert res1["by_genre"]["biography"] >= 1
    assert res1["by_genre"]["prospectus"] == 1
    assert res1["by_genre"]["open_internet"] == 1

    # Re-running with same payloads adds 0 duplicates
    res2 = foec.fetch_corpus(out_path=pool, count=10, opener=fake_opener)
    assert res2["added_count"] == 0
    assert res2["total_count"] == 6


def test_open_json_falls_back_to_curl_on_ssl_error(monkeypatch):
    def failing_urlopen(*args, **kwargs):
        raise urllib.error.URLError(ssl.SSLCertVerificationError("self signed certificate in certificate chain"))

    monkeypatch.setattr(urllib.request, "urlopen", failing_urlopen)
    monkeypatch.setattr(foec, "_curl_get_bytes", lambda url, timeout=20.0: b'{"ok": true}')
    assert foec._open_json("https://en.wikipedia.org/w/api.php") == {"ok": True}
