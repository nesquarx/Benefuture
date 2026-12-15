"""LI.75-76: `blind.v6`, what the blind.v5 pilot verdict and the author's fresh categorisations name: content is what the event engages, exchanges or consumes (v5's
"activity then objects" scored 0.42-0.50 on the fresh items), each competence label carries a `basis_hint` (shown or implied) so the basis is per label, the minimum list
lengths are guidance (the validator no longer rejects a short list; the report measures them), and each event carries a `quantities` block (timespan, costs, counts) the
agent extracts only as stated.
Red first: the baseline tests pass on the code that exists (blind.v5) and show the v5 outcomes v6 replaces (v5 has no quantities and rejects an answer that carries them,
rejects a one-label content list, and assigns the basis per event); the v6 tests are red until v6 exists."""
import copy
import json
import re
from pathlib import Path

import pytest

import lifeimage.label_match as lm
import lifeimage.two_pass as tp
from lifeimage.validate import ValidationError, validate_answers, validate_blind_answer
from test_blind_v5 import MODES, _blind, _judge, _meta, _rel, _w, good5

ROOT = Path(__file__).resolve().parent.parent
ID = re.compile(r"\b[csf]\.[a-z][a-z0-9_]+\b")


def quantities(**over):
    q = {"timespan": {"start": None, "end": None, "duration": None, "recurrence": None, "span_unit": None}, "costs": [], "counts": {"entity": "unknown", "world": None}}
    for k, v in over.items():
        if k in q["timespan"]:
            q["timespan"][k] = v
        else:
            q[k] = v
    return q


def good6(n=1, mode="occurred", hint="shown"):
    """A valid v6 answer: v5's events plus `quantities` and a `basis_hint` on every real competence label."""
    a = good5(n, mode)
    for e in a["events"]:
        for c in e["blind"]["competence"]:
            c["basis_hint"] = hint
        e["quantities"] = quantities()
    return a


# ---- the baseline: what v5 accepts and rejects today ----
def test_baseline_v5_events_carry_no_quantities_and_reject_them():
    validate_blind_answer(good5(1), version=5)  # accepted with no quantities
    a = good5(1)
    a["events"][0]["quantities"] = quantities()
    with pytest.raises(ValidationError, match="exactly"):
        validate_blind_answer(a, version=5)  # v5 has no place for a stated duration or amount


def test_baseline_v5_rejects_a_one_label_content_list_without_a_reason():
    a = good5(1)
    a["events"][0]["blind"]["content"] = [_w("the ride", 1.0)]
    with pytest.raises(ValidationError, match="content"):
        validate_blind_answer(a, version=5)  # the author's doctor visit lists one content label: v5 would reject it


def test_baseline_v5_basis_is_per_event_and_ignores_a_label_hint():
    assert tp.competence_basis("occurred", "attested") == "demonstrated"  # every competence label of an attested occurred event, whatever it only implies
    with pytest.raises(TypeError):
        tp.competence_basis("occurred", "attested", "implied", "extra")


# ---- the validator: accepted and rejected ----
def test_v6_accepts_a_good_answer_and_several_events():
    validate_blind_answer(good6(1), version=6)
    validate_blind_answer(good6(2), version=6)
    for m in MODES:
        validate_blind_answer(good6(1, mode=m, hint="implied"), version=6)


def test_v6_keeps_the_v5_rules():
    a = good6(1)
    del a["events"][0]["mode"]
    with pytest.raises(ValidationError, match="exactly|mode"):
        validate_blind_answer(a, version=6)
    b = good6(1)
    b["events"][0]["layers"]["role"] = "no such form label"
    with pytest.raises(ValidationError, match="layers"):
        validate_blind_answer(b, version=6)
    c = good6(1)
    c["events"][0]["blind"]["setting"][-1]["weight"] = 0.1  # the unknown terminator keeps weight 0
    with pytest.raises(ValidationError, match="unknown|weight"):
        validate_blind_answer(c, version=6)
    d = good6(2)
    d["events"][0]["relational"]["links"] = []
    d["events"][1]["relational"]["links"] = []
    with pytest.raises(ValidationError, match="link"):
        validate_blind_answer(d, version=6)


