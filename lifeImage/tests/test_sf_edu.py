"""Sourced depth for education source-first events (P.LI140.9): the standards fix the duration, the class fixes the level, code reads the figure.

Outcome tests first: before the change the education events (graduating from a tertiary programme, graduating with a doctorate, being enrolled in a tertiary programme, per field) that passed rarity stay
`depth: not drawable` although every programme level has a sourced nominal duration. A scratch rebuild admits them with a sourced duration in years and a lifetime frequency; one whose figure cannot be read
(a standard that is not cached) stays held with a degraded entry, never a guess."""
import json
import re
import statistics
import warnings
from pathlib import Path

import pytest

from lifeimage import bank_v4 as b
from lifeimage import final_match as fm
from lifeimage.canonical import content_hash
from test_final_match import _scratch_bank, _rows, REAL
from test_sf_depth import _scratch_batches, _bank_ids, _held_for_depth

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "data" / "library" / "sources"
SPECS = ROOT / "data" / "library" / "li130" / "source_first_specs.jsonl"
EDU = {"educ_uoe_grad02_ed58": "completion", "educ_uoe_grad02_ed8": "completion", "educ_uoe_enrt03": "enrolment"}


def _specs():
    return [json.loads(l) for l in SPECS.read_text(encoding="utf-8").splitlines() if l.strip()]


def _edu_specs():
    return [s for s in _specs() if s["table"] in EDU]


def _cell(path, field, level, geo="EU27_2020"):
    """Independent oracle: one cell of a cached Eurostat cube, decoded here from the index values."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))["data"]
    ids, size = d["id"], d["size"]
    cat = {k: d["dimension"][k]["category"]["index"] for k in ids}
    pos = {"geo": cat["geo"][geo], "iscedf13": cat["iscedf13"][field], "isced11": cat["isced11"][level]}
    flat = 0
    for k, n in zip(ids, size):
        flat = flat * n + pos.get(k, 0)
    return d["value"].get(str(flat))


def _ects_midpoints():
    """Independent oracle: the ECTS paragraph's numbers read by position: [credits per year, short-cycle low, high, bachelor's a, b, master's a, b]."""
    para = json.loads((SOURCES / "ects_levels.json").read_text(encoding="utf-8"))["data"]["paragraph"]
    n = [int(x) for x in re.findall(r"\d+", para)]
    year, s0, s1, b0, b1, m0, m1 = n[0], n[1], n[2], n[3], n[4], n[5], n[6]
    return {"ED5": (s0 + s1) / 2 / year, "ED6": (b0 + b1) / 2 / year, "ED7": (m0 + m1) / 2 / year}


def _real_held_edu():
    """Education events the committed bank holds for depth today (the rebuild has not run on this change)."""
    held = {r["id"] for r in _rows(REAL["candidates"]) if r["field"] == "entry" and "map_ready incomplete: depth" in r["reason"]}
    return sorted(s["id"] for s in _edu_specs() if s["id"] in held)


