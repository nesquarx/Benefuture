"""`blind.v12` and `agency_judge.v3` (LI.114, refines LI.104-105): running a body is producing, a solo performance at an event is producer of it with
participation in the event, a purchase is an exchange with a small governed producer weight. The answer schema is v11's and v2's."""
import json
import re
from pathlib import Path

import pytest

import lifeimage.governed as gv
import lifeimage.review as rv
import lifeimage.two_pass as tp
from lifeimage.validate import ValidationError, validate_answers, validate_blind_answer
from test_blind_v9 import _blocks, _prompt
from test_blind_v11 import _judge, _norm, _tool

ROOT = Path(__file__).resolve().parent.parent
PROBE = ROOT / "data" / "library" / "probes" / "agency_mix_probe.jsonl"

NEW_EXAMPLES = [
    ("Lucia chaired the school's appeals panel on Thursday.", "producer"),
    ("Nadia performed her floor routine at the regional gymnastics meet.", "producer"),
]


def test_versions_and_examples_validate():
    assert tp.LATEST_BLIND_VERSION == 12 and rv.JUDGE_VERSION == 3
    assert len(_blocks(12)) == len(_blocks(11))
    for b in _blocks(12):
        validate_blind_answer({"verdict": "blind", "reason": "r", **b}, version=12)
    validate_blind_answer({"verdict": "blind", "reason": "r", **_blocks(11)[0]}, version=11)


def test_prompts_state_the_three_rules():
    for p in (_norm(_prompt(12)), _norm(_judge(3))):
        for text, agency in NEW_EXAMPLES:
            assert text in p and agency in p[p.index(text):p.index(text) + 400]
        for needle in ("running it is a service made", "invigilating", "refereeing", "about 0.7", "about 0.3",
                       "A purchase is an exchange", "about 0.8", "about 0.1", "the choice of what to buy", "getting what was wanted",
                       "compared offers, negotiated, found the scarce part", "toward 0.3", "decided the outcome",
                       "mentions the build and verifies it"):
            assert needle in p, needle
        assert "serving on a body" not in p and "member of a body" not in p and "LI.114" not in p
    assert "the member sitting on a body (not the one running it)" in _norm(_prompt(12))
    assert "sitting on a body (not running it" in _norm(_judge(3))


def test_v12_and_judge_v3_keep_the_rest_of_their_predecessors():
    def strip(s):  # drop the added examples and the purchase paragraph
        s = re.sub(r'- "Lucia chaired.*?\(about 0\.7\) and `participant` in the meet \(about 0\.3\)\.\n', "", s, flags=re.S)
        return re.sub(r"\nA purchase is an exchange.*?plain purchase\.\n", "", s, flags=re.S)

    a, b = strip(_prompt(12)), _prompt(11)
    assert a.replace("version 12", "version 11").split("## Step 2")[0].count("\n") == b.split("## Step 2")[0].count("\n")
    assert a.split("## Step 2")[1].split("## Categories")[0] == b.split("## Step 2")[1].split("## Categories")[0]
    assert strip(_judge(3)).replace("version 3", "version 2").split("## Answer")[1] == _judge(2).split("## Answer")[1]
    assert len(_prompt(12).splitlines()) - len(_prompt(11).splitlines()) <= 12 and len(_judge(3).splitlines()) - len(_judge(2).splitlines()) <= 12


def test_ticket_example_is_the_purchase_mix():
    ev = _blocks(12)[1]["events"][0]["layers"]
    assert [(m["agency"], m["weight"]) for m in ev["agency_mix"]] == [("participant", 0.8), ("producer", 0.1), ("beneficiary", 0.1)]
    assert ev["agency"] == "participant" and ev["weight_basis"] == "production_share"


