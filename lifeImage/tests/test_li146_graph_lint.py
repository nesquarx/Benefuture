"""LI.146 domain graph lint: each fault kind found in the spot checks is counted by code, so a fix can be shown to work."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("gl", Path(__file__).resolve().parents[1] / "tools/li146_graph_lint.py")
gl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gl)

GOOD = "Planting, weeding and harvesting vegetables in a home or community garden."


def node(i, label, desc=GOOD, aliases=()):
    return {"id": i, "label": label, "level": "fine" if i.startswith("f.") else "coarse", "description": desc, "aliases": list(aliases)}


def graph(*nodes, parents=True):
    ids = [n["id"] for n in nodes]
    edges = [{"source": i, "target": "c.top", "rel": "upstream", "weight": 1.0} for i in ids if i.startswith("f.")] if parents else []
    return {"nodes": [node("c.top", "Top"), *nodes], "edges": edges}


def test_a_clean_graph_has_no_faults():
    assert gl.lint(graph(node("f.gardening", "Gardening")))["counts"] == {}


def faults(n, **kw):
    return set(gl.lint(graph(n, **kw))["counts"])


def test_each_fault_kind_is_named():
    assert faults(node("f.a", "Watching biking", "ATUS 2025 third-tier activity category (under Sports).")) == {"metadata"}
    assert faults(node("f.a", "Work class", "Work class seen in public records; examples: Q26882561.")) == {"metadata"}
    assert faults(node("f.a", "Health research", "R&D Health")) == {"classification_text", "short"}
    assert faults(node("f.a", "Community health pilots", "santo domingo")) == {"short", "fragment"}
    assert faults(node("f.a", "Film festival selection", "Film festival selection")) == {"short", "repeats_label"}
    assert faults(node("f.a", "Clinical biochemistry", "Clinical Biochemistry is a peer-reviewed scientific journal covering the analytical field.")) == {"journal"}
    assert faults(node("f.a", "Phylogenetics", "In biology, phylogenetics () is the study of the evolutionary history of life.")) == {"wiki_residue"}
    assert faults(node("f.a", "Immune disease", "A disease of anatomical entity that is located_in the immune system of the body.")) == {"ontology_jargon"}
    assert faults(node("f.a", "Printing trades workers")) == {"person_noun_label"}
    assert faults(node("f.a", "Authors", "Authors write works. Tasks performed usually include: writing literary works; appraising merits of")) == {"cut_off"}
    assert faults(node("f.a", "Gardening"), parents=False) == {"no_parent"}


def test_aliases_shared_between_nodes_are_counted():
    g = graph(node("f.a", "Aerospace engineering", aliases=["aeronautical engineering"]), node("f.b", "Aircraft design", aliases=["Aeronautical engineering"]))
    rep = gl.lint(g)
    assert rep["counts"] == {"shared_alias": 2} and rep["examples"]["shared_alias"] == ["f.a", "f.b"]


def test_abbreviations_are_not_words():
    assert faults(node("f.a", "ACT", "Standardized test used for college admissions in the United States.")) == {"abbreviation_label"}
    g = graph(node("f.a", "ACT college admission test", aliases=["ACT"]), node("f.b", "Acting", aliases=["act"]))
    assert "shared_alias" not in gl.lint(g)["counts"]
