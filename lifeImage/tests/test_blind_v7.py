"""`blind.v7`, the freeze for wave-1 mapping: v5's prompt (its content definition, its enforced minimum list lengths and its short_reason rule) plus v6's `quantities`
block and per-label `basis_hint`. The v6 pilot kept content as "engages, exchanges or consumes" and made the lengths guidance; the wave-1 mapping takes the two additions
that are not in doubt (stated quantities, a basis per competence label) and keeps what scored best on the fresh items (v5's definitions).
Red first: the baseline tests pass on the code that exists (blind.v5) and show the outcome v7 replaces (v5 has no quantities and rejects an answer that carries them, its
prompt teaches none, its competence labels carry no hint); the v7 tests are red until v7 exists (before it, the validator treated any version from 6 as guidance-length
and the catalogue was no pilot set)."""
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

import lifeimage.domain_refine as dr
import lifeimage.label_match as lm
import lifeimage.two_pass as tp
from lifeimage.validate import ValidationError, validate_answers, validate_blind_answer
from test_blind_v5 import MODES, _w, good5
from test_blind_v6 import good6, quantities

ROOT = Path(__file__).resolve().parent.parent
ID = re.compile(r"\b[csf]\.[a-z][a-z0-9_]+\b")


def good7(n=1, mode="occurred", hint="shown"):
    return good6(n, mode, hint)


def _prompt(v=7):
    return (ROOT / "prompts" / f"blind.v{v}.md").read_text(encoding="utf-8")


def _blocks(v=7):
    return [json.loads(b) for b in re.findall(r"```json\n(.*?)\n```", _prompt(v), re.S)]


# ---- the baseline: v5 today ----
def test_baseline_v5_has_no_quantities_neither_in_the_prompt_nor_in_the_validator():
    assert "## Quantities" not in _prompt(5) and "`quantities`" not in _prompt(5) and "basis_hint" not in _prompt(5)
    validate_blind_answer(good5(1), version=5)  # an answer with no stated duration, cost or count is all v5 can hold
    a = good5(1)
    a["events"][0]["quantities"] = quantities(duration={"value": 2, "unit": "hour"}, span_unit="hour")
    with pytest.raises(ValidationError, match="exactly"):
        validate_blind_answer(a, version=5)


def test_baseline_v5_answers_carry_no_hint_so_the_basis_follows_the_event():
    assert all("basis_hint" not in c for e in good5(1)["events"] for c in e["blind"]["competence"])
    assert _blocks(5) and all("quantities" not in e for b in _blocks(5) for e in b["events"])


# ---- the validator ----
def test_v7_accepts_a_good_answer_every_mode_and_several_events():
    validate_blind_answer(good7(1), version=7)
    validate_blind_answer(good7(2), version=7)
    for m in MODES:
        validate_blind_answer(good7(1, mode=m, hint="implied"), version=7)


def test_v7_requires_quantities_and_a_hint_per_real_competence_label():
    a = good7(1)
    del a["events"][0]["quantities"]
    with pytest.raises(ValidationError, match="exactly"):
        validate_blind_answer(a, version=7)
    b = good7(1)
    del b["events"][0]["blind"]["competence"][0]["basis_hint"]
    with pytest.raises(ValidationError, match="basis_hint|exactly"):
        validate_blind_answer(b, version=7)
    c = good7(1)
    c["events"][0]["blind"]["competence"][1]["basis_hint"] = "demonstrated"
    with pytest.raises(ValidationError, match="basis_hint"):
        validate_blind_answer(c, version=7)
    d = good7(1)
    d["events"][0]["quantities"] = quantities(counts={"entity": "unknown", "world": 3})
    with pytest.raises(ValidationError, match="world"):
        validate_blind_answer(d, version=7)


def test_v7_accepts_stated_quantities():
    a = good7(1)
    a["events"][0]["quantities"] = quantities(duration={"value": 2, "unit": "hour"}, span_unit="hour", recurrence="weekly",
                                              costs=[{"amount": 40, "unit": "EUR", "what": "lesson fee"}], counts={"entity": 3, "world": None})
    validate_blind_answer(a, version=7)