def test_judge_v3_behaves_as_v2_for_mix_and_weight_basis():
    t = rv.build_judge_batch([{"id": "s1", "text": "Kwame sat the paper."}], {}, "t", version=3)
    assert t[0]["prompt_version"] == 3 and t[0]["prefix"] == _judge(3)
    ok = {"verdict": "judged", "agency": "producer", "reason": "r"}
    with pytest.raises(ValidationError, match="agency_mix"):
        rv.validate_agency_judge_answer(ok, t[1])
    mix = [{"agency": "participant", "weight": 0.8, "scope": "the exchange"}, {"agency": "producer", "weight": 0.1, "scope": "the choice"},
           {"agency": "beneficiary", "weight": 0.1, "scope": "the goods"}]
    rv.validate_agency_judge_answer(dict(ok, agency="participant", weight_basis="production_share", agency_mix=mix), t[1])
    with pytest.raises(ValidationError, match="heaviest"):
        rv.validate_agency_judge_answer(dict(ok, weight_basis="production_share", agency_mix=mix), t[1])
    with pytest.raises(ValidationError, match="weight_basis"):
        rv.validate_agency_judge_answer(dict(ok, agency="participant", weight_basis="share", agency_mix=mix), t[1])
    ex = json.loads(re.findall(r"```json\n(.*?)\n```", _judge(3), re.S)[0])
    tl = [json.dumps(x) for x in t]
    ans = {"task_id": t[1]["task_id"], "task_type": t[1]["task_type"], "input_hash": t[1]["input_hash"], "variant": 0, "model": rv.MODEL, "prompt_version": 3, **ex}
    assert validate_answers(tl, [json.dumps(ans)]) == []


def test_review_tool_builds_v3_stages_with_their_own_files():
    t = _tool("review")
    assert t.judge_paths("aj.w03.r1", 3)[1].name == "w03.judge.v3.json" and t.judge_paths("aj.w03.r2", 3)[1].name == "w03.judge.v3.rep2.json"
    assert t.judge_paths("aj.w03.r1", 3)[0] == "agency_judge.v3.aj.w03.r1.jsonl"
    assert _tool("writer").judge_file("w03", 3).name == "w03.judge.v3.json"


def test_purchase_producer_weight_is_a_governed_threshold():
    g = gv.GOVERNED["agency.purchase.producer_weight"]
    assert g["default"] == 0.1 and "LI.114" in g["source"] and gv.governed("agency.purchase.producer_weight") == 0.1
    assert "0.1" in _norm(_prompt(12)) and "0.1" in _norm(_judge(3))


def test_probe_items_cover_the_three_rules_with_their_expectations():
    rows = {r["id"]: r for r in map(json.loads, PROBE.read_text(encoding="utf-8").splitlines())}
    assert [f"st.probe.p{i:02d}" for i in range(1, 17)] == list(rows)
    new = [rows[f"st.probe.p{i}"] for i in range(11, 17)]
    assert all(r["text"] and r["focus"] and r["expect"] in ("single", "mix") for r in new)
    assert [r["expect_detail"] for r in new[:2]] == ["producer", "producer"] and all(r["expect"] == "single" for r in new[:2])
    for r in new[2:]:
        assert r["expect"] == "mix" and abs(sum(r["expect_mix"].values()) - 1) < 1e-9
        assert max(r["expect_mix"], key=r["expect_mix"].get) in ("participant", "producer")
    assert new[2]["expect_mix"]["producer"] == 0.7 and new[3]["expect_mix"]["producer"] == 0.1
    assert new[4]["expect_detail"] == "causal" and new[4]["expect_mix"]["producer"] == 0.3
    assert new[5]["expect_mix"]["participant"] == 0.8 and "building" in new[5]["text"]


def test_new_examples_and_probes_leak_nothing():
    stm = ROOT / "data" / "library" / "statements"
    texts = {json.loads(l)["text"] for w in ("w01", "w02", "w03", "w04", "w05") for l in (stm / f"{w}.jsonl").read_text(encoding="utf-8").splitlines()}
    new = [t for t, _ in NEW_EXAMPLES] + [json.loads(l)["text"] for l in PROBE.read_text(encoding="utf-8").splitlines()[10:]]
    assert not set(new) & texts
    for p in (_norm(_prompt(12)), _norm(_judge(3))):
        assert not any(t in p for t in texts)
