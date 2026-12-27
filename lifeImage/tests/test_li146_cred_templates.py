"""LI.146(d,e): every record of the credential bank is a template; any field can patch a qualification."""
import pytest

from lifeimage import credentials as C
from lifeimage import depth as D
from lifeimage import li146_credential_attach as A

NURSING = "f.midwifery_nursing_professional"
BACHELOR, MASTER = "cred.isced.6_bachelors", "cred.isced.7_masters"
NEW = ("cred.prof.medical_specialty_board", "cred.prof.teaching_licence", "cred.exam.national_university_entrance",
       "cred.voc.apprenticeship_completion")
# Education levels: the record's domains are the coarse achievement point, and content comes from the field patch.
LEVELS = ("cred.isced.", "cred.au.non_school", "cred.in.cbse", "cred.za.nsc", "cred.ke.kcse", "cred.uk.a_level", "cred.fr.baccalaureat",
          "cred.de.fachhochschulreife", "cred.cn.gaokao_yiben", "cred.cn.gaokao_double", "cred.cn.gaokao_project",
          "cred.voc.", "cred.award.first_class")


def _records():
    return {r["id"]: r for r in C.load_bank(C.BANK_FILE)}


def _share(rid):
    return _records()[rid]["prevalence"].get("share_pure", _records()[rid]["prevalence"]["share_engaged"])


def _by(got):
    return {e["domain"]: e for e in got["domains"]}


def test_a_bachelors_in_nursing_paints_nursing_deeper_than_the_achievement():
    got = C.instantiate(BACHELOR, patch="nursing")
    level = got["achievement"]["depth"]
    assert _by(got)[NURSING]["depth"] == D.prevalence_radius("young adulthood", _share(BACHELOR) * 0.142437) > level
    assert _by(got)[NURSING]["intensity"] == 1.0 and got["patch"] == NURSING and got["degraded"] == []
    assert {e["domain"] for e in got["achievement"]["domains"]} == {"c.higher_education"}


@pytest.mark.parametrize("record, patch, level_code, field", [
    (MASTER, "f.law", "ISCED11_7", "F04"), (MASTER, "computer science", "ISCED11_7", "F06"),
    (BACHELOR, "Accounting", "ISCED11_6", "F04"), ("cred.isced.8_doctorate", "c.physics", "ISCED11_8", "F05"),
])
def test_any_field_domain_patches_any_qualification_at_its_level_share(record, patch, level_code, field):
    got = C.instantiate(record, patch=patch)
    stage = _records()[record]["prevalence"]["cohort"]
    share = C.field_table()["percent"][level_code][field] / 100
    assert got["domains"][-1]["depth"] == D.prevalence_radius(stage, _share(record) * share) > got["achievement"]["depth"]


def test_a_field_with_no_sourced_share_keeps_the_level_depth_loudly():
    got = C.instantiate(BACHELOR, patch="c.loneliness_isolation")
    assert _by(got)["c.loneliness_isolation"]["depth"] == got["achievement"]["depth"]
    assert [e["mechanism"] for e in got["degraded"]] == ["credential_field_share"]


def test_the_field_table_holds_the_sourced_oecd_shares():
    t = C.field_table()
    assert t["source"]["url"].startswith("https://sdmx.oecd.org/")
    assert {"ISCED11_35", "ISCED11_45", "ISCED11_5", "ISCED11_5T8", "ISCED11_6", "ISCED11_7", "ISCED11_8"} <= set(t["percent"])
    for level in t["percent"].values():
        assert set(level) == {f"F{i:02d}" for i in range(11)} and 75 < sum(level.values()) <= 100.5
    ids = C.graph_domain_ids()
    assert set(t["domain_field"]) <= ids and set(t["aliases"].values()) <= ids
    assert all(C.field_of(d) for d in t["aliases"].values())


def test_an_ielts_without_a_score_takes_the_minimum_per_section_loudly():
    got = C.instantiate("cred.ielts.overall_band")
    assert got["score_source"] == "assumed_min_pass"
    assert got["section_score_source"] == {s: "assumed_min_pass" for s in ("listening", "reading", "writing", "speaking")}
    assert got["domains"] and all(e["intensity"] == 1 / 9 for e in got["domains"])
    assert "credential_min_pass" in {e["mechanism"] for e in got["degraded"]}


