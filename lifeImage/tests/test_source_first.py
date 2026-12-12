"""Source-first round (LI.137, LI.64): event specs come FROM cached official tables, one per unused indicator class, with the share computed by code.

Outcome tests, not feature tests: every spec's share recomputes from its cube; no spec lacks full provenance; no class is used twice (bank, pending candidates, specs);
every class of every planned table is accounted for (spec, used, or excluded with a reason); the drafting batches cover the specs once and show runners no figure, url or domain."""
import json
from pathlib import Path

import pytest

from lifeimage import source_first as sf
from lifeimage.validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
BATCHES = ROOT / "data" / "batches" / "library"


def _specs():
    return sf.load_specs()


def test_every_spec_share_recomputes_from_its_cube():
    specs = _specs()
    assert len(specs) >= 100
    for s in specs:
        assert abs(sf.recompute_share(s) - s["share_pure"]) < 1e-9, s["id"]


def test_no_spec_without_full_provenance():
    for s in _specs():
        pv = s["prevalence"]
        assert 0 < s["share_pure"] <= 1 and pv["share_pure"] == s["share_pure"], s["id"]
        assert s["snippet"] and s["locator"].startswith("https://") and s["retrieved_on"][:2] == "20", s["id"]
        assert pv["denominator"]["population"] and 0 < pv["denominator"]["share_of_population"] <= 1, s["id"]
        assert 0.5 < pv["confidence"] <= 0.85 and pv["source"]["url"].startswith("https://"), s["id"]
        assert s["field"] in sf.FIELDS and s["what"] and s["class_label"] and s["fit"], s["id"]


def test_no_class_used_twice():
    specs = _specs()
    ids = [s["class_id"] for s in specs]
    assert len(ids) == len(set(ids))
    assert len({s["id"] for s in specs}) == len(specs)
    used = sf.used_classes()
    assert not set(ids) & set(used["exact"]), "a spec repeats a class a bank entry or pending candidate already uses"
    # a table the bank cites without naming the class holds its classes back (they may be used)
    assert not {s["table"] for s in specs} & set(used["table_only_multi"]), "a spec comes from a multi-class table the bank cites without a class code"


def test_every_planned_class_is_accounted_for():
    a = sf.audit()
    assert a["classes"] == a["used"] + a["held_back"] + a["unused_usable"] + a["excluded"]
    assert a["unused_usable"] == len(_specs())
    assert all(r["reason"] for r in a["excluded_rows"])
    for f in ("education", "policy", "health", "academia", "science", "arts", "early_childhood"):
        assert f in a["by_field"], f
        assert a["by_field"][f]["unused_usable"] >= 1, f


def test_audit_counts_are_recomputed_not_stored():
    a = sf.audit()
    assert json.loads(sf.AUDIT.read_text()) == a


def test_drafting_batches_cover_the_specs_once_and_show_no_figure():
    parts = sorted(p for p in BATCHES.glob("source_statement.v1.sf1.*.jsonl") if not p.name.endswith(".answers.jsonl"))
    names = {p.name.split("sf1.")[1] for p in parts}
    assert "pilot10.jsonl" in names and any(n.startswith("s100.") for n in names)
    seen = []
    for p in parts:
        lines = [json.loads(l) for l in p.read_text().splitlines()]
        head, tasks = lines[0], lines[1:]
        assert head["task_type"] == "source_statement" and head["model"] == "haiku", p.name
        assert (10 if "pilot10" in p.name else 18) <= len(tasks) <= 25, p.name
        body = "\n".join(p.read_text().splitlines()[1:])
        for banned in ("share_pure", "share_engaged", "intended", "data/gold", "label_match", "https://", "snippet", "locator", "confidence", "prevalence", "class_id"):
            assert banned not in body, (p.name, banned)
        seen += [t["input"]["item"]["id"] for t in tasks]
    assert sorted(seen) == sorted(s["id"] for s in _specs())


def test_the_pilot_spans_the_fields_and_the_priority_fields_are_drafted_first():
    specs = _specs()
    pilot = sf.pilot_ids(specs, 10)
    by = {s["id"]: s for s in specs}
    assert len(pilot) == 10 and {by[i]["field"] for i in pilot} >= set(sf.PRIORITY)
    order = [s["field"] for s in sf.draft_order(specs)]
    assert order.index("other") > max(i for i, f in enumerate(order) if f in sf.PRIORITY)


def _task(spec):
    return sf.draft_task(spec, voice="diary")


def test_a_draft_answer_must_be_a_plain_statement_about_the_class():
    spec = _specs()[0]
    t = _task(spec)
    ok = {"task_id": t["task_id"], "task_type": "source_statement", "input_hash": t["input_hash"], "variant": 0, "model": "haiku", "prompt_version": 1,
          "verdict": "written", "reason": "one line", "statement": "Marta spent the morning at the clinic having her blood pressure taken.", "focus": "Marta"}
    sf.validate_draft(ok, t)
    for bad in ({"statement": "Marta did it, as 41% of adults do."}, {"statement": "Marta " + "word " * 70}, {"focus": "Bram"}, {"statement": "Eurostat says Marta went."},
                {"statement": "Marta went.\nThen home."}, {"verdict": "unsourced"}):
        with pytest.raises(ValidationError):
            sf.validate_draft({**ok, **bad}, t)


