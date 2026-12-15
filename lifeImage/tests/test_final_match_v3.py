"""LI.114 relation conventions in `final_match.v3` (LI.127 stage 6 review: v2 never stated them, so every re-match of a solo routine repeated the error),
the builder's default for new stages, and the flag (not a rejection) for a solo-routine-shaped answer with a pure agency."""
import json
import sys
from pathlib import Path

import pytest

from lifeimage import final_match as fm
from test_final_match import answer_for, blind_for, event  # noqa: E402  (shared synthetic fixtures)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))


def _low(v):
    return " ".join(fm.read_prefix(version=v).lower().split())


def test_v3_states_the_li114_conventions_each_with_an_example_and_keeps_v2():
    v2, v3 = fm.read_prefix(version=2), fm.read_prefix(version=3)
    for para in (p for p in v2.split("\n\n") if p.strip()):
        assert para.strip() in v3, para[:60]  # v3 is v2 plus the conventions
    low = _low(3)
    for needle in ("solo routine with an output", "ironing", "gardening", "without an output", "hiking", "self-study", "keeping animals", "producer 0.7", "participant 0.3", "participant 1.0", "competence",
                   "care for another", "purchase or exchange", "participant 0.8", "producer 0.1", "beneficiary 0.1",
                   "consumption", "reading", "listening", "watching", "never the person's name", "never infer a group"):
        assert needle in low, needle
    assert "li.114" in low and "li.111(3)" in low and "li.135" in low


def test_the_builder_defaults_to_v3_and_existing_stages_stay_v2(tmp_path):
    from build_final_match_batches import main
    assert fm.NEXT_STAGE_VERSION == 3 and fm.VERSION == 1
    main(["--stage", "probe3", "--n", "3", "--out", str(tmp_path)])
    out = sorted(p.name for p in tmp_path.glob("final_match.*"))
    assert out and all(n.startswith("final_match.v3.probe3") for n in out), out
    header = json.loads((tmp_path / "final_match.v3.probe3.jsonl").read_text().splitlines()[0])
    assert header["prompt_version"] == 3 and header["prefix"] == fm.read_prefix(version=3)
    assert (fm.STAGE_DIR / "final_match.v2.stage6.manifest.json").exists() or list(fm.STAGE_DIR.glob("final_match.v2.stage1*"))  # v2 stage batches untouched


def _solo(statement, mix):
    return {"roles": [{"role": "member", "agency_mix": mix, "weight_basis": "production_share", "confidence": 0.8}], "statement": statement}


PURE_P = [{"agency": "producer", "weight": 1, "scope": "the work"}]
PURE_PART = [{"agency": "participant", "weight": 1, "scope": "the routine"}]
SPLIT = [{"agency": "producer", "weight": 0.7, "scope": "the work"}, {"agency": "participant", "weight": 0.3, "scope": "the routine"}]


@pytest.mark.parametrize("statement,mix,flagged", [
    ("Dara ironed a week of shirts on Sunday evening.", PURE_P, True),
    ("Mirek spent Saturday pruning the apple trees in his garden.", PURE_PART, True),
    ("Lena hiked the ridge trail alone before breakfast.", PURE_P, True),   # LI.135: a hike produces nothing
    ("Lena hiked the ridge trail alone before breakfast.", SPLIT, True),    # LI.135: no output, so no producer share
    ("Lena hiked the ridge trail alone before breakfast.", PURE_PART, False),  # LI.135: participation is the convention
    ("Omar spent the evening on self-study of Spanish verbs.", PURE_PART, False),
    ("Dara ironed a week of shirts on Sunday evening.", SPLIT, False),   # the convention: not flagged
    ("Dara bought a new iron at the market.", PURE_PART, False),          # a purchase is not a solo routine
    ("Dara read a novel on the sofa all afternoon.", PURE_PART, False),   # consumption is participant
    ("Lena hiked the ridge trail with her walking club.", PURE_P, False),  # a stated group is no solo routine
])
def test_a_solo_routine_with_a_pure_agency_is_flagged_never_rejected(statement, mix, flagged):
    ans = _solo(statement, mix)
    flags = fm.solo_routine_flags(statement, ans)
    assert bool(flags) is flagged
    if flagged:
        assert flags[0]["role"] == "member" and flags[0]["agency"] == mix[0]["agency"]


def test_the_validator_still_accepts_the_flagged_answer_and_the_report_counts_it(monkeypatch):
    monkeypatch.setattr(fm, "REQUIRE_DRAWABLE", False)
    ev = event()
    ev["statement"] = "Mina ironed the week's shirts on Sunday evening."
    s = fm.source_from_event(ev)
    b3 = fm.Builder(version=3, expand_fine_children=False)
    t = b3.task(s, blind_for(ev))
    a = answer_for(t, prompt_version=3)
    a["roles"] = [dict(r, confidence=0.8, agency_mix=PURE_P) for r in a["roles"]]
    fm.validate_final_match_answer(a, t)  # flagged, not rejected
    res = fm.ingest([s], {s["id"]: a}, {})
    rep = fm.report([s], {s["id"]: a}, {}, res, base_counts=fm.b.map_ready_counts([]))
    assert rep["solo_routine_pure_agency"] == [{"id": s["id"], "role": a["roles"][0]["role"], "agency": "producer"}]
