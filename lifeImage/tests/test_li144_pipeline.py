"""Offline unit tests for LI.144 training-bank preparation, biography fetcher, and seeded paragraph sampler."""
from __future__ import annotations

import json
import sys
import urllib.error
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import wiki_bio_sampler as wbs
from tools import fetch_li144_biographies as flb
from tools import fetch_li144_mundane_biographies as flm
from tools import prepare_li144_training_bank as prep


def test_deterministic_bank_repair_clean_invariants():
    rep = prep.repair_bank_deterministic(root=ROOT, dry_run=True)
    assert rep["after_unknown_domain_events"] == 0
    assert rep["after_duplicate_statements"] == 0
    assert rep["unique_leaf_domains"] >= 400


def test_enrich_single_event_and_hard_negative_with_mock_llm():
    known = {"c.finance_accounting": "Finance", "c.medical_care": "Medical care", "c.sport_participation": "Sport"}
    catalog = ", ".join(sorted(known))

    def fake_llm(sys_p, user_p, temp, max_tok):
        if "independent agency auditor" in sys_p:
            return {"agency": "consumer", "reason": "client uses advisory service"}
        if "2 hard negative" in sys_p:
            return {
                "trivial_word_sense": {
                    "statement": "Omar watched a Celtic football match in Glasgow with his brother.",
                    "focus": "Omar",
                    "shared_word": "Celtic",
                    "true_coarse_hint": "c.sport_participation",
                },
                "wrong_subject": {
                    "statement": "Tariq sat beside Dr. Mei Chen while she transcribed ancient Celtic manuscripts.",
                    "target_subject": "Tariq",
                    "actual_actor": "Mei Chen",
                    "should_discard_for_target": True,
                },
            }
        return {
            "propositions": [
                {
                    "subject": "Elena",
                    "verb": "met with",
                    "content": "financial adviser about retirement savings",
                    "agency": "consumer",
                    "span": "Elena met with a financial adviser about retirement savings.",
                }
            ],
            "agency": "consumer",
            "agency_reason": "client receiving advisory service",
            "second_domain": "c.medical_care",
            "second_domain_reason": "cross-check test",
        }

    rec = prep.enrich_single_event(
        {
            "id": "ev.test.1",
            "domain_id": "f.financial_advisory",
            "domain_name": "Financial advisory",
            "statement": "Elena met with a financial adviser about retirement savings.",
            "focus": "Elena",
            "agency": "producer",
            "upstream": {"c.finance_accounting": 1.0},
        },
        known_ids=known,
        coarse_catalog=catalog,
        llm_call=fake_llm,
    )
    assert rec["agency_original"] == "producer"
    assert rec["agency_main"] == "consumer"
    assert rec["agency_check"] == "consumer"
    assert rec["agency_agreed"] is True
    assert rec["agency"] == "consumer"
    assert rec["agency_changed"] is True
    assert len(rec["propositions"]) == 1
    assert rec["second_domain"] == "c.medical_care"

    neg = prep.generate_leaf_hard_negative(
        "f.celtic_studies",
        "Celtic studies",
        "A scholar translated an Old Irish manuscript.",
        known_ids=known,
        coarse_catalog=catalog,
        llm_call=fake_llm,
    )
    assert len(neg["negatives"]) == 2
    assert neg["negatives"][0]["hard_negative_type"] == "trivial_word_sense"
    assert neg["negatives"][0]["true_coarse_hint"] == "c.sport_participation"
    assert neg["negatives"][1]["hard_negative_type"] == "wrong_subject"
    assert neg["negatives"][1]["should_discard_for_target"] is True


def test_wikipedia_biographies_list_invariants():
    rows = wbs.load_biography_list(ROOT / "data/library/li144/wikipedia_biographies.jsonl")
    assert len(rows) >= 100
    titles = [r["title"] for r in rows]
    assert len(titles) == len(set(titles))
    train_titles = {r["title"] for r in rows if r["split"] == "train"}
    held_titles = {r["title"] for r in rows if r["split"] == "held_out"}
    assert train_titles.isdisjoint(held_titles)
    assert 0.20 <= len(held_titles) / len(rows) <= 0.40

    by_sec = Counter(r["sector"] for r in rows)
    assert len(by_sec) == 16
    assert all(cnt >= 5 for cnt in by_sec.values())

    by_angle = Counter(r["angle_group"] for r in rows)
    assert all(cnt >= 5 for cnt in by_angle.values())


