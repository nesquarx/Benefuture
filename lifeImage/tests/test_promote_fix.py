"""Promotion fixes (wave 1 lead review): field from parents first, credential detection, variant 2 adjudication, next-wave prompt."""
import importlib.util
import json
from pathlib import Path

import pytest

from lifeimage import refine_promote as rp
from lifeimage.render.basemap import load_all_cards

ROOT = Path(__file__).resolve().parent.parent
BATCHES = ROOT / "data" / "batches"
V0 = [BATCHES / f"domain_refine_events.v2.wave1.part{i}.jsonl" for i in range(4)]
V1A = [BATCHES / f"domain_refine_events.v2.wave1v1.part{i}.answers.jsonl" for i in range(4)]
V2A = [BATCHES / "domain_refine_events.v2.wave1v2.part0.answers.jsonl"]
LI130 = ROOT / "data" / "library" / "li130"


def _jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


@pytest.fixture(scope="module")
def cards():
    return {c["id"]: c for c in load_all_cards(ROOT)}


@pytest.fixture(scope="module")
def regenerated(cards):
    v0, cands = [], {}
    for b in V0:
        cands.update({t["task_id"][:-3]: t["input"]["candidate"] for t in _jl(b)[1:]})
        v0 += _jl(b.with_name(b.name.replace(".jsonl", ".answers.jsonl")))
    v1 = [a for p in V1A for a in _jl(p)]
    promos, dis = rp.promote_all(v0, v1, cands, cards)
    v2 = [a for p in V2A if p.exists() for a in _jl(p)]
    lead = []
    if v2:
        more, _, lead = rp.adjudicate(v0, v1, v2, cands, cards)
        promos += more
        promos, lead = rp.apply_decisions(promos, lead, _jl(LI130 / "promotion_lead_decisions.jsonl"), cards)
        done = {p["source_task_ids"][0][:-3] for p in promos}
        dis = [d for d in dis if d["source_task_ids"][0][:-3] not in done]
    for p in promos:
        p["wave"] = 1  # the committed files tag each promotion with its wave (`refine_promote.main`)
    promos, _ = rp.dedupe_across_waves(promos, rp.load_synonyms())
    return {p["name"]: p for p in promos if p["kind"] != "rejection"}, dis, lead, promos


@pytest.mark.parametrize("name,field", [
    ("Pretend play and make-believe", "early_childhood"),
    ("Bachelor's degree", "academia"), ("Master's degree", "academia"), ("Doctorate", "academia"),
    ("University transcript and grade average", "academia"),
    ("School report card", "education"), ("Drawing", "arts"), ("Depression", "health"),
])
def test_field_follows_the_agreed_parents(regenerated, name, field):
    assert regenerated[0][name]["field"] == field


@pytest.mark.parametrize("name,bad", [("Managing one's own time", "health"), ("Sharing meals at the table", "health"),
                                       ("Communication", "science")])
def test_field_is_not_taken_from_keywords_or_a_minority_parent(regenerated, name, bad):
    assert regenerated[0][name]["field"] != bad


def test_licence_keeps_an_education_field(regenerated):
    assert regenerated[0]["Teaching licence"]["field"] in ("education", "academia")


def test_keywords_in_the_runner_reason_never_decide_the_field(cards):
    a = {"task_id": "t-v0", "verdict": "accept_new_fine", "verdict_confidence": 0.8, "name": "Evening routine", "variant": 0,
         "upstream": {"c.everyday_conversation": 1.0}, "reason": "a university research laboratory thesis degree", "typed_parents": [],
         "aliases": []}
    b = dict(a, task_id="t-v1", variant=1)
    rec = rp.promotion_record({"id": "f.x", "label": "Evening routine", "description": ""}, a, b, cards)
    assert rec["field"] is None


