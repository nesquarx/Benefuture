"""Reference categorisation sheet (author's correction sheet for 30 held-out events): round trip, record shape, selection, and the prompt guard.

The guard is permanent: no statement and no multi-word label of these reference events may ever appear in a `prompts/*.md` file, so the
author's corrected categorisations stay a clean held-out test of the prompted extractors.
"""
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("reference_sheet", ROOT / "tools" / "reference_sheet.py")
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)

SHEET = rs.DRAFT_SHEET
DRAFTS = rs.DRAFT_RECORDS


@pytest.fixture(scope="module")
def drafts():
    return rs.read_jsonl(DRAFTS)


@pytest.fixture(scope="module")
def catalogue():
    return rs.load_catalogue()


def reference_record_sets():
    sets = [rs.read_jsonl(DRAFTS)]
    if rs.AUTHOR_RECORDS.exists():
        sets.append(rs.read_jsonl(rs.AUTHOR_RECORDS))
    return sets


def test_draft_sheet_round_trips_unchanged(catalogue):
    text = SHEET.read_text(encoding="utf-8")
    records = rs.parse_sheet(text, catalogue, status="draft")
    assert rs.render_sheet(records) == text


def test_draft_records_match_the_sheet(drafts, catalogue):
    assert rs.parse_sheet(SHEET.read_text(encoding="utf-8"), catalogue, status="draft") == drafts
    assert {r["status"] for r in drafts} == {"draft"}


def test_parse_defaults_to_author_status_and_honours_skip(catalogue):
    text = SHEET.read_text(encoding="utf-8")
    first = re.search(r"^## 1\. .*\n.*\n", text, re.M)
    edited = text[: first.end()] + "skip: wrong scale\n" + text[first.end():]
    records = rs.parse_sheet(edited, catalogue)
    assert records[0]["status"] == "skip" and records[0]["skip_reason"] == "wrong scale"
    assert {r["status"] for r in records[1:]} == {"author"}


def test_parse_reads_author_edits(catalogue):
    text = SHEET.read_text(encoding="utf-8")
    edited = text.replace("form: pickpocketing, theft from the person,", "form: theft from the person, pickpocketing,", 1)
    edited = edited.replace("target selection (predicted)", "target selection (demonstrated)", 1)
    rec = rs.parse_sheet(edited, catalogue)[0]
    assert rec["events"][0]["form"][:2] == ["theft from the person", "pickpocketing"]
    assert rec["events"][0]["competence"][-1] == {"label": "target selection", "basis": "demonstrated"}


@pytest.mark.parametrize("bad", [
    ("competence: sleight of hand (demonstrated),", "competence: sleight of hand,"),
    ("mode: occurred", "mode: happened"),
    ("world blank", "world 3"),
    ("duration 1 second", "duration one second"),
])
def test_parse_rejects_malformed_lines(catalogue, bad):
    text = SHEET.read_text(encoding="utf-8").replace(bad[0], bad[1], 1)
    with pytest.raises(rs.SheetError):
        rs.parse_sheet(text, catalogue)


def test_quantities_shape(drafts):
    for r in drafts:
        for ev in r["events"]:
            q = ev["quantities"]
            ts = q["timespan"]
            assert set(ts) == {"start", "end", "duration", "recurrence", "span_unit"}
            assert (ts["duration"] is None) == (ts["span_unit"] is None)
            if ts["duration"]:
                assert ts["duration"]["unit"] in rs.UNITS and ts["duration"]["value"] >= 0
            assert q["counts"]["world"] is None
            assert isinstance(q["costs"], list)


def test_records_shape(drafts, catalogue):
    for r in drafts:
        assert r["statement"] == catalogue[r["id"]]["text"]
        ids = [e["id"] for e in r["events"]]
        assert ids == [f"e{i}" for i in range(1, len(ids) + 1)]
        for ev in r["events"]:
            assert ev["mode"] in rs.MODES
            assert ev["form"], f"{r['id']} {ev['id']}: form is never empty"
            for c in ev["competence"]:
                assert c["basis"] in rs.BASES
            if ev["mode"] != "occurred":
                assert all(c["basis"] == "predicted" for c in ev["competence"]), "profile statements predict competence"
            for link in ev["links"]:
                assert link["other"] in ids and link["other"] != ev["id"]
        if r["lang"] != "en":
            assert r.get("translation")


def test_selection_spans_the_requested_variety(drafts):
    """30 held-out items: all six scale bands, 6+ sectors, 4+ harm, 2+ compound, 2+ stated quantities, 2+ profile-like, 1+ non-English."""
    assert len(drafts) == 30 and len({r["id"] for r in drafts}) == 30
    assert set(Counter(r["scale_band"] for r in drafts)) == {"momentary", "minutes", "hours-day", "weeks-months", "years", "lifetime-generations"}
    assert len({r["sector_hint"] for r in drafts}) >= 6
    assert sum(r["harm"] for r in drafts) >= 4
    assert sum("compound" in r["shapes"] for r in drafts) >= 2
    assert sum(len(r["events"]) > 1 for r in drafts) >= 2
    assert sum("quantity" in r["shapes"] for r in drafts) >= 2
    assert sum("profile" in r["shapes"] for r in drafts) >= 2
    assert sum(r["lang"] != "en" for r in drafts) >= 1


def held_out_phrases(records):
    phrases = set()
    for r in records:
        phrases.add(r["statement"])
        if r.get("translation"):
            phrases.add(r["translation"])
        for ev in r["events"]:
            phrases.add(ev["text"])
            labels = [l for f in ("form", "content", "outcome", "setting") for l in ev[f]] + [c["label"] for c in ev["competence"]]
            phrases |= {l for l in labels if len(l.split()) > 1}
    return phrases


def _norm(text):
    return re.sub(r"\s+", " ", text.lower())


def test_reference_statements_and_labels_never_in_prompts():
    prompts = {p.name: _norm(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "prompts").glob("*.md"))}
    assert prompts
    leaks = []
    for records in reference_record_sets():
        for phrase in sorted(held_out_phrases(records)):
            pat = re.compile(r"(?<!\w)" + re.escape(_norm(phrase)) + r"(?!\w)")
            hits = [name for name, text in prompts.items() if pat.search(text)]
            if hits:
                leaks.append(f"{phrase!r} in {', '.join(hits)}")
    assert not leaks, "held-out reference phrases found in prompts:\n" + "\n".join(leaks)
