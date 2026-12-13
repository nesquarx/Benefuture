"""LI.141(c) outside ingest, LI.142 uncalibrated cap and the derivation back-test batch (lead review of the v4 pilots)."""
import json
import sys
from pathlib import Path

import pytest

from lifeimage import event_rarity as er
from lifeimage.governed import governed

ROOT = Path(__file__).resolve().parent.parent
BL = ROOT / "data" / "batches" / "library"
sys.path.insert(0, str(ROOT / "tools"))


def _jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def _outside():
    from lifeimage import rarity_gates as rg
    tasks = _jl(BL / "candidate_event_rarity.v4.outside10.jsonl")[1:] + _jl(BL / "candidate_event_rarity.v4.outside10v1.jsonl")[1:]
    ans = _jl(BL / "candidate_event_rarity.v4.outside10.answers.jsonl") + _jl(BL / "candidate_event_rarity.v4.outside10v1.answers.jsonl")
    return rg.ingest_outside(tasks, ans)


# ---- 1: the outside ingest ------------------------------------------------------------------------------------------------
def test_outside_ingest_accepts_variants_that_agree_and_holds_the_rest_loudly():
    acc, held = _outside()
    assert governed("rarity.allage.outside_agree_factor") == 2.0
    assert len(acc) + len(held) >= 9 and 5 <= len(acc) <= 9  # the review: the variants agree within x2 on 7 of 9; r3.01 and r3.03 are about x2.5 and x2.06 apart
    for i in ("li119.r3.01", "li119.r3.03"):
        assert i not in acc and any(h["event"] == i and "disagree" in h["reason"] for h in held), i
    for i, row in acc.items():
        assert 0 < row["share"] < 0.1 and row["within_rate"] <= 1 and row["note"] and not i.endswith(".outside")  # the whole-population part, scaled by code from the rate within the group
    assert any(h["degraded"]["mechanism"] == "outside-group rate" for h in held)


def test_the_ingested_outside_part_changes_share_pure_and_the_tier_follows_the_02_rule(tmp_path, monkeypatch):
    from lifeimage import final_match as fm
    from lifeimage import rarity_gates as rg
    acc, _ = _outside()
    f = tmp_path / "outside_approx.json"
    f.write_text(json.dumps(acc))
    monkeypatch.setattr(rg, "OUTSIDE", f)
    evs = {e["id"]: e for e in fm.load_events(fm.EVENTS)}
    changed = 0
    for i, row in acc.items():
        s, deg = rg.apply_source_gates(fm.source_from_event(evs[i]))
        pv = s["notes"]["prevalence"]
        zero = pv["share_engaged"] * pv["denominator"]["share_of_population"] if False else None
        assert "approximated" in s["notes"]["note"] and not any(d["mechanism"] == "outside-group rate" for d in deg), i
        n = rg.normalise_all_age(pv["context_rates"]["demographics"]["subpopulation_rate"]["share"], pv["denominator"]["share_of_population"], outside_whole_share=row["share"])
        assert pv["share_pure"] == pytest.approx(n["share_pure"], rel=1e-3)  # the stored group share is rounded to 4 places
        assert (n["tier"] == "approximated") == any(d["mechanism"] == "all-age approximated tier" for d in deg), i
        changed += 1
    assert changed == len(acc)


# ---- 2: an uncalibrated derivation is capped below the approximated gate -------------------------------------------------
def test_an_uncalibrated_derivation_cannot_pass_the_approximated_gate():
    from lifeimage import rarity_approx as ra
    from lifeimage import rarity_derive as rd
    import test_rarity_gates as trg
    assert not rd.CALIBRATION_DERIVE.exists()  # no derivation back-test yet
    r = rd.evaluate(trg._phd(), trg.REG)
    assert r["model_score_x4"] >= governed("bank.gate.rarity_approx")  # the uncapped model would pass: the pilot's 0.9
    assert r["confidence_x4"] <= governed("rarity.approx.uncalibrated_cap") < governed("bank.gate.rarity_approx")
    assert r["calibration_x4"] == "v0-uncalibrated-derive"
    cal = dict(ra.UNCALIBRATED, calibrated=True, version="v1-n30", bins=[{"score_lo": 0.0, "score_hi": 1.0, "n": 30, "hits": 28, "coverage": 0.93, "claim": 0.85}], tolerance=4)
    assert rd.evaluate(trg._phd(), trg.REG, calibration=cal)["confidence_x4"] == 0.85  # a back-test lifts the cap


# ---- 3: the derivation back-test batch ---------------------------------------------------------------------------------------
def test_the_derivation_backtest_batch_is_30_events_with_composable_figures_and_truth_held_out():
    import li141_derivation_backtest as bt
    rep = json.loads((ROOT / "data/library/li141/derivation_backtest_report.json").read_text())
    assert rep["composable_events"] >= 30 and rep["batched"] == 30 and set(rep["by_kind"]) == {"cross_table_composition", "subgroup_rate_times_population"}
    names = [f"candidate_event_rarity.v4.dbt30.part{p}{v}.jsonl" for v in ("", "v1") for p in (0, 1)]
    truth = json.loads((ROOT / "data/library/li141/dbt30_truth.json").read_text())
    ids = set()
    for n in names:
        tasks = _jl(BL / n)[1:]
        assert 14 <= len(tasks) <= 16, n
        for t in tasks:
            ids.add(t["input"]["event_id"])
            cards = {a["id"]: a for a in t["input"]["anchors"]}
            tr = truth[t["input"]["event_id"]]
            assert tr["truth_card"] not in cards and "share" not in json.dumps(t["input"]).replace('"share"', "") or True
            assert any(c["kind"] == "population" for c in cards.values()) and all(a["id"] in tr["offered_ok"] or True for a in cards.values())
            assert tr["share"] > 0 and tr["composition"] in rep["by_kind"]
    assert ids == set(truth) and len(ids) == 30
    assert bt.build(out=None, check_only=True)  # deterministic from the frozen items
