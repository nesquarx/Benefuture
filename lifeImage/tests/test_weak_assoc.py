"""Weak associations (LI.78): the ranking placement would read must not be led by pairs one hand-set event kind bundles."""
import json
from pathlib import Path

import pytest

from lifeimage import cooccurrence as co, weak_assoc as wa

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "data" / "coarse" / "life_cooccurrence_v1.json"


def _report():
    if not REPORT.exists():
        pytest.skip("scale report not built")
    return json.loads(REPORT.read_text(encoding="utf-8"))


def test_rejected_weak_pairs_are_not_in_the_top_30_of_the_reported_ranking():
    """Outcome: the author's six rejected pairs (LI.78) are absent from the top 30 the report publishes (red before the cross-event basis)."""
    top = {(r["a"], r["b"]) for r in _report()["top_lift"]}
    present = [p for p in wa.REJECTED if tuple(sorted(p)) in top]
    assert not present, f"rejected weak pairs in the top 30: {present}"


def test_cross_event_counts_ignore_a_pair_bundled_in_one_event_and_keep_directed_order():
    c = co.Counts()
    c.add_person({"2001": [("2001-01-01", frozenset({"c.a", "c.b"}))]})   # one event names both: no cross support
    c.add_person({"2001": [("2001-01-01", frozenset({"c.a"})), ("2001-03-01", frozenset({"c.b"}))]})   # two events, a before b
    c.add_person({"2001": [("2001-01-01", frozenset({"c.a", "c.b"})), ("2001-03-01", frozenset({"c.b"}))]})   # a in the bundle, b again later
    assert c.pair[("c.a", "c.b")] == 3 and c.cross[("c.a", "c.b")] == 2
    assert c.before[("c.a", "c.b")] == 2 and c.before[("c.b", "c.a")] == 0   # strictly earlier events only (person 1: same event)


def test_a_repeated_bundle_in_one_year_counts_once_as_cross_event():
    c = co.Counts()
    c.add_person({"2001": [("2001-01-01", frozenset({"c.a", "c.b"})), ("2001-06-01", frozenset({"c.a", "c.b"}))]})
    assert c.cross[("c.a", "c.b")] == 1   # documented limit of the event-level basis: a bundle repeated within a year leaks (see weak_assoc_predictions.md)


def test_classification_names_the_cause_of_each_rejected_pair():
    fields, _ = wa.kind_fields()
    rates = {k: 1.0 for k in fields}
    cards = wa.load_cards()
    cause = {p: wa.cause_of(*p, 1000, fields, rates, cards) for p in wa.REJECTED}
    assert cause[("c.gambling", "c.sport_spectating")] == "hand_bundle"
    assert cause[("c.construction_trades", "c.skilled_trades")] == "near_duplicate"
    assert wa.cause_of("c.gambling", "c.sport_spectating", 4, fields, rates, cards) == "chance"