@pytest.mark.parametrize("record, floor, top", [
    ("cred.act.composite_30_plus", 30, 36), ("cred.toefl.ibt_100_plus", 25, 30), ("cred.pisa.maths_level_5_plus", 607, 1000),
    ("cred.gmat.focus_705_plus", 78, 90),
])
def test_a_band_record_without_a_score_takes_its_band_floor(record, floor, top):
    got = C.instantiate(record)
    low = min(x["min"] for x in _records()[record].get("sections") or [_records()[record]["scale"]])
    assert max(e["intensity"] for e in got["domains"]) == pytest.approx((floor - low) / (top - low))


def test_every_scorecard_test_has_sourced_sections():
    for r in _records().values():
        if r["kind"] != "test_score":
            continue
        assert r.get("sections"), r["id"]
        for s in r["sections"]:
            for k in ("provenance", "min_pass_provenance"):
                assert s[k].get("assumed") or s[k]["url"].startswith("https://")


def test_every_record_is_templated_with_fine_domains_of_the_cleaned_graph():
    ids = C.graph_domain_ids()
    for r in _records().values():
        doms = r["domains"] + [d for p in r.get("patches", {}).values() for d in p["domains"]]
        assert {d["id"] for d in doms} <= ids, r["id"]
        if not r["id"].startswith(LEVELS):
            assert any(d["id"].startswith("f.") for d in r["domains"]), r["id"]
            assert r.get("shape_provenance"), r["id"]


@pytest.mark.parametrize("record, domain", [
    ("cred.driving.eu_category_b", "f.driving_vehicle"), ("cred.pmi.certification", "f.management_strategy"),
    ("cred.us.registered_nurse_licence", NURSING), ("cred.usmle.step_2_ck_pass", "f.internal_medicine"),
])
def test_a_licence_or_certification_paints_its_own_fine_domains(record, domain):
    assert domain in _by(C.instantiate(record))


def test_the_new_records_carry_sourced_prevalence():
    recs = _records()
    for rid in NEW:
        pv = recs[rid]["prevalence"]
        assert pv["source"]["url"].startswith("https://") and "population:" in pv["basis"], rid


@pytest.mark.parametrize("node, record", [
    ("f.passing_a_specialty_board_examination", NEW[0]), ("f.teaching_licence", NEW[1]),
    ("f.national_university_entrance_examination", NEW[2]), ("f.apprenticeship_completion_certificate", NEW[3]),
])
def test_the_new_credential_nodes_attach_to_their_records(node, record):
    act = {"actor": "focus", "status": "occurred", "span": "", "relations": {"content": [node]}}
    assert A.attach_credential(act) == "moved" and act["credential"]["record"] == record


def test_an_apprenticeship_takes_its_trade_from_the_vocational_field_shares():
    got = C.instantiate(NEW[3], patch="electrician")
    assert got["domains"][-1]["depth"] > got["achievement"]["depth"] and got["degraded"] == []



def test_withholding_a_band_score_never_gains_over_reporting_the_band_floor():
    silent = {e["domain"]: e["intensity"] for e in C.instantiate("cred.gmat.focus_705_plus")["domains"]}
    told = {e["domain"]: e["intensity"] for e in C.instantiate("cred.gmat.focus_705_plus", scores={"total": 705})["domains"]}
    assert all(told[d] >= silent[d] for d in silent)


GENERIC = [("She took the ACT.", "cred.act.composite", {"english": 12 / 35, "math": 12 / 35, "reading": 12 / 35}),
           ("He sat the TOEFL.", "cred.toefl.ibt", {"reading": 4 / 30, "listening": 9 / 30, "speaking": 16 / 30, "writing": 13 / 30}),
           ("They prepared for the GMAT.", "cred.gmat.focus",
            {"quantitative": 0.0, "verbal": 0.0, "data_insights": 0.0})]