@pytest.mark.parametrize("facet,short", [("form", 4), ("content", 3), ("setting", 3), ("competence", 2), ("outcome", 1)])
def test_v7_keeps_v5s_enforced_minimum_lengths(facet, short):
    a = good7(1)
    e = a["events"][0]
    keep = [x for x in e["blind"][facet] if x["label"] != "unknown"][:short]
    ws = [short - i for i in range(short)]
    for x, w in zip(keep, ws):
        x["weight"] = w / sum(ws)  # strictly falling, summing to 1
    e["blind"][facet] = keep
    e["layers"] = {"role": {"none": "no role"}, "purpose": {"none": "no purpose"}, "sub_skill": {"none": "no concrete skill"}}
    with pytest.raises(ValidationError, match=facet):
        validate_blind_answer(a, version=7)  # v6 accepts the same list: the v7 outcome v6 replaced
    e["short_reason"] = {facet: "the statement cannot fill it further"}
    validate_blind_answer(a, version=7)


def test_v7_rejects_a_short_reason_for_a_facet_that_is_not_short_and_the_v6_difference_holds():
    a = good7(1)
    a["events"][0]["short_reason"] = {"content": "no reason needed"}
    with pytest.raises(ValidationError, match="short_reason"):
        validate_blind_answer(a, version=7)
    validate_blind_answer(a, version=6)  # guidance only in v6: the reason is checked for shape, not for need


def test_v6_stays_guidance_length_and_v5_unchanged():
    a = good6(1)
    a["events"][0]["blind"]["content"] = [_w("the ride", 1.0)]
    validate_blind_answer(a, version=6)
    b = good5(1)
    b["events"][0]["blind"]["content"] = [_w("the ride", 1.0)]
    with pytest.raises(ValidationError, match="content"):
        validate_blind_answer(b, version=5)


def test_v7_answers_pass_the_runner_validator_with_the_header_version(tmp_path):
    items = [{"id": "cal.a", "text": "A baker sells bread at the market"}]
    (bp,) = tp.write_blind_batches("t", tp.build_blind_batches(items, variants=1, prompt_version=7), tmp_path, prompt_version=7)
    lines = bp.read_text(encoding="utf-8").splitlines()
    t = json.loads(lines[1])
    ans = {"task_id": t["task_id"], "task_type": "blind", "input_hash": t["input_hash"], "variant": 0, "model": json.loads(lines[0])["model"], "prompt_version": 7, **good7(2)}
    assert validate_answers(lines, [json.dumps(ans)]) == []
    del ans["events"][0]["quantities"]
    assert validate_answers(lines, [json.dumps(ans)])


# ---- the prompt ----
def test_prompt_v7_is_v5s_definitions_plus_v6s_additions():
    p = re.sub(r"\s+", " ", _prompt())
    v5 = re.sub(r"\s+", " ", _prompt(5))
    assert p.startswith("# Task: blind (pass 1 of two-pass extraction), version 7")
    for needle in ("the activity itself first (the purchase, the posting, the lesson)",  # v5's content definition
                   "Minimum lengths (real labels, `unknown` not counted): form at least 5, content at least 4, setting at least 4, competence at least 3, outcome at least 2",
                   "A short list without a reason is rejected", "a null outcome needs a `short_reason`", "At least 3; fewer only with a `short_reason`"):
        assert needle in p and needle in v5, needle
    assert "engages, exchanges or consumes" not in p and "Lengths are guidance" not in p
    for needle in ("## Quantities of each event", "timespan", "duration", "recurrence", "span_unit", "costs", "counts", "never invented", "plainly implies", "a breath", "generation",
                   "basis_hint", "shown", "implied", "the pipeline, not you"):
        assert needle in p, needle
    assert re.search(r"world[^.]*(null|never)", p)


