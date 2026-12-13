"""Sourced depth from Eurostat HETUS time use (P.LI140.8): a source-first event matched to a HETUS activity takes its duration (minutes per diary day among participants) and, where the class wording gives
no frequency, its daily frequency (the participation rate) from the cached tables, read by code. The runner only classifies (activity code or none); it states no figure and no confidence.

Outcome tests first: before the change the 80+ events held `depth: not drawable` stay held although a sourced figure exists for them (tables cached since P.LI140.7); every figure is per participating diary day, never
per occurrence, and a broad activity or a disagreeing check variant gives no figure."""
import json
import sys
from pathlib import Path

import pytest

from lifeimage import bank_v4 as b
from lifeimage import final_match as fm
from lifeimage.canonical import content_hash
from test_final_match import _scratch_bank, _rows
from test_sf_depth import _scratch_batches, _bank_ids, _held_for_depth, _spec_ids, SPECS

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "data" / "library" / "sources"
OCC = "lfsa_egai2d"  # occupation classes: wording gives no interval; a work shift matches the HETUS job activity


def _cube_median(path, unit, acl, year="2010"):
    """Independent oracle: the median over countries of one activity's figure in the cached cube (age total, sex total, the 2010 round); minutes for hh:mm text."""
    import statistics
    d = json.loads(Path(path).read_text(encoding="utf-8"))["data"]
    ids, size = d["id"], d["size"]
    cat = {k: d["dimension"][k]["category"]["index"] for k in ids}
    vals = []
    for geo in cat["geo"]:
        pos = {"freq": cat["freq"]["A"], "unit": cat["unit"][unit], "sex": cat["sex"]["T"], "age": cat["age"]["TOTAL"], "acl00": cat["acl00"][acl], "geo": cat["geo"][geo], "time": cat["time"][year]}
        flat = 0
        for k, n in zip(ids, size):
            flat = flat * n + pos[k]
        v = d["value"].get(str(flat))
        if v is None:
            continue
        vals.append(int(v.split(":")[0]) * 60 + int(v.split(":")[1]) if isinstance(v, str) else float(v))
    return statistics.median(vals), len(vals)


def _minutes(acl):
    return _cube_median(SOURCES / "hetus_tus_00age_ptp_time.json", "PTP_TIME", acl)[0]


def _rate(acl):
    return _cube_median(SOURCES / "hetus_tus_00age_ptp_rt.json", "PTP_RT", acl)[0] / 100.0


