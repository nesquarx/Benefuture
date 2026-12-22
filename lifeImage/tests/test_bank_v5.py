"""Bank v5: code, not the labeller, builds the specific-to-broad chains and rejects the fault kinds it can see (bank_v5/AUDIT.md)."""
import pytest

from lifeimage import bank_v5 as b

GRAPH = {"nodes": [{"id": i, "label": i, "level": "fine" if i.startswith("f.") else "coarse"} for i in ("f.leaf", "c.near", "c.far", "c.top", "f.other")],
         "edges": [{"source": "f.leaf", "target": "c.far", "rel": "upstream", "weight": 0.3}, {"source": "f.leaf", "target": "c.near", "rel": "upstream", "weight": 0.7},
                   {"source": "c.near", "target": "c.top", "rel": "upstream", "weight": 1.0}, {"source": "c.top", "target": "c.near", "rel": "upstream", "weight": 1.0},
                   {"source": "f.leaf", "target": "f.other", "rel": "overlap", "weight": 1.0}]}


def entry(**over):
    act = {"verb": "measures", "span": "I measure the ice", "actor": "focus", "status": "occurred", "agency": "producer",
           "relations": {"form": ["f.leaf"], "content": [], "outcome": [], "setting": []}, "outcome_text": ""}
    act.update(over.pop("act", {}))
    return {"id": "e1", "statement": "I measure the ice on the glacier.", "focus": "I", "life_stage": "adult", "acts": [act], **over}


def test_a_chain_runs_from_the_leaf_to_its_parents_by_weight_without_cycling():
    chain = b.chain("f.leaf", b.Graph(GRAPH))
    assert [d for d, _ in chain] == ["f.leaf", "c.near", "c.far", "c.top"]
    weights = [w for _, w in chain]
    assert weights == sorted(weights, reverse=True) and weights[0] == 1.0 and weights[-1] > 0


def test_a_good_entry_passes():
    assert b.lint_entry(entry(), b.Graph(GRAPH)) == []


@pytest.mark.parametrize("over,fault", [
    ({"act": {"span": "I climb the ice"}}, "span"),
    ({"act": {"agency": "investigator"}}, "agency"),
    ({"act": {"status": "did"}}, "status"),
    ({"act": {"relations": {"form": ["f.nowhere"], "content": [], "outcome": [], "setting": []}}}, "domain"),
    ({"act": {"relations": {"form": [], "content": [], "outcome": [], "setting": []}}}, "no_domain"),
    ({"act": {"relations": {"form": ["c.near"], "content": [], "outcome": [], "setting": []}}}, "coarse_only"),
    ({"act": {"outcome_text": ""}, "extra": 0}, None),
    ({"act": {"relations": {"form": ["f.leaf"], "content": [], "outcome": ["f.leaf"], "setting": []}}}, "outcome_unstated"),
    ({"life_stage": "grown"}, "life_stage"),
])
def test_each_visible_fault_is_named(over, fault):
    over = {k: v for k, v in over.items() if k != "extra"}
    got = b.lint_entry(entry(**over), b.Graph(GRAPH))
    assert got == ([] if fault is None else [fault])


def test_others_acts_carry_no_domains():
    assert b.lint_entry(entry(act={"actor": "other"}), b.Graph(GRAPH)) == ["other_credited", "no_act"]


def test_set_faults_are_counted_over_the_whole_bank():
    rows = [{"id": str(i), "statement": f"I spent the morning checking item {i}."} for i in range(40)] + [{"id": "d", "statement": "I spent the morning checking item 1."}]
    rep = b.lint_bank(rows)
    assert rep["duplicates"] == [["1", "d"]]
    assert rep["openings_over_limit"] == {"i spent": 41}


def test_leaf_names_quoted_in_statements_are_counted():
    rows = [{"id": "a", "statement": "I study glaciology at night.", "leaf_label": "Glaciology"}, {"id": "b", "statement": "I drill ice cores.", "leaf_label": "Glaciology"}]
    assert b.lint_bank(rows)["leaf_named"] == ["a"]
