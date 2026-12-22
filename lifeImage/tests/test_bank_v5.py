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


def test_write_tasks_vary_voice_status_and_opening_by_code_and_repeat_exactly():
    leaves = [f"f.x{i}" for i in range(200)]
    specs = [b.spec(x, 0) for x in leaves]
    assert specs == [b.spec(x, 0) for x in leaves] and specs != [b.spec(x, 1) for x in leaves]
    for key, least in (("voice", 2), ("status", 5), ("life_stage", 4), ("opening", 4), ("agency", 4)):
        assert len({s[key] for s in specs}) >= least


@pytest.mark.parametrize("statement,spec,fault", [
    ("Last spring I mapped where the old wells had stood behind our barn.", {"purpose": False}, None),
    ("Last spring I studied glaciology behind our barn with my aunt.", {"purpose": False}, "names_domain"),
    ("Last spring I dug out the old well to find my ring behind the barn.", {"purpose": False}, "purpose"),
    ("After the same checks, I filed the resulting data with the night desk.", {"purpose": False}, "needs_context"),
    ("Too short here.", {"purpose": False}, "length"),
])
def test_statement_faults_are_named(statement, spec, fault):
    got = b.lint_statement(statement, {"voice": "I", **spec}, "Glaciology")
    assert got == ([] if fault is None else [fault])


def test_an_invented_verb_and_a_purpose_recorded_as_an_act_are_caught():
    assert b.lint_entry(entry(act={"verb": "published"}), b.Graph(GRAPH)) == ["verb_unstated"]
    e = entry(act={"span": "to find my ring", "verb": "find"}, statement="I dug the well to find my ring.")
    assert b.lint_entry(e, b.Graph(GRAPH)) == ["purpose_as_act"]


def test_the_shortlist_holds_the_seed_and_its_siblings_in_an_order_that_hides_them():
    raw = {"nodes": GRAPH["nodes"] + [{"id": "f.sib", "label": "sib", "level": "fine"}], "edges": GRAPH["edges"] + [{"source": "f.sib", "target": "c.near", "rel": "upstream", "weight": 1.0}]}
    got = b.Shortlist(b.Graph(raw)).candidates("I measure the ice.", "f.leaf")
    ids = [c["id"] for c in got]
    assert {"f.leaf", "f.sib", "c.near"} <= set(ids) and ids == sorted(ids)
