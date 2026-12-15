import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import os

import pytest


def pytest_configure(config):
    """Tiers (as the parent repository's CI): the default is the fast tier (`-m 'not full'`); BF_TIER=full runs every test; `-m full` runs the heavy tests alone."""
    if os.environ.get("BF_TIER") == "full" and config.option.markexpr == "not full":
        config.option.markexpr = ""


def make_card(id="d.test", **over):
    card = {
        "id": id,
        "label": "Test domain",
        "aliases": [{"text": "Testing", "lang": "en"}],
        "description": "A domain used in tests.",
        "level": "coarse",
        "anchors": [{"source": "wikidata", "code": "Q1", "label": "test"}],
        "links": [],
        "axes": {"abstract_tangible": 0.5, "personal_global": -0.25},
        "radius": None,
        "arc": None,
        "status": "provisional",
        "successors": [],
        "basemap_version": "2027.0",
        "provenance": {"label": {"source": "wikidata", "confidence": 0.9}},
    }
    card.update(over)
    return card


@pytest.fixture
def card():
    return make_card


def link(id, rel="upstream", weight=1.0, **extra):
    return {"id": id, "rel": rel, "weight": weight, **extra}


def membership(domain, rel="content", weight=1.0):
    return {"domain": domain, "rel": rel, "weight": weight}


def make_row(**over):
    row = {
        "entity": "person:1",
        "relation": "causal",
        "memberships": [membership("a")],
        "basemap_version": "2027.0",
        "channel": "positive",
        "sign": 1,
        "magnitude": 1.0,
        "valid_time": "2020-05",
        "record_time": "2020-05",
        "tier": "claimed",
        "confidence": 0.4,
        "provenance": {"source": "resume.pdf", "span": "p1:l3-l5"},
        "revoked": False,
    }
    row.update(over)
    return row


@pytest.fixture(scope="session")
def fitted_classifier():
    """Shared session-scoped NeurosymbolicClassifier (uses saved joblib if BF_FAST_CLF=1)."""
    from lifeimage import neurosymbolic_extract as nx

    root = Path(__file__).resolve().parent.parent
    model_p = root / "data" / "library" / "local_loop" / "extractor_model.joblib"
    if os.environ.get("BF_FAST_CLF") == "1" and model_p.exists():
        return nx.NeurosymbolicClassifier.load(model_p)
    return nx.NeurosymbolicClassifier(root).fit()


@pytest.fixture(scope="session", autouse=True)
def _no_test_writes_a_tracked_pilot_batch():
    """The lead found four tracked pilot batches rewritten after a local full run (the v3 builder read the live anchor pool): every tracked pilot batch and answer file (`candidate_event_rarity.v[34].*10*`) is byte-identical at
    the end of the session, whichever test ran."""
    import hashlib
    from pathlib import Path
    bl = Path(__file__).resolve().parent.parent / "data" / "batches" / "library"
    snap = lambda: {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(bl.glob("candidate_event_rarity.v[34].*10*.jsonl"))}  # noqa: E731
    before = snap()
    yield
    assert snap() == before, "a test rewrote a tracked pilot batch file"
