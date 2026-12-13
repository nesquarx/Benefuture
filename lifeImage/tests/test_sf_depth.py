"""Source-first depth (frequency and duration): outcome tests over a scratch rebuild of the bank (tools/final_match_ingest.py --all --write).

The source-first round (stage sf1) admitted 0 of 329: 80 events that pass rarity were held `depth: not drawable (map_ready incomplete: depth)`, since source-first events carry no
frequency or duration. These tests state the outcome: an event whose source encodes its depth is drawable and admitted; an event whose depth a runner answered (and code validated)
is admitted at that answer's confidence; a depth no one sourced never enters (the event waits, never a guess)."""
import json
import shutil
import sys
from pathlib import Path

import pytest

from lifeimage import bank_v4 as b
from lifeimage import final_match as fm
from lifeimage.canonical import content_hash
from test_final_match import _scratch_bank, _rows

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "data" / "library" / "li130" / "source_first_specs.jsonl"
STATED = "hlth_ehis_pe6e"      # "walked or cycled at least 30 minutes a day": the class states the interval and the duration
WINDOW = "hlth_ehis_am1e"      # "visited a health professional within the last year": the class states the window, not the length of a visit


def _spec_ids(table):
    return [s["id"] for s in map(json.loads, SPECS.read_text(encoding="utf-8").splitlines()) if s["table"] == table]


def _scratch_batches(tmp_path, monkeypatch):
    d = tmp_path / "batches"
    shutil.copytree(fm.STAGE_DIR, d)
    monkeypatch.setattr(fm, "STAGE_DIR", d)
    return d


def _bank_ids(d):
    return {r["task_id"] for r in _rows(d / "events.jsonl")} | {r["task_id"] for r in _rows(d / "v4.jsonl")}


def _held_for_depth(d):
    return {r["id"] for r in _rows(d / "candidates.jsonl") if r["field"] == "entry" and "map_ready incomplete: depth" in r["reason"]}


def _depth_batch(batches, name, events, answers):
    """A `source_depth` batch with its answers and manifest, written the way the runner and `tools/source_depth.py` do."""
    header = {"kind": "header", "task_type": "source_depth", "model": "haiku", "prompt_version": 1, "prefix": "synthetic"}
    tasks, lines = [], []
    for e in events:
        inp = {"id": e, "statement": "placeholder statement", "focus": "the narrator", "known_frequency": None}
        h = content_hash(inp)
        t = {"kind": "task", "task_id": f"{h[:16]}-v0", "task_type": "source_depth", "prompt_version": 1, "input_hash": h, "variant": 0, "k": 1, "input": inp, "allowed_verdicts": ["estimated", "no_basis"]}
        tasks.append(t)
        a = {"task_id": t["task_id"], "task_type": "source_depth", "input_hash": h, "variant": 0, "model": "haiku", "prompt_version": 1, **answers[e]}
        lines.append(a)
    stem = f"source_depth.v1.{name}"
    (batches / f"{stem}.jsonl").write_text("\n".join(json.dumps(x) for x in [header] + tasks) + "\n", encoding="utf-8")
    (batches / f"{stem}.answers.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
    (batches / f"{stem}.manifest.json").write_text(json.dumps({"stage": name, "kind": "source_depth", "version": 1, "events": list(events),
                                                               "batches": {"main": [f"{stem}.jsonl"], "check": []}}) + "\n", encoding="utf-8")


def _est(freq=None, dur=None, reason="synthetic"):
    return {"verdict": "estimated", "reason": reason, "frequency": freq, "duration": dur}


def test_an_event_whose_source_states_its_depth_is_drawable_and_admitted(tmp_path, monkeypatch):
    """Today: held for depth, since source-first notes carry neither. The class text 'at least 30 minutes a day' states both."""
    d, ing = _scratch_bank(tmp_path, monkeypatch)
    ing.main(["--all", "--write"])
    (eid,) = _spec_ids(STATED)
    assert eid not in _held_for_depth(d), "an event whose source states its frequency and duration was held for depth"
    row = next(r for r in _rows(d / "events.jsonl") if r["task_id"] == eid)
    assert b.map_ready(row)["depth"] and row["frequency"]["per"] == "day" and row["duration"] == {"value": 30, "unit": "minute"}


def test_a_runner_depth_answer_makes_a_held_event_drawable_at_its_confidence(tmp_path, monkeypatch):
    base_d, base_ing = _scratch_bank(tmp_path, monkeypatch, "base")
    base_ing.main(["--all", "--write"])
    held = sorted(_held_for_depth(base_d) & set(_spec_ids(WINDOW)))
    assert len(held) >= 3, "the fixture needs held window events"
    ok, low, none = held[:3]
    d, ing = _scratch_bank(tmp_path, monkeypatch, "run")
    batches = _scratch_batches(tmp_path, monkeypatch)
    f = {"per": "year", "typical": 2, "confidence": 0.75, "basis": "a person who visits a dentist in a year usually goes for a check-up and a follow-up"}
    du = {"value": 30, "unit": "minute", "confidence": 0.75, "basis": "a dental check-up appointment is about half an hour"}
    _depth_batch(batches, "t1", [ok, low, none], {ok: _est(f, du), low: _est(dict(f, confidence=0.4), dict(du, confidence=0.4)), none: {"verdict": "no_basis", "reason": "no basis", "frequency": None, "duration": None}})
    ing.main(["--all", "--write"])
    ids = _bank_ids(d)
    assert ok in ids and low not in ids and none not in ids  # the answered event is drawable; a figure under the depth gate and an unanswered one wait as candidates
    row = next(r for r in _rows(d / "events.jsonl") if r["task_id"] == ok)
    assert row["frequency"] == {"per": "year", "typical": 2} and row["duration"] == {"value": 30, "unit": "minute"} and b.map_ready(row)["depth"]
    assert {low, none} <= _held_for_depth(d) | {r["id"] for r in _rows(d / "candidates.jsonl")}