def test_prompt_v7_examples_are_valid_v7_answers_with_hints_and_quantities():
    blocks = _blocks()
    assert len(blocks) == 10 and len(_blocks(5)) == 9
    for b in blocks:
        validate_blind_answer({"verdict": "blind", "reason": "r", **b}, version=7)
    evs = [e for b in blocks for e in b["events"]]
    assert any(e["quantities"]["timespan"]["duration"] for e in evs) and any(e["quantities"]["costs"] for e in evs)
    assert any(e["quantities"]["timespan"]["recurrence"] for e in evs) and any(e["quantities"]["timespan"]["duration"] is None for e in evs)
    assert {c["basis_hint"] for e in evs for c in e["blind"]["competence"] or [] if c["label"] != "unknown"} == {"shown", "implied"}
    # the first example keeps v5's content (the activity first), not v6's rewrite of the author's own list
    assert [c["label"] for c in blocks[0]["events"][0]["blind"]["content"]][:2] == ["selling bread", "bread"]
    assert ([c["label"] for c in blocks[0]["events"][0]["blind"]["content"]] == [c["label"] for c in _blocks(5)[0]["events"][0]["blind"]["content"]])


def test_prompt_v7_carries_the_author_examples_and_no_held_out_or_profile_or_fresh_phrase():
    p = re.sub(r"\s+", " ", _prompt())
    for needle in ("form sale, retail, exchange, financial transaction", "content bread, baked goods, food, direct human-to-human transaction", "outcome money input, inventory spent",
                   "A baker sells bread at the market", "A woman buys a train ticket", "form purchase, booking, travel planning, logistics",
                   "content ticket/pass, receipt, train, public transportation", "setting point of sale (rest unknown)"):
        assert needle in p, needle
    low = p.lower()
    assert not re.search(r"\bbus\b|\bbuses\b|\bpassenger", low)
    for held_out in ("commuter", "commuting", "polling station", "ballot", "arrival at work", "voting", "voter", "maize", "electoral", "turnout", "vehicle ride", "democra",
                     "journey made", "time spent travelling", "inside vehicle", "road network", "going to work", "preparation for work", "work related", "pedestrian",
                     "street sign", "getting on and off", "getting on/off", "recognising a bus", "bus travel"):
        assert held_out not in low, held_out
    for profile in ("county hospital", "treasurer", "category b", "master's degree", "study law", "violin", "good with numbers", "strong swimmer", "retired engineer"):
        assert profile not in low, profile
    assert not ID.search(p)
    phrases = ["basketball", "html", "check-up", "tutoring", "pedagogy"]
    for d in lm.HELD_OUT_FRESH.values():
        phrases.append(d["text"])
        phrases += [x for r in ("form", "content", "outcome", "setting", "competence") for x in (d.get(r) or []) if " " in x or "-" in x]
    for t in phrases:
        assert t.lower() not in low, t
    for v in range(1, 7):
        assert (ROOT / "prompts" / f"blind.v{v}.md").exists()  # earlier versions kept


