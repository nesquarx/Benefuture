"""LI.146 domain graph lint: each fault kind found in the spot checks is counted by code, so a fix can be shown to work."""
import importlib.util
import json
import sys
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


def test_new_prevention_guardrails():
    assert "survey_label_jargon" in faults(node("f.a", "Activities Related to Nonhh Children's Health"))
    assert "survey_label_jargon" in faults(node("f.a", "Vehicle repair and maintenance (by self)"))
    assert "taxonomy_header" in faults(node("f.a", "Upper secondary study", "Upper secondary general education, level completed with access to tertiary."))
    assert "taxonomy_header" in faults(node("f.a", "Heritage curation", "Cultural and natural heritage (cultural statistics domain)."))
    assert "wiki_homonym" in faults(node("f.a", "Cocktail preparation", "Mixology is an American sitcom that aired during the 2013-14 television season."))
    assert "dangling_cutoff" in faults(node("f.a", "Mammalogy", "Mammalogy studies animals with fur, mammary glands, four-chambered hearts, and."))
    assert "dangling_cutoff" in faults(node("f.a", "Veterinary medicine", "X" * 160))
    assert "etym_pron_artifact" in faults(node("f.a", "Anatomy", "Anatomy 'dissection') is the branch of biology studying body structure."))
    assert "etym_pron_artifact" in faults(node("f.a", "Organology", "Organology (; from Ancient Greek organon) is the study of musical instruments."))
    assert "repeats_label" in faults(node("f.a", "Andes and South America region", "Andes and South America region"))
    assert "parent_label_echo" in faults(node("f.a", "Platform work", "Top"))
    assert "junk_alias" in faults(node("f.a", "Emergency medical services", aliases=["🚑"]))
    assert "junk_alias" in faults(node("f.a", "Marketing", aliases=["PR"]))
    assert "self_dup_alias" in faults(node("f.a", "Malpractice", aliases=["malpractice"]))
    assert "survey_desc_or_alias_jargon" in faults(node("f.a", "Household email", "HH & personal e-mail and messages."))
    assert "survey_desc_or_alias_jargon" in faults(node("f.a", "Telephone calls", aliases=["Telephone calls (except hotline counseling)"]))
    assert "survey_desc_or_alias_jargon" in faults(node("f.a", "Religiosity", 'The Oxford English Dictionary defines religiosity as "Religiousness [...]".'))
    assert "unclosed_paren_desc" in faults(node("f.a", "Orthopaedic brace use", "Orthopaedic appliances and prosthetics (excluding glasses and"))
    g_he = {
        "nodes": [
            node("c.higher_education", "Higher education"),
            node("f.voc", "Upper secondary vocational", "Vocational education without direct access to tertiary education."),
        ],
        "edges": [{"source": "f.voc", "target": "c.higher_education", "rel": "upstream", "weight": 1.0}],
    }
    assert "higher_ed_contradiction" in gl.lint(g_he)["counts"]


def test_abbreviations_are_not_words():
    assert faults(node("f.a", "ACT", "Standardized test used for college admissions in the United States.")) == {"abbreviation_label"}
    g = graph(node("f.a", "ACT college admission test", aliases=["ACT"]), node("f.b", "Acting", aliases=["act"]))
    assert "shared_alias" not in gl.lint(g)["counts"]


def test_the_built_graph_keeps_only_the_allowed_journal_fault_and_no_twin_descriptions():
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    from tools import li146_graph_hygiene as gh

    raw = json.loads(gh.DEFAULT_GRAPH_PATH.read_text(encoding="utf-8"))
    clean, id_map, _ = gh.hygienize_graph(raw, overrides=gh.load_override_files(gh.DEFAULT_OVERRIDE_FILES))
    assert gl.lint(clean)["counts"] == {"journal": 1}
    descs = [n["description"].lower().rstrip(". ") for n in clean["nodes"]]
    assert len(descs) == len(set(descs))
    assert set(id_map.values()) <= {n["id"] for n in clean["nodes"]}
    assert id_map == json.loads(gh.DEFAULT_OUT_MAP.read_text(encoding="utf-8"))