def test_pinned_fetcher_and_seeded_paragraph_sampler(tmp_path):
    class _FakeResp:
        def __init__(self, payload):
            self._raw = json.dumps(payload).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return self._raw

    class _FakeOpener:
        def __init__(self):
            self.urls = []

        def open(self, req, timeout=20):
            self.urls.append(req.full_url)
            return _FakeResp({
                "parse": {
                    "title": "Marie Curie",
                    "pageid": 20408,
                    "revid": 123456789,
                    "text": {
                        "*": (
                            "<p>Marie Curie conducted pioneering research on radioactivity and won two Nobel Prizes.<sup class='reference'>[1]</sup></p>"
                            "<h2><span class='mw-headline'>Early life</span></h2>"
                            "<p>She grew up in Warsaw where she attended clandestine classes at the Flying University during her youth.</p>"
                            "<h2><span class='mw-headline'>References</span></h2>"
                            "<p>1. Quinn, Susan (1995).</p>"
                        )
                    },
                }
            })

    lp = tmp_path / "bios.jsonl"
    cd = tmp_path / "cache"
    lp.write_text(
        json.dumps({
            "title": "Marie Curie",
            "lang": "en",
            "sector": "s.science",
            "coarse_domain": "c.physics",
            "angle_group": "experimental_sciences",
            "split": "held_out",
            "pageid": None,
            "revid": None,
            "url": "https://en.wikipedia.org/wiki/Marie_Curie",
        }) + "\n",
        encoding="utf-8",
    )

    opener = _FakeOpener()
    res = flb.fetch_all(list_path=lp, cache_dir=cd, opener=opener, delay_s=0.0)
    assert res["fetched_and_pinned"] == 1
    assert not res["errors"]

    pinned = wbs.load_biography_list(lp)[0]
    assert pinned["pageid"] == 20408
    assert pinned["revid"] == 123456789

    # Re-fetch with --force uses pinned oldid=<revid>
    flb.fetch_all(list_path=lp, cache_dir=cd, opener=opener, delay_s=0.0, force=True)
    assert "oldid=123456789" in opener.urls[-1]

    # Seeded paragraph getter is deterministic and preserves attested/claimed tier
    p1 = wbs.get_random_paragraph("seed-abc", split="held_out", list_path=lp, cache_dir=cd, min_chars=40)
    p2 = wbs.get_random_paragraph("seed-abc", split="held_out", list_path=lp, cache_dir=cd, min_chars=40)
    assert p1 == p2
    assert p1["revid"] == 123456789
    assert p1["tier"] == ("attested" if p1["has_citation"] else "claimed")


def test_fetch_pinned_biography_retries_on_429():
    class _FakeResp:
        def __init__(self, payload):
            self._raw = json.dumps(payload).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return self._raw

    class _FlakyOpener:
        def __init__(self):
            self.calls = 0

        def open(self, req, timeout=20):
            self.calls += 1
            if self.calls == 1:
                raise urllib.error.HTTPError(
                    req.full_url,
                    429,
                    "Too Many Requests",
                    {"Retry-After": "3"},
                    None,
                )
            return _FakeResp({
                "parse": {
                    "title": "Ada Lovelace",
                    "pageid": 974,
                    "revid": 987654321,
                    "text": {
                        "*": (
                            "<p>Ada Lovelace was an English mathematician known for her work on the "
                            "Analytical Engine and her published notes on the first algorithm.<sup class='reference'>[1]</sup></p>"
                        )
                    },
                }
            })

    waits: list[float] = []
    opener = _FlakyOpener()
    doc = flb.fetch_pinned_biography(
        {"title": "Ada Lovelace", "lang": "en"},
        opener=opener,
        base_backoff_s=1.0,
        sleep_fn=lambda s: waits.append(s),
    )
    assert opener.calls == 2
    assert len(waits) == 1
    assert waits[0] >= 3.0
    assert doc["revid"] == 987654321
    assert doc["cited_paragraph_count"] == 1


