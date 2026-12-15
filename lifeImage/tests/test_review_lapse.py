"""A review action belongs to the stage whose match it reviewed (lead ruling, LI.131): when a later stage re-matches the event, the earlier review actions on that event (holds too) lapse, are
reported loudly, and never apply to the new match. Actions on events no later stage re-matched still apply."""
import json
import re
import shutil
import sys
import warnings

import pytest

from lifeimage import bank_v4 as b
from lifeimage import final_match as fm

ROOT = fm.ROOT
sys.path.insert(0, str(ROOT / "tools"))
import final_match_ingest as ing  # noqa: E402

REAL_ACTIONS = fm.REVIEW_ACTIONS
STAGE6 = {e["id"] for e in json.loads((fm.STAGE_DIR / "final_match.v2.stage6.manifest.json").read_text())["events"]}
REVIEW5 = "data/library/reviews/bank_review_stage5.md"


def _rows(p):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def _bank(d):
    return {r["task_id"]: r for n in ("events.jsonl", "v4.jsonl") for r in _rows(d / n)}


def _scratch(tmp_path, monkeypatch, actions):
    d = tmp_path / "lib"
    (d / "data" / "library").mkdir(parents=True)
    for src, dst in ((fm.EVENTS_V4, "events.jsonl"), (b.V4, "v4.jsonl"), (b.CANDIDATES, "candidates.jsonl"), (fm.PROPOSALS, "proposals.jsonl")):
        shutil.copy(src, d / dst)
    acts = d / "review_actions.jsonl"
    acts.write_text("".join(json.dumps(a) + "\n" for a in actions), encoding="utf-8")
    monkeypatch.setattr(fm, "REVIEW_ACTIONS", acts)
    monkeypatch.setattr(fm, "EVENTS_V4", d / "events.jsonl")
    monkeypatch.setattr(fm, "PROPOSALS", d / "proposals.jsonl")
    monkeypatch.setattr(fm, "ROOT", d)
    monkeypatch.setattr(b, "V4", d / "v4.jsonl")
    monkeypatch.setattr(b, "CANDIDATES", d / "candidates.jsonl")
    return d


def _rebuild(d):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        ing.main(["--all", "--version", "2", "--write"])
    return [str(x.message) for x in w]


def _latest_stage(eid):
    """The number of the latest stage whose manifest names the event."""
    return max((int(re.search(r"stage(\d+)", m["stage"]).group(1)) for m in _manifests() if eid in {e["id"] for e in m["events"]}), default=0)


def _manifests():
    return [json.loads(p.read_text(encoding="utf-8")) for p in fm.STAGE_DIR.glob("final_match.v2.stage*.manifest.json")]


def _at(rec, path):
    for p in path.split("."):
        rec = rec[int(p) if isinstance(rec, list) and p.isdigit() else next((x for x in rec if x.get("role") == p), None) if isinstance(rec, list) else p]
    return rec


def _real_actions():
    return [a for a in fm.load_review_actions(REAL_ACTIONS) if "withdrawn" not in a]


def test_the_committed_review_actions_rebuild_with_stage6_present(tmp_path, monkeypatch):
    d = _scratch(tmp_path, monkeypatch, _real_actions())
    _rebuild(d)  # the red baseline: ValidationError, no item 'actor' on the path 'roles.actor'
    assert (d / "data" / "library" / "final_match_v2_stage6_report.json").exists()


def test_a_stage5_correction_on_a_stage6_event_lapses_loudly_and_is_absent_from_the_bank(tmp_path, monkeypatch):
    acts = _real_actions()
    corr = [a for a in acts if a["action"] == "correct" and a["review"] == REVIEW5 and a["id"] in STAGE6]
    assert len(corr) >= 10, "premise: stage 5 corrections on events stage 6 re-matched"
    d = _scratch(tmp_path, monkeypatch, acts)
    warns = _rebuild(d)
    lapsed = json.loads((d / "data" / "library" / "final_match_v2_review_lapsed.json").read_text())
    by = {(x["id"], x["action"], x.get("field")): x for x in lapsed}
    for a in corr:
        x = by[(a["id"], "correct", a["field"])]
        assert x["superseded_by"] == "stage6" and x["review"] == REVIEW5
    bank = _bank(d)
    for a in corr:
        assert not any(r.get("field") == a["field"] for r in (bank.get(a["id"]) or {"provenance": {}})["provenance"].get("review", []))
    assert any("DEGRADED review action lapsed" in w for w in warns)


def test_a_lapsed_hold_does_not_hold_the_new_match(tmp_path, monkeypatch):
    acts = _real_actions()
    holds = [a for a in acts if a["action"] == "hold" and a["review"] == REVIEW5 and a["id"] in STAGE6]
    assert holds
    d = _scratch(tmp_path, monkeypatch, acts)
    _rebuild(d)
    lapsed = json.loads((d / "data" / "library" / "final_match_v2_review_lapsed.json").read_text())
    assert {a["id"] for a in holds} <= {x["id"] for x in lapsed if x["action"] == "hold"}
    assert not [c for c in _rows(d / "candidates.jsonl") if c["id"] in {a["id"] for a in holds} and c["reason"].startswith("review hold:") and "awaiting the stage6r rerun" not in c["reason"]]


def test_actions_on_events_no_later_stage_rematched_still_apply(tmp_path, monkeypatch):
    acts = _real_actions()
    keep = [a for a in acts if (fm.review_stage(a) or 0) >= _latest_stage(a["id"])]
    assert any(a["action"] == "hold" for a in keep) and any(a["action"] == "correct" for a in keep)
    d = _scratch(tmp_path, monkeypatch, acts)
    _rebuild(d)
    lapsed = {(x["id"], x["review_stage"]) for x in json.loads((d / "data" / "library" / "final_match_v2_review_lapsed.json").read_text())}
    assert not lapsed & {(a["id"], fm.review_stage(a)) for a in keep}  # an event can hold a lapsed earlier action and a live later one
    bank, cands = _bank(d), _rows(d / "candidates.jsonl")
    for a in keep:
        if a["action"] == "hold":
            assert a["id"] not in bank, a["id"]  # held, or not admitted by the gates anyway (then the hold is a loud no-op)
            assert any(c["id"] == a["id"] and c["reason"].startswith("review hold") for c in cands) or any(c["id"] == a["id"] and c["field"] == "entry" for c in cands), a["id"]
        else:
            rec = bank[a["id"]]
            assert any(r["field"] == a["field"] for r in rec["provenance"].get("review", [])) or _at(rec, a["field"]) == a["value"], a["id"]  # applied, or the match already held the value


def test_the_stale_r5_043_flow_entry_is_gone_from_the_bank_and_a_rebuild_keeps_it_out(tmp_path, monkeypatch):
    committed = {r["task_id"]: r for n in ("event_types_v4_events.jsonl", "event_types_v4.jsonl") for r in _rows(ROOT / "data" / "library" / n)}
    assert committed.get("li119.r5.043", {}).get("rarity", {}).get("share_pure") != 0.0163
    d = _scratch(tmp_path, monkeypatch, _real_actions())
    _rebuild(d)
    assert _bank(d).get("li119.r5.043", {}).get("rarity", {}).get("share_pure") != 0.0163


def test_review_stage_is_read_from_the_review_file():
    assert fm.review_stage({"review": REVIEW5}) == 5
    assert fm.review_stage({"review": "reviews/test.md"}) is None
