"""LI.130: a sourced in-field candidate pool from published international classifications (ISCED, ISCED-F, ISCO-08, COFOG, FORD, UNESCO FCS, SHA)."""
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

import pytest

from lifeimage import li130
from lifeimage.render.basemap import load_all_cards

ROOT = Path(__file__).resolve().parent.parent
POOL = ROOT / "data" / "library" / "li130" / "standard_candidates.jsonl"
SOURCES = ROOT / "data" / "library" / "li130" / "standard_sources.json"
BATCHES = ROOT / "data" / "batches"
KEYS = {"id", "label", "description", "standard", "code", "edition", "source_url", "field", "proposed_parents"}
NEW_PER_FIELD_MIN = {"academia": 25, "early_childhood": 25}


def _tool():
    spec = importlib.util.spec_from_file_location("build_dre", ROOT / "tools" / "build_domain_refine_events_batch.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _ids(paths):
    out = set()
    for p in paths:
        if not p.name.endswith(".answers.jsonl"):
            out |= {json.loads(l)["input"]["candidate"]["id"] for l in p.read_text(encoding="utf-8").splitlines()[1:] if l.strip()}
    return out


def _rows():
    assert POOL.exists(), "standard_candidates.jsonl is missing"
    return [json.loads(l) for l in POOL.read_text(encoding="utf-8").splitlines() if l.strip()]


@pytest.fixture(scope="module")
def cards():
    return load_all_cards(ROOT)


@pytest.fixture(scope="module")
def eligible(cards):
    """The pools as the refinement builder forms them once waves 1 and 2 are excluded."""
    t = _tool()
    excl = _ids(sorted(BATCHES.glob("domain_refine_events.v2.*.jsonl"))) | _ids(sorted(BATCHES.glob("domain_refine_events.v3.wave2.*.jsonl")))
    excl |= t.earlier_candidate_ids()
    pools = t.candidate_pools(ROOT / "data/library/li119/domain_network_refinement/leaf_and_draft_triage.json",
                              ROOT / "data/library/li119/domain_network_refinement/network_parent_proposals.jsonl", cards, excl)
    return pools


def test_in_field_pool_grows_to_300_with_academia_and_early_childhood_covered(eligible, cards):
    cb = {c["id"]: c for c in cards}
    flagged = [(c, li130.field_of(c, cb)) for pool in eligible.values() for c in pool]
    n_in = Counter(f for _, f in flagged if f)
    assert sum(n_in.values()) >= 300, dict(n_in)
    for f, k in NEW_PER_FIELD_MIN.items():
        assert n_in[f] >= k, (f, n_in[f])
    assert set(n_in) == set(li130.FIELDS)


def test_every_row_is_complete_unique_and_carries_a_fetched_source(cards):
    rows = _rows()
    assert len(rows) >= 300
    src = json.loads(SOURCES.read_text(encoding="utf-8"))["sources"]
    by_url = {s["fetched_url"]: s for s in src}
    assert all(s["http_status"] == 200 and s["sha256"] and s["title_confirmed"] and s["edition"] for s in src)
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids))
    card_ids = {c["id"] for c in cards}
    for r in rows:
        assert KEYS <= set(r), r["id"]
        assert r["source_url"] in by_url and by_url[r["source_url"]]["standard"] == r["standard"], r["id"]
        assert r["edition"] == by_url[r["source_url"]]["edition"]
        assert r["code"] and r["label"] and len(r["description"]) >= 30, r["id"]
        assert r["field"] in li130.FIELDS
        assert r["proposed_parents"] and set(r["proposed_parents"]) <= card_ids, r["id"]


def test_all_seven_standards_are_used_and_none_duplicates_an_existing_domain(cards):
    rows = _rows()
    std = Counter(r["standard"] for r in rows)
    assert set(std) >= {"ISCED 2011", "ISCED-F 2013", "ISCO-08", "COFOG", "FORD (Frascati 2015)", "UNESCO FCS 2009", "SHA 2011"}
    norm = lambda s: re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
    existing = {norm(c["label"]) for c in cards}
    assert not [r["id"] for r in rows if norm(r["label"]) in existing]


def test_the_wave2_builder_takes_the_standard_pool(tmp_path):
    mix = _tool().main(["--wave2-out-dir", str(tmp_path)])
    kinds = Counter(json.loads(l)["input"]["candidate"]["kind"] for f in tmp_path.glob("*.jsonl") for l in f.read_text(encoding="utf-8").splitlines()[1:])
    assert kinds["li130_standard_candidate"] > 0
    assert mix["tasks"] > 192 and mix["fields"].get("academia", 0) >= 25 and mix["fields"].get("early_childhood", 0) >= 25