# ---- outcome: a held education event becomes drawable with a sourced duration; one without a figure stays held, loudly ----
def test_held_education_events_become_drawable_with_a_sourced_duration_in_years(tmp_path, monkeypatch):
    """Today: the education events that passed rarity are held `depth: not drawable`. After the change a scratch rebuild admits them (the doctoral class and the mixed-level classes alike) with a lifetime frequency
    and a nominal duration in years read from the standards and the cached tables, and its notes say nominal and per programme."""
    held_before = _real_held_edu()
    assert len(held_before) >= 100, "the fixture needs the education events held for depth"
    _scratch_batches(tmp_path, monkeypatch)
    d, ing = _scratch_bank(tmp_path, monkeypatch, "run")
    ing.main(["--all", "--write"])
    admitted = _bank_ids(d)
    got = [i for i in held_before if i in admitted]
    why = {r["id"]: r["reason"] for r in _rows(d / "candidates.jsonl") if r["id"] in set(held_before)}
    assert len(got) >= 0.9 * len(held_before), f"only {len(got)} of {len(held_before)} education events became drawable; held for: {sorted(set(why.values()))[:3]}"
    rows = {r["task_id"]: r for r in _rows(d / "events.jsonl")}
    spec = {s["id"]: s for s in _edu_specs()}
    for i in got[:5] + got[-5:]:
        row = rows[i]
        assert b.map_ready(row)["depth"]
        assert row["frequency"]["per"] == "lifetime" and row["frequency"]["typical"] == 1
        assert row["duration"]["unit"] == "year" and 1.0 < row["duration"]["value"] < 8.0, (spec[i]["table"], row["duration"])
        assert "nominal" in row["provenance"]["notes"] and "ECTS" in row["provenance"]["notes"]
    # the doctoral class and a mixed class carry the figure the oracle computes independently
    mid = _ects_midpoints()
    for i in got:
        s = spec[i]
        if s["table"] == "educ_uoe_grad02_ed58":
            f = s["class_key"]["iscedf13"]
            w = {lv: _cell(SOURCES / "edu_grad02_by_level.json", f, lv) or 0 for lv in ("ED5", "ED6", "ED7", "ED8")}
            if w["ED8"] == 0 and sum(w.values()) > 0:
                want = sum(w[lv] * mid[lv] for lv in mid) / sum(w.values())
                assert rows[i]["duration"]["value"] == pytest.approx(want, abs=0.01)
                return
    pytest.fail("no mixed-level class without a doctoral part to check against the oracle")


def test_an_event_whose_standard_is_not_cached_stays_held_with_a_degraded_entry(tmp_path, monkeypatch):
    """No figure is invented: with the ECTS paragraph missing the level durations cannot be read, so every education event stays held, each reason is returned, and the enrichment warns loudly once."""
    from lifeimage import sf_edu as se
    from lifeimage import sf_depth as sd
    monkeypatch.setattr(se, "ECTS", tmp_path / "missing.json")
    se.clear_cache()
    try:
        depths, why = se.event_depths(_edu_specs())
        assert depths == {} and len(why) == len(_edu_specs()) and all("standards" in w for w in why)
        src = [{"id": _edu_specs()[0]["id"], "kind": "event", "notes": {}}]
        with pytest.warns(UserWarning, match="DEGRADED"):
            out = sd.enrich(src, code={}, answers={}, calibration=None, hetus={})
        assert "frequency" not in out[0]["notes"] and "duration" not in out[0]["notes"]
    finally:
        se.clear_cache()


# ---- the sourced figures ----
def test_the_ects_standard_gives_the_credit_ranges_and_midpoints_in_years():
    from lifeimage import sf_edu as se
    se.clear_cache()
    assert se.standard_years() == {"ED5": (1.5, 2.0), "ED6": (3.0, 4.0), "ED7": (1.5, 2.0)}
    assert [se.level_years(l) for l in ("ED5", "ED6", "ED7")] == [1.75, 3.5, 1.75]
    assert se.level_years("ED6") == _ects_midpoints()["ED6"]


def test_the_doctoral_duration_is_derived_by_code_and_back_tested_over_the_countries():
    """The doctoral level has no credit range; its duration is enrolled / graduates over the bias that ratio shows at levels 5 to 7. The back-test covers every country and level with both counts (at least 50 cases),
    the derived claim clears the approximated depth gate, and the figure is a plausible doctorate."""
    from lifeimage import sf_edu as se
    from lifeimage.governed import governed
    bt = se.backtest()
    assert bt["n"] >= 50 and bt["p4"] >= 0.9
    assert se.derived_confidence() >= governed("bank.gate.depth_approx")
    y, basis = se.doctoral_years("TOTAL")
    ratio = _cell(SOURCES / "edu_enrt03_by_level.json", "TOTAL", "ED8") / _cell(SOURCES / "edu_grad02_by_level.json", "TOTAL", "ED8")
    mid = _ects_midpoints()
    bias = statistics.median(_cell(SOURCES / "edu_enrt03_by_level.json", "TOTAL", lv) / _cell(SOURCES / "edu_grad02_by_level.json", "TOTAL", lv) / mid[lv] for lv in mid)
    assert y == pytest.approx(ratio / bias) and 2.0 < y < 6.0
    assert "assumption" in basis and "derived by code" in basis and "back-test" in basis