@pytest.mark.parametrize("text, record, fractions", GENERIC)
def test_a_bare_test_name_attaches_the_generic_template_at_the_lowest_published_band(text, record, fractions):
    """LI.146(e): no pass mark, so the floor of the issuer's lowest published band; never a higher band record."""
    act = {"actor": "focus", "status": "occurred", "span": text, "relations": {"content": ["f.gardening"]}}
    assert A.attach_credential(act) == "matched" and act["credential"]["record"] == record
    got = C.instantiate(record)
    assert got["score_source"] == "assumed_min_pass"
    by_domain = _by(got)
    rec = _records()[record]
    weights = {d["id"]: d.get("weight", 1.0) for d in rec["domains"]}
    expect = {}  # a domain several sections test (TOEFL listening and speaking) takes the highest of them
    for s in rec["sections"]:
        for d in s["domains"]:
            expect[d] = max(expect.get(d, 0.0), weights[d] * fractions[s["name"]])
    assert all(by_domain[d]["intensity"] == pytest.approx(v) for d, v in expect.items())


@pytest.mark.parametrize("text, record", [
    ("She scored ACT 30 in maths.", "cred.act.composite_30_plus"), ("TOEFL iBT 100", "cred.toefl.ibt_100_plus"),
    ("a GMAT 705", "cred.gmat.focus_705_plus"),
])
def test_a_stated_band_still_attaches_the_band_record(text, record):
    assert A.record_named_in(text) == record


def test_the_bare_act_node_attaches_the_generic_template():
    act = {"actor": "focus", "status": "occurred", "span": "", "relations": {"content": ["f.act"]}}
    assert A.attach_credential(act) == "moved" and act["credential"]["record"] == "cred.act.composite"


def _degree_act(slot, field, **extra):
    return {"actor": "focus", "status": "occurred", "span": "", "relations": {slot: [field], "outcome": ["f.bachelor_s_degree"]}, **extra}


@pytest.mark.parametrize("slot", ["content", "form"])
def test_the_field_studied_becomes_the_credential_patch_and_stays_in_its_slot(slot):
    act = _degree_act(slot, NURSING)
    assert A.attach_credential(act) == "moved"
    cred = act["credential"]
    assert cred["patch"] == NURSING and act["relations"][slot] == [NURSING]
    got = C.instantiate(cred["record"], patch=cred["patch"])
    assert _by(got)[NURSING]["depth"] > got["achievement"]["depth"]


def test_an_already_attached_credential_gains_its_missing_patch():
    act = _degree_act("content", NURSING, credential={"record": BACHELOR, "patch": None})
    assert A.attach_credential(act) == "patched" and act["credential"]["patch"] == NURSING
    assert A.attach_credential(act) == ""


@pytest.mark.parametrize("record, field", [
    (BACHELOR, "c.loneliness_isolation"),       # no sourced field
    (BACHELOR, "c.higher_education"),           # the achievement point itself, not a field studied
    ("cred.act.composite", NURSING),            # not a qualification
    ("cred.isced.1_primary", NURSING),          # no field distribution at this level
])
def test_no_patch_without_a_field_the_qualification_takes(record, field):
    act = {"actor": "focus", "status": "occurred", "relations": {"content": [field]}, "credential": {"record": record, "patch": None}}
    assert A.attach_credential(act) == "" and act["credential"]["patch"] is None


def test_a_score_at_the_bottom_of_its_range_paints_nothing_and_the_band_floor_paints_its_position():
    from lifeimage import credentials as cr
    gm = cr.instantiate("cred.gmat.focus", scores={"total": 205})
    assert all(d["intensity"] == 0 for d in gm["domains"])
    act = cr.instantiate("cred.act.composite")
    assert act["score_source"] == "assumed_min_pass"
    assert max(d["intensity"] for d in act["domains"]) <= (13 - 1) / (36 - 1) + 1e-9
    assert max(d["intensity"] for d in act["domains"]) > 0


def test_advising_doctoral_students_confers_no_credential_on_the_advisor():
    from lifeimage import li146_credential_attach as attach
    a = {"actor": "focus", "agency": "producer", "status": "occurred", "span": "has advised 76 Ph.D. graduates",
         "outcome_text": "", "relations": {"form": [], "content": [], "outcome": [], "setting": []}}
    assert attach.attach_credential(a) == "" and "credential" not in a