def test_v6_accepts_short_lists_with_or_without_a_short_reason():
    a = good6(1)
    b = a["events"][0]["blind"]
    b["content"] = [_w("the ride", 1.0)]
    b["setting"] = [_w("vehicle interior", 1.0)]
    b["form"] = [_w("riding", 0.6), _w("travel", 0.4)]
    a["events"][0]["layers"] = {"role": {"none": "no role"}, "purpose": {"none": "no purpose"}, "sub_skill": "operating a thing a"}
    validate_blind_answer(a, version=6)  # no short_reason, and none demanded
    a["events"][0]["short_reason"] = {"content": "the statement names one thing only"}
    validate_blind_answer(a, version=6)  # an optional short_reason is still accepted
    a["events"][0]["short_reason"] = {"content": ""}
    with pytest.raises(ValidationError, match="short_reason"):
        validate_blind_answer(a, version=6)  # but a malformed one is not
    a["events"][0]["short_reason"] = {"nonsense": "x"}
    with pytest.raises(ValidationError, match="short_reason"):
        validate_blind_answer(a, version=6)


def test_v6_a_short_list_is_not_padded_by_the_validator_but_empty_lists_stay_rejected():
    a = good6(1)
    a["events"][0]["blind"]["content"] = []
    with pytest.raises(ValidationError, match="content"):
        validate_blind_answer(a, version=6)


def test_v5_minimums_are_unchanged_by_v6():
    a = good5(1)
    a["events"][0]["blind"]["setting"] = [_w("vehicle interior", 1.0)]
    with pytest.raises(ValidationError, match="setting"):
        validate_blind_answer(a, version=5)


# ---- basis_hint ----
def test_v6_every_real_competence_label_carries_a_basis_hint_shown_or_implied():
    a = good6(1)
    del a["events"][0]["blind"]["competence"][0]["basis_hint"]
    with pytest.raises(ValidationError, match="basis_hint|exactly"):
        validate_blind_answer(a, version=6)
    b = good6(1)
    b["events"][0]["blind"]["competence"][1]["basis_hint"] = "demonstrated"
    with pytest.raises(ValidationError, match="basis_hint"):
        validate_blind_answer(b, version=6)
    c = good6(1)
    c["events"][0]["blind"]["competence"][2]["basis_hint"] = None
    with pytest.raises(ValidationError, match="basis_hint"):
        validate_blind_answer(c, version=6)


def test_v6_a_basis_hint_belongs_to_competence_only_and_the_unknown_terminator_has_none():
    a = good6(1)
    a["events"][0]["blind"]["content"][0]["basis_hint"] = "shown"
    with pytest.raises(ValidationError, match="exactly"):
        validate_blind_answer(a, version=6)
    b = good6(1)
    b["events"][0]["blind"]["competence"] = [*b["events"][0]["blind"]["competence"][:2], _w("a third skill", 0.27, "gloss"), ]
    b["events"][0]["blind"]["competence"][2]["basis_hint"] = "implied"
    b["events"][0]["blind"]["competence"][0]["weight"], b["events"][0]["blind"]["competence"][1]["weight"] = 0.4, 0.33
    b["events"][0]["blind"]["competence"].append({**_w("unknown", 0, "nothing more is required"), "basis_hint": "shown"})
    with pytest.raises(ValidationError, match="unknown|exactly|basis_hint"):
        validate_blind_answer(b, version=6)
    b["events"][0]["blind"]["competence"][-1] = _w("unknown", 0, "nothing more is required")
    validate_blind_answer(b, version=6)


def test_v6_competence_may_be_null_with_no_hint_to_give():
    a = good6(1)
    a["events"][0]["blind"]["competence"] = None
    a["events"][0]["layers"]["sub_skill"] = {"none": "the statement requires no skill that can be named"}
    validate_blind_answer(a, version=6)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("validation", ["formal", "attested", "claimed", "none", None])
@pytest.mark.parametrize("hint", ["shown", "implied"])
def test_competence_basis_is_demonstrated_only_for_occurred_validated_and_shown(mode, validation, hint):
    want = "demonstrated" if mode == "occurred" and validation in ("formal", "attested") and hint == "shown" else "predicted"
    assert tp.competence_basis(mode, validation, hint) == want


def test_competence_basis_each_branch():
    assert tp.competence_basis("occurred", "attested", "shown") == "demonstrated"
    assert tp.competence_basis("occurred", "formal", "shown") == "demonstrated"
    assert tp.competence_basis("occurred", "attested", "implied") == "predicted"  # the event is validated but this skill is only implied
    assert tp.competence_basis("occurred", "claimed", "shown") == "predicted"  # not a validated record
    assert tp.competence_basis("occurred", None, "shown") == "predicted"
    assert tp.competence_basis("plan", "formal", "shown") == "predicted"  # not an occurred event
    assert tp.competence_basis("credential", "attested", "shown") == "predicted"


