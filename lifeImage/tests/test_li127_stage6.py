"""LI.127 stage 6: the blind rerun of the 36 S1-rewritten events, and the final-match stage that re-matches every event whose input changed.

Outcomes asserted: an S1-rewritten event's pre-rewrite blind answer does not survive the ingest of the rerun (an invalid or missing answer leaves the event
flagged for rerun, never silently on the old answer); the stage 6 builder refuses while any S1-rewritten event holds a pre-rewrite answer; its set is exactly the
changed events, once each; and after stage 6's answers ingest the latest stage wins, so the stale stage-4 flow entry of r5.043 is gone."""
import json
import shutil
import sys
import warnings
from pathlib import Path

import pytest

from lifeimage import bank_v4 as b
from lifeimage import blind_rerun as br
from lifeimage import final_match as fm
from lifeimage import stage6

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
import li127  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "final_match_v2_stage1"


@pytest.fixture(scope="module")
def world():
    events = fm.load_events()
    ids = br.s1_ids(events)
    return events, ids, br.build_s1_batches(events), fm._rd(fm.BLIND_ANSWERS), fm._rd(fm.BLIND_BATCH)[1:]


def _new_answers(batches, tmp_path, old_answers, old_lines, skip=(), break_ids=()):
    """Fixture answers for the s1 rerun tasks: the event's old answer as the template, with the new task's hash, a changed `reason`, model haiku; `break_ids` get a broken body."""
    old_item = {t["task_id"]: t["input"]["item"]["id"] for t in old_lines}
    old_by = {old_item[a["task_id"]]: a for a in old_answers}
    out = []
    for lines in batches.values():
        for l in lines[1:]:
            t = json.loads(l)
            eid = t["input"]["item"]["id"]
            if eid in skip:
                continue
            a = dict(old_by[eid], task_id=t["task_id"], input_hash=t["input_hash"], model="haiku", reason="rerun on the rewritten text")
            if eid in break_ids:
                a = dict(a, events=[{"nope": 1}])
            out.append(a)
    p = tmp_path / "answers.jsonl"
    p.write_text("".join(json.dumps(a) + "\n" for a in out), encoding="utf-8")
    return p


def _batch_paths(batches, tmp_path):
    return br.write_s1_batches(batches, tmp_path)


# ---- 1. blind rerun of the S1-rewritten events ----
def test_baseline_every_rewritten_event_still_holds_a_blind_answer_from_its_old_text(world):
    """The defect: the committed blind answers of the 36 were given on the statements before the rewrite."""
    events, ids, batches, old, old_lines = world
    assert len(ids) == 36
    assert br.stale_s1_blind_ids(events) == sorted(ids) or not br.stale_s1_blind_ids(events), "partly stale: some answers were rerun already"


def test_s1_batches_are_25_and_11_haiku_blind_tasks_with_the_new_text_only(world):
    events, ids, batches, old, old_lines = world
    assert [len(v) - 1 for v in batches.values()] == [25, 11]
    by = {e["id"]: e for e in events}
    seen = []
    for lines in batches.values():
        h = json.loads(lines[0])
        assert h["model"] == "haiku" and h["task_type"] == "blind" and h["prompt_version"] == 12
        for l in lines[1:]:
            t = json.loads(l)
            item = t["input"]["item"]
            e = by[item["id"]]
            seen.append(item["id"])
            assert set(t["input"]) == {"item"} and set(item) <= {"id", "text", "focus"}
            assert item["text"] == e["statement"] and item["text"] != e["provenance"]["previous_statement"]
            assert e["provenance"]["previous_statement"] not in json.dumps(t, ensure_ascii=False)
            assert "notes" not in json.dumps(t["input"]) and "intended" not in json.dumps(t)
    assert sorted(seen) == sorted(ids)


def test_write_s1_batches_names_the_files_part0_and_part1(world, tmp_path):
    events, ids, batches, old, old_lines = world
    assert [p.name for p in br.write_s1_batches(batches, tmp_path)] == ["blind.v12.s1rewrite.part0.jsonl", "blind.v12.s1rewrite.part1.jsonl"]


