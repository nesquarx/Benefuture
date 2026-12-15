"""`blind.v11` and `agency_judge.v2` (LI.104, refines LI.99): agency is read at the scale of the event the statement records. A made thing is a
producer act when the record is about that thing, participation when the record is about the larger production it serves; a statement recording
both is one event with a weighted `agency_mix` (LI.105, which withdraws the two-event reading). Baseline: v10 and judge v1 state no scale rule (over 300 statements the commonest v10 disagreement with the judge is
producer vs participant, both directions, and the judge reads 59% as producer: `w02_predictions.md` item 20)."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

import lifeimage.label_match as lm
import lifeimage.review as rv
import lifeimage.two_pass as tp
from lifeimage.validate import ValidationError, validate_answers, validate_blind_answer
from test_blind_v9 import _blocks, _prompt

ROOT = Path(__file__).resolve().parent.parent
STM = ROOT / "data" / "library" / "statements"

# (statement, focus, agency the scale rule gives)
EXAMPLES = [
    ("While Kofi presented his river survey to the class, Dalia put up her hand and asked how the water samples were collected.", "Dalia", "participant"),
    ("Efe wrote the methods section of the group's lab report, which the four of them handed in as one report.", "Efe", "participant"),
    ("I wrote the methods section, three pages on how we ran the tests.", "the narrator", "producer"),
    ("Mehmet scored the second goal in Saturday's match against the next village.", "Mehmet", "participant"),
]


def _norm(s):
    return re.sub(r"\s+", " ", s)


def _blocks_text(v):
    return "\n".join(re.findall(r"```json\n(.*?)\n```", _prompt(v), re.S))


def _judge(v):
    return (ROOT / "prompts" / f"agency_judge.v{v}.md").read_text(encoding="utf-8")


def _tool(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---- the baseline ----
def test_baseline_v10_and_judge_v1_state_no_scale_rule():
    assert "Scale of the event" not in _prompt(10)
    assert "Scale of the event" not in _judge(1)


# ---- versions ----
def test_latest_is_11_and_examples_still_validate():
    assert tp.LATEST_BLIND_VERSION >= 11
    blocks = _blocks(11)
    assert len(blocks) == len(_blocks(10))
    for b in blocks:
        validate_blind_answer({"verdict": "blind", "reason": "r", **b}, version=11)
    validate_blind_answer({"verdict": "blind", "reason": "r", **_blocks(10)[0]}, version=10)


def test_judge_version_is_2_and_v1_stays_buildable():
    assert rv.JUDGE_VERSION >= 2
    rows = [{"id": "s1", "text": "Kwame sat the paper."}]
    for v in (1, 2):
        lines = rv.build_judge_batch(rows, {"s1": "Kwame"}, "t", version=v)
        assert lines[0]["prompt_version"] == v and lines[0]["prefix"] == _judge(v)
        bare = {"verdict": "judged", "agency": "participant", "reason": "r"}
        if v == 1:
            rv.validate_agency_judge_answer(bare, lines[1])
        else:  # LI.105: v2 always carries the mix (pilot and probe: an optional mix was never given)
            with pytest.raises(ValidationError, match="agency_mix"):
                rv.validate_agency_judge_answer(bare, lines[1])
            rv.validate_agency_judge_answer(dict(bare, weight_basis="production_share", agency_mix=[{"agency": "participant", "weight": 1, "scope": "s"}]), lines[1])
    assert rv.build_judge_batch(rows, {}, "t")[0]["prompt_version"] == rv.JUDGE_VERSION


def test_judge_v2_examples_validate_through_the_batch_validator():
    lines = [json.dumps(l) for l in rv.build_judge_batch([{"id": "s1", "text": "Kwame sat the paper."}], {}, "t", version=2)]
    t = json.loads(lines[1])
    ex = json.loads(re.findall(r"```json\n(.*?)\n```", _judge(2), re.S)[0])
    ans = {"task_id": t["task_id"], "task_type": t["task_type"], "input_hash": t["input_hash"], "variant": 0, "model": rv.MODEL, "prompt_version": 2, **ex}
    assert validate_answers(lines, [json.dumps(ans)]) == []
    with pytest.raises(ValidationError):
        rv.validate_agency_judge_answer({"verdict": "judged", "agency": "maker"}, t)


# ---- the prompts ----
def test_prompts_state_the_scale_rule_and_both_directions():
    for p in (_norm(_prompt(11)), _norm(_judge(2))):
        assert p.count("## Scale of the event") == 1
        for needle in ("participation when the record is about the larger production", "producer act when the record is about that thing",
                       "the scale of the event the statement records", "agency_mix", "one event", "weight_basis"):
            assert needle in p, needle
        for text, _, agency in EXAMPLES:
            assert text in p, text
            assert agency in p[p.index(text):p.index(text) + 600]
        assert "two events" not in p.split("## Scale of the event")[1].split(" ## ")[0]
        assert "provisional" not in p and "LI.105" not in p
        for needle in ("causal contribution", "`production_share`", "`causal`", "decisive", "critical"):
            assert needle in p, needle


def test_v11_and_judge_v2_keep_the_rest_of_their_predecessors():
    def strip(s):
        return re.sub(r"\n## Scale of the event\n.*?(?=\n## )", "", s, flags=re.S)

    def nomix(s):  # the v11 examples differ from v10's only by the `agency_mix` entry
        return re.sub(r" \"agency_mix\": \[\{[^\]]*\}\], \"weight_basis\": \"production_share\",", "", s)

    assert nomix(strip(_prompt(11))).replace("version 11", "version 10").split("## Step 2")[0] == _prompt(10).split("## Step 2")[0]
    assert nomix(_blocks_text(11)) == _blocks_text(10)
    head = lambda s: s.split("Besides `agency`")[0] if "Besides `agency`" in s else s.split("## Answer")[0]
    assert head(strip(_judge(2))).replace("version 2", "version 1") == head(_judge(1))


def test_scale_examples_leak_nothing():
    texts = {json.loads(l)["text"] for w in ("w01", "w02", "w03", "w04", "w05") for l in (STM / f"{w}.jsonl").read_text(encoding="utf-8").splitlines()}
    assert len(texts) >= 300
    for ex, _, _ in EXAMPLES:
        assert ex not in texts
    for p in (_norm(_prompt(11)), _norm(_judge(2))):
        for t in texts:
            assert t not in p, t
        low = p.lower()
        for held_out in ("commuter", "commuting", "polling station", "ballot", "voting", "voter", "maize", "electoral", "turnout"):
            assert held_out not in low, held_out
        phrases = ["basketball", "html", "check-up", "tutoring", "pedagogy"]
        for d in lm.HELD_OUT_FRESH.values():
            phrases.append(d["text"])
            phrases += [x for r in ("form", "content", "outcome", "setting", "competence") for x in (d.get(r) or []) if " " in x or "-" in x]
        for t in phrases:
            assert t.lower() not in low, t


# ---- the tools ----
def test_review_tool_builds_v2_stages_with_their_own_files():
    t = _tool("review")
    p1, p2, r2 = t.judge_paths("aj.w03.r1", 1), t.judge_paths("aj.w03.r1", 2), t.judge_paths("aj.w03.r2", 2)
    assert p1[1].name == "w03.judge.json" and p1[0] == "agency_judge.v1.aj.w03.r1.jsonl"
    assert p2[1].name == "w03.judge.v2.json" and p2[0] == "agency_judge.v2.aj.w03.r1.jsonl"
    assert r2[1].name == "w03.judge.v2.rep2.json"
    assert t.judge_paths("aj.w03.r2", 1)[1].name == "w03.judge.rep2.json"


def test_writer_tool_scores_against_the_chosen_judge_version():
    t = _tool("writer")
    assert t.judge_file("w03", 1).name == "w03.judge.json"
    assert t.judge_file("w03", 2).name == "w03.judge.v2.json"


def test_agency_compare_takes_arms_and_judge():
    src = (ROOT / "tools" / "agency_compare.py").read_text(encoding="utf-8")
    assert "--arms" in src and "--judge" in src


# ---- LI.105: agency_mix ----
def _ev(mix, agency=None, basis="causal"):
    b = json.loads(json.dumps(_blocks(11)[0]))
    ev = b["events"][0]
    ev["layers"]["agency_mix"] = mix
    ev["layers"].pop("weight_basis", None)
    if basis is not None:
        ev["layers"]["weight_basis"] = basis
    if agency:
        ev["layers"]["agency"] = agency
        for p in ev["relational"]["participants"]:
            if p.get("focus"):
                p["agency"] = agency
    return {"verdict": "blind", "reason": "r", **b}


def _check(mix, agency=None, basis="causal"):
    validate_blind_answer(_ev(mix, agency, basis), version=11)


def test_agency_mix_accepts_single_and_weighted_entries():
    for mix, ag in (([{"agency": "producer", "weight": 1, "scope": "the code"}], "producer"),
                    ([{"agency": "producer", "weight": 0.7, "scope": "the lander's code"}, {"agency": "participant", "weight": 0.3, "scope": "the landing"}], "producer"),
                    ([{"agency": "participant", "weight": 0.6, "scope": "the landing"}, {"agency": "producer", "weight": 0.4, "scope": "the code"}], "participant"),
                    ([{"agency": "producer", "weight": 0.5, "scope": "the code"}, {"agency": "participant", "weight": 0.5, "scope": "the landing"}], "producer"),
                    ([{"agency": "producer", "weight": 0.5, "scope": "a"}, {"agency": "producer", "weight": 0.3, "scope": "b"}, {"agency": "participant", "weight": 0.2, "scope": "c"}], "producer")):
        _check(mix, ag)


def test_agency_mix_counterexamples():
    one = {"agency": "producer", "weight": 1, "scope": "the code"}
    pa = {"agency": "participant", "weight": 0.4, "scope": "the landing"}
    pr = {"agency": "producer", "weight": 0.6, "scope": "the code"}
    bad = [([dict(one, weight=0.9)], None, "sum"), ([dict(pr, weight=0.5), pa], None, "sum"),
           ([pr, pa], "participant", "heaviest"), ([dict(pr, weight=0.4), dict(pa, weight=0.6)], "producer", "heaviest"),
           ([dict(one, agency="maker")], None, "agency"), ([dict(one, scope="")], None, "scope"), ([dict(one, scope="  ")], None, "scope"),
           ([dict(pr, weight=0), dict(pa, weight=1)], "participant", "weight"), ([dict(pr, weight=-0.2), dict(pa, weight=1.2)], None, "weight"),
           ([], None, "agency_mix"), ([pr, pa, dict(pa, scope="x"), dict(pa, scope="y")], None, "agency_mix"),
           ([pr, dict(pr)], None, "distinct"), ("producer", None, "agency_mix"), ([dict(one, extra=1)], None, "agency_mix")]
    for mix, ag, msg in bad:
        with pytest.raises(ValidationError, match=msg):
            _check(mix, ag)
    ev = _ev([one])
    del ev["events"][0]["layers"]["agency_mix"]
    with pytest.raises(ValidationError, match="agency_mix"):
        validate_blind_answer(ev, version=11)


def test_weight_basis_causal_or_production_share():
    one = [{"agency": "producer", "weight": 1, "scope": "the code"}]
    for b in ("causal", "production_share"):
        _check(one, "producer", b)
    for bad in ("share", "", None, 1, "Causal"):
        with pytest.raises(ValidationError, match="weight_basis"):
            _check(one, "producer", bad)
    a = {"verdict": "blind", "reason": "r", **_blocks(10)[0]}
    a["events"][0]["layers"]["weight_basis"] = "causal"
    with pytest.raises(ValidationError, match="weight_basis"):
        validate_blind_answer(a, version=10)


def test_agency_mix_tie_goes_to_producer_first():
    with pytest.raises(ValidationError, match="heaviest"):
        _check([{"agency": "producer", "weight": 0.5, "scope": "a"}, {"agency": "participant", "weight": 0.5, "scope": "b"}], "participant")
    with pytest.raises(ValidationError, match="heaviest"):
        _check([{"agency": "participant", "weight": 0.5, "scope": "b"}, {"agency": "subject", "weight": 0.5, "scope": "c"}], "subject")
    _check([{"agency": "participant", "weight": 0.5, "scope": "b"}, {"agency": "subject", "weight": 0.5, "scope": "c"}], "participant")


def test_v10_answers_must_not_carry_agency_mix():
    a = {"verdict": "blind", "reason": "r", **_blocks(10)[0]}
    validate_blind_answer(a, version=10)
    a["events"][0]["layers"]["agency_mix"] = [{"agency": "producer", "weight": 1, "scope": "x"}]
    with pytest.raises(ValidationError, match="agency_mix"):
        validate_blind_answer(a, version=10)


def test_judge_v2_agency_mix_required_and_validated():
    t = rv.build_judge_batch([{"id": "s1", "text": "t"}], {}, "t", version=2)[1]
    ok = {"verdict": "judged", "agency": "producer", "reason": "r"}
    with pytest.raises(ValidationError):
        rv.validate_agency_judge_answer(ok, t)
    rv.validate_agency_judge_answer(dict(ok, weight_basis="causal", agency_mix=[{"agency": "producer", "weight": 0.7, "scope": "the code"}, {"agency": "participant", "weight": 0.3, "scope": "the landing"}]), t)
    for mix in ([{"agency": "producer", "weight": 0.7, "scope": "c"}], [{"agency": "participant", "weight": 1, "scope": "c"}],
                [{"agency": "maker", "weight": 1, "scope": "c"}], [{"agency": "producer", "weight": 1, "scope": ""}], []):
        with pytest.raises(ValidationError):
            rv.validate_agency_judge_answer(dict(ok, weight_basis="causal", agency_mix=mix), t)
    mix1 = [{"agency": "producer", "weight": 1, "scope": "c"}]
    rv.validate_agency_judge_answer(dict(ok, weight_basis="production_share", agency_mix=mix1), t)
    for bad in (dict(ok, agency_mix=mix1), dict(ok, weight_basis="share", agency_mix=mix1), dict(ok, weight_basis="causal")):
        with pytest.raises(ValidationError, match="weight_basis"):
            rv.validate_agency_judge_answer(bad, t)
    t1 = rv.build_judge_batch([{"id": "s1", "text": "t"}], {}, "t", version=1)[1]
    with pytest.raises(ValidationError, match="agency_mix"):
        rv.validate_agency_judge_answer(dict(ok, weight_basis="causal", agency_mix=[{"agency": "producer", "weight": 1, "scope": "c"}]), t1)


def test_agency_compare_reports_mix_overlap():
    import lifeimage.agency_mix as m
    assert "mix_overlap" in (ROOT / "tools" / "agency_compare.py").read_text(encoding="utf-8")
    a = [{"agency": "producer", "weight": 0.7, "scope": "x"}, {"agency": "participant", "weight": 0.3, "scope": "y"}]
    b = [{"agency": "participant", "weight": 0.5, "scope": "z"}, {"agency": "producer", "weight": 0.5, "scope": "w"}]
    assert abs(m.mix_overlap(a, b) - 0.8) < 1e-9 and m.mix_overlap(a, a) == 1.0
    assert m.mix_overlap([{"agency": "subject", "weight": 1, "scope": "s"}], a) == 0
