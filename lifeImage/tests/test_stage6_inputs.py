"""Stage 6 inputs (LI.131): a task's roles are never a personal name, the 2026-12-12 events file keeps the notes of the 2026-12-11 one (the S1 rewrite changes statements only), Owen's dental check-up
carries no invented rarity, and the events whose stage 6 answer was given on a wrong input are held until the stage6r rerun answers."""
import json

from lifeimage import final_match as fm

LI119 = fm.LI119


def _events(name):
    return {json.loads(l)["id"]: json.loads(l) for l in (LI119 / name).read_text(encoding="utf-8").splitlines() if l.strip()}


def test_no_task_role_is_a_personal_name():
    blind, bad = fm.load_blind(), []
    for e in fm.load_events():
        if e["id"] in blind:
            rs = fm._roles(fm.source_from_event(e), blind[e["id"]])
            bad += [(e["id"], r) for r in rs if fm._is_name(r)]
    assert not bad, bad


def test_a_name_given_as_the_focus_role_falls_back_to_the_layers_occupation():
    ans = {"events": [{"layers": {"role": "forestry worker"}, "relational": {"participants": [{"role": "Soren", "focus": True}, {"role": "buyers"}]}}]}
    assert fm._roles({"roles": None}, ans) == ["forestry worker"]
    ans["events"][0]["relational"]["participants"][0]["role"] = "ICT support technician"
    assert fm._roles({"roles": None}, ans) == ["ICT support technician"]


def test_the_s1_events_file_changes_statements_only():
    old, new = _events("events_r1_r7_2026-12-11.jsonl"), _events("events_r1_r7_2026-12-12.jsonl")
    assert old.keys() == new.keys()
    assert [i for i in old if old[i]["notes"] != new[i]["notes"]] == ["li119.r7.024"], "notes differ beyond Owen's unsourced rarity: the stock restatement was lost again"


def test_owens_dental_checkup_has_an_unsourced_rarity_not_an_internet_use_figure():
    pv = _events("events_r1_r7_2026-12-12.jsonl")["li119.r7.024"]["notes"]["prevalence"]
    assert pv["share_pure"] is None and pv["share_engaged"] is None and pv["confidence"] == 0.0 and "unsourced" in pv and pv["rejected_proxy"]["share"] == 0.29461


def test_the_rerun_ids_cover_the_stale_inputs_and_are_in_the_stage6r_batches():
    ids = json.loads(fm.RERUN_IDS.read_text(encoding="utf-8"))
    assert {"li119.r5.043", "li119.r7.084", "li119.r7.024", "li119.r5.075", "li119.r5.062", "li119.r5.074", "li119.r5.063", "li119.r5.065"} <= set(ids)
    main, _ = fm.stage_files("stage6r", version=2)
    got = {json.loads(l)["input"]["id"] for f in main for l in f.read_text(encoding="utf-8").splitlines()[1:]}
    assert got == set(ids)


def test_stage6_files_do_not_pick_up_the_stage6r_batches():
    main, check = fm.stage_files("stage6", version=2)
    assert main and all(".stage6.part" in p.name for p in main + check)


def test_the_bank_holds_none_of_the_rerun_events_until_stage6r_answers():
    bank = {json.loads(l)["task_id"] for n in ("event_types_v4_events.jsonl", "event_types_v4.jsonl") for l in (fm.ROOT / "data" / "library" / n).read_text(encoding="utf-8").splitlines() if l.strip()}
    main, _ = fm.stage_files("stage6r", version=2)
    answered = all(f.with_name(f.name[:-6] + ".answers.jsonl").exists() for f in main)
    if not answered:
        assert not bank & set(json.loads(fm.RERUN_IDS.read_text(encoding="utf-8")))