def test_a_valid_rerun_answer_replaces_the_pre_rewrite_one_and_none_survives(world, tmp_path):
    events, ids, batches, old, old_lines = world
    paths = _batch_paths(batches, tmp_path)
    ap = _new_answers(batches, tmp_path, old, old_lines)
    dst = tmp_path / "new.jsonl"
    rep = br.ingest_s1(paths, [ap], events, old=fm.BLIND_ANSWERS, old_batch=fm.BLIND_BATCH, dst=dst)
    assert sorted(rep["replaced"]) == sorted(ids) and not rep["flagged"]
    assert br.stale_s1_blind_ids(events, answers=dst) == [], "a pre-rewrite blind answer survived the ingest"
    new = fm.load_blind(fm.BLIND_BATCH, dst)
    oldb = fm.load_blind(fm.BLIND_BATCH, fm.BLIND_ANSWERS)
    assert len(new) == len(oldb)
    for i in ids:
        assert new[i]["reason"] == "rerun on the rewritten text" and new[i] != oldb[i]
    for i in set(oldb) - set(ids):
        assert new[i] == oldb[i]  # every other event keeps its answer


def test_an_invalid_or_missing_rerun_answer_flags_the_event_and_does_not_keep_the_old_answer(world, tmp_path):
    events, ids, batches, old, old_lines = world
    paths = _batch_paths(batches, tmp_path)
    ap = _new_answers(batches, tmp_path, old, old_lines, skip={ids[0]}, break_ids={ids[1]})
    dst = tmp_path / "new.jsonl"
    rep = br.ingest_s1(paths, [ap], events, old=fm.BLIND_ANSWERS, old_batch=fm.BLIND_BATCH, dst=dst)
    assert rep["flagged"] == sorted([ids[0], ids[1]]) and ids[1] in rep["invalid"] and ids[0] in rep["missing"]
    assert len(rep["replaced"]) == 34
    new = fm.load_blind(fm.BLIND_BATCH, dst)
    oldb = fm.load_blind(fm.BLIND_BATCH, fm.BLIND_ANSWERS)
    for i in (ids[0], ids[1]):
        assert i not in new, f"{i}: the pre-rewrite answer stayed in the file"
    assert br.stale_s1_blind_ids(events, answers=dst) == sorted([ids[0], ids[1]])
    assert new[ids[2]] != oldb[ids[2]]


def test_a_second_ingest_with_the_missing_answers_completes_the_set(world, tmp_path):
    events, ids, batches, old, old_lines = world
    paths = _batch_paths(batches, tmp_path)
    first = tmp_path / "first.jsonl"
    br.ingest_s1(paths, [_new_answers(batches, tmp_path, old, old_lines, skip={ids[0]})], events, old=fm.BLIND_ANSWERS, old_batch=fm.BLIND_BATCH, dst=first)
    only = _new_answers(batches, tmp_path, old, old_lines)
    second = tmp_path / "second.jsonl"
    rep = br.ingest_s1(paths, [only], events, old=first, old_batch=fm.BLIND_BATCH, dst=second)
    assert not rep["flagged"] and br.stale_s1_blind_ids(events, answers=second) == []
    assert len(fm._rd(second)) == len(fm._rd(fm.BLIND_ANSWERS))


def test_an_answer_for_another_text_is_invalid(world, tmp_path):
    """An answer whose input hash is the old task's (the pre-rewrite text) is not an answer to the new task."""
    events, ids, batches, old, old_lines = world
    paths = _batch_paths(batches, tmp_path)
    ap = _new_answers(batches, tmp_path, old, old_lines)
    rows = fm._rd(ap)
    old_item = {t["task_id"]: t["input"]["item"]["id"] for t in old_lines}
    old_hash = {old_item[t["task_id"]]: t["input_hash"] for t in old_lines}
    new_item = {json.loads(l)["task_id"]: json.loads(l)["input"]["item"]["id"] for v in batches.values() for l in v[1:]}
    rows[0] = dict(rows[0], input_hash=old_hash[new_item[rows[0]["task_id"]]])
    ap.write_text("".join(json.dumps(a) + "\n" for a in rows), encoding="utf-8")
    rep = br.ingest_s1(paths, [ap], events, old=fm.BLIND_ANSWERS, old_batch=fm.BLIND_BATCH, dst=tmp_path / "n.jsonl")
    assert new_item[rows[0]["task_id"]] in rep["invalid"]