def test_drafted_statements_become_events_that_carry_the_sourced_notes(tmp_path):
    specs = _specs()[:3]
    drafts = {s["id"]: {"statement": f"Marta{i} did the thing that day.", "focus": f"Marta{i}"} for i, s in enumerate(specs)}
    events = sf.events_from_drafts(specs, drafts)
    assert [e["id"] for e in events] == [s["id"] for s in specs]
    for e, s in zip(events, specs):
        n = e["notes"]
        assert n["prevalence"]["share_pure"] == s["share_pure"] and n["snippet"] == s["snippet"] and n["locator"] == s["locator"] and n["retrieved_on"] == s["retrieved_on"]
        assert e["intended_domains"] and e["round"] == "sf1"
    with pytest.raises(ValidationError):
        sf.events_from_drafts(specs, {specs[0]["id"]: drafts[specs[0]["id"]]})  # a spec without a draft never becomes an event


def test_the_dispatch_manifest_queues_stage7_with_the_first_batch_set():
    m = json.loads((BATCHES / "source_first.dispatch.json").read_text())
    first = m["first_set"]
    s7 = [x for x in first if x["name"].startswith("final_match.v3.stage7")]
    assert {x["name"] for x in s7} == {"final_match.v3.stage7.jsonl", "final_match.v3.stage7.check.jsonl"}
    assert all(x["tasks"] == 8 for x in s7)  # the 8 sourced candidate events and their check variant
    pilot = [x for x in first if x["name"].startswith("source_statement.v1.sf1.pilot10")]
    assert len(pilot) == 1 and pilot[0]["tasks"] == 10
    for x in first:
        assert (BATCHES / x["name"]).exists(), x["name"]
    later = {p["phase"] for p in m["later_phases"]}
    assert {"s100", "s500", "blind", "final_match"} <= later
    staged = [b["name"] for p in m["later_phases"] for b in p.get("batches", [])]
    assert len(staged) == len(set(staged)) and all((BATCHES / n).exists() for n in staged)
    assert sum(x["tasks"] for x in pilot) + sum(b["tasks"] for p in m["later_phases"] for b in p.get("batches", [])) == len(_specs())
    assert "data/gold" in m["runner_rules"] and "never" in m["runner_rules"]


def test_the_chain_from_drafts_to_blind_batches_runs_and_the_final_match_waits_for_blind_answers(tmp_path):
    specs = _specs()[:3]
    batch = tmp_path / "source_statement.v1.sf1.pilot10.jsonl"
    lines = [json.dumps(sf.draft_header())] + [json.dumps(sf.draft_task(s, voice="log")) for s in specs]
    batch.write_text("\n".join(lines) + "\n")
    answers = []
    for i, line in enumerate(lines[1:]):
        t = json.loads(line)
        answers.append(json.dumps({"task_id": t["task_id"], "task_type": "source_statement", "input_hash": t["input_hash"], "variant": 0, "model": "haiku", "prompt_version": 1, "verdict": "written",
                                   "reason": "one line", "statement": f"Marta{i} spent the whole morning on it and wrote it up in the log afterwards.", "focus": f"Marta{i}"}))
    ans = tmp_path / "source_statement.v1.sf1.pilot10.answers.jsonl"
    ans.write_text("\n".join(answers) + "\n")
    assert sf.check_drafts(lines, answers) == []
    drafts = sf.load_drafts([(batch, ans)])
    assert set(drafts) == {s["id"] for s in specs}
    events = sf.events_from_drafts(specs, drafts)
    names = sf.write_blind_batches(events, out_dir=tmp_path)
    assert names == ["blind.v12.sf1.part0.jsonl"]
    body = (tmp_path / names[0]).read_text().split("\n", 1)[1]
    for banned in ("share_pure", "intended", "snippet", "locator", "https://", "data/gold"):
        assert banned not in body
    r = sf.build_final_match(events, batches_dir=tmp_path, out_dir=tmp_path)
    assert "blocked" in r and len(r["missing_blind"]) == 3  # no blind answer, no final-match task
    assert not list(tmp_path.glob("final_match*"))


def test_the_drafting_prompt_never_names_a_figure_or_a_url_to_use():
    text = (ROOT / "prompts" / "source_statement.v1.md").read_text()
    assert "https://" not in text and "share_pure" not in text and "data/gold" not in text


def test_blind_answers_in_two_digit_parts_reach_the_final_match():
    """Fourteen blind parts: the answers of part10 to part13 must count, or 92 events stay blocked."""
    events = [json.loads(l) for l in (Path(sf.ROOT) / "data/library/li130/source_first_events.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()] if (Path(sf.ROOT) / "data/library/li130/source_first_events.jsonl").exists() else []
    parts = sorted((Path(sf.BATCHES)).glob("blind.v12.sf1.part1?.answers.jsonl"))
    if not events or not parts:
        pytest.skip("no two-digit blind answers in this checkout")
    from lifeimage import final_match as fm
    got = {}
    for batch in sorted(Path(sf.BATCHES).glob("blind.v12.sf1.part*.jsonl")):
        if batch.name.endswith(".answers.jsonl"):
            continue
        ans = batch.with_name(batch.stem + ".answers.jsonl")
        if ans.exists():
            got.update(fm.load_blind(batch, ans))
    assert all(e["id"] in got for e in events)
    assert {p.name for p in sf.blind_batches(sf.BATCHES, "sf1")} == {p.name for p in Path(sf.BATCHES).glob("blind.v12.sf1.part*.jsonl") if not p.name.endswith(".answers.jsonl")}
