"""Test-first unit tests for LI.146 Task 4 domain sourcing fetcher (code only, no labelling)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import li146_domain_sourcing as ds


def test_mask_contact_details():
    s = "Contact alice.smith@example.org or call +1 (555) 234-5678 for bookings."
    masked, n = ds.mask_contact_details(s)
    assert "alice.smith@example.org" not in masked
    assert "234-5678" not in masked
    assert "[EMAIL]" in masked
    assert "[PHONE]" in masked
    assert n >= 2


def test_filter_and_cap_domain_name_echoes():
    sents = [
        "Dental studies prepares clinicians for oral care across community clinics.",
        "Students in dental studies practice tooth restoration on simulators.",
        "Clinicians examine enamel decay, gum disease, and jaw alignment daily.",
        "Preventive cleanings reduce cavities and support long-term patient health.",
        "Dental studies graduates often complete supervised hospital rotations.",
    ]
    kept = ds.select_sentences_with_name_cap(sents, domain_label="Dental studies", max_total=4, max_name_share=0.25)
    assert len(kept) <= 4
    echo_count = sum(1 for x in kept if "dental studies" in x.lower())
    assert echo_count <= 1
    assert all(x in sents for x in kept)


def test_fetch_domain_sentences_mock_opener():
    class _FakeResp:
        def __init__(self, body: bytes):
            self._body = body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return self._body

    class _FakeOpener:
        def open(self, req, timeout=20):
            url = req.full_url
            if "list=search" in url:
                return _FakeResp(json.dumps({
                    "query": {"search": [{"title": "Sourdough", "pageid": 101}]}
                }).encode("utf-8"))
            return _FakeResp(json.dumps({
                "parse": {
                    "title": "Sourdough",
                    "pageid": 101,
                    "revid": 999,
                    "text": {"*": (
                        "<p>Sourdough uses wild yeast and lactic acid bacteria to ferment flour and water into dough. "
                        "Bakers shape the loaves by hand and score the crust before baking in a hot deck oven. "
                        "For inquiries write baker@example.com about starter cultures and regional grains.</p>"
                    )},
                }
            }).encode("utf-8"))

    rows = ds.fetch_domain_sources(
        {"id": "f.sourdough_baking", "label": "Sourdough baking", "aliases": []},
        opener=_FakeOpener(),
        max_sentences=4,
        max_name_share=0.25,
        delay_s=0.0,
    )
    assert len(rows) >= 2
    for r in rows:
        assert r["domain_id"] == "f.sourdough_baking"
        assert r["licence"] == "CC BY-SA 4.0"
        assert r["url"].startswith("https://en.wikipedia.org/")
        assert "baker@example.com" not in r["text"]
        assert r["verbatim_from_page"] is True