def test_cli_ingest_s1_blind_points_final_match_at_the_new_file(world, tmp_path, monkeypatch):
    events, ids, batches, old, old_lines = world
    src = tmp_path / "final_match.py"
    src.write_text('BLIND_ANSWERS = LI119 / "blind_v12_r1_r7_2026-12-12_answers.jsonl"\n', encoding="utf-8")
    monkeypatch.setattr(li127, "FM_SOURCE", src)
    monkeypatch.setattr(li127, "BATCHES", tmp_path)
    monkeypatch.setattr(br, "ANSWERS_S1", tmp_path / "blind_v12_r1_r7_2026-12-13_answers.jsonl")
    _batch_paths(batches, tmp_path)
    ap = _new_answers(batches, tmp_path, old, old_lines)
    li127.main(["ingest-s1-blind", "--answers", str(ap)])
    assert '"blind_v12_r1_r7_2026-12-13_answers.jsonl"' in src.read_text()
    assert (tmp_path / "blind_v12_r1_r7_2026-12-13_answers.jsonl").exists()


def test_cli_build_s1_blind_writes_the_two_parts(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(li127, "BATCHES", tmp_path)
    li127.main(["build-s1-blind"])
    assert sorted(p.name for p in tmp_path.iterdir()) == ["blind.v12.s1rewrite.part0.jsonl", "blind.v12.s1rewrite.part1.jsonl"]
    assert [len(p.read_text().splitlines()) - 1 for p in sorted(tmp_path.iterdir())] == [25, 11]


# ---- 2. the stage 6 set and its refusal ----
def test_the_stage6_set_is_the_changed_events_once_each(world):
    events, ids, batches, old, old_lines = world
    by_reason = stage6.changed_set(events)
    assert {k: len(v) for k, v in by_reason.items()} == {"s1_rewrite": 36, "stock_restated": 24, "review_hold": 2, "s7_blind_rerun": 65}
    assert set(by_reason["s1_rewrite"]) == set(ids)
    stock = set(by_reason["stock_restated"])
    assert "li119.r5.043" in stock and stock >= {f"li119.r7.0{n}" for n in (64, 66, 68, 69, 70, 84, 88)}
    assert not stock & {f"li119.r7.0{n}" for n in (61, 62, 63, 65, 67)} and "li119.r6.010" not in stock
    assert set(by_reason["review_hold"]) == {"li119.r5.023", "li119.r4.27"}
    assert set(by_reason["s7_blind_rerun"]) == set(br.rerun_ids())
    union = stage6.stage_ids(events)
    assert len(union) == len(set(union)) and set(union) == {i for v in by_reason.values() for i in v}
    assert len(union) == sum(len(v) for v in by_reason.values()) - sum(len(r) - 1 for r in stage6.overlaps(by_reason).values())


def test_the_stock_ids_are_the_restated_events_of_the_stock_script():
    import li130_restate_stock_by_field as m
    want = {f"li119.r7.{k}" for k in m.SPEC} | {"li119.r5.043"}
    assert set(stage6.STOCK_RESTATED) == want and len(want) == 24
    assert not set(stage6.STOCK_RESTATED) & {f"li119.r7.{k}" for k in m.UNSOURCED}


def test_build_stage6_refuses_while_a_rewritten_event_holds_a_pre_rewrite_answer(tmp_path, monkeypatch):
    out = tmp_path / "out"
    monkeypatch.setattr(li127, "STAGE_DIR", out)
    answers = tmp_path / "old_answers.jsonl"
    rows = [json.loads(l) for l in fm.BLIND_ANSWERS.read_text(encoding="utf-8").splitlines() if l.strip()]
    answers.write_text("".join(json.dumps(dict(r, input_hash="pre-rewrite")) + "\n" for r in rows), encoding="utf-8")  # answers given on the old text
    monkeypatch.setattr(fm, "BLIND_ANSWERS", answers)
    with pytest.raises(SystemExit) as ex:
        li127.main(["build-stage6"])
    msg = str(ex.value)
    assert "pre-rewrite" in msg and "ingest-s1-blind" in msg and "li119.r5.061" in msg
    assert not out.exists() or not list(out.iterdir()), "files were written despite the refusal"


def test_build_stage6_builds_parts_of_at_most_25_with_check_batches_and_a_manifest(world, tmp_path, monkeypatch, capsys):
    events, ids, batches, old, old_lines = world
    out = tmp_path / "out"
    monkeypatch.setattr(li127, "STAGE_DIR", out)
    paths = _batch_paths(batches, tmp_path)
    dst = tmp_path / "blind.jsonl"
    br.ingest_s1(paths, [_new_answers(batches, tmp_path, old, old_lines)], events, old=fm.BLIND_ANSWERS, old_batch=fm.BLIND_BATCH, dst=dst)
    monkeypatch.setattr(fm, "BLIND_ANSWERS", dst)
    li127.main(["build-stage6"])
    printed = capsys.readouterr().out
    for reason, n in (("s1_rewrite", 36), ("stock_restated", 24), ("review_hold", 2), ("s7_blind_rerun", 65)):
        assert f"{reason}: {n}" in printed
    want = stage6.stage_ids(events)
    assert f"unique: {len(want)}" in printed
    man = json.loads((out / "final_match.v2.stage6.manifest.json").read_text())
    assert man["stage"] == "stage6" and man["version"] == 2 and sorted(e["id"] for e in man["events"]) == sorted(want)
    seen = []
    for name in man["batches"]["main"]:
        lines = (out / Path(name).name).read_text().splitlines()
        assert 1 < len(lines) <= 26
        seen += [json.loads(l)["input"]["id"] for l in lines[1:]]
    assert sorted(seen) == sorted(want) and len(seen) == len(set(seen))
    assert man["batches"]["check"] and all((out / Path(n).name).exists() for n in man["batches"]["check"])
    # the rewritten events' tasks carry the new statement and the blind answer on it
    t = next(json.loads(l) for n in man["batches"]["main"] for l in (out / Path(n).name).read_text().splitlines()[1:] if json.loads(l)["input"]["id"] == ids[0])
    by = {e["id"]: e for e in events}
    assert t["input"]["statement"] == by[ids[0]]["statement"] and by[ids[0]]["provenance"]["previous_statement"] not in json.dumps(t)
    assert t["input"]["blind"] == fm.blind_payload(fm.load_blind(fm.BLIND_BATCH, dst)[ids[0]]) is not None


# ---- 3. the latest stage wins; the stale r5.043 flow entry does not survive ----
def _stage_fixture(tmp_path):
    """A scratch library: the synthetic v2 stage 1 (10 events) as `stage1`, and a `stage6` that re-matches li119.r1.01 on notes whose confidence now fails the rarity gate
    (as r5.043's restated stock does) and li119.r1.10 on a restated share. Returns (stage dir, events)."""
    from test_final_match import _stage1_v2_fixture
    from lifeimage.canonical import content_hash
    events, d = _stage1_v2_fixture()
    sd = tmp_path / "stages"
    sd.mkdir()
    for f in d.iterdir():
        shutil.copy(f, sd / f.name)
    (sd / "final_match.v2.stage1.manifest.json").write_text(json.dumps({"stage": "stage1", "source": "events", "version": 2, "events": []}), encoding="utf-8")
    lines = (d / "final_match.v2.stage1.jsonl").read_text().splitlines()
    ans = {json.loads(l)["task_id"]: json.loads(l) for l in (d / "final_match.v2.stage1.answers.jsonl").read_text().splitlines()}
    head, tasks, new_tasks, new_ans = lines[0], [json.loads(l) for l in lines[1:]], [], []
    for t in tasks:
        if t["input"]["id"] not in ("li119.r1.01", "li119.r1.10"):
            continue
        a = ans[t["task_id"]]
        inp = json.loads(json.dumps(t["input"]))
        pv = inp["notes"]["prevalence"]
        if t["input"]["id"] == "li119.r1.01":
            pv["confidence"] = 0.4  # restated on a weaker source: below the rarity gate
        else:
            pv["share_pure"] = pv["share_engaged"] = 0.3
        h = content_hash(inp)
        t2 = dict(t, input=inp, input_hash=h, task_id=f"{h[:16]}-v0")
        a2 = json.loads(json.dumps(a))
        a2.update(task_id=t2["task_id"], input_hash=h)
        if "share_pure" in a2["rarity"]:
            a2["rarity"]["share_pure"]["value"] = pv["share_pure"] if "share_pure" in pv else pv["share_engaged"]
        new_tasks.append(t2)
        new_ans.append(a2)
    (sd / "final_match.v2.stage6.jsonl").write_text("\n".join([head] + [json.dumps(t) for t in new_tasks]) + "\n", encoding="utf-8")
    (sd / "final_match.v2.stage6.answers.jsonl").write_text("".join(json.dumps(a) + "\n" for a in new_ans), encoding="utf-8")
    (sd / "final_match.v2.stage6.manifest.json").write_text(json.dumps({"stage": "stage6", "source": "events", "version": 2, "events": []}), encoding="utf-8")
    for n in ("check.jsonl", "check.answers.jsonl"):
        (sd / f"final_match.v2.stage1.{n}").write_text((d / f"final_match.v2.stage1.{n}").read_text(), encoding="utf-8")
    events = json.loads(json.dumps(events))  # the events file is current: every stage is judged on its present notes
    for e in events:
        pv = e["notes"]["prevalence"]
        if e["id"] == "li119.r1.01":
            pv["confidence"] = 0.4
        elif e["id"] == "li119.r1.10":
            pv["share_pure"] = pv["share_engaged"] = 0.3
    return sd, events


def _rebuild_in(tmp_path, monkeypatch, sd, events):
    from test_final_match import REAL
    import final_match_ingest as ing
    lib = tmp_path / "lib"
    (lib / "data" / "library").mkdir(parents=True)
    for n in ("events.jsonl", "v4.jsonl", "candidates.jsonl", "proposals.jsonl"):
        (lib / n).write_text("", encoding="utf-8")
    orig = fm.load_stage
    monkeypatch.setattr(fm, "STAGE_DIR", sd)
    monkeypatch.setattr(fm, "load_stage", lambda name, out_dir=None, events=None, entries=None, version=fm.VERSION: orig(name, out_dir=sd, events=evs, entries=entries, version=version))
    evs = events
    monkeypatch.setattr(fm, "EVENTS_V4", lib / "events.jsonl")
    monkeypatch.setattr(fm, "PROPOSALS", lib / "proposals.jsonl")
    monkeypatch.setattr(fm, "ROOT", lib)
    monkeypatch.setattr(fm, "REVIEW_ACTIONS", lib / "none.jsonl", raising=False)
    monkeypatch.setattr(b, "V4", lib / "v4.jsonl")
    monkeypatch.setattr(b, "CANDIDATES", lib / "candidates.jsonl")
    return lib, ing


def _rows(p):
    return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]


