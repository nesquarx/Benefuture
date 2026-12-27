"""Test-first unit tests for LI.146 Task 3 Domain Graph Hygiene."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import li146_score
from tools import li146_graph_hygiene as gh
from tools import li146_retrieval as ret


def test_merge_duplicates_and_redirect_edges():
    graph = {
        "nodes": [
            {"id": "c.health", "label": "Health", "level": "coarse", "description": "Medical care and health services", "aliases": []},
            {"id": "f.family_and_general_practice_medicine", "label": "Family and general practice medicine", "level": "fine", "description": "Generalist Medical Practitioners", "aliases": []},
            {"id": "f.family_practice", "label": "Family Practice", "level": "fine", "description": "medical specialty", "aliases": ["GP"]},
            {"id": "f.dental_studies", "label": "Dental studies", "level": "fine", "description": "Dental studies", "aliases": []},
            {"id": "f.studying_dentistry", "label": "Studying dentistry", "level": "fine", "description": "Dental studies", "aliases": ["dentistry student"]},
        ],
        "edges": [
            {"source": "f.family_and_general_practice_medicine", "target": "c.health", "rel": "upstream"},
            {"source": "f.family_practice", "target": "c.health", "rel": "upstream"},
            {"source": "f.family_practice", "target": "f.family_and_general_practice_medicine", "rel": "upstream"},
            {"source": "f.studying_dentistry", "target": "c.health", "rel": "upstream"},
        ],
    }
    clean, id_map, stats = gh.hygienize_graph(graph)
    node_ids = {n["id"] for n in clean["nodes"]}
    assert "f.family_practice" not in node_ids
    assert "f.studying_dentistry" not in node_ids
    assert "f.family_and_general_practice_medicine" in node_ids
    assert "f.dental_studies" in node_ids
    assert id_map["f.family_practice"] == "f.family_and_general_practice_medicine"
    assert id_map["f.studying_dentistry"] == "f.dental_studies"
    assert stats["merged_nodes"] == 2
    # Self-loops and duplicate edges removed
    for e in clean["edges"]:
        assert e["source"] != e["target"]
    edge_keys = [(e["source"], e["target"], e["rel"]) for e in clean["edges"]]
    assert len(edge_keys) == len(set(edge_keys))
    # Aliases preserved on canonical nodes
    by_id = {n["id"]: n for n in clean["nodes"]}
    fp_aliases = {a.lower() for a in by_id["f.family_and_general_practice_medicine"]["aliases"]}
    assert "gp" in fp_aliases and "family practice" in fp_aliases
    # NO boilerplate template ever injected without explicit overrides
    desc = by_id["f.dental_studies"]["description"].lower()
    assert "is an activity, practice, or domain under" not in desc
    assert "is a life activity, practice, or knowledge domain" not in desc
    assert "also known as:" not in desc
    assert stats["definitions_applied"] == 0


def test_is_fragment_description():
    assert gh.is_fragment_description({"id": "f.a", "label": "Foo", "description": ""})
    assert gh.is_fragment_description({"id": "f.a", "label": "Dental studies", "description": "dental studies"})
    assert gh.is_fragment_description({"id": "f.a", "label": "Community health pilot programs", "description": "santo domingo"})
    assert gh.is_fragment_description({"id": "f.a", "label": "Observing shifts", "description": "last decade"})
    assert gh.is_fragment_description({"id": "f.a", "label": "After-school care", "description": "academic pressure"})
    assert gh.is_fragment_description({"id": "f.a", "label": "Aerospace Engineering", "description": "branch of engineering"})
    assert gh.is_fragment_description({"id": "f.a", "label": "Household Activities", "description": "ATUS 2025 major activity category."})
    # Coarse nodes are not treated as fine fragments
    assert not gh.is_fragment_description({"id": "c.chemistry", "label": "Chemistry", "description": "Chemical science and analysis"})
    # Good >= 6-word fine definitions pass
    assert not gh.is_fragment_description({
        "id": "f.abuse_child",
        "label": "child abuse",
        "description": "physical, sexual or emotional maltreatment or neglect of a child",
    })
    # Genuine synonyms with different stems must NOT be auto-dropped as stray fragments
    assert not gh.is_likely_stray_fragment("tasseography", "Tasseomancy and tea leaf reading")
    assert not gh.is_likely_stray_fragment("health tech", "Medical diagnostic and treatment technology")
    assert not gh.is_likely_stray_fragment("yeast biochemistry", "Zymology and fermentation science")
    # Clearly broken clause/metadata fragments still trigger
    assert gh.is_likely_stray_fragment("laboratory report confirming", "Agricultural laboratory testing")
    assert gh.is_likely_stray_fragment("ATUS 2025 major activity category.", "Household Activities")


def test_select_pilot_fragments_deterministic():
    nodes = [
        {"id": f"f.dom_{i:03d}", "label": f"Dom {i}", "description": ""}
        for i in range(120)
    ] + [
        {"id": "c.coarse", "label": "Coarse", "description": ""},
        {"id": "f.good", "label": "Good", "description": "A complete plain English definition with plenty of words here."},
    ]
    g = {"nodes": nodes, "edges": []}
    s1 = gh.select_pilot_fragments(g, n=50)
    s2 = gh.select_pilot_fragments(g, n=50)
    assert len(s1) == 50
    assert [x["id"] for x in s1] == [x["id"] for x in s2]
    assert all(x["id"].startswith("f.dom_") for x in s1)
    assert len({x["id"] for x in s1}) == 50


def test_validate_definition():
    good = "Training and study in preventing, diagnosing, and treating tooth, gum, and mouth conditions."
    ok, reasons = gh.validate_definition(good, label="Dental studies", drop_aliases=[])
    assert ok, reasons

    bad_boilerplate = "Dental studies is an activity, practice, or domain under Health."
    ok, reasons = gh.validate_definition(bad_boilerplate, label="Dental studies", drop_aliases=[])
    assert not ok and any("boilerplate" in r for r in reasons)

    bad_short = "Studying teeth and gums."
    ok, reasons = gh.validate_definition(bad_short, label="Dental studies", drop_aliases=[])
    assert not ok and any("short" in r for r in reasons)

    bad_multiline = "Training in tooth care.\nUsed by dentists everywhere."
    ok, reasons = gh.validate_definition(bad_multiline, label="Dental studies", drop_aliases=[])
    assert not ok and any("multiline" in r for r in reasons)

    bad_echo = "Running local health pilots in santo domingo to test community clinic outreach."
    ok, reasons = gh.validate_definition(
        bad_echo,
        label="Community health pilot programs",
        drop_aliases=["santo domingo"],
    )
    assert not ok and any("dropped_fragment" in r for r in reasons)


def test_hygienize_applies_overrides_and_scrubs_aliases():
    graph = {
        "nodes": [
            {"id": "c.health", "label": "Health", "level": "coarse", "description": "Medical care and health services", "aliases": []},
            {
                "id": "f.community_health_pilot_programs",
                "label": "Community health pilot programs",
                "level": "fine",
                "description": "santo domingo",
                "aliases": ["local health intervention trials", "pilot health initiatives", "santo domingo"],
            },
        ],
        "edges": [
            {"source": "f.community_health_pilot_programs", "target": "c.health", "rel": "upstream"},
        ],
    }
    overrides = {
        "f.community_health_pilot_programs": {
            "definition": "Planning and running small, time-limited local health trials to test clinics, screening, or outreach before wider rollout.",
            "drop_aliases": ["santo domingo"],
        }
    }
    clean, _, stats = gh.hygienize_graph(graph, overrides=overrides)
    node = {n["id"]: n for n in clean["nodes"]}["f.community_health_pilot_programs"]
    assert node["description"] == overrides["f.community_health_pilot_programs"]["definition"]
    assert [a.lower() for a in node["aliases"]] == ["local health intervention trials", "pilot health initiatives"]
    assert stats["definitions_applied"] == 1
    assert stats["aliases_dropped"] == 1


def test_li146_score_applies_id_map():
    graph = {"nodes": [], "edges": [{"source": "f.dental_studies", "target": "c.health", "rel": "upstream"}]}
    a = [{"id": "1", "acts": [{"verb": "studied", "span": "studied dentistry", "actor": "focus", "status": "occurred", "agency": "participant", "relations": {"form": ["f.dental_studies"], "content": [], "outcome": [], "setting": []}}]}]
    b = [{"id": "1", "acts": [{"verb": "studied", "span": "studied dentistry", "actor": "focus", "status": "occurred", "agency": "participant", "relations": {"form": ["f.studying_dentistry"], "content": [], "outcome": [], "setting": []}}]}]
    sc_raw = li146_score.compare(a, b, graph)
    assert sc_raw["leaf_exact"] == 0.0
    sc_mapped = li146_score.compare(a, b, graph, id_map={"f.studying_dentistry": "f.dental_studies"})
    assert sc_mapped["leaf_exact"] == 1.0


def test_li146_retrieval_parse_args_positional_and_flag():
    a_pos = ret.parse_args(["Qwen/Qwen3-Embedding-0.6B"])
    assert a_pos.model_list == ("Qwen/Qwen3-Embedding-0.6B",)
    a_flag = ret.parse_args(["--models", "Qwen/Qwen3-Embedding-0.6B,BAAI/bge-m3"])
    assert a_flag.model_list == ("Qwen/Qwen3-Embedding-0.6B", "BAAI/bge-m3")
    a_def = ret.parse_args([])
    assert a_def.model_list == ret.MODELS


def test_is_person_noun_domain():
    assert gh.is_person_noun_domain({"id": "f.abandoned_child", "label": "abandoned child", "description": ""})
    assert gh.is_person_noun_domain({"id": "f.abused_teenager", "label": "Abused teenagers", "description": ""})
    assert gh.is_person_noun_domain({"id": "f.salesperson_shop", "label": "Shop salespersons", "description": "Shop salespersons sell goods."})
    assert gh.is_person_noun_domain({"id": "f.autobiographer", "label": "autobiographer", "description": "Occupation seen in public records."})
    assert gh.is_person_noun_domain({"id": "f.refugee", "label": "refugee", "description": "type of displaced person"})
    assert gh.is_person_noun_domain({"id": "f.parent_single", "label": "single parent", "description": "parent raising a child alone"})
    # Negatives: coarse, gerund activity, prepositional activity, physics homonym
    assert not gh.is_person_noun_domain({"id": "c.child_abuse_neglect", "label": "Child abuse and neglect", "description": ""})
    assert not gh.is_person_noun_domain({"id": "f.adult_helping_household", "label": "Helping Household Adults", "description": ""})
    assert not gh.is_person_noun_domain({"id": "f.working_as_a_legislator", "label": "Working as a legislator", "description": "Legislators"})
    assert not gh.is_person_noun_domain({"id": "f.supervising_doctoral_students", "label": "Supervising doctoral students", "description": ""})
    assert not gh.is_person_noun_domain({"id": "f.against_domestic_men_violence", "label": "domestic violence against men", "description": ""})
    assert not gh.is_person_noun_domain({"id": "f.rheology_and_fluid_mechanics", "label": "Rheology and fluid mechanics", "description": "Rheology"})


def test_validate_field_rewrite():
    ok, reasons = gh.validate_field_rewrite(
        "Child abandonment",
        "Leaving a child without care or support by parents or guardians, including child welfare response and study.",
    )
    assert ok, reasons

    ok, reasons = gh.validate_field_rewrite(
        "abandoned child",
        "Leaving a child without care or support by parents or guardians, including child welfare response.",
    )
    assert not ok and any("person_noun_label" in r for r in reasons)

    ok, reasons = gh.validate_field_rewrite(
        "Child abandonment",
        "A child who has been left without care or support by parents or guardians.",
    )
    assert not ok and any("person_framed_def" in r for r in reasons)

    ok, reasons = gh.validate_field_rewrite(
        "Retail shop sales",
        "Shop salespersons sell goods directly to customers in retail stores and handle payments.",
    )
    assert not ok and any("person_framed_def" in r for r in reasons)


def test_hygienize_renames_label_and_preserves_old_label_as_alias():
    graph = {
        "nodes": [
            {"id": "c.child_abuse_neglect", "label": "Child abuse and neglect", "level": "coarse", "description": "Maltreatment of children", "aliases": []},
            {"id": "f.abandoned_child", "label": "abandoned child", "level": "fine", "description": "", "aliases": []},
        ],
        "edges": [
            {"source": "f.abandoned_child", "target": "c.child_abuse_neglect", "rel": "upstream"},
        ],
    }
    overrides = {
        "f.abandoned_child": {
            "new_label": "Child abandonment",
            "definition": "Leaving a child without care or support by parents or guardians, including child welfare response and study.",
        }
    }
    clean, _, stats = gh.hygienize_graph(graph, overrides=overrides)
    node = {n["id"]: n for n in clean["nodes"]}["f.abandoned_child"]
    assert node["id"] == "f.abandoned_child"
    assert node["label"] == "Child abandonment"
    assert node["description"] == overrides["f.abandoned_child"]["definition"]
    assert "abandoned child" in [a.lower() for a in node["aliases"]]
    assert stats["labels_renamed"] == 1
    assert stats["definitions_applied"] == 1


def test_is_person_noun_catches_building_trades_not_building_activities():
    assert gh.is_person_noun_domain({
        "id": "f.building_finisher_related_trade_worker",
        "label": "Building finishers and related trades workers",
        "description": "Building finishers cover walls and floors.",
    })
    assert gh.is_person_noun_domain({
        "id": "f.building_housekeeping_supervisor",
        "label": "Building and housekeeping supervisors",
        "description": "Building and housekeeping supervisors coordinate staff.",
    })
    assert not gh.is_person_noun_domain({
        "id": "f.building_house_other_site_structure_wildlife",
        "label": "Building houses, wildlife sites, & other structures",
        "description": "ATUS 2025 third-tier activity category.",
    })


def test_classify_non_field_domain():
    assert gh.classify_non_field_domain({
        "id": "f.award_science",
        "label": "science award",
        "description": "Award class seen in public records; examples: EFF Award.",
    }) == "award_class"
    assert gh.classify_non_field_domain({
        "id": "f.medal",
        "label": "medal",
        "description": "Award class seen in public records; examples: Albert Medal.",
    }) == "award_class"
    assert gh.classify_non_field_domain({
        "id": "f.as_consumption_listening_media_podcast",
        "label": "podcast listening as media consumption",
        "description": "Named in a cached answer as lacking a domain of its own.",
    }) == "meta_note"
    assert gh.classify_non_field_domain({
        "id": "f.other_agricultural_sciences_research",
        "label": "Other agricultural sciences research",
        "description": "Other agricultural sciences research",
    }) == "catchall_other"
    assert gh.classify_non_field_domain({
        "id": "f.job_other_work",
        "label": "Work, other job(s)",
        "description": "ATUS 2025 third-tier activity category (under Working).",
    }) == "catchall_other"
    assert gh.classify_non_field_domain({
        "id": "f.financial_other_service_using",
        "label": "Using other financial services",
        "description": "ATUS 2025 third-tier activity category.",
    }) == "catchall_other"
    assert gh.classify_non_field_domain({
        "id": "f.armed_force_occupation_other_rank",
        "label": "Armed forces occupations, other ranks",
        "description": "Armed forces occupations, other ranks include all conscripted.",
    }) == "catchall_other"
    assert gh.classify_non_field_domain({
        "id": "f.labor_union",
        "label": "labor union",
        "description": "organization of workers with common goals",
    }) == "organization_or_group"
    assert gh.classify_non_field_domain({
        "id": "f.party_political",
        "label": "political party",
        "description": "organization that seeks to influence government policy",
    }) == "organization_or_group"
    assert gh.classify_non_field_domain({
        "id": "f.big_tent",
        "label": "big tent",
        "description": "political party with a balanced program",
    }) == "organization_or_group"
    assert gh.classify_non_field_domain({
        "id": "f.governmental_non_organization",
        "label": "non-governmental organization",
        "description": "organization independent of any government",
    }) == "organization_or_group"
    assert gh.classify_non_field_domain({
        "id": "f.1_j_visa",
        "label": "J-1 visa",
        "description": "non-immigrant visa issued by the United States",
    }) == "object_or_artifact"
    assert gh.classify_non_field_domain({
        "id": "f.captcha",
        "label": "CAPTCHA (Challenge-response test)",
        "description": "",
    }) == "object_or_artifact"
    assert gh.classify_non_field_domain({
        "id": "f.adware",
        "label": "adware",
        "description": "software that automatically adds unwanted advertisements",
    }) == "object_or_artifact"
    assert gh.classify_non_field_domain({
        "id": "f.malware",
        "label": "malware",
        "description": "software that is intentionally hostile",
    }) == "object_or_artifact"
    assert gh.classify_non_field_domain({
        "id": "f.arcade_game_machine_video",
        "label": "arcade video game machine",
        "description": "coin-operated video game machine",
    }) == "object_or_artifact"
    assert gh.classify_non_field_domain({
        "id": "f.blog",
        "label": "blog",
        "description": "discussion or informational website",
    }) == "object_or_artifact"
    assert gh.classify_non_field_domain({
        "id": "f.gift",
        "label": "gift",
        "description": "object given without the expectation of payment",
    }) == "object_or_artifact"
    assert gh.classify_non_field_domain({
        "id": "f.condo_hotel",
        "label": "condo hotel",
        "description": "building, which is legally a condominium",
    }) == "object_or_artifact"
    assert gh.classify_non_field_domain({
        "id": "f.admission_fee",
        "label": "Fees and admissions",
        "description": "",
    }) == "object_or_artifact"
    assert gh.classify_non_field_domain({
        "id": "f.control_parental",
        "label": "parental controls",
        "description": "software feature allowing content filtering",
    }) == "object_or_artifact"
    # Negatives: valid activity/field nodes & coarse nodes
    assert gh.classify_non_field_domain({"id": "f.constructing", "label": "constructing", "description": "Building, repairing, installing and finishing."}) is None
    assert gh.classify_non_field_domain({"id": "f.do_it_yourself", "label": "do it yourself", "description": "building, modifying, or repairing something"}) is None
    assert gh.classify_non_field_domain({"id": "f.designing_buildings_as_an_architect", "label": "Designing buildings as an architect", "description": "Building Architects"}) is None
    assert gh.classify_non_field_domain({"id": "f.working_as_a_community_health_worker", "label": "Working as a community health worker", "description": "Community Health Workers"}) is None
    assert gh.classify_non_field_domain({"id": "c.health", "label": "Health", "description": "Medical care and health services"}) is None


def test_hygienize_renormalizes_upstream_weights_after_merge():
    graph = {
        "nodes": [
            {"id": "c.health", "label": "Health", "level": "coarse", "description": "", "aliases": []},
            {"id": "c.education", "label": "Education", "level": "coarse", "description": "", "aliases": []},
            {"id": "f.dental_studies", "label": "Dental studies", "level": "fine", "description": "", "aliases": []},
            {"id": "f.studying_dentistry", "label": "Studying dentistry", "level": "fine", "description": "", "aliases": []},
        ],
        "edges": [
            {"source": "f.dental_studies", "target": "c.health", "rel": "upstream", "weight": 0.6},
            {"source": "f.dental_studies", "target": "c.education", "rel": "upstream", "weight": 0.4},
            {"source": "f.studying_dentistry", "target": "c.health", "rel": "upstream", "weight": 0.4},
        ],
    }
    clean, id_map, _ = gh.hygienize_graph(graph)
    assert id_map["f.studying_dentistry"] == "f.dental_studies"
    by_src: dict[str, list[float]] = {}
    for e in clean["edges"]:
        if e["rel"] == "upstream":
            by_src.setdefault(e["source"], []).append(float(e.get("weight", 1.0)))
    for src, ws in by_src.items():
        assert abs(sum(ws) - 1.0) < 1e-6, f"{src} upstream weights sum to {sum(ws)}"


def test_hygienize_applies_merge_to_parent_overrides():
    graph = {
        "nodes": [
            {"id": "s.science", "label": "Science", "level": "sector", "description": "", "aliases": []},
            {"id": "f.award_science", "label": "science award", "level": "fine", "description": "Award class", "aliases": []},
            {"id": "f.medal", "label": "medal", "level": "fine", "description": "Award class", "aliases": []},
        ],
        "edges": [
            {"source": "f.award_science", "target": "s.science", "rel": "upstream", "weight": 1.0},
            {"source": "f.medal", "target": "s.science", "rel": "upstream", "weight": 1.0},
        ],
    }
    overrides = {
        "f.award_science": {
            "recommended_action": "merge_to_parent",
            "merge_target": "s.science",
            "new_label": "Scientific honors and recognition",
            "definition": "Formal awards recognizing scientific achievements.",
        },
        "f.medal": {
            "recommended_action": "merge_to_parent",
            "merge_target": "s.science",
            "new_label": "Scientific honors and recognition",
            "definition": "Formal awards recognizing scientific achievements.",
        },
    }
    clean, id_map, stats = gh.hygienize_graph(graph, overrides=overrides)
    node_ids = {n["id"] for n in clean["nodes"]}
    assert "f.award_science" not in node_ids
    assert "f.medal" not in node_ids
    assert id_map["f.award_science"] == "s.science"
    assert id_map["f.medal"] == "s.science"
    assert stats["merged_nodes"] == 2
    sci = {n["id"]: n for n in clean["nodes"]}["s.science"]
    al_low = {a.lower() for a in sci["aliases"]}
    assert "science award" in al_low and "medal" in al_low


def test_default_override_files_are_listed():
    names = [p.name for p in gh.DEFAULT_OVERRIDE_FILES]
    assert "domain_descriptions_sample50.jsonl" in names
    assert "domain_person_noun_fixes.jsonl" in names
    assert "domain_non_field_fixes.jsonl" in names


def test_fetch_wikipedia_summary_and_prompt_web_context(monkeypatch):
    import io, json as _json, urllib.error, urllib.request

    class _FakeResp(io.BytesIO):
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    def _ok_urlopen(req, timeout=5.0):
        body = {
            "type": "standard",
            "title": "Romanitas",
            "extract": "Romanitas refers to the collection of political and cultural concepts and practices by which the Romans defined themselves.",
            "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Romanitas"}},
        }
        return _FakeResp(_json.dumps(body).encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", _ok_urlopen)
    info = gh.fetch_wikipedia_summary("Romanitas")
    assert info is not None
    assert info["title"] == "Romanitas"
    assert "Romans defined themselves" in info["extract"]
    assert info["url"] == "https://en.wikipedia.org/wiki/Romanitas"

    prompt = gh._format_user_prompt(
        {"id": "f.romanita", "label": "Romanitas", "description": "", "aliases": []},
        {"parents": ["Culture"], "siblings": []},
        web_context=info,
    )
    assert "web_reference" in prompt
    assert "Romans defined themselves" in prompt

    # Network failure returns None cleanly without raising
    def _fail_urlopen(req, timeout=5.0):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(urllib.request, "urlopen", _fail_urlopen)
    assert gh.fetch_wikipedia_summary("NoSuchThingXYZ") is None


def test_clean_cutoff_isco_desc_and_lint_person_rx():
    cut = "Tasks performed usually include: laying bricks; installing pipes; operating cranes"
    fixed = gh.clean_cutoff_isco_desc(cut)
    assert fixed.endswith(".")
    assert "operating cranes" not in fixed
    assert "installing pipes." in fixed

    assert gh.is_person_noun_domain({"id": "f.printing_trade_worker", "label": "Printing trades workers", "description": ""})
    assert gh.is_person_noun_domain({"id": "f.associate_midwifery_nursing_professional", "label": "Nursing and midwifery associate professionals", "description": ""})


def _n(i, label, desc="A plain definition sentence long enough to be kept as it is.", aliases=()):
    return {"id": i, "label": label, "level": "fine" if i.startswith("f.") else "coarse", "description": desc, "aliases": list(aliases)}


def _write(path, *rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def test_parent_decisions_give_orphans_weighted_parents_and_drop_non_domains(tmp_path):
    graph = {"nodes": [_n("c.a", "A"), _n("c.b", "B"), _n("f.x", "X"), _n("f.thing", "Thing")], "edges": []}
    first = _write(tmp_path / "defs.jsonl", {"id": "f.x", "definition": "Doing the x activity with other people every week.", "new_label": "Doing x"})
    second = _write(
        tmp_path / "parents.jsonl",
        {"id": "f.x", "patch": True, "replace_parents": ["c.a", "c.b"], "parent_weights": [0.7, 0.3]},
        {"id": "f.thing", "patch": True, "recommended_action": "remove"},
    )
    clean, _, _ = gh.hygienize_graph(graph, overrides=gh.load_override_files([first, second]))
    by_id = {n["id"]: n for n in clean["nodes"]}
    assert "f.thing" not in by_id
    assert by_id["f.x"]["label"] == "Doing x"  # the parent patch keeps the earlier rewrite
    assert {(e["target"], e["weight"]) for e in clean["edges"] if e["source"] == "f.x"} == {("c.a", 0.7), ("c.b", 0.3)}


def test_merging_override_keeps_loser_label_as_alias_and_maps_its_id():
    graph = {"nodes": [_n("f.w", "Winner"), _n("f.l", "Loser")], "edges": []}
    clean, id_map, _ = gh.hygienize_graph(graph, overrides={"f.l": {"recommended_action": "merge_to_parent", "merge_target": "f.w"}})
    assert id_map == {"f.l": "f.w"} and clean["nodes"][0]["aliases"] == ["Loser"]


def test_abbreviation_aliases_never_collide_with_words():
    graph = {"nodes": [_n("f.act", "ACT"), _n("f.acting", "Acting", aliases=["act"]), _n("f.law", "act", aliases=["ACT"]), _n("f.law2", "Statute", aliases=["ACT"])], "edges": []}
    overrides = {
        "f.act": {"new_label": "ACT college admission test"},
        "f.acting": {"drop_aliases": ["ACT"]},
        "f.law2": {"new_label": "Act", "definition": ""},
    }
    clean, _, _ = gh.hygienize_graph(graph, merge_map={}, overrides=overrides)
    by_id = {n["id"]: n for n in clean["nodes"]}
    assert by_id["f.act"]["aliases"] == ["ACT"]
    assert by_id["f.acting"]["aliases"] == ["act"]  # dropping ACT leaves the word
    assert by_id["f.law"]["aliases"] == ["ACT"]  # not a case-only duplicate of the label "act"
    merged, _, _ = gh.hygienize_graph({"nodes": [_n("f.w", "act"), _n("f.l", "ACT")], "edges": []}, merge_map={"f.l": "f.w"})
    assert merged["nodes"][0]["aliases"] == ["ACT"]


def test_apply_promoted_domains_adds_nodes_and_edges(tmp_path):
    prom = tmp_path / "promoted.jsonl"
    prom.write_text(
        json.dumps({
            "id": "f.political_lobbying",
            "label": "Political lobbying",
            "level": "fine",
            "description": "Organized efforts to influence lawmakers and public policy decisions.",
            "parents": ["c.political_discourse"],
            "aliases": ["lobbying"],
            "valid": True,
        }) + "\n",
        encoding="utf-8",
    )
    g = {
        "nodes": [{"id": "c.political_discourse", "label": "Political discourse", "level": "coarse", "description": "Politics", "aliases": []}],
        "edges": [],
    }
    clean, _, stats = gh.hygienize_graph(g, merge_map={}, promoted_path=prom)
    ids = {n["id"] for n in clean["nodes"]}
    assert "f.political_lobbying" in ids
    assert stats["promoted_added"] == 1
    assert stats["promoted_edges_added"] == 1
    assert any(e["source"] == "f.political_lobbying" and e["target"] == "c.political_discourse" and e["rel"] == "upstream" for e in clean["edges"])
