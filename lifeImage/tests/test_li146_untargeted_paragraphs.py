"""Test-first unit tests for LI.146 Task 5 untargeted paragraphs (cached, masked, unlabelled)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import li146_untargeted_paragraphs as up


def test_tag_untargeted_paragraph():
    tags = up.tag_paragraph("I had planned to open my bakery in June, but the storm cancelled our lease and forced a setback.")
    assert "first_person" in tags
    assert "setback" in tags
    assert "unfulfilled_plan" in tags

    tags2 = up.tag_paragraph("Every morning I take the bus, buy groceries, and cook dinner for my kids.")
    assert "first_person" in tags2
    assert "everyday_event" in tags2


def test_fetch_untargeted_mock_opener():
    class _RawResp:
        def __init__(self, body: bytes):
            self._body = body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return self._body

    gv_posts = [
        {
            "id": 42,
            "link": "https://globalvoices.org/2025/01/01/daily-shift/",
            "content": {
                "rendered": (
                    "<p>I had planned to start my evening nursing classes last autumn, but a sudden clinic closure cancelled the cohort. Write me at nurse@example.org if you know a local program.</p>"
                )
            },
        }
    ]

    class _FakeOpener:
        def open(self, req, timeout=20):
            if "globalvoices.org" in req.full_url:
                return _RawResp(json.dumps(gv_posts).encode("utf-8"))
            return _RawResp(json.dumps({"results": []}).encode("utf-8"))

    rows = up.fetch_untargeted_paragraphs(
        gv_queries=("cancelled",),
        target_gv=1,
        target_loc=0,
        opener=_FakeOpener(),
        delay_s=0.0,
    )
    assert len(rows) == 1
    r = rows[0]
    assert r["unlabelled"] is True
    assert r["licence"] == "CC-BY 3.0 (Global Voices)"
    assert "nurse@example.org" not in r["text"]
    assert "[EMAIL]" in r["text"]
    assert r["masked_count"] >= 1
    assert "first_person" in r["tags"]
    assert "unfulfilled_plan" in r["tags"]