def test_competence_basis_without_a_hint_keeps_the_v5_per_event_rule_and_rejects_a_bad_hint():
    assert tp.competence_basis("occurred", "attested") == "demonstrated"
    assert tp.competence_basis("occurred", "attested", None) == "demonstrated"
    with pytest.raises(ValueError, match="hint"):
        tp.competence_basis("occurred", "attested", "obvious")
    with pytest.raises(ValueError, match="mode"):
        tp.competence_basis("rumour", "attested", "shown")
    with pytest.raises(ValueError, match="validation"):
        tp.competence_basis("occurred", "believed", "shown")


# ---- quantities ----
def test_v6_requires_the_quantities_block_with_exactly_its_keys():
    a = good6(1)
    del a["events"][0]["quantities"]
    with pytest.raises(ValidationError, match="exactly"):
        validate_blind_answer(a, version=6)
    for bad in ({"timespan": None, "costs": [], "counts": {"entity": "unknown", "world": None}}, {"costs": [], "counts": {"entity": "unknown", "world": None}}, "none", None):
        b = good6(1)
        b["events"][0]["quantities"] = bad
        with pytest.raises(ValidationError, match="quantities|timespan"):
            validate_blind_answer(b, version=6)
    c = good6(1)
    c["events"][0]["quantities"]["extra"] = 1
    with pytest.raises(ValidationError, match="quantities"):
        validate_blind_answer(c, version=6)


def _with(**over):
    a = good6(1)
    a["events"][0]["quantities"] = quantities(**over)
    return a


def test_v6_a_stated_duration_amount_and_recurrence_are_accepted():
    validate_blind_answer(_with(duration={"value": 2, "unit": "hour"}, span_unit="hour", recurrence="weekly", start="2026-03-01", end="2026-03-01",
                                costs=[{"amount": 40, "unit": "EUR", "what": "lesson fee"}, {"amount": 2.5, "unit": "hour", "what": "driving time"}],
                                counts={"entity": 3, "world": None}), version=6)
    validate_blind_answer(_with(duration={"value": 3, "unit": "second"}, span_unit="second"), version=6)  # a breath lasts seconds
    validate_blind_answer(_with(duration={"value": 4, "unit": "generation"}, span_unit="generation", recurrence="yearly"), version=6)  # farming a field for generations
    validate_blind_answer(_with(costs=[{"amount": 0, "unit": "USD", "what": "free of charge"}]), version=6)


def test_v6_units_come_from_the_governed_list():
    from lifeimage.governed import governed
    units = governed("blind.v6.duration_units")
    assert {"second", "minute", "hour", "day", "week", "month", "year", "decade", "century", "generation"} <= set(units)
    with pytest.raises(ValidationError, match="unit"):
        validate_blind_answer(_with(duration={"value": 2, "unit": "fortnights"}, span_unit="week"), version=6)
    with pytest.raises(ValidationError, match="span_unit|unit"):
        validate_blind_answer(_with(duration={"value": 2, "unit": "hour"}, span_unit="aeon"), version=6)
    with pytest.raises(ValidationError, match="unit"):
        validate_blind_answer(_with(costs=[{"amount": 3, "unit": "dollarish", "what": "fee"}]), version=6)
    assert "kg" in governed("blind.v6.cost_units") and set(units) <= set(governed("blind.v6.cost_units"))


def test_v6_values_are_non_negative_numbers():
    for bad in (-1, "3", True, None, float("nan")):
        with pytest.raises(ValidationError, match="value|amount|non-negative|number"):
            validate_blind_answer(_with(duration={"value": bad, "unit": "hour"}, span_unit="hour"), version=6)
    for bad in (-5, "5", False, None):
        with pytest.raises(ValidationError, match="amount|non-negative|number"):
            validate_blind_answer(_with(costs=[{"amount": bad, "unit": "EUR", "what": "fee"}]), version=6)
    with pytest.raises(ValidationError, match="non-negative|number|entity"):
        validate_blind_answer(_with(counts={"entity": -2, "world": None}), version=6)


def test_v6_costs_need_a_unit_and_a_what_and_are_a_list():
    for bad in ({"amount": 3, "unit": "EUR"}, {"amount": 3, "what": "fee"}, {"unit": "EUR", "what": "fee"}, {"amount": 3, "unit": "EUR", "what": ""},
                {"amount": 3, "unit": "EUR", "what": "fee", "note": "x"}):
        with pytest.raises(ValidationError, match="cost"):
            validate_blind_answer(_with(costs=[bad]), version=6)
    with pytest.raises(ValidationError, match="costs"):
        validate_blind_answer(_with(costs={"amount": 3, "unit": "EUR", "what": "fee"}), version=6)


def test_v6_a_currency_code_is_a_unit():
    validate_blind_answer(_with(costs=[{"amount": 12, "unit": "JPY", "what": "ticket"}]), version=6)
    with pytest.raises(ValidationError, match="unit"):
        validate_blind_answer(_with(costs=[{"amount": 12, "unit": "jpy", "what": "ticket"}]), version=6)