def test_mundane_biography_fetchers_and_sampler(tmp_path):
    class _RawResp:
        def __init__(self, body: bytes):
            self._body = body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return self._body

    bias_payload = {
        "features": [
            {"name": "hard_text", "type": {"_type": "Value", "dtype": "string"}},
            {"name": "profession", "type": {"_type": "ClassLabel", "names": ["accountant", "nurse"]}},
        ],
        "rows": [
            {
                "row_idx": i,
                "row": {
                    "hard_text": (
                        f"Person {i} is a licensed {'accountant' if i < 3 else 'nurse'} working in a busy "
                        f"neighborhood {'tax practice preparing small business filings and payroll' if i < 3 else 'clinic caring for outpatient families and coordinating follow-ups'}."
                    ),
                    "profession": 0 if i < 3 else 1,
                },
            }
            for i in range(6)
        ],
    }
    loc_search_payload = {
        "results": [
            {"title": "Interview with a Portland baker", "url": "https://www.loc.gov/item/afc2020001/"}
        ]
    }
    loc_item_payload = {
        "item": {
            "id": "https://www.loc.gov/item/afc2020001/",
            "title": "Interview with a Portland baker",
            "subject": ["bakers", "artisan bread"],
            "description": ["Oral history interview with a contemporary neighborhood baker."],
        },
        "resources": [
            {"fulltext_file": "https://www.loc.gov/resource/afc2020001/transcript.txt"}
        ],
    }
    loc_transcript = (
        "WEBVTT\n\n00:00:01.000 --> 00:00:09.000\n"
        "I wake up around four in the morning to check the sourdough starter and preheat the deck ovens "
        "before the rest of the bakery crew arrives for the morning shift.\n\n"
        "After the loaves come out, we pack orders for three local cafes and sweep the flour off the benches.\n"
    )
    bls_index_html = (
        "<html><body>"
        "<a href='/careeroutlook/2023/interview/electrician.htm'>Electrician interview</a>"
        "</body></html>"
    )
    bls_article_html = (
        "<html><head><title>Interview with an electrician</title></head><body>"
        "<h1>Interview with an electrician</h1>"
        "<p>I completed a four-year apprenticeship learning residential wiring, safety codes, and troubleshooting circuit breakers across older homes.</p>"
        "<p>Last Modified Date: January 1, 2023</p>"
        "</body></html>"
    )

    gv_payload = [
        {
            "id": 9001,
            "link": "https://globalvoices.org/2024/05/01/vietnam-tailor-story/",
            "title": {"rendered": "A tailor in Hue preserves traditional sewing skills"},
            "content": {
                "rendered": (
                    "<p>Nguyen runs a small tailoring shop near the river in Hue where she fits custom coats and repairs uniforms for local teachers.</p>"
                    "<p>Every morning she buys silk and cotton bolts at the Dong Ba market before opening the shutters for customers.</p>"
                )
            },
        }
    ]
    oa_payload = {
        "results": [
            {"orcid": "https://orcid.org/0000-0001-2345-6789", "display_name": "Sokha Dara"}
        ]
    }
    orcid_person_payload = {
        "name": {"given-names": {"value": "Sokha"}, "family-name": {"value": "Dara"}},
        "biography": {
            "content": (
                "I am a public-health pharmacist based in Phnom Penh focusing on rural clinic supply chains, "
                "essential medicine storage, and training community health workers in cold-chain checks."
            )
        },
        "keywords": {"keyword": [{"content": "pharmacy"}, {"content": "public health"}]},
    }

    class _MultiSourceOpener:
        def __init__(self):
            self.bias_calls = 0

        def open(self, req, timeout=20):
            url = req.full_url
            if "datasets-server.huggingface.co/rows" in url:
                self.bias_calls += 1
                if self.bias_calls == 1:
                    raise urllib.error.HTTPError(url, 429, "Too Many Requests", {"Retry-After": "2"}, None)
                if "offset=0&" in url:
                    return _RawResp(json.dumps(bias_payload).encode("utf-8"))
                return _RawResp(json.dumps({"rows": []}).encode("utf-8"))
            if "collections/occupational-folklife-project/" in url:
                if "sp=1" in url:
                    return _RawResp(json.dumps(loc_search_payload).encode("utf-8"))
                return _RawResp(json.dumps({"results": []}).encode("utf-8"))
            if "loc.gov/item/afc2020001/" in url:
                return _RawResp(json.dumps(loc_item_payload).encode("utf-8"))
            if "transcript.txt" in url:
                return _RawResp(loc_transcript.encode("utf-8"))
            if "bls.gov/careeroutlook/subject/interview.htm" in url:
                return _RawResp(bls_index_html.encode("utf-8"))
            if "bls.gov/careeroutlook/subject/youre-a-what.htm" in url:
                return _RawResp(b"<html><body></body></html>")
            if "bls.gov/careeroutlook/2023/interview/electrician.htm" in url:
                return _RawResp(bls_article_html.encode("utf-8"))
            if "globalvoices.org/wp-json/wp/v2/posts" in url:
                if "search=vietnam" in url:
                    return _RawResp(json.dumps(gv_payload).encode("utf-8"))
                return _RawResp(b"[]")
            if "api.openalex.org/authors" in url:
                if "country_code:KH" in url:
                    return _RawResp(json.dumps(oa_payload).encode("utf-8"))
                return _RawResp(json.dumps({"results": []}).encode("utf-8"))
            if "pub.orcid.org/v3.0/0000-0001-2345-6789/person" in url:
                return _RawResp(json.dumps(orcid_person_payload).encode("utf-8"))
            raise AssertionError(f"Unexpected URL: {url}")

    mp = tmp_path / "mundane.jsonl"
    mcd = tmp_path / "mundane_cache"
    waits: list[float] = []
    res = flm.fetch_all_mundane(
        list_path=mp,
        cache_dir=mcd,
        sources=("bias_in_bios", "loc_ofp", "bls_career_outlook", "global_voices", "orcid_global"),
        bias_per_occ=3,
        loc_count=1,
        bls_count=1,
        gv_per_region=1,
        orcid_per_country=1,
        delay_s=0.0,
        opener=_MultiSourceOpener(),
        sleep_fn=waits.append,
    )
    assert not res["errors"]
    assert len(waits) == 1 and waits[0] >= 2.0
    assert res["by_source"]["bias_in_bios"] == 6
    assert res["by_source"]["loc_ofp"] == 1
    assert res["by_source"]["bls_career_outlook"] == 1
    assert res["by_source"]["global_voices"] == 1
    assert res["by_source"]["orcid_global"] == 1

    rows = wbs.load_biography_list(mp)
    splits = {r["split"] for r in rows}
    assert splits == {"train", "held_out"}

    p1 = wbs.get_random_paragraph("seed-m1", split="all", source="mundane", list_path=mp, cache_dir=mcd, min_chars=40)
    p2 = wbs.get_random_paragraph("seed-m1", split="all", source="mundane", list_path=mp, cache_dir=mcd, min_chars=40)
    assert p1 == p2
    assert p1["tier"] == "claimed"
    assert p1["source"] in ("bias_in_bios", "loc_ofp", "bls_career_outlook", "global_voices", "orcid_global")

    p_loc = wbs.get_random_paragraph("seed-loc", split="all", source="loc_ofp", list_path=mp, cache_dir=mcd, min_chars=40)
    assert p_loc["source"] == "loc_ofp"
    assert "WEBVTT" not in p_loc["text"]

    p_gv = wbs.get_random_paragraph("seed-gv", split="all", source="global_voices", list_path=mp, cache_dir=mcd, min_chars=40)
    assert p_gv["source"] == "global_voices"
    assert p_gv["region"] == "vietnam"

    p_or = wbs.get_random_paragraph("seed-or", split="all", source="orcid_global", list_path=mp, cache_dir=mcd, min_chars=40)
    assert p_or["source"] == "orcid_global"
    assert p_or["region"] == "KH"


def test_hard_negative_shared_word_validator():
    assert prep._is_valid_shared_word("Byzantine", "Byzantinology", "She studied imperial charters.") is True
    assert prep._is_valid_shared_word("enzyme", "Enzymology", "He measured reaction kinetics.") is True
    assert prep._is_valid_shared_word("shell", "Malacology", "She collected a marine shell on the shore.") is True
    assert prep._is_valid_shared_word("leaf", "Assyriology", "He translated a cuneiform tablet.") is False
    assert prep._is_valid_shared_word("leaflet", "Bushcraft and wilderness survival", "He built a shelter.") is False