def _match_batch(batches, name, events, answers, check=None):
    """A `hetus_match` batch (main, and a check variant when `check` is given) with answers and manifest, as the runner and `tools/hetus_match.py` write them."""
    header = {"kind": "header", "task_type": "hetus_match", "model": "haiku", "prompt_version": 1, "prefix": "synthetic"}
    names = {"main": [], "check": []}
    for variant, ans, suffix, kind in ((0, answers, "", "main"), (1, check, ".check", "check")):
        if ans is None:
            continue
        tasks, lines = [], []
        for e in events:
            inp = {"id": e, "statement": "placeholder statement", "focus": "the narrator"}
            h = content_hash(inp)
            t = {"kind": "task", "task_id": f"{h[:16]}-v{variant}", "task_type": "hetus_match", "prompt_version": 1, "input_hash": h, "variant": variant, "k": 1, "input": inp, "allowed_verdicts": ["matched", "none"]}
            tasks.append(t)
            lines.append({"task_id": t["task_id"], "task_type": "hetus_match", "input_hash": h, "variant": variant, "model": "haiku", "prompt_version": 1, **ans[e]})
        stem = f"hetus_match.v1.{name}{suffix}"
        (batches / f"{stem}.jsonl").write_text("\n".join(json.dumps(x) for x in [dict(header)] + tasks) + "\n", encoding="utf-8")
        (batches / f"{stem}.answers.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
        names[kind].append(f"{stem}.jsonl")
    (batches / f"hetus_match.v1.{name}.manifest.json").write_text(json.dumps({"stage": name, "kind": "hetus_match", "version": 1, "events": list(events), "batches": names}) + "\n", encoding="utf-8")


def _m(code, fit="exact", reason="a work shift is time in the job"):
    return {"verdict": "matched", "reason": reason, "activity": code, "fit": fit}


NONE = {"verdict": "none", "reason": "no activity of the time-use list is this event", "activity": None, "fit": None}


# ---- outcome: a matched event is drawable with sourced per-day depth; anything weaker is held ----
def test_a_matched_event_is_drawable_with_the_sourced_per_day_figures_and_weaker_matches_wait(tmp_path, monkeypatch):
    """Today: all five occupation events are held for depth. With a main answer (and an agreeing check) naming the job activity at an exact fit, the event is admitted with the cube's participating-day minutes
    and the participation rate as a daily frequency (the class wording gives none); a broader fit (from the main answer, or only from the check variant), no match and a disagreeing check variant each leave the event held, with no figure."""
    batches = _scratch_batches(tmp_path, monkeypatch)
    base_d, base_ing = _scratch_bank(tmp_path, monkeypatch, "base")
    base_ing.main(["--all", "--write"])
    held = sorted(_held_for_depth(base_d) & set(_spec_ids(OCC)))
    assert len(held) >= 5, "the fixture needs five held occupation events"
    ok, broader, broad, none, split = held[:5]
    d, ing = _scratch_bank(tmp_path, monkeypatch, "run")
    main = {ok: _m("AC1A"), broader: _m("AC1A", "broader"), broad: _m("AC1A"), none: NONE, split: _m("AC1A")}
    check = {ok: _m("AC1A"), broader: _m("AC1A", "broader"), broad: _m("AC1A", "broader"), none: NONE, split: _m("AC321")}
    _match_batch(batches, "t1", [ok, broader, broad, none, split], main, check)
    ing.main(["--all", "--write"])
    ids = _bank_ids(d)
    assert ok in ids, "a matched event with a sourced time-use figure stayed held for depth"
    assert not ({broader, broad, none, split} & ids)
    row = next(r for r in _rows(d / "events.jsonl") if r["task_id"] == ok)
    assert b.map_ready(row)["depth"]
    assert row["duration"] == {"value": pytest.approx(_minutes("AC1A"), abs=0.1), "unit": "minute"}
    assert row["frequency"]["per"] == "day" and row["frequency"]["typical"] == pytest.approx(_rate("AC1A"), abs=0.001)
    notes = row["provenance"]["notes"]
    assert "HETUS" in notes and "per diary day" in notes and "not per occurrence" in notes and "AC1A" in notes


def test_a_table_first_time_use_event_gets_its_duration_without_a_runner(tmp_path, monkeypatch):
    """Today: the HETUS classes' events are held for depth although their own table fixes the activity (the wording fixes the frequency, nothing fixes the duration). A leaf activity (cleaning the dwelling) is admitted
    with its participating-day minutes; an aggregate (all leisure, employment with travel) is a proxy under the depth gate and stays held."""
    _scratch_batches(tmp_path, monkeypatch)
    base_d, ing = _scratch_bank(tmp_path, monkeypatch, "run")
    specs = {s["class_key"]["acl00"]: s["id"] for s in map(json.loads, SPECS.read_text(encoding="utf-8").splitlines()) if s["table"].startswith("hetus")}
    ing.main(["--all", "--write"])
    ids = _bank_ids(base_d)
    leaf, aggregate = specs["AC321"], specs["AC4-8"]
    assert leaf in ids and aggregate not in ids and aggregate in (_held_for_depth(base_d) | {r["id"] for r in _rows(base_d / "candidates.jsonl")})
    row = next(r for r in _rows(base_d / "events.jsonl") if r["task_id"] == leaf)
    assert row["duration"] == {"value": pytest.approx(_minutes("AC321"), abs=0.1), "unit": "minute"} and "not per occurrence" in row["provenance"]["notes"]


def test_the_wording_keeps_a_frequency_it_fixes_and_sources_only_what_is_missing():
    """The class wording stays first (parsimony): a frequency it fixes is not replaced by the rate; the duration (which no wording fixes) and a missing frequency come from the table."""
    from lifeimage import sf_hetus as sh
    full = sh.depth_for("AC321", "exact")
    assert full["duration"]["unit"] == "minute" and full["frequency"]["per"] == "day" and 0 < full["frequency"]["typical"] <= 1
    assert "frequency" not in sh.depth_for("AC321", "exact", wording_frequency=True)


def test_every_figure_is_per_diary_day_with_its_derivation_and_a_fit_confidence_under_the_gates_for_a_proxy():
    from lifeimage import sf_hetus as sh
    from lifeimage.governed import governed
    d = sh.depth_for("AC321", "exact")
    assert d["duration"]["confidence"] == governed("source_depth.hetus.fit.exact") >= governed("bank.gate.depth")
    for text in (d["frequency"]["basis"], d["duration_basis"]):
        assert "tus_00age" in text and "2010" in text and "median of" in text and "per diary day" in text and "not per occurrence" in text and "AC321" in text
    proxy = sh.depth_for("AC321", "broader")
    assert proxy["duration"]["confidence"] == governed("source_depth.hetus.fit.proxy") < governed("bank.gate.depth")
    assert d["frequency"]["typical"] * d["duration"]["value"] <= 1440  # one diary day holds it


def test_a_broad_or_catch_all_activity_is_a_proxy_whatever_the_runner_claims():
    """Gaming: naming a broad activity to get some figure. Code downgrades every aggregate and catch-all to a proxy; the runner may only downgrade further, never upgrade."""
    from lifeimage import sf_hetus as sh
    for code in ("AC0", "AC03", "AC1_TR", "AC2", "AC3", "AC37_39", "AC4-8", "AC9A"):
        assert sh.fit_of(code, "exact") == "proxy", code
    assert sh.fit_of("AC321", "exact") == "exact" and sh.fit_of("AC321", "broader") == "proxy"


def test_the_activity_list_offers_only_specific_activities_with_both_figures():
    from lifeimage import sf_hetus as sh
    codes = [c for c, _ in sh.activities()]
    assert not set(codes) & sh.BROAD and {c for c, _ in sh.all_activities()} >= sh.BROAD - {"AC03"} | {"AC321"}
    assert "AC321" in codes and "AC1A" in codes and "TOTAL" not in codes and not [c for c in codes if c.endswith("NSP")]
    assert all(sh.figures(c)["minutes"] > 0 and 0 < sh.figures(c)["rate"] <= 1 for c in codes)


def test_the_cached_tables_keep_their_provenance_and_the_fetch_notes_what_else_exists():
    """LI.64: each cached cube names its url and retrieval date; the sources README records that the dataset offers only a participation rate, a participation time and a population-average time (no per-episode figure)."""
    for f in ("hetus_tus_00age_ptp_rt.json", "hetus_tus_00age_ptp_time.json"):
        doc = json.loads((SOURCES / f).read_text(encoding="utf-8"))
        assert doc["url"].startswith("https://ec.europa.eu/eurostat/") and doc["retrieved"]
    readme = (SOURCES / "README.md").read_text(encoding="utf-8")
    assert "TIME_SP" in readme and "per-episode" in readme


# ---- the runner kind ----
def _task(statement="Worked a shift at the council depot, cleaning streets from six."):
    inp = {"id": "sf.x", "statement": statement, "focus": "the narrator"}
    h = content_hash(inp)
    return {"kind": "task", "task_id": f"{h[:16]}-v0", "task_type": "hetus_match", "prompt_version": 1, "input_hash": h, "variant": 0, "k": 1, "input": inp, "allowed_verdicts": ["matched", "none"]}


def _ans(task, **over):
    a = {"task_id": task["task_id"], "task_type": "hetus_match", "input_hash": task["input_hash"], "variant": 0, "model": "haiku", "prompt_version": 1, **_m("AC1A")}
    a.update(over)
    return a


def test_a_valid_match_passes_and_each_gaming_move_is_rejected():
    from lifeimage import sf_hetus as sh
    from lifeimage.validate import ValidationError
    t = _task()
    sh.validate_answer(_ans(t), t)
    sh.validate_answer(_ans(t, **NONE), t)
    bad = [dict(activity="AC999"), dict(activity="TOTAL"), dict(activity="AC99NSP"), dict(activity="AC3"), dict(activity="AC4-8"),   # not on the list: aggregates and catch-alls are never offered
           dict(activity=None), dict(fit=None), dict(fit="close"),                        # matched needs a code and a fit
           dict(verdict="none"), dict(verdict="guess"),                                   # none carries no code
           dict(reason="about 441 minutes on a working day"),                              # a figure smuggled into the reason
           dict(reason="see https://ec.europa.eu"), dict(reason=""),
           dict(confidence=0.9)]                                                          # the runner has no confidence to state
    for over in bad:
        with pytest.raises(ValidationError):
            sh.validate_answer(_ans(t, **over), t)


def test_the_generic_validator_accepts_the_match_keys_and_still_rejects_them_elsewhere():
    from lifeimage import validate as v
    t = _task()
    line = json.dumps(_ans(t))
    assert v.validate_answers([json.dumps({"kind": "header", "task_type": "hetus_match", "model": "haiku", "prompt_version": 1, "prefix": "p"}), json.dumps(t)], [line]) == []


def test_main_and_check_must_agree_on_the_code_and_the_fit_is_the_weaker():
    from lifeimage import sf_hetus as sh
    t = _task()
    assert sh.matched(_ans(t), _ans(t)) == (("AC1A", "exact"), "")
    assert sh.matched(_ans(t), _ans(t, fit="broader"))[0] == ("AC1A", "proxy")
    code, why = sh.matched(_ans(t), _ans(t, activity="AC1B"))
    assert code is None and "disagree" in why
    assert sh.matched(_ans(t, **NONE), _ans(t))[0] is None and sh.matched(_ans(t), None)[0] == ("AC1A", "exact")  # unchecked production answers are the caller's choice: the pilot always has a check


# ---- the pilot (LI.97) ----
def test_the_pilot_is_ten_depth_held_source_first_events_with_a_check_variant_and_no_code_on_a_card():
    d = fm.STAGE_DIR
    main, check = d / "hetus_match.v1.hm1.pilot10.jsonl", d / "hetus_match.v1.hm1.pilot10.check.jsonl"
    if not main.exists():
        pytest.skip("pilot batch not built in this checkout")
    ml, cl = main.read_text(encoding="utf-8").splitlines(), check.read_text(encoding="utf-8").splitlines()
    assert len(ml) == 11 and len(cl) == 11
    mt, ct = [json.loads(l) for l in ml[1:]], [json.loads(l) for l in cl[1:]]
    assert [t["input"] for t in mt] == [t["input"] for t in ct] and {t["variant"] for t in mt} == {0} and {t["variant"] for t in ct} == {1}
    assert all(set(t["input"]) == {"id", "statement", "focus"} for t in mt) and all(t["input"]["id"].startswith("sf.") for t in mt)
    body = "\n".join(json.dumps(t["input"]) for t in mt)
    for banned in ("share_pure", "https://", "data/gold", "AC1A", "PTP_"):
        assert banned not in body
    man = json.loads((d / "hetus_match.v1.hm1.manifest.json").read_text(encoding="utf-8"))
    assert man["events"] == [t["input"]["id"] for t in mt] and man["batches"] == {"main": [main.name], "check": [check.name]}
    prefix = json.loads(ml[0])["prefix"]
    assert prefix == (ROOT / "prompts" / "hetus_match.v1.md").read_text(encoding="utf-8").rstrip("\n") and "data/gold" not in prefix


def test_the_prompt_lists_exactly_the_offered_activities_and_states_no_figure():
    from lifeimage import sf_hetus as sh
    text = (ROOT / "prompts" / "hetus_match.v1.md").read_text(encoding="utf-8")
    for code, label in sh.activities():
        assert f"`{code}`" in text and label in text, code
    assert "PTP_" not in text and "minutes per" not in text


# ---- the second stage, hm2 (LI.97: about 100 more, in batches of about 25; education and already-fixed events left out) ----
def _hm():
    sys.path.insert(0, str(ROOT / "tools"))
    import hetus_match
    return hetus_match


def _stage_world(n_ok=60):
    """A synthetic world: n_ok eligible events over three tables, plus an education event (by table), an education event (by domain only), an event whose wording fixes both figures, a table-first HETUS event and one already matched."""
    def spec(i, table, field="health", what="smoked a cigarette", label="Daily smokers"):
        return {"id": i, "table": table, "dataset": table, "field": field, "what": what, "class_label": label, "class_key": {}}
    specs = [spec(f"sf.{k:04d}", ("hlth_a", "lfsa_b", "ilc_c")[k % 3]) for k in range(n_ok)]
    specs += [spec("sf.edu1", "educ_uoe_enrt03", "education"), spec("sf.edu2", "other_t", "early_childhood"),
              spec("sf.both", "hlth_ehis_pe6e", what="walked or cycled at least 30 minutes a day", label="Walking and cycling"),
              spec("sf.het", "hetus_tus_00age_ptp_rt"), spec("sf.done", "hlth_a")]
    held = [s["id"] for s in specs] + ["cev.not_source_first"]
    index = {s["id"]: {"id": s["id"], "statement": f"Statement {s['id']}.", "focus": "a person"} for s in specs}
    return specs, held, index


def test_the_stage_excludes_education_fixed_wording_hetus_tables_and_matched_events_and_is_deterministic():
    hm = _hm()
    specs, held, index = _stage_world()
    by_id = {s["id"]: s for s in specs}
    a = hm.stage_ids(held, by_id, 100, exclude={"sf.done"})
    assert a == hm.stage_ids(list(reversed(held)), by_id, 100, exclude={"sf.done"}) == sorted(a)  # the order is the id order, whatever order the pool comes in
    assert len(a) == 60 and not {"sf.edu1", "sf.edu2", "sf.both", "sf.het", "sf.done", "cev.not_source_first"} & set(a)
    assert hm.is_education(by_id["sf.edu1"]) and hm.is_education(by_id["sf.edu2"]) and not hm.is_education(by_id["sf.0000"])
    assert hm.stage_ids(held, by_id, 25, exclude={"sf.done"}) == a[:25]  # n caps the stage; fewer eligible events than n gives all of them


def test_the_stage_batches_are_about_25_tasks_each_with_a_check_variant_a_manifest_and_a_frozen_item_list(tmp_path):
    hm = _hm()
    specs, held, index = _stage_world(60)
    by_id = {s["id"]: s for s in specs}
    frozen = tmp_path / "items.json"
    r = hm.build_stage("hmx", 100, out=tmp_path, frozen=frozen, held=held, specs=by_id, index=index, exclude={"sf.done"})
    assert r["eligible"] == 60 and r["taken"] == 60 and len(r["batches"]["main"]) == len(r["batches"]["check"]) == 2
    man = json.loads((tmp_path / f"hetus_match.v{__import__('lifeimage.sf_hetus', fromlist=['x']).VERSION}.hmx.manifest.json").read_text(encoding="utf-8"))
    assert man["stage"] == "hmx" and man["kind"] == "hetus_match" and man["batches"] == r["batches"] and len(man["events"]) == 60
    seen = []
    for m, c in zip(man["batches"]["main"], man["batches"]["check"]):
        ml, cl = (tmp_path / m).read_text(encoding="utf-8").splitlines(), (tmp_path / c).read_text(encoding="utf-8").splitlines()
        mt, ct = [json.loads(l) for l in ml[1:]], [json.loads(l) for l in cl[1:]]
        assert 20 <= len(mt) <= 30 and [t["input"] for t in mt] == [t["input"] for t in ct]
        assert {t["variant"] for t in mt} == {0} and {t["variant"] for t in ct} == {1}
        seen += [t["input"]["id"] for t in mt]
    assert seen == man["events"] == json.loads(frozen.read_text(encoding="utf-8"))["events"]
    # frozen: a later change of the pool never re-samples a built stage
    r2 = hm.build_stage("hmx", 100, out=tmp_path, frozen=frozen, held=held[:5], specs=by_id, index=index, exclude=set())
    assert r2["events"] == r["events"]


def test_a_stage_with_fewer_eligible_events_than_n_takes_all_and_reports_the_count(tmp_path):
    hm = _hm()
    specs, held, index = _stage_world(30)
    by_id = {s["id"]: s for s in specs}
    r = hm.build_stage("hmy", 100, out=tmp_path, frozen=tmp_path / "i.json", held=held, specs=by_id, index=index, exclude={"sf.done"})
    assert r["eligible"] == 30 and r["taken"] == 30 and len(r["batches"]["main"]) == 1


# ---- hm2 review: an item done within an activity is a part of it (P.LI140.8) ----
FOOD_HABITS = ["sf.487cee77b7", "sf.6330755152", "sf.63ab490d90", "sf.bcc9469f96", "sf.f0bfb30933"]  # fruit with meals, five a day, vegetables with meals, daily orange juice, daily fizzy drink: matched to eating at an exact fit by both variants


def test_the_five_food_habits_the_runners_matched_to_eating_get_no_figure():
    """Outcome: eating time per day covers whole meals, not an apple, a glass or a portion within them. Both variants called these exact; code must read them as proxies (held under the depth gate), so the day's
    eating time never becomes the depth of one item."""
    from lifeimage import sf_hetus as sh
    from lifeimage.governed import governed
    answers = sh.load_answers()
    if not all(i in answers for i in FOOD_HABITS):
        pytest.skip("hm2 answers not in this checkout")
    for i in FOOD_HABITS:
        main, chk = answers[i]
        assert main["activity"] == "AC02" and main["fit"] == "exact" and chk["fit"] == "exact"  # the recorded answers, as the runners gave them
        (code, fit), _ = sh.matched(main, chk)
        assert code == "AC02" and fit == "proxy", i
        assert sh.depth_for(code, fit)["duration"]["confidence"] < governed("bank.gate.depth")


def test_a_container_activity_is_never_an_exact_fit_and_a_specific_one_still_is():
    """Guard: an activity whose day-time is a container of many items (eating) is a proxy by code whatever the runner says; its day-time is not the length of one item. Cost: a whole-meal event also waits.
    Gaming: the runner relabelling a food habit as a leaf activity is stopped by the check variant and the lead review, not here."""
    from lifeimage import sf_hetus as sh
    assert "AC02" in sh.CONTAINER and sh.fit_of("AC02", "exact") == "proxy"
    assert sh.fit_of("AC321", "exact") == "exact" and sh.fit_of("AC1A", "exact") == "exact"


def test_prompt_v2_keeps_v1_and_adds_the_part_of_rule_with_a_worked_example():
    from lifeimage import sf_hetus as sh
    v1 = (ROOT / "prompts" / "hetus_match.v1.md").read_text(encoding="utf-8")
    v2 = (ROOT / "prompts" / "hetus_match.v2.md").read_text(encoding="utf-8")
    assert "within an activity" not in v1 and sh.VERSION == 2
    assert "within an activity" in v2 and "`broader`" in v2 and "Worked examples" in v2 and "orange juice" in v2
    for code, label in sh.activities():
        assert f"`{code}`" in v2 and label in v2
    assert "PTP_" not in v2 and "minutes per" not in v2
    t = sh.hetus_task({"id": "sf.x", "statement": "s", "focus": "f"})
    assert t["prompt_version"] == 2 and sh.hetus_header()["prefix"] == v2.rstrip("\n")


def test_v1_batches_and_their_answers_still_read():
    from lifeimage import sf_hetus as sh
    t = _task()
    sh.validate_answer(_ans(t), t)  # a v1 task and answer (prompt_version 1) validate as before
