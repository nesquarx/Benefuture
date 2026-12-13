"""LI.141(c)/LI.142 pilot redesign (lead review li141_pilots_review.md): the outside group is asked as a rate WITHIN the group and an outside part above the group's share is refused; derivation cards offer registry
figures (rates, totals, population groups); pilot batch builds are deterministic and frozen, and no test writes a tracked batch file; check/ingest tools match answers by task_id."""
import hashlib
import json
import random
from pathlib import Path

import pytest

from lifeimage import event_rarity as er
from lifeimage import rarity_approx as ra

ROOT = Path(__file__).resolve().parent.parent
BL = ROOT / "data" / "batches" / "library"
V3 = ["candidate_event_rarity.v3.outside10", "candidate_event_rarity.v3.outside10v1", "candidate_event_rarity.v3.deriv10", "candidate_event_rarity.v3.deriv10v1"]
V4 = ["candidate_event_rarity.v4.outside10", "candidate_event_rarity.v4.outside10v1", "candidate_event_rarity.v4.deriv10", "candidate_event_rarity.v4.deriv10v1"]


def _jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


@pytest.fixture(scope="session", autouse=True)
def _no_test_writes_a_tracked_pilot_batch():
    """The lead found four tracked pilot batches rewritten after a local full run: every tracked pilot batch and answer file is byte-identical at the end of the session."""
    files = sorted(p for p in BL.glob("candidate_event_rarity.v[34].*10*.jsonl"))
    before = {p: _sha(p) for p in files}
    yield
    after = {p: _sha(p) for p in BL.glob("candidate_event_rarity.v[34].*10*.jsonl") if p in before}
    assert after == before, "a test rewrote a tracked pilot batch file"


# ---- 4: answers matched by task_id ----------------------------------------------------------------------------
def test_check_answers_matches_by_task_id_whatever_the_line_order():
    batch = (BL / "candidate_event_rarity.v3.outside10.jsonl").read_text().splitlines()
    ans = [l for l in (BL / "candidate_event_rarity.v3.outside10.answers.jsonl").read_text().splitlines() if l.strip()]
    shuffled = ans[:]
    random.Random(1).shuffle(shuffled)
    assert er.check_answers(batch, ans) == [] and er.check_answers(batch, shuffled) == []


def test_check_answers_still_refuses_a_missing_duplicate_or_foreign_answer():
    batch = (BL / "candidate_event_rarity.v3.outside10.jsonl").read_text().splitlines()
    ans = [l for l in (BL / "candidate_event_rarity.v3.outside10.answers.jsonl").read_text().splitlines() if l.strip()]
    assert er.check_answers(batch, ans[:-1])
    assert er.check_answers(batch, ans[:-1] + [ans[0]])
    assert er.check_answers(batch, ans[:-1] + [json.dumps({**json.loads(ans[-1]), "task_id": "nope-v0"})])