def test_the_duration_of_a_completion_and_an_enrolment_use_their_own_weights_and_never_each_other():
    """Gaming: an attempt or a stock counted as a completion. Completion weights are graduates, enrolment weights are enrolled students (different mixes), each basis names which, and an enrolment is never a completed duration."""
    from lifeimage import sf_edu as se
    se.clear_cache()
    spec = {s["class_key"]["iscedf13"]: s for s in _edu_specs() if s["table"] == "educ_uoe_enrt03"}
    f, s = next((f, s) for f, s in spec.items() if se.counts("completion", f) and se.counts("enrolment", f))
    comp = se.class_depth(dict(s, table="educ_uoe_grad02_ed58"))[0]
    enrol = se.class_depth(s)[0]
    assert "graduates" in comp["duration_basis"] and "enrolled students" in enrol["duration_basis"]
    assert comp["duration"]["value"] != enrol["duration"]["value"]
    assert "not the observed time" in enrol["duration_basis"] and "nominal" in enrol["duration_basis"]


def test_a_doctoral_class_and_a_class_with_a_large_doctoral_share_are_derived_and_the_rest_sourced():
    from lifeimage import sf_edu as se
    from lifeimage.governed import governed
    docs = [s for s in _edu_specs() if s["table"] == "educ_uoe_grad02_ed8"]
    out = [se.class_depth(s)[0] for s in docs]
    assert all(o and o["duration"]["tier"] == "approximated" and o["duration"]["derived"] and o["duration"]["confidence"] >= governed("bank.gate.depth_approx") for o in out)
    tiers = {se.class_depth(s)[0]["duration"]["tier"] for s in _edu_specs() if s["table"] != "educ_uoe_grad02_ed8" and se.class_depth(s)[0]}
    assert "sourced" in tiers
    sourced = [se.class_depth(s)[0]["duration"] for s in _edu_specs() if s["table"] != "educ_uoe_grad02_ed8" and se.class_depth(s)[0]]
    assert all(d["confidence"] == governed("source_depth.edu.fit.exact") for d in sourced if d["tier"] == "sourced")


def test_a_stale_year_or_a_missing_level_mix_is_held_never_read_from_another_year():
    from lifeimage import sf_edu as se
    spec = next(s for s in _edu_specs() if s["table"] == "educ_uoe_enrt03")
    got, why = se.class_depth(dict(spec, year="2019"))
    assert got is None and "2019" in why and se.cached_year() in why
    got, why = se.class_depth(dict(spec, class_key={"iscedf13": "F9999"}))
    assert got is None and "no enrolled students" in why
    got, why = se.class_depth(dict(spec, table="educ_uoe_perp01"))
    assert got is None


def test_a_thin_doctoral_cell_falls_back_to_the_all_field_ratio_and_says_so(monkeypatch):
    from lifeimage import sf_edu as se
    from lifeimage.governed import GOVERNED
    se.clear_cache()
    monkeypatch.setitem(GOVERNED["source_depth.edu.min_graduates"], "default", 10 ** 9)
    y, basis = se.doctoral_years("F081")
    assert "thin" in basis and "all-field" in basis and y == pytest.approx(se.doctoral_years("TOTAL")[0])


def test_frequency_times_duration_must_fit_its_period():
    """An enrolment of 3.5 years once a year does not fit; once in a lifetime does. Why the frequency is lifetime 1, not per year 1."""
    from lifeimage import sf_edu as se
    dur = {"value": 3.5, "unit": "year"}
    assert not se.fits({"per": "year", "typical": 1}, dur)
    assert se.fits({"per": "lifetime", "typical": 1}, dur)
    assert not se.fits({"per": "lifetime", "typical": 30}, dur)


