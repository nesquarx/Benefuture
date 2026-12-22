"""LI.146 step 2 measure: where each reference domain ranks among all domains for its act's words."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("li146r", Path(__file__).resolve().parents[1] / "tools/li146_retrieval.py")
li = importlib.util.module_from_spec(spec)
spec.loader.exec_module(li)


def test_gold_pairs_are_the_focus_acts_domains_once_per_relation():
    act = {"actor": "focus", "span": "sang hymns", "relations": {"form": ["f.a"], "content": ["c.b"], "outcome": ["f.a"], "setting": []}}
    rows = [{"id": "x", "acts": [act, dict(act, actor="other")]}]
    assert li.gold(rows) == [("sang hymns", "f.a"), ("sang hymns", "c.b")]


def test_recall_counts_the_reference_domain_and_its_family():
    ranked = [["f.z", "f.a"], ["f.sib", "c.q"]]
    r = li.recall(ranked, ["f.a", "f.b"], {"f.b": {"c.p"}, "f.sib": {"c.p"}}, ks=(1, 2))
    assert r == {"n": 2, "recall@1": 0.0, "recall@2": 0.5, "family@1": 0.5, "family@2": 1.0}