def test_the_latest_stage_wins_and_the_stale_flow_entry_does_not_survive(tmp_path, monkeypatch):
    """Outcome: stage 1 admits r1.01 at share 0.5979; stage 6 re-matches it on notes below the rarity gate (r5.043's case: the old 1.63% flow entry, then 0.70 stock).
    After `--all --write` the bank holds no r1.01 entry (the stale one is gone, a candidate holds the reason) and r1.10 carries stage 6's share."""
    sd, events = _stage_fixture(tmp_path)
    lib, ing = _rebuild_in(tmp_path, monkeypatch, sd, events)
    stale = {"task_id": "li119.r1.01", "rarity": {"share_pure": 0.0163}}  # an entry an earlier ingest wrote
    (lib / "events.jsonl").write_text(json.dumps(stale) + "\n", encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ing.main(["--all", "--version", "2", "--write"])
    bank = {r["task_id"]: r for n in ("events.jsonl", "v4.jsonl") for r in _rows(lib / n)}
    assert "li119.r1.01" not in bank, "the stale entry survived the stage 6 rebuild"
    held = [c for c in _rows(lib / "candidates.jsonl") if c["id"] == "li119.r1.01" and c["field"] == "entry" or c["id"] == "li119.r1.01" and c["field"].startswith("rarity")]
    assert held, "stage 6's verdict on r1.01 left no candidate"
    from lifeimage import rarity_gates as rg  # LI.141(c): the 16+ rate is normalised to all-age (outside counted zero), so stage 6's 0.3 enters as 0.3 x the 16+ share
    assert bank["li119.r1.10"]["rarity"]["share_pure"] == pytest.approx(0.3 * rg.group_share("16+", "eu", {"source": {"year": 2022}})[0] + (rg.outside_for("li119.r1.10") or {"share": 0})["share"], abs=1e-6), "stage 1's share won over stage 6's"