def test_v6_span_unit_and_duration_go_together():
    with pytest.raises(ValidationError, match="span_unit|duration"):
        validate_blind_answer(_with(span_unit="hour"), version=6)
    with pytest.raises(ValidationError, match="span_unit|duration"):
        validate_blind_answer(_with(duration={"value": 2, "unit": "hour"}), version=6)
    with pytest.raises(ValidationError, match="duration"):
        validate_blind_answer(_with(duration={"value": 2}, span_unit="hour"), version=6)
    with pytest.raises(ValidationError, match="timespan"):
        a = _with()
        a["events"][0]["quantities"]["timespan"]["colour"] = "blue"
        validate_blind_answer(a, version=6)


@pytest.mark.parametrize("entity", ["first", "nth", "routine", "unknown", 0, 1, 7, 2.5])
def test_v6_the_entity_count_is_a_stated_repetition_or_a_number(entity):
    validate_blind_answer(_with(counts={"entity": entity, "world": None}), version=6)


@pytest.mark.parametrize("entity", ["often", "", None, True, [1], {"n": 1}])
def test_v6_the_entity_count_rejects_anything_else(entity):
    with pytest.raises(ValidationError, match="entity"):
        validate_blind_answer(_with(counts={"entity": entity, "world": None}), version=6)


@pytest.mark.parametrize("world", [0, 1, 0.3, "common", "unknown", {"n": 1}, True])
def test_v6_the_world_count_is_never_filled_by_the_agent(world):
    with pytest.raises(ValidationError, match="world"):
        validate_blind_answer(_with(counts={"entity": "unknown", "world": world}), version=6)
    with pytest.raises(ValidationError, match="counts|world"):
        validate_blind_answer(_with(counts={"entity": "unknown"}), version=6)


def test_v6_answers_pass_the_runner_validator_with_the_header_version(tmp_path):
    items = [{"id": "cal.a", "text": "A baker sells bread at the market"}]
    (bp,) = tp.write_blind_batches("t", tp.build_blind_batches(items, variants=1, prompt_version=6), tmp_path, prompt_version=6)
    lines = bp.read_text(encoding="utf-8").splitlines()
    t = json.loads(lines[1])
    ans = {"task_id": t["task_id"], "task_type": "blind", "input_hash": t["input_hash"], "variant": 0, "model": json.loads(lines[0])["model"], "prompt_version": 6, **good6(2)}
    assert validate_answers(lines, [json.dumps(ans)]) == []
    del ans["events"][0]["quantities"]
    assert validate_answers(lines, [json.dumps(ans)])


# ---- the prompt ----
def _prompt():
    return (ROOT / "prompts" / "blind.v6.md").read_text(encoding="utf-8")


def _blocks():
    return [json.loads(b) for b in re.findall(r"```json\n(.*?)\n```", _prompt(), re.S)]


def test_prompt_v6_content_is_what_the_event_engages_exchanges_or_consumes():
    p = re.sub(r"\s+", " ", _prompt())
    assert "engages, exchanges or consumes" in p
    for kind in ("things", "information", "people", "media", "occasion"):
        assert kind in p, kind
    assert "activity then objects" not in p and "the activity itself first" not in p
    old = re.sub(r"\s+", " ", (ROOT / "prompts" / "blind.v5.md").read_text(encoding="utf-8"))
    assert "the activity itself first" in old  # v5 is kept as it was


def test_prompt_v6_carries_the_author_examples_and_not_the_held_out_answers_or_the_profile_items():
    p = re.sub(r"\s+", " ", _prompt())
    for needle in ("form sale, retail, exchange, financial transaction", "content bread, baked goods, food, direct human-to-human transaction",
                   "outcome money input, inventory spent", "setting market, stall/store/shop, point of sale, retail, commerce, business",
                   "A baker sells bread at the market", "A woman buys a train ticket", "form purchase, booking, travel planning, logistics",
                   "content ticket/pass, receipt, train, public transportation", "outcome ticket obtained, promise obtained, seat booked, documentation",
                   "setting point of sale (rest unknown)"):
        assert needle in p, needle
    low = p.lower()
    assert not re.search(r"\bbus\b|\bbuses\b|\bpassenger", low)
    for held_out in ("commuter", "commuting", "polling station", "ballot", "arrival at work", "voting", "voter", "maize", "electoral", "turnout",
                     "vehicle ride", "democra", "journey made", "time spent travelling", "inside vehicle", "road network", "going to work", "preparation for work",
                     "work related", "pedestrian", "street sign", "getting on and off", "getting on/off", "recognising a bus", "bus travel"):
        assert held_out not in low, held_out
    for profile in ("county hospital", "treasurer", "category b", "master's degree", "study law", "violin", "good with numbers", "strong swimmer", "retired engineer"):
        assert profile not in low, profile
    assert not ID.search(p)
    for v in range(1, 6):
        assert (ROOT / "prompts" / f"blind.v{v}.md").exists()  # earlier versions kept