def test_every_cached_source_keeps_its_provenance():
    """LI.64: url, retrieval date, table and dimensions beside the unchanged response; the sources README lists them."""
    for f in ("edu_enrt03_by_level.json", "edu_grad02_by_level.json", "edu_enrt03_countries.json", "edu_grad02_countries.json", "ects_levels.json", "uis_theoretical_duration.json", "aes_instruction_hours.json"):
        doc = json.loads((SOURCES / f).read_text(encoding="utf-8"))
        assert doc["url"].startswith("https://") and re.match(r"\d{4}-\d\d-\d\d$", doc["retrieved"]) and doc["table"] and doc["dimensions"] and doc["data"], f
    readme = (SOURCES / "README.md").read_text(encoding="utf-8")
    assert "edu_enrt03_by_level.json" in readme and "ects_levels.json" in readme and "aes_instruction_hours.json" in readme


# ---- the runner kind (a class that names no level) ----
def _task(statement="A three-year-old spent the morning at nursery."):
    inp = {"id": "sf.x", "statement": statement, "focus": "the child"}
    h = content_hash(inp)
    return {"kind": "task", "task_id": f"{h[:16]}-v0", "task_type": "edu_level_match", "prompt_version": 1, "input_hash": h, "variant": 0, "k": 1, "input": inp, "allowed_verdicts": ["matched", "none"]}


def _ans(task, **over):
    a = {"task_id": task["task_id"], "task_type": "edu_level_match", "input_hash": task["input_hash"], "variant": 0, "model": "haiku", "prompt_version": 1,
         "verdict": "matched", "reason": "a young child in a nursery is in early childhood education", "level": "ED0", "fit": "exact"}
    a.update(over)
    return a


def test_a_valid_level_match_passes_and_each_gaming_move_is_rejected():
    from lifeimage import sf_edu as se
    from lifeimage.validate import ValidationError
    t = _task()
    se.validate_answer(_ans(t), t)
    se.validate_answer(_ans(t, verdict="none", level=None, fit=None), t)
    bad = [dict(level="ED9"), dict(level="PhD"), dict(level=None), dict(fit=None), dict(fit="close"), dict(verdict="none"), dict(verdict="guess"),
           dict(reason="a programme of six years"), dict(reason="about 180 ECTS"), dict(reason="see https://uis.unesco.org"), dict(reason=""), dict(confidence=0.9), dict(duration=6)]
    for over in bad:
        with pytest.raises(ValidationError):
            se.validate_answer(_ans(t, **over), t)


def test_main_and_check_must_name_the_same_level_and_the_weaker_fit_wins():
    from lifeimage import sf_edu as se
    t = _task()
    main, chk = _ans(t), _ans(t, variant=1)
    assert se.matched(main, chk) == (("ED0", "exact"), "")
    assert se.matched(main, _ans(t, fit="broader")) == (("ED0", "proxy"), "")
    got, why = se.matched(main, _ans(t, level="ED1"))
    assert got is None and "disagrees" in why
    assert se.matched(main, _ans(t, verdict="none", level=None, fit=None))[0] is None


def test_a_runner_named_level_is_read_from_a_standard_and_a_proxy_is_under_the_gate():
    from lifeimage import sf_edu as se
    from lifeimage.governed import governed
    se.clear_cache()
    e = se.depth_for_level("ED0", "exact")
    assert e["duration"]["unit"] == "year" and 1 <= e["duration"]["value"] <= 8 and e["duration"]["confidence"] == governed("source_depth.edu.fit.exact") >= governed("bank.gate.depth")
    assert "UNESCO UIS" in e["duration_basis"] and "runner named the level" in e["duration_basis"]
    assert e["duration"]["value"] == pytest.approx(se.uis_years("ED0")[0])
    p = se.depth_for_level("ED0", "proxy")
    assert p["duration"]["confidence"] == governed("source_depth.edu.fit.proxy") < governed("bank.gate.depth")
    assert se.depth_for_level("ED6", "exact")["duration"]["value"] == 3.5
    d8 = se.depth_for_level("ED8", "exact")["duration"]
    assert d8["tier"] == "approximated" and d8["derived"] and d8["confidence"] >= governed("bank.gate.depth_approx")