def test_name_keywords_are_only_the_fallback_when_no_parent_has_a_field(cards):
    a = {"task_id": "t-v0", "verdict": "accept_new_fine", "verdict_confidence": 0.8, "name": "Preschool pickup", "variant": 0,
         "upstream": {"c.everyday_conversation": 1.0}, "reason": "", "typed_parents": [], "aliases": []}
    rec = rp.promotion_record({"id": "f.x", "label": "x", "description": ""}, a, dict(a, task_id="t-v1", variant=1), cards)
    assert rec["field"] == "early_childhood"


CRED = {"Bachelor's degree", "Master's degree", "Doctorate", "Bar admission to practise law", "Teaching licence",
        "Civil service grade and appointment", "Degree honours and dean's list", "University transcript and grade average",
        "Apprenticeship completion certificate", "Scholarship or bursary award", "Research grant award",
        "Tenure-track academic appointment", "School report card", "Thesis defence", "Named inventor on a patent",
        "Security clearance and vetting"}


def test_credential_types_on_the_real_proposals(regenerated):
    got = {n for n, p in regenerated[0].items() if "credential_type" in p}
    assert got == CRED
    for n in ("Drawing", "Depression", "Lab research apprenticeship", "Peer review of manuscripts"):
        assert "credential_type" not in regenerated[0][n]


@pytest.mark.parametrize("name", ["Security clearance", "Security clearance for government work", "Medical licence"])
def test_security_clearance_is_a_credential(cards, name):
    a = {"task_id": "t-v0", "verdict": "accept_new_fine", "verdict_confidence": 0.8, "name": name, "variant": 0,
         "upstream": {"c.public_administration": 1.0}, "reason": "", "typed_parents": [], "aliases": []}
    rec = rp.promotion_record({"id": "f.x", "label": "x", "description": ""}, a, dict(a, task_id="t-v1", variant=1), cards)
    assert "credential_type" in rec


def test_regenerated_counts_match_the_committed_files(regenerated):
    """v0, v1 and v2 answers plus the lead's decisions regenerate exactly the committed proposal, disagreement and lead files."""
    _, dis, lead, promos = regenerated
    committed = [p for p in _jl(LI130 / "promotion_proposals.jsonl") if p.get("wave") == 1]  # later waves never change wave 1's records
    key = lambda p: p["id"]
    assert sorted(committed, key=key) == sorted(json.loads(json.dumps(promos)), key=key) and len(committed) == 89
    wave1 = {t["task_id"][:-3] for b in V0 for t in _jl(b)[1:]}
    assert [d["id"] for d in _jl(LI130 / "promotion_disagreements.jsonl") if d["source_task_ids"][0][:-3] in wave1] == [d["id"] for d in dis]
    assert [d["id"] for d in _jl(LI130 / "promotion_lead_queue.jsonl")] == [d["id"] for d in lead] == []


# variant 2
def _a(stem, v, verdict="accept_new_fine", conf=0.8, up=None, target=None):
    return {"task_id": f"{stem}-v{v}", "variant": v, "verdict": verdict, "verdict_confidence": conf, "name": "N",
            "alias_target": target, "upstream": up or {"c.a": 1.0}, "typed_parents": [], "aliases": [], "reason": ""}


def test_variant_two_promotes_the_pair_it_agrees_with():
    c = {"t": {"id": "f.t", "label": "N", "description": ""}}
    v0 = [_a("t", 0, "accept_alias", target="f.x")]
    v1 = [_a("t", 1)]
    v2 = [_a("t", 2)]
    promos, dis, lead = rp.adjudicate(v0, v1, v2, c, {})
    assert len(promos) == 1 and promos[0]["source_task_ids"] == ["t-v1", "t-v2"] and not lead
    v2b = [_a("t", 2, "accept_alias", target="f.x")]
    promos, dis, lead = rp.adjudicate(v0, v1, v2b, c, {})
    assert promos[0]["source_task_ids"] == ["t-v0", "t-v2"] and promos[0]["kind"] == "alias"


def test_three_way_disagreement_goes_to_the_lead_queue():
    c = {"t": {"id": "f.t", "label": "N", "description": ""}}
    v0 = [_a("t", 0, "accept_alias", target="f.x")]
    v1 = [_a("t", 1)]
    v2 = [_a("t", 2, "reparent_multi")]
    promos, dis, lead = rp.adjudicate(v0, v1, v2, c, {})
    assert not promos and [q["id"] for q in lead] == ["lead.t"] and len(lead[0]["variants"]) == 3