def test_prompt_v6_teaches_the_basis_hint():
    p = re.sub(r"\s+", " ", _prompt())
    for needle in ("basis_hint", "shown", "implied", "the pipeline, not you"):
        assert needle in p, needle
    assert "demonstrated" in p and "predicted" in p


def test_prompt_v6_minimum_lengths_are_guidance_not_quotas():
    p = re.sub(r"\s+", " ", _prompt())
    assert "guidance" in p and "do not pad" in p.lower()
    assert "is rejected" not in p and "Fewer is allowed only" not in p
    assert "one label" in p  # a plain event may have a single content or setting label


def test_prompt_v6_teaches_the_quantities_block():
    p = re.sub(r"\s+", " ", _prompt())
    for needle in ("quantities", "timespan", "duration", "recurrence", "span_unit", "costs", "counts", "entity", "world", "generation", "never invent",
                   "plainly implies", "a breath"):
        assert needle in p, needle
    assert re.search(r"world[^.]*(null|never)", p)


def test_prompt_v6_examples_are_valid_v6_answers():
    blocks = _blocks()
    assert len(blocks) >= 7
    for b in blocks:
        validate_blind_answer({"verdict": "blind", "reason": "r", **b}, version=6)
    evs = [e for b in blocks for e in b["events"]]
    assert any(e["quantities"]["timespan"]["duration"] for e in evs), "an example states a duration"
    assert any(e["quantities"]["costs"] for e in evs), "an example states a cost"
    assert any(e["quantities"]["timespan"]["recurrence"] for e in evs), "an example shows a recurrence"
    assert any(e["quantities"]["timespan"]["duration"] is None for e in evs), "an example leaves the duration null when the statement gives none"
    assert all(e["quantities"]["counts"]["world"] is None for e in evs)
    hints = {c["basis_hint"] for e in evs for c in e["blind"]["competence"] or [] if c["label"] != "unknown"}
    assert hints == {"shown", "implied"}
    assert any(len(b["events"]) >= 2 for b in blocks)
    for e in evs:
        ls = e["blind"]["setting"]
        if ls and ls[-1]["label"] == "unknown":
            assert ls[-1]["weight"] == 0


def test_prompt_v6_keeps_the_v5_rules():
    p = re.sub(r"\s+", " ", _prompt())
    for needle in ("up to 10", "weight 0", "the event itself makes true", "likely but unstated", "split", "part_of", "causes", "concurrent", "issue ticket",
                   "no fixed ladder", "competence", "skills and know-how", "acting entity", "concrete to generic", "ordinary inference", "layers", "mode",
                   "occurred", "claim", "plan", "credential", "role", "self_assessment", "examinee", "sub-skills", "the pipeline"):
        assert needle in p, needle


def test_fresh_phrases_are_in_no_v6_prompt():
    low = _prompt().lower()
    phrases = []
    for d in lm.HELD_OUT_FRESH.values():
        phrases.append(d["text"])
        phrases += [x for r in ("form", "content", "outcome", "setting", "competence") for x in (d.get(r) or []) if " " in x or "-" in x]
    for t in phrases + ["basketball", "html", "check-up", "tutoring", "pedagogy"]:
        assert t.lower() not in low, t


# ---- the pilot batches ----
def test_pilot_v6_batches_cover_controls_profile_and_fresh_in_two_variants(tmp_path):
    paths = tp.pilot_blind_batches(tmp_path, prompt_version=6, sets=("controls", "fresh"))
    assert sorted(p.name for p in paths) == [f"blind.v6.{s}.var{v}.part0.jsonl" for s in ("controls", "fresh") for v in (0, 1)]
    prof = {i["id"] for i in tp.profile_items()}
    for p in paths:
        lines = p.read_text(encoding="utf-8").splitlines()
        h = json.loads(lines[0])
        assert h["prompt_version"] == 6 and h["task_type"] == "blind" and len(lines) - 1 == (40 if ".controls." in p.name else 3)
        assert h["prefix"].startswith(_prompt().rstrip("\n")) and not ID.search(p.read_text(encoding="utf-8"))
        tasks = [json.loads(l) for l in lines[1:]]
        assert json.loads(lines[1])["prompt_version"] == 6
        if ".controls." in p.name:
            assert prof <= {t["input"]["item"]["id"] for t in tasks}
        else:
            assert {t["input"]["item"]["id"] for t in tasks} == {"fresh.f01", "fresh.f02", "fresh.f03"}
    assert tp.LATEST_BLIND_VERSION >= 6  # v7 (the wave-1 freeze) is the latest since
    assert len(tp.pilot_items(6)["controls"]) == 40 and len(tp.pilot_items(4)["controls"]) == 32