def test_a_table_first_education_class_is_never_overridden_by_a_runner_answer():
    from lifeimage import sf_edu as se
    own = _edu_specs()[0]["id"]
    other = "sf.not-an-education-class"
    t = _task()
    out = se.runner_depths(specs=_specs(), answers={own: (_ans(t, level="ED1"), None), other: (_ans(t, level="ED1"), None)})
    assert own not in out  # an education class names its level itself; only an event of a class that names none takes a runner's level


def test_the_cached_uis_figures_match_the_eurostat_country_names_loudly():
    """The EU-27 names are joined to UIS's by name; a country without a value is counted and listed, never silently dropped."""
    from lifeimage import sf_edu as se
    se.clear_cache()
    y, n, missing = se.uis_years("ED3")
    assert n + len(missing) == 27 and n >= 20 and 2 <= y <= 5


def test_every_basis_is_one_line_the_matcher_can_name_and_the_derivation_is_kept_for_audit():
    """The final matcher names a notes figure only with a one-line basis of at most 300 characters; the long derivation of the doctoral part lives in `duration_derivation`."""
    from lifeimage import sf_edu as se
    depths, why = se.event_depths(_edu_specs())
    assert not why and len(depths) == len(_edu_specs())
    for d in depths.values():
        assert fm._line(d["duration_basis"]) and fm._line(d["frequency"]["basis"])
        assert "derived by code" in d["duration_derivation"] or d["duration"]["tier"] == "sourced"


def test_the_pilot_is_ten_tasks_of_classes_that_name_no_level_with_controls_and_a_check_variant(tmp_path):
    """LI.97: ten tasks (five early childhood enrolment classes, five teacher classes as controls), a main batch and a check variant that differ only in variant, no figure and no source in the prompt, none already answered."""
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import edu_level_match as el
    from lifeimage import sf_edu as se
    out = el.build_pilot(10, out=tmp_path)
    assert len(out["events"]) == 10 and sorted(out["tables"]).count("educ_uoe_enrp02") == 5 and sorted(out["tables"]).count("educ_uoe_perp01") == 5
    main = (tmp_path / out["batches"]["main"][0]).read_text(encoding="utf-8").splitlines()
    chk = (tmp_path / out["batches"]["check"][0]).read_text(encoding="utf-8").splitlines()
    assert len(main) == len(chk) == 11
    tm, tc = [json.loads(l) for l in main[1:]], [json.loads(l) for l in chk[1:]]
    assert all(a["input"] == b["input"] and a["variant"] == 0 and b["variant"] == 1 and set(a["input"]) == {"id", "statement", "focus"} for a, b in zip(tm, tc))
    assert se.check(main, ["x"] * 10) and se.check(main, [])  # answers are validated by the module's own check
    prefix = json.loads(main[0])["prefix"]
    assert re.search(r"`ED8`: Doctoral", prefix) and not re.search(r"\d+ ?(years|ECTS|credits)", prefix) and "eurostat" not in prefix.lower()
    assert (tmp_path / "edu_level_match.v1.el1.manifest.json").exists()


def test_the_committed_prompt_is_the_one_the_tool_builds():
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import edu_level_match as el
    from lifeimage import sf_edu as se
    committed = (ROOT / "prompts" / "edu_level_match.v1.md").read_text(encoding="utf-8")
    assert all(f"- `{c}`: {el.prompt_level_label(c)}" in committed for c in se.LEVEL_CODES)
    assert el.TEXT.format(levels="\n".join(f"- `{c}`: {el.prompt_level_label(c)}" for c in se.LEVEL_CODES)) == committed
