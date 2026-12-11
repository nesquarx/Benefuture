"""S7 (LI.127): the blind v12 rerun of the 65 round-7 events whose blind answers name only a generic role, and the merge of its answers."""
import json
from pathlib import Path

import pytest

from lifeimage import bank_v4 as b
from lifeimage import blind_rerun as br
from lifeimage import final_match as fm
from lifeimage.validate import validate_answers


@pytest.fixture(scope="module")
def world():
    events = fm.load_events()
    ids = br.rerun_ids()
    batches = br.build_batches(events, ids)
    old = fm._rd(br.ANSWERS_OLD)
    old_lines = fm._rd(br.BATCH_OLD)[1:]
    return events, ids, batches, old, old_lines


def specific(old_answer, role="primary school teacher"):
    a = json.loads(json.dumps(old_answer))
    for e in a["events"]:
        for p in e["relational"]["participants"]:
            if p.get("focus"):
                p["role"] = role
    return a


def test_the_baseline_old_answers_for_those_ids_are_generic(world):
    events, ids, batches, old, old_lines = world
    item = {t["task_id"]: t["input"]["item"]["id"] for t in old_lines}
    mine = [a for a in old if item[a["task_id"]] in set(ids)]
    assert len(ids) == 65 and len(mine) == 65
    assert not any(br.names_specific_role(a) for a in mine)  # the defect the rerun fixes


def test_parts_of_at_most_25_cover_exactly_the_65_ids_with_model_haiku(world):
    events, ids, batches, old, old_lines = world
    assert [len(v) - 1 for v in batches.values()] == [25, 25, 15]
    seen = []
    for lines in batches.values():
        h = json.loads(lines[0])
        assert h["model"] == "haiku" and h["task_type"] == "blind" and h["prompt_version"] == 12
        seen += [json.loads(l)["input"]["item"]["id"] for l in lines[1:]]
    assert sorted(seen) == sorted(ids)
    assert set(ids) == {e["id"] for e in events if e["id"] in ids}


def test_blind_task_hides_notes_and_intent(world):
    events, ids, batches, old, old_lines = world
    by = {e["id"]: e for e in events}
    for lines in batches.values():
        for l in lines[1:]:
            t = json.loads(l)
            assert set(t["input"]) == {"item"} and set(t["input"]["item"]) <= {"id", "text", "focus"}
            e = by[t["input"]["item"]["id"]]
            blob = json.dumps(t, ensure_ascii=False)
            assert "notes" not in t["input"]["item"] and "intended" not in blob and "share_engaged" not in blob
            for d in e.get("intended_domains", []):
                assert d["id"] not in blob
            b.assert_notes_absent(t["input"], {"provenance": {"notes": json.dumps(e["notes"], ensure_ascii=False)}})
            n = e["notes"].get("note")
            assert not n or n not in blob


def test_rerun_task_ids_equal_the_original_batch_so_the_final_matcher_joins_them(world):
    events, ids, batches, old, old_lines = world
    orig = {t["input"]["item"]["id"]: t["task_id"] for t in old_lines}
    for lines in batches.values():
        for l in lines[1:]:
            t = json.loads(l)
            assert t["task_id"] == orig[t["input"]["item"]["id"]]
    assert json.loads(next(iter(batches.values()))[0])["prefix"] == json.loads(open(br.BATCH_OLD).readline())["prefix"]


def _rerun_world(world, tmp_path, role_for):
    events, ids, batches, old, old_lines = world
    item = {t["task_id"]: t["input"]["item"]["id"] for t in old_lines}
    paths = br.write_batches(batches, tmp_path)
    tasks = [json.loads(l) for p in paths for l in p.read_text().splitlines()[1:]]
    old_by = {a["task_id"]: a for a in old}
    ans = []
    for t in tasks:
        a = specific(old_by[t["task_id"]], role_for(t["input"]["item"]["id"]) or "actor")
        a = dict(a, model="haiku")
        ans.append(a)
    ap = tmp_path / "rerun_answers.jsonl"
    ap.write_text("".join(json.dumps(a) + "\n" for a in ans))
    return paths, ap


def test_a_rerun_answer_naming_a_specific_role_replaces_the_generic_one(world, tmp_path):
    events, ids, batches, old, old_lines = world
    target = ids[0]
    paths, ap = _rerun_world(world, tmp_path, lambda i: "primary school teacher" if i == target else None)
    dst = tmp_path / "new.jsonl"
    rep = br.ingest(paths, [ap], dst=dst)
    new = fm._rd(dst)
    assert rep["replaced"] == [target] and len(rep["still_generic"]) == 64
    assert len(new) == len(old)
    item = {t["task_id"]: t["input"]["item"]["id"] for t in old_lines}
    for a, n in zip(old, new):
        if item[a["task_id"]] == target:
            assert br.focus_roles(n) == ["primary school teacher"] and n["task_id"] == a["task_id"] and n["model"] == "haiku"
        else:
            assert a == n  # every other answer, including the 64 reruns that stayed generic, is untouched
    assert br.focus_roles(next(a for a in old if item[a["task_id"]] == target)) == ["actor"]


def test_the_merged_file_is_what_the_final_matcher_reads(world, tmp_path):
    events, ids, batches, old, old_lines = world
    target = ids[0]
    paths, ap = _rerun_world(world, tmp_path, lambda i: "primary school teacher" if i == target else None)
    dst = tmp_path / "new.jsonl"
    br.ingest(paths, [ap], dst=dst)
    blind = fm.load_blind(br.BATCH_OLD, dst)
    src = fm.source_from_event(next(e for e in events if e["id"] == target))
    assert fm._roles(dict(src, roles=None), blind[target])[0] == "primary school teacher"


def test_a_still_generic_or_invalid_rerun_leaves_the_old_answer(world):
    events, ids, batches, old, old_lines = world
    lines = [l for v in batches.values() for l in v[1:]]
    item = {t["task_id"]: t["input"]["item"]["id"] for t in old_lines}
    old_by = {item[a["task_id"]]: a for a in old}
    generic = dict(old_by[ids[0]], model="haiku")
    broken = dict(old_by[ids[1]], model="haiku", events=[{"nope": 1}])
    merged, rep = br.merge_answers(old, [generic, broken], lines, old_lines)
    assert merged == old and rep["replaced"] == [] and rep["still_generic"] == [ids[0]] and ids[1] in rep["invalid"]
    assert set(rep["missing"]) == set(ids) - {ids[0], ids[1]}


def test_the_rerun_batch_passes_the_generic_validator_with_a_valid_answer(world, tmp_path):
    events, ids, batches, old, old_lines = world
    lines = next(iter(batches.values()))
    t = json.loads(lines[1])
    a = dict(specific(next(x for x in old if x["task_id"] == t["task_id"])), model="haiku")
    assert validate_answers(lines[:2], [json.dumps(a)]) == []