def test_the_batches_of_the_two_variants_differ_only_in_reading_order(tmp_path):
    a, b = tp.pilot_blind_batches(tmp_path, prompt_version=6, sets=("controls",))
    ha, hb = (json.loads(p.read_text(encoding="utf-8").splitlines()[0]) for p in (a, b))
    assert ha["prefix"] != hb["prefix"] and ha["prefix"].split("## Reading order")[0] == hb["prefix"].split("## Reading order")[0]


# ---- label_match and the report ----
def _pairs6(tmp_path, n_events=1, extra=(), build=None):
    ids = ("cal.d01", "cal.d02", "cal.s04", "cal.s08", "cal.m02") + tuple(extra)
    items = [{"id": k, "text": f"text of {k}"} for k in ids]
    paths = tp.write_blind_batches("t", tp.build_blind_batches(items, prompt_version=6), tmp_path, prompt_version=6)
    out = []
    for p in paths:
        lines = p.read_text(encoding="utf-8").splitlines()
        ans = []
        for l in lines[1:]:
            t = json.loads(l)
            body = (build or (lambda item: good6(n_events)))(t["input"]["item"])
            ans.append(json.dumps({"task_id": t["task_id"], "task_type": "blind", "input_hash": t["input_hash"], "variant": t["variant"], "model": json.loads(lines[0])["model"],
                                   "prompt_version": 6, **body}))
        ap = p.with_name(p.name.replace(".jsonl", ".answers.jsonl"))
        ap.write_text("\n".join(ans) + "\n", encoding="utf-8")
        out.append((p, ap))
    return out


def test_label_match_v6_batches_include_the_fresh_items(tmp_path):
    pairs = _pairs6(tmp_path, extra=("fresh.f01", "fresh.f02", "fresh.f03"))
    b = lm.build_label_match_batches(pairs, authors={**lm.AUTHOR_LABELS, **lm.held_out(6)}, negatives=lm.NEGATIVE_LABELS)
    tasks = [json.loads(l) for v in b.values() for l in v[1:]]
    assert {t["input"]["item"]["id"] for t in tasks} >= {"fresh.f01", "fresh.f02", "fresh.f03"}
    assert sum(1 for t in tasks if t["input"]["item"]["id"] == "fresh.f02" and t["input"]["relation"] == "content") == 2  # one author content label, two variants


def _fresh_report(tmp_path, build=None, verdict=lambda t: ("match", "r0")):
    pairs = _pairs6(tmp_path, extra=("fresh.f01", "fresh.f02", "fresh.f03"), build=build)
    b = lm.build_label_match_batches(pairs, authors={**lm.AUTHOR_LABELS, **lm.held_out(6)}, negatives=lm.NEGATIVE_LABELS)
    return tp.blind_v6_report(tp.answers_by_item(pairs), _judge(b, verdict))


def test_report_v6_judges_the_five_pre_registered_predictions(tmp_path):
    rep = _fresh_report(tmp_path)
    p = rep["predictions"]
    assert set(p) == {"fresh_content_at_least_0.6_each_item", "fresh_form_and_setting_at_least_0.6", "quantities_present_on_90pct_of_stated",
                      "world_null_everywhere", "basketball_basis_agrees_with_author_under_attested"}
    assert p["fresh_content_at_least_0.6_each_item"] is True and p["fresh_form_and_setting_at_least_0.6"] is True
    assert p["world_null_everywhere"] is True


def test_report_v6_fresh_content_is_judged_per_item(tmp_path):
    rep = _fresh_report(tmp_path, verdict=lambda t: ("none", None) if t["input"]["item"]["id"] == "fresh.f02" and t["input"]["relation"] == "content" else ("match", "r0"))
    assert rep["heldout_fresh"]["fresh.f02"]["content"] == 0.0
    assert rep["predictions"]["fresh_content_at_least_0.6_each_item"] is False
    assert rep["predictions"]["fresh_form_and_setting_at_least_0.6"] is True
    rep = _fresh_report(tmp_path, verdict=lambda t: ("none", None) if t["input"]["relation"] == "setting" and t["input"]["item"]["id"].startswith("fresh") else ("match", "r0"))
    assert rep["predictions"]["fresh_form_and_setting_at_least_0.6"] is False and rep["predictions"]["fresh_content_at_least_0.6_each_item"] is True
    # undecided while the fresh items have no answers
    assert tp.blind_v6_report({}, [])["predictions"]["fresh_content_at_least_0.6_each_item"] is None