# ---- the wave-1 batches ----
def test_wave1_items_are_the_development_catalogue_and_never_the_held_out_rows():
    items = tp.wave1_items()
    assert len(items) == 1806 and all(i["id"].startswith("w1-") for i in items)
    assert len({i["id"] for i in items}) == 1806 and [i["id"] for i in items] == sorted(i["id"] for i in items)
    held = {json.loads(l)["id"] for l in (ROOT / "data" / "events" / "catalogue_v1_heldout.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    assert held and not held & {i["id"] for i in items}


def test_pilot_items_offer_wave1_from_v7_only():
    assert "wave1" in tp.pilot_items(7) and "wave1" not in tp.pilot_items(6) and "wave1" not in tp.pilot_items(5) and "wave1" not in tp.pilot_items()


def test_wave1_batches_two_variants_at_most_fifty_tasks_per_file(tmp_path):
    paths = tp.pilot_blind_batches(tmp_path, prompt_version=7, sets=("wave1",))
    assert len(paths) == 74  # 1,806 statements = 36 files of 50 and one of 6, per variant
    names = {p.name for p in paths}
    assert names == {f"blind.v7.wave1.var{v}.part{n}.jsonl" for v in (0, 1) for n in range(37)}
    seen = {0: [], 1: []}
    for p in paths:
        lines = p.read_text(encoding="utf-8").splitlines()
        h = json.loads(lines[0])
        assert h["prompt_version"] == 7 and h["task_type"] == "blind" and 1 <= len(lines) - 1 <= 50
        assert h["prefix"].startswith(_prompt().rstrip("\n")) and "## Quantities of each event" in h["prefix"]
        for l in lines[1:]:
            t = json.loads(l)
            assert t["prompt_version"] == 7 and t["task_id"].endswith(f"-v{t['variant']}") and t["allowed_verdicts"] == ["blind"]
            seen[t["variant"]].append(t["input"]["item"]["id"])
    assert seen[0] and sorted(seen[0]) == sorted(seen[1]) == sorted(i["id"] for i in tp.wave1_items())


# ---- the ingest path into the refinement feed ----
def _tool():
    spec = importlib.util.spec_from_file_location("domain_refine_tool", ROOT / "tools" / "domain_refine.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(ROOT))
    spec.loader.exec_module(mod)
    return mod


def _wave1_pairs(tmp_path, n=3):
    items = tp.wave1_items()[:n]
    paths = tp.write_blind_batches("wave1", tp.build_blind_batches(items, prompt_version=7), tmp_path, prompt_version=7)
    for p in paths:
        lines = p.read_text(encoding="utf-8").splitlines()
        rows = []
        for l in lines[1:]:
            t = json.loads(l)
            body = good7(1)
            body["events"][0]["quantities"] = quantities(duration={"value": 2, "unit": "hour"}, span_unit="hour", counts={"entity": "first", "world": None})
            rows.append(json.dumps({"task_id": t["task_id"], "task_type": "blind", "input_hash": t["input_hash"], "variant": t["variant"],
                                    "model": json.loads(lines[0])["model"], "prompt_version": 7, **body}))
        p.with_name(p.name.replace(".jsonl", ".answers.jsonl")).write_text("\n".join(rows) + "\n", encoding="utf-8")
    return items


def test_ingest_turns_validated_v7_wave1_answers_into_refinement_events_and_records(tmp_path):
    items = _wave1_pairs(tmp_path)
    tool = _tool()
    pairs = tool.answer_pairs(tmp_path, [7], ["wave1"])
    assert len(pairs) == 2
    events = dr.collect_events(pairs)
    assert len(events) == 2 * len(items) and {e["item"] for e in events} == {i["id"] for i in items}
    e = events[0]
    assert e["version"] == 7 and e["quantities"]["timespan"]["duration"] == {"value": 2, "unit": "hour"} and e["quantities"]["counts"]["entity"] == "first"
    assert e["hints"] and set(e["hints"].values()) == {"shown"} and set(e["hints"]) <= set(e["labels"]["competence"])
    res = dr.refine(events, [{"id": "c.transport", "label": "Public transport", "aliases": [], "level": "fine"}], corpus="wave1.blind.v7")
    assert res["prompt_versions"] == [7] and res["corpus_items"] == len(items) and res["corpus_events"] == len(events)
    recs = dr.records(res)
    assert recs and {r["item"] for r in recs} == {"wave1.blind.v7"} and {r["prompt_version"] for r in recs} == {7}


def test_ingest_refuses_an_answer_that_fails_validation(tmp_path):
    _wave1_pairs(tmp_path, 1)
    p = sorted(tmp_path.glob("blind.v7.wave1.var0.part0.answers.jsonl"))[0]
    row = json.loads(p.read_text(encoding="utf-8").splitlines()[0])
    del row["events"][0]["quantities"]
    p.write_text(json.dumps(row) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        dr.collect_events(_tool().answer_pairs(tmp_path, [7], ["wave1"]))


def test_ingest_of_older_versions_still_reads_without_quantities(tmp_path):
    from test_domain_refine import SALE, answer, pairs_for
    pairs = pairs_for(tmp_path, {"i1": answer("i1", SALE)}, version=5)
    ev = dr.collect_events(pairs)
    assert ev and all("quantities" not in e and "hints" not in e for e in ev)
