"""LI.146 grow loop prevention: credentials go to the credential bank (LI.146(e)) and the map faults the lead's spot checks found
(2026-12-23/24) are stopped at the grow guard's deterministic pre-check, before any model review."""
from tools import li146_bank_build as bb
from tools import li146_grow_guard as gg

GOOD_DESC = "Planting, weeding and harvesting vegetables in a home or community garden."
GRAPH = {
    "nodes": [
        {"id": "c.horticulture_farming", "label": "Horticulture and farming", "level": "coarse", "description": "Growing crops and plants.", "aliases": []},
        {"id": "f.gardening", "label": "Gardening", "level": "fine", "description": GOOD_DESC, "aliases": ["kitchen gardening"]},
        {"id": "f.acting", "label": "Acting", "level": "fine", "description": "Performing roles on stage or screen.", "aliases": ["act"]},
    ],
    "edges": [{"source": "f.gardening", "target": "c.horticulture_farming", "rel": "upstream", "weight": 1.0}],
}


def para(acts, text="She earned a PhD in English at Leeds in 1990."):
    return {"id": "p1", "focus": "Ann Lee", "text": text, "life_stage": "adult", "acts": acts}


def act(**kw):
    base = {"verb": "earned", "span": "earned a PhD in English", "actor": "focus", "status": "occurred", "agency": "beneficiary",
            "relations": {"content": ["f.gardening"]}, "confidence": 0.9}
    base.update(kw)
    return base


def counts(rec):
    return bb.lint_bank_records([rec], {"f.gardening", "f.doctorate", "f.sat"})


def test_a_credential_placed_as_a_domain_is_flagged():
    assert counts(para([act(relations={"content": ["f.gardening"], "outcome": ["f.doctorate"]})]))["credential_as_content"] == 1


def test_a_degree_outcome_without_a_credential_is_flagged():
    assert counts(para([act(outcome_text="a PhD in English", outcome_strength="strong")]))["credential_missing"] == 1


def test_a_templated_credential_passes():
    good = act(credential={"record": "cred.isced.8_doctorate", "patch": None, "scores": None, "score_source": None})
    rep = counts(para([good]))
    assert (rep["credential_missing"], rep["credential_unknown_record"], rep["credential_bad_score_source"]) == (0, 0, 0)


def test_an_unknown_credential_record_is_flagged():
    assert counts(para([act(credential={"record": "made_up_degree"})]))["credential_unknown_record"] == 1


def test_a_scored_credential_must_say_where_its_score_came_from():
    sat = lambda **c: para([act(span="scored 1400 on the SAT", verb="scored", credential={"record": "cred.sat.total", **c})], "He scored 1400 on the SAT.")
    assert counts(sat(scores={"total": 1400}, score_source="reported"))["credential_bad_score_source"] == 0
    assert counts(sat(scores=None, score_source="assumed_min_pass"))["credential_bad_score_source"] == 0
    assert counts(sat(scores=None))["credential_bad_score_source"] == 1
    assert counts(sat(scores=None, score_source="reported"))["credential_bad_score_source"] == 1


def map_item(**kw):
    base = {"id": "f.new_node", "label": "Community orchard keeping", "description": "Planting and tending fruit trees shared by a neighbourhood.",
            "aliases": [], "parents": ["Horticulture and farming"]}
    base.update(kw)
    return gg._precheck_map_item(base, graph=GRAPH)


def test_a_clean_new_domain_passes():
    assert map_item() is None


def test_map_faults_found_in_the_spot_checks_are_stopped():
    cases = {
        "journal": dict(description="Clinical Biochemistry is a peer-reviewed scientific journal covering the analytical field."),
        "abbreviation_label": dict(label="GRE"),
        "person_noun_label": dict(label="Printing trades workers"),
        "classification_text": dict(description="R&D Health"),
        "duplicate_description": dict(description=GOOD_DESC),
        "duplicate_label": dict(label="gardening"),
        "unknown_parent": dict(parents=["Underwater basket weaving"]),
        "no_parent": dict(parents=[]),
        "credential_not_domain": dict(label="Master's degree in economics", description="Completing a master's degree in the study of economics."),
    }
    got = {k: (map_item(**v) or {}).get("category") for k, v in cases.items()}
    assert got == {k: k for k in cases}


def test_an_abbreviation_alias_does_not_collide_with_a_word():
    assert map_item(aliases=["ACT"]) is None
    assert map_item(aliases=["act"])["category"] == "duplicate_label"


def test_migration_moves_a_credential_node_to_the_act_and_keeps_the_field():
    from tools import li146_credential_migrate as mig
    not_domains, bank, _ = bb._credential_context()
    a = act(relations={"content": ["f.gardening"], "outcome": ["f.doctorate"]})
    assert mig.migrate_act(a, not_domains, bank) == "moved"
    assert a["relations"] == {"content": ["f.gardening"], "outcome": []}
    assert a["credential"]["record"] == "cred.isced.8_doctorate" and a["credential"]["scores"] is None
    assert counts(para([a]))["credential_as_content"] == 0 and counts(para([a]))["credential_missing"] == 0


def test_migration_never_invents_a_score():
    from tools import li146_credential_migrate as mig
    not_domains, bank, _ = bb._credential_context()
    a = act(span="sat the SAT", relations={"content": ["f.gardening"], "outcome": ["f.sat"]})
    mig.migrate_act(a, not_domains, bank)
    assert a["credential"]["score_source"] == "assumed_min_pass" and a["credential"]["scores"] is None


def test_the_bank_s_own_names_attach_credentials_and_abbreviations_keep_their_case():
    from lifeimage import li146_credential_attach as attach
    assert attach.record_named_in("became a registered nurse licence holder") == "cred.us.registered_nurse_licence"
    assert attach.record_named_in("He scored 1450 on the SAT") == "cred.sat.total"
    assert attach.record_named_in("they sat in the hall") is None
    a = act(span="earned her RN licence", outcome_text="RN licence", relations={"content": ["f.gardening"]})
    assert attach.attach_credential(a) == "matched" and a["credential"]["record"] == "cred.us.registered_nurse_licence"


def test_the_guard_runs_the_whole_map_checks_on_the_map_built_in_its_directory(tmp_path):
    import json
    (tmp_path / gg.DEFAULT_GRAPH_PATH.name).write_text(json.dumps(GRAPH))
    cfg = gg.GrowGuardConfig(li146_dir=tmp_path)
    item = {"id": "f.new_node", "label": "Gardening", "description": "Growing flowers at home for pleasure.", "aliases": [],
            "parents": ["Horticulture and farming"]}
    called = []
    rep = gg.process_batch("map", [item], cfg=cfg, llm_fn=lambda s, u: called.append(1) or {"verdict": "good", "category": "ok", "reason": "", "confidence": 0.9})
    assert not called and json.dumps(rep).count("duplicate_label") >= 1


def test_degrees_written_as_graduations_licences_or_spaced_abbreviations_are_not_missed():
    """Local's 2026-12-26 batches: these four acts reached the bank without a credential and the lint passed them."""
    from lifeimage import li146_credential_attach as attach
    for said in ("He is a graduate of the University of Queensland (B Sc (Hons)), Macquarie University (M Sc)",
                 "graduated from the University of the State of Santa Catarina",
                 "Licensed dentist registered with the Regional Dental Council"):
        assert attach.names_a_credential(said), said
    assert attach.record_named_in("a graduate of Macquarie University (M Sc)") == "cred.isced.7_masters"
    assert attach.record_named_in("University of Queensland (B Sc (Hons))") == "cred.isced.6_bachelors"