def _by_label(t):
    """The judge finds the run's first competence label for basketball knowledge and its second for friendly social interaction; everything else matches r0."""
    return ("match", "r1") if t["input"]["author_label"] == "friendly social interaction" else ("match", "r0")


def test_report_v6_the_basketball_basis_follows_the_hint_under_attested_validation(tmp_path):
    def build(item):
        a = good6(1)
        if item["id"] == "fresh.f03":
            comp = a["events"][0]["blind"]["competence"]
            comp[0]["label"], comp[0]["basis_hint"] = "basketball knowledge", "implied"
            comp[1]["label"], comp[1]["basis_hint"] = "friendly social interaction", "shown"
            a["events"][0]["layers"]["sub_skill"] = "basketball knowledge"
        return a
    rep = _fresh_report(tmp_path, build=build, verdict=_by_label)
    ag = rep["fresh_basis_agreement"]
    k, s = ag["fresh.f03:basketball knowledge"], ag["fresh.f03:friendly social interaction"]
    assert k["author_basis"] == "predicted" and k["judged"] == 2 and k["agree_attested"] == 2  # implied: predicted whatever the validation
    assert s["author_basis"] == "demonstrated" and s["agree_attested"] == 2 and s["agree_unvalidated"] == 0  # shown and attested: demonstrated
    assert rep["predictions"]["basketball_basis_agrees_with_author_under_attested"] is True
    assert tp.blind_v6_report({}, [])["predictions"]["basketball_basis_agrees_with_author_under_attested"] is None


def test_report_v6_the_basketball_basis_fails_when_the_hint_is_wrong(tmp_path):
    def build(item):
        a = good6(1, hint="shown")  # every label shown: basketball knowledge would be demonstrated, the author says predicted
        if item["id"] == "fresh.f03":
            comp = a["events"][0]["blind"]["competence"]
            comp[0]["label"] = "basketball knowledge"
            comp[1]["label"] = "friendly social interaction"
            a["events"][0]["layers"]["sub_skill"] = "basketball knowledge"
        return a
    rep = _fresh_report(tmp_path, build=build, verdict=_by_label)
    assert rep["fresh_basis_agreement"]["fresh.f03:basketball knowledge"]["agree_attested"] == 0
    assert rep["predictions"]["basketball_basis_agrees_with_author_under_attested"] is False


def test_report_v6_a_missing_basketball_label_leaves_the_basis_undecided(tmp_path):
    rep = _fresh_report(tmp_path, verdict=lambda t: ("none", None) if t["input"]["relation"] == "competence" else ("match", "r0"))
    assert rep["predictions"]["basketball_basis_agrees_with_author_under_attested"] is None


def _answer_with(text, q):
    a = good6(1)
    a["events"][0]["text"] = text
    a["events"][0]["quantities"] = q
    return {**a, **_meta(0)}


def test_report_v6_quantities_present_on_events_with_a_stated_duration_or_amount():
    stated = {"cal.q1": "A student pays 40 euros for a two-hour driving lesson", "cal.q2": "A nurse works a 12-hour shift", "cal.q3": "Tutoring a neighbour for free"}
    rows = {"cal.q1": quantities(duration={"value": 2, "unit": "hour"}, span_unit="hour", costs=[{"amount": 40, "unit": "EUR", "what": "fee"}]),
            "cal.q2": quantities(duration={"value": 12, "unit": "hour"}, span_unit="hour"),
            "cal.q3": quantities(costs=[{"amount": 0, "unit": "USD", "what": "free"}])}
    by_item = {k: {0: (t, _answer_with(t.lower(), rows[k]))} for k, t in stated.items()}
    rep = tp.blind_v6_report(by_item, [])
    q = rep["quantities"]
    assert q["events"] == 3 and q["stated"] == 3 and q["stated_with_quantities"] == 3 and q["share_stated"] == 1.0
    assert rep["predictions"]["quantities_present_on_90pct_of_stated"] is True
    # one stated event with an empty block: 2 of 3 is under 90%
    by_item["cal.q2"] = {0: (stated["cal.q2"], _answer_with("a nurse works a 12-hour shift", quantities()))}
    rep = tp.blind_v6_report(by_item, [])
    assert rep["quantities"]["stated_with_quantities"] == 2 and rep["predictions"]["quantities_present_on_90pct_of_stated"] is False
    # a recurrence alone counts as stated and present only when the block carries it
    by_item = {"cal.q4": {0: ("A nurse gives the yearly flu vaccine", _answer_with("a nurse gives the yearly flu vaccine", quantities(recurrence="yearly")))}}
    assert tp.blind_v6_report(by_item, [])["quantities"]["stated_with_quantities"] == 1


