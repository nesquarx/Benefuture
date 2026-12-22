"""Contact details of private people never reach the committed biography cache (author, 2026-12-22)."""
import json
from pathlib import Path

import pytest

from tools import fetch_li144_mundane_biographies as flm

CACHE = Path(__file__).resolve().parents[1] / "data/library/li144/mundane_cache"


@pytest.mark.parametrize("text,gone,kept", [
    ("He can be reached at 502-555-0121, by email info@example.com, or at http://www.example.com.", ["0121", "info@", "example.com"], "He can be reached at"),
    ("Her office is listed as: 3219 Sample Rd Dubuque, IA 52001-8401 and can be reached via phone at (563) 555-0140.", ["3219", "52001", "0140"], "Her office is listed as"),
    ("Address No. 201, Sec.2, Sample Road, Taipei, 112 Taiwan Email a.b@c.gov.tw Telephone 886-2-5550-0100 ext 12", ["201", "Sec.2", "a.b@", "5550"], "Address"),
    ("455 Sample Cir Suite D Rochester Hills, MI 48307-4774 is the office.", ["455", "48307"], "is the office"),
])
def test_contact_details_are_removed(text, gone, kept):
    out = flm.mask_contact_details(text)
    assert not [g for g in gone if g in out], out
    assert kept in out


@pytest.mark.parametrize("text", [
    "She worked there from 1998-2004 and supervised 76 graduates.",
    "He holds position No.5 and published 120 papers in 2019 2020 2021.",
    "The programme served 1,200 300 families; ISBN and grants of 250 000 dollars.",
    "In 2003 Drive for Peace held 12 Street concerts.",
])
def test_ordinary_numbers_are_kept(text):
    assert flm.mask_contact_details(text) == text


def test_written_docs_are_masked(tmp_path):
    p = tmp_path / "x.json"
    flm._write_json_atomic(p, {"url": "https://source.example/1", "paragraphs": [{"text": "Call (605) 555-0126 now."}]})
    d = json.loads(p.read_text())
    assert "0126" not in d["paragraphs"][0]["text"]
    assert d["url"] == "https://source.example/1"


def test_committed_cache_holds_no_contact_details():
    leaks = [f.name for f in sorted(CACHE.glob("*.json"))
             for q in json.loads(f.read_text(encoding="utf-8"))["paragraphs"] if flm.mask_contact_details(q["text"]) != q["text"]]
    assert leaks == []
