"""LI.137: candidate events get their rarity from cached official tables by code; an event without a sourced rate never enters a stage-7 batch."""
import json
from pathlib import Path

import pytest

from lifeimage import candidate_rarity as cr
from lifeimage import event_rarity as er
from lifeimage.validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data" / "batches" / "candidate_stage7.manifest.json"


def _ids():
    return json.loads(MANIFEST.read_text())["events"]


def _rows():
    return cr._jl(cr.SOURCED)


def test_every_manifest_event_is_mapped_sourced_with_a_fit_or_unsourced_with_a_reason():
    m = cr.load_map()["events"]
    assert set(m) == set(_ids()) and len(m) == 103
    for i, e in m.items():
        if e["verdict"] == "sourced":
            assert e["fit"] and 0.5 < e["confidence"] <= 0.85, i
        else:
            assert e["verdict"] == "unsourced" and len(e["reason"]) > 40, i


def test_the_sourced_rows_file_is_what_the_map_computes_now():
    q = {r["id"]: r for r in cr._jl(cr.QUEUE)}
    fresh = cr.sourced_rows([q[i] for i in _ids()], cr.load_map())
    assert fresh == _rows()  # recomputed from the cached cubes: nothing in the file is hand-written


def test_a_sourced_rate_carries_snippet_locator_retrieval_date_and_denominator():
    ready = [r for r in _rows() if cr.stage7_ready(r)]
    assert len(ready) >= 8
    for r in ready:
        rn = r["rarity_notes"]
        pv = rn["prevalence"]
        assert rn["snippet"] and ("value" in rn["snippet"] or "persons held" in rn["snippet"] or "participation rate" in rn["snippet"])
        assert rn["locator"].startswith("https://") and "dataset" in rn["locator"]
        assert len(rn["retrieved_on"]) == 10
        den = pv["denominator"]
        assert den["population"] and 0 < den["share_of_population"] <= 1 and den["source"]
        assert pv["source"]["url"].startswith("https://") and pv["source"]["region"]
        assert 0 < pv["share_pure"] <= 1


def test_unsourced_rows_carry_no_figure():
    for r in _rows():
        if r["rarity_sourcing"]["verdict"] == "unsourced":
            assert r["share_pure"] is None and r["status"] != "sourced_computed" and not r.get("rarity_notes") and not cr.stage7_ready(r)


# hand checks, from numbers read off the cached tables by eye
def test_hand_check_influenza_vaccination_share():
    # EHIS 2019 EU-27 15+: 16.8%; population 1 Jan 2019 446,149,924, under 15: 21,617,658 + 22,790,683 + 23,234,385
    pop15 = 446_149_924 - (21_617_658 + 22_790_683 + 23_234_385)
    want = 0.168 * pop15 / 446_149_924
    r = {x["id"]: x for x in _rows()}["cev.004d18e68cdf87d8.00"]
    assert r["share_pure"] == pytest.approx(want, abs=1e-6) and abs(want - 0.14253) < 1e-4
    assert r["rarity_notes"]["prevalence"]["denominator"]["share_of_population"] == pytest.approx(pop15 / 446_149_924, abs=1e-4)


def test_hand_check_doctoral_graduates_and_prison_shares():
    rows = {x["id"]: x for x in _rows()}
    assert rows["cev.c3340d2b7d450e28.00"]["share_pure"] == pytest.approx(102_713 / 448_268_023, abs=1e-7)  # ED8 graduates, all fields, EU-27 2023
    assert rows["cev.c26006b9ec08afe8.00"]["share_pure"] == pytest.approx(483_593 / 446_178_368, abs=1e-7)  # persons held 2022 over the 27 countries' population


def test_a_runner_answer_never_becomes_a_stage_event():
    q = {r["id"]: r for r in cr._jl(cr.QUEUE)}["cev.004d18e68cdf87d8.00"]
    forged = dict(q, status="sourced_unverified", share_pure=0.2, rarity_notes={"prevalence": {"share_pure": 0.2}, "quote": "q", "retrieved_on": "2026-12-12"})
    with pytest.raises(ValidationError):
        er.to_event(forged)


def test_the_stage7_events_file_holds_only_ready_rows_and_every_one_of_them():
    ev = cr._jl(cr.EVENTS7)
    ready = {r["id"] for r in _rows() if cr.stage7_ready(r)}
    assert {e["id"] for e in ev} == ready and ready  # no unsourced event, and no sourced event left out
    assert all(e["notes"]["snippet"] and e["notes"]["locator"] and e["notes"]["prevalence"]["denominator"] for e in ev)


def test_stage7_is_blocked_without_blind_answers_and_never_builds_an_unsourced_event(tmp_path):
    ev = cr._jl(cr.EVENTS7)
    out = cr.build_stage7(out_dir=tmp_path, batches_dir=tmp_path)  # no answers in tmp_path
    assert "blocked" in out and set(out["missing_blind"]) == {e["id"] for e in ev} and not list(tmp_path.iterdir())
    bad = tmp_path / "events.jsonl"
    stripped = [dict(e, notes={k: v for k, v in e["notes"].items() if k != "snippet"}) for e in ev]
    bad.write_text("".join(json.dumps(e) + "\n" for e in stripped))
    with pytest.raises(ValidationError):
        cr.build_stage7(events_path=bad, out_dir=tmp_path, batches_dir=tmp_path)


def test_stage7_builds_parts_of_25_for_exactly_the_sourced_events_with_blind_answers(tmp_path):
    batches = ROOT / "data" / "batches"
    donor_batch, donor_ans = batches / "blind.v12.s7rerun.part0.jsonl", batches / "blind.v12.s7rerun.part0.answers.jsonl"
    tasks = cr._jl(donor_batch)
    answers = cr._jl(donor_ans)
    ev = cr._jl(cr.EVENTS7)
    # a stand-in blind batch/answers pair: the donor's first answers re-keyed onto the sourced events
    head, body = tasks[0], tasks[1:len(ev) + 1]
    for t, e in zip(body, ev):
        t["input"]["item"]["id"] = e["id"]
    (tmp_path / "blind.v12.cand7.part0.jsonl").write_text("".join(json.dumps(x) + "\n" for x in [head] + body))
    (tmp_path / "blind.v12.cand7.part0.answers.jsonl").write_text("".join(json.dumps(x) + "\n" for x in answers[:len(ev)]))
    out = cr.build_stage7(out_dir=tmp_path / "stage", batches_dir=tmp_path)
    assert "built" in out and set(out["events"]) == {e["id"] for e in ev}
    for p in out["built"]["main"]:
        lines = cr._jl(p)
        assert lines[0]["prompt_version"] == 3 and len(lines) - 1 <= 25
        for t in lines[1:]:
            n = t["input"]["notes"]
            assert n["snippet"] and n["locator"] and n["retrieved_on"] and n["prevalence"]["denominator"]