def test_report_v6_events_with_nothing_stated_are_not_counted_against_quantities():
    a = good6(1)
    a["events"][0]["text"] = "a man posts a letter"
    rep = tp.blind_v6_report({"cal.z": {0: ("A man posts a letter at the post office", {**a, **_meta(0)})}}, [])
    assert rep["quantities"]["stated"] == 0 and rep["quantities"]["share_stated"] is None
    assert rep["predictions"]["quantities_present_on_90pct_of_stated"] is None


def test_the_stated_quantity_detector():
    from lifeimage.two_pass import states_quantity
    for t in ("pays 40 euros for a lesson", "a two-hour lesson", "works a twelve hour shift", "tutoring for free", "takes a 5 minute break", "farms the field for three generations",
              "pays 3,50 EUR", "runs 10 km", "a yearly flu shot", "meets every Monday"):
        assert states_quantity(t), t
    for t in ("A baker sells bread at the market", "A woman buys a train ticket", "a man posts a letter", "she waters the plants"):
        assert not states_quantity(t), t


def test_report_v6_world_null_is_checked_across_all_events():
    a = good6(2)
    rep = tp.blind_v6_report({"cal.m02": {0: ("t", {**a, **_meta(0)})}}, [])
    assert rep["quantities"]["world_filled"] == 0 and rep["predictions"]["world_null_everywhere"] is True
    a["events"][1]["quantities"]["counts"]["world"] = 12  # an unvalidated answer slipping through
    rep = tp.blind_v6_report({"cal.m02": {0: ("t", {**a, **_meta(0)})}}, [])
    assert rep["quantities"]["world_filled"] == 1 and rep["predictions"]["world_null_everywhere"] is False


def test_report_v6_measures_list_lengths_against_the_former_minimums():
    a = good6(2)
    a["events"][0]["blind"]["content"] = [_w("the ride", 1.0)]
    a["events"][1]["blind"]["setting"] = [_w("vehicle interior", 1.0)]
    rep = tp.blind_v6_report({"cal.m02": {0: ("t", {**a, **_meta(0)})}}, [])
    ll = rep["list_lengths"]
    assert ll["events"] == 2 and ll["below_former_minimum"]["content"] == 1 and ll["below_former_minimum"]["setting"] == 1 and ll["below_former_minimum"]["form"] == 0
    assert ll["median"]["form"] == 5 and ll["median"]["competence"] == 3
    assert ll["share_below_former_minimum"]["content"] == 0.5
    assert "median_labels_at_least_minimum" not in rep["predictions"]


def test_report_v6_keeps_the_v5_measures_as_reported_not_registered(tmp_path):
    rep = _fresh_report(tmp_path)
    for k in ("mode_profile", "competence_form_overlap", "layers_none", "heldout_fresh", "negatives_judged", "fresh_short_reason"):
        assert k in rep, k
    assert "commuter_form_at_least_0.7" not in rep["predictions"]


# ---- the pre-registration, the governed values, the CLI ----
def test_predictions_are_preregistered_before_any_v6_answer_exists():
    t = (ROOT / "data" / "gold" / "blind_v6_predictions.md").read_text(encoding="utf-8")
    for needle in ("Confidence 0.5", "0.6", "content", "form", "setting", "90%", "world", "null", "basketball", "attested", "basis_hint", "quantities", "guided only one",
                   "fresh.f01", "fresh.f02", "fresh.f03", "blind.v6", "competence_basis", "guidance"):
        assert needle in t, needle
    assert not list((ROOT / "data" / "batches").glob("blind.v6.*.answers.jsonl")) or "judged" in t


def test_governed_values_of_blind_v6_are_listed():
    from lifeimage.governed import GOVERNED
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for k in ("blind.v6.duration_units", "blind.v6.cost_units"):
        assert GOVERNED[k]["source"].strip() and k in readme, k


def test_build_script_knows_v6():
    src = (ROOT / "tools" / "build_two_pass.py").read_text(encoding="utf-8")
    for needle in ("report_v6", "--blind-version 6", "blind.v6"):
        assert needle in src, needle


def test_the_earlier_prompts_are_untouched():
    for v in range(1, 6):
        assert (ROOT / "prompts" / f"blind.v{v}.md").exists()
    assert "basis_hint" not in (ROOT / "prompts" / "blind.v5.md").read_text(encoding="utf-8")
    assert "timespan" not in (ROOT / "prompts" / "blind.v5.md").read_text(encoding="utf-8")