def test_variant_two_batch_holds_the_27_disagreements_blind(cards):
    p = BATCHES / "domain_refine_events.v2.wave1v2.part0.jsonl"
    L = _jl(p)
    v0, cands = [], {}
    for b in V0:
        cands.update({t["task_id"][:-3]: t["input"]["candidate"] for t in _jl(b)[1:]})
        v0 += _jl(b.with_name(b.name.replace(".jsonl", ".answers.jsonl")))
    _, dis = rp.promote_all(v0, [a for q in V1A for a in _jl(q)], cands, cards)  # recomputed, not the adjudicated file
    assert len(dis) == 27
    assert L[0]["model"] == "haiku" and L[0]["prompt_version"] == 2 and len(L) - 1 == 27
    assert {t["task_id"] for t in L[1:]} == {d["source_task_ids"][0][:-3] + "-v2" for d in dis}
    assert all(t["variant"] == 2 for t in L[1:])
    text = p.read_text(encoding="utf-8")
    assert "verdict_confidence" not in text.split("\n", 1)[1]  # no answer text in the tasks


DECIDED = {"Human evolution": {"c.anthropology": 0.6, "c.life_sciences": 0.4},
           "Basic digital skills": {"c.basic_skills": 0.6, "c.digital_tool_use": 0.4},
           "Working out tax amounts": {"c.taxation_compliance": 0.7, "c.personal_finance": 0.3},
           "Academic research": {"c.research_training": 0.5, "c.science_research_work": 0.5}}


def test_lead_decisions_leave_the_queue_and_become_lead_decided_proposals(regenerated):
    _, _, lead, promos = regenerated
    assert lead == []
    decided = {p["source_candidate_label"]: p for p in promos if p["status"] == "lead_decided"}
    assert len(decided) == 6 and all(p["reason"] for p in decided.values())
    assert decided["Personal Activities"]["kind"] == "rejection"
    for n, up in DECIDED.items():
        p = next(p for p in decided.values() if p["name"] == n)
        assert p["kind"] == "fine_domain" and p["upstream"] == up
    al = decided["digital literacy"]
    assert al["kind"] == "alias" and al["alias_target"] == decided["Basic digital skills"]["domain_id"] == "f.basic_digital_skills"
    assert len(promos) == 89 and not any(p["name"] == "Personal Activities" for p in regenerated[0].values())


def test_apply_decisions_keeps_undecided_items_in_the_queue():
    lead = [{"id": "lead.a", "source_candidate_id": "f.a", "source_candidate_label": "A", "source_task_ids": ["a-v0", "a-v1", "a-v2"]},
            {"id": "lead.b", "source_candidate_id": "f.b", "source_candidate_label": "B", "source_task_ids": ["b-v0", "b-v1", "b-v2"]}]
    promos, left = rp.apply_decisions([], lead, [{"id": "lead.a", "decision": "reject", "reason": "umbrella"}], {})
    assert [p["id"] for p in promos] == ["promo.a"] and promos[0]["status"] == "lead_decided" and promos[0]["reason"] == "umbrella"
    assert [l["id"] for l in left] == ["lead.b"]


def test_next_wave_default_uses_the_new_prompt_version(tmp_path):
    spec = importlib.util.spec_from_file_location("build_dre", ROOT / "tools" / "build_domain_refine_events_batch.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    import argparse
    from lifeimage import domain_refine_events as dre
    assert dre.NEXT_WAVE_VERSION == 3
    prompt = (ROOT / "prompts" / "domain_refine_events.v3.md").read_text(encoding="utf-8")
    assert "same concept at the same granularity" in prompt and "narrower activity inside" in prompt
    assert (ROOT / "prompts" / "domain_refine_events.v2.md").read_text(encoding="utf-8").count("granularity") == 0
    assert m.default_prompt_version() == 3
