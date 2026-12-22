"""LI.146: two labellings of the same paragraphs are compared act by act, each failure type on its own."""
from lifeimage import li146_score as s

GRAPH = {"nodes": [{"id": i} for i in ("f.a", "f.b", "c.p", "c.q", "f.z")],
         "edges": [{"source": "f.a", "target": "c.p", "rel": "upstream"}, {"source": "f.b", "target": "c.p", "rel": "upstream"}, {"source": "f.z", "target": "c.q", "rel": "upstream"}]}


def act(span, actor="focus", agency="producer", form=(), content=()):
    return {"verb": span.split()[0], "span": span, "actor": actor, "status": "occurred", "agency": agency, "relations": {"form": list(form), "content": list(content), "outcome": [], "setting": []}}


def rows(*acts):
    return [{"id": "x", "acts": list(acts)}]


def test_identical_labellings_agree_fully():
    a = rows(act("wrote a book", form=["f.a"]), act("she sang", actor="other"))
    r = s.compare(a, a, GRAPH)
    assert r["act_f1"] == r["actor"] == r["agency"] == r["leaf_exact"] == r["leaf_family"] == r["relation"] == 1.0


def test_each_failure_type_is_counted_separately():
    a = rows(act("wrote a long book", form=["f.a"], content=["f.z"]), act("led the choir", form=["f.z"]), act("ran home", form=["f.a"]))
    b = rows(act("wrote a long book in winter", agency="participant", form=["f.b"], content=["f.z"]), act("led the choir", actor="other"))
    r = s.compare(a, b, GRAPH)
    assert r["acts"] == {"a": 3, "b": 2, "matched": 2} and r["act_f1"] == 0.8
    assert r["actor"] == 0.5 and r["agency"] == 0.0
    assert r["leaf_exact"] == round(2 / 4, 3) and r["leaf_family"] == 1.0  # f.a and f.b share a parent
    assert r["relation"] == 1.0  # the shared domain f.z sits under content in both


def test_a_domain_placed_under_another_relation_is_a_relation_disagreement():
    r = s.compare(rows(act("sang hymns", form=["f.a"])), rows(act("sang hymns", content=["f.a"])), GRAPH)
    assert r["relation"] == 0.0 and r["leaf_exact"] == 1.0


def test_a_domain_under_two_relations_keeps_both():
    a = act("gained a degree", form=["f.a"])
    a["relations"]["outcome"] = ["f.a"]
    r = s.compare(rows(a), rows(act("gained a degree", form=["f.a"])), GRAPH)
    assert r["relation"] == 0.5