def test_the_calibration_tool_reads_answers_by_task_id(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import rarity_calibration as rc
    b = BL.parent.parent / "candidate_event_rarity.v2.pilot10.jsonl"
    a = [l for l in (BL.parent.parent / "candidate_event_rarity.v2.pilot10.answers.jsonl").read_text().splitlines() if l.strip()]
    random.Random(2).shuffle(a)
    p = tmp_path / "a.jsonl"
    p.write_text("\n".join(a) + "\n")
    truth = json.loads((ROOT / "data/library/li139/pilot10_truth.json").read_text())
    rep_in_order = rc.report([b], [BL.parent.parent / "candidate_event_rarity.v2.pilot10.answers.jsonl"], truth)
    rep_shuffled = rc.report([b], [p], truth)
    assert rep_in_order["rows"] == rep_shuffled["rows"]


# ---- 1: outside group -------------------------------------------------------------------------------------------
def test_an_outside_part_above_the_groups_share_is_refused_on_the_pilots_actual_answers():
    from lifeimage import rarity_gates as rg
    tasks = _jl(BL / "candidate_event_rarity.v3.outside10.jsonl")[1:] + _jl(BL / "candidate_event_rarity.v3.outside10v1.jsonl")[1:]
    ans = _jl(BL / "candidate_event_rarity.v3.outside10.answers.jsonl") + _jl(BL / "candidate_event_rarity.v3.outside10v1.answers.jsonl")
    results, _ = er.ingest(tasks, ans, calibration=ra.UNCALIBRATED)
    got = {r["event_id"].removesuffix(".outside"): rg.checked_outside_part(r["event_id"].removesuffix(".outside"), r["share_pure"], semantics="whole") for r in results}
    assert got["li119.r1.01"]["accepted"] is False and "above the outside group's share" in got["li119.r1.01"]["reason"]  # 0.4454 against a group of about a quarter of the population
    assert sum(not g["accepted"] for g in got.values()) >= 6  # the review counted 6 of 9 above the bound
    assert all(g["degraded"]["mechanism"] == "outside-group rate" for g in got.values() if not g["accepted"])
    assert all(g["whole_share"] is None for g in got.values() if not g["accepted"])


def test_a_rate_within_the_outside_group_is_multiplied_by_the_groups_share_by_code():
    from lifeimage import rarity_gates as rg
    g = rg.checked_outside_part("li119.r1.01", 0.3, semantics="within")
    assert g["accepted"] and g["whole_share"] == pytest.approx(0.3 * g["outside_share"]) and 0.2 < g["outside_share"] < 0.3
    assert not rg.checked_outside_part("li119.r1.01", 1.2, semantics="within")["accepted"]


def test_v4_outside_tasks_ask_for_the_rate_within_the_group_and_say_which_anchors_are_measured_on_it():
    tasks = _jl(BL / f"{V4[0]}.jsonl")[1:]
    assert len(tasks) == 10 and len(_jl(BL / f"{V4[1]}.jsonl")[1:]) == 10
    for t in tasks:
        i = t["input"]
        assert i["target"]["kind"] == "share_within_group" and 0 < i["target"]["group_share_of_population"] < 0.5 and i["target"]["group"]
        assert all({"id", "label", "share", "measured_on"} <= set(a) for a in i["anchors"])
        assert all(isinstance(a["on_group"], bool) for a in i["anchors"])
    prefix = json.loads((BL / f"{V4[0]}.jsonl").read_text().splitlines()[0])["prefix"]
    assert "within the group" in prefix and "never the share of the whole population" in prefix


# ---- 2: derivation cards offer registry figures ---------------------------------------------------------------------
def test_v4_derivation_cards_offer_rates_totals_and_population_figures_with_provenance():
    from lifeimage import rarity_derive as rd
    tasks = _jl(BL / f"{V4[2]}.jsonl")[1:]
    assert len(tasks) == 10
    reg = rd.figure_registry()
    kinds = set()
    for t in tasks:
        for a in t["input"]["anchors"]:
            assert a["id"] in reg and a["kind"] in ("rate", "total", "population") and reg[a["id"]]["provenance"], a["id"]
            kinds.add(a["kind"])
    assert {"rate", "total", "population"} <= kinds
    rep = json.loads((ROOT / "data/library/li141/derivation_cards_report.json").read_text())
    assert set(rep["events"]) == {t["input"]["event_id"] for t in tasks} and "composable" in next(iter(rep["events"].values())) and "summary" in rep


# ---- 3: deterministic, frozen builds ------------------------------------------------------------------------------------
def test_pilot_builds_are_deterministic_frozen_and_equal_the_tracked_files(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import li141_pilots as lp
    one, two = tmp_path / "one", tmp_path / "two"
    lp.main(out=one)
    lp.main(out=two)
    for n in V4:
        assert (one / f"{n}.jsonl").read_bytes() == (two / f"{n}.jsonl").read_bytes() == (BL / f"{n}.jsonl").read_bytes(), n
    assert (ROOT / "data/library/li141/pilot_items_v4.json").exists()  # the items are frozen: a later bank or pool change never re-samples a built pilot


def test_the_builder_never_writes_into_the_tracked_directory_unless_asked():
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import inspect
    import li141_pilots as lp
    assert inspect.signature(lp.main).parameters["out"].default is None  # a test cannot write the tracked files by calling it
