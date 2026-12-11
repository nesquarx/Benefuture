"""S1 (LI.127): rewriting statements that paste a registry class label. The validator accepts a natural act of the same class and rejects the
template paste, a rewrite that drops the class, and malformed answers."""
import json
from pathlib import Path

import pytest

from lifeimage import statement_rewrite as sr
from lifeimage.validate import ValidationError, validate_answers

LI119 = sr.LI119


def ev(statement, focus, label="Business and administration professionals", failure="class_label.and_or_list: 'as an accountant and business administration professional'"):
    e = {"id": "t.1", "statement": statement, "focus": focus,
         "notes": {"prevalence": {"source": {"name": f"Eurostat LFS lfsa_egai2d 2023 OC24 {label}"}}, "frequency": {"per": "week", "typical": 5}, "typical_age": {"value": 36.0}}}
    return e, {"id": "t.1", "statement": statement, "failure": failure}


PASTE = "Arthur spends several hours working as an accountant and business administration professional preparing statutory financial statements for corporate clients."
GOOD = "Every weekday morning, Arthur spends several hours as an accountant preparing statutory financial statements for corporate clients."


def task_for(statement=PASTE, focus="Arthur", **kw):
    e, q = ev(statement, focus, **kw)
    batch = sr.build_batches([q], [e])[0]
    return json.loads(batch[1])


def answer(task, **over):
    a = {"task_id": task["task_id"], "task_type": sr.TASK, "input_hash": task["input_hash"], "variant": 0, "model": "haiku", "prompt_version": 1,
         "verdict": "rewritten", "reason": "replaced the pasted label", "rewritten": GOOD, "confidence": 0.8, "class_kept": True}
    a.update(over)
    return a


def rejects(task, match, **over):
    with pytest.raises(ValidationError, match=match):
        sr.validate_rewrite_answer(answer(task, **over), task)


# ---- acceptance: what must pass ----
def test_a_natural_rewrite_of_the_same_class_passes():
    t = task_for()
    assert sr.validate_rewrite_answer(answer(t), t)["rewritten"] == GOOD


def test_an_inflected_job_noun_keeps_the_class():
    t = task_for()
    sr.validate_rewrite_answer(answer(t, rewritten="Arthur prepares statutory financial statements for corporate clients, as one of the firm's accountants."), t)


def test_the_task_shows_the_class_not_the_rarity_notes():
    t = task_for()
    assert t["input"]["class"] == {"label": "Business and administration professionals", "code": "OC24", "source": "Eurostat LFS lfsa_egai2d 2023 OC24 Business and administration professionals"}
    assert t["input"]["age"] == 36.0 and t["input"]["cadence"] == {"per": "week", "typical": 5}
    assert {"accountant", "business", "administration"} <= set(t["input"]["key_nouns"]) and "professional" not in t["input"]["key_nouns"]
    assert "share_engaged" not in json.dumps(t) and "intended" not in json.dumps(t)


# ---- adversarial: what must fail ----
def test_a_template_paste_fails():
    t = task_for()
    rejects(t, "lint|class_label", rewritten=PASTE.replace("spends several hours working", "spends several hours working"))
    rejects(t, "lint|class_label", rewritten="Arthur worked as a business/administrative accountant, preparing statements for corporate clients.")
    rejects(t, "lint|class_label", rewritten="Arthur served as an associate professional in accounting, preparing statements for corporate clients.")


def test_dropping_the_class_fails():
    t = task_for()
    rejects(t, "class", rewritten="Arthur spent the morning at his desk reading a long report that came in late on Friday.")


def test_losing_the_focus_or_a_registry_code_fails():
    t = task_for()
    rejects(t, "focus", rewritten="Every weekday morning, he spends several hours as an accountant preparing statutory financial statements.")
    rejects(t, "code", rewritten="Arthur, an accountant in the OC24 group, spends several hours preparing statutory financial statements.")


def test_malformed_answers_fail():
    t = task_for()
    rejects(t, "class_kept", class_kept=False)
    rejects(t, "class_kept", class_kept="yes")
    for c in (0, 1, 1.0, -0.2, 1.5, True, "0.8", None):
        rejects(t, "confidence", confidence=c)
    rejects(t, "verdict", verdict="written")
    rejects(t, "rewritten", rewritten="")
    rejects(t, "rewritten", rewritten=GOOD + "\nSecond line.")
    rejects(t, "rewritten", rewritten=["x"])
    rejects(task_for(statement=GOOD), "unchanged")
    rejects(t, "keys", statement=GOOD)
    a = answer(t)
    del a["confidence"]
    with pytest.raises(ValidationError, match="confidence"):
        sr.validate_rewrite_answer(a, t)


def test_the_generic_validator_accepts_the_answer_line_and_runs_the_class_check():
    e, q = ev(PASTE, "Arthur")
    batch = sr.build_batches([q], [e])[0]
    t = json.loads(batch[1])
    assert validate_answers(batch, [json.dumps(answer(t))]) == []
    errs = validate_answers(batch, [json.dumps(answer(t, rewritten="Arthur spent the morning at his desk reading a long report that came in late."))])
    assert any("class" in x for x in errs)


# ---- the real queue ----
def test_every_queued_statement_fails_its_own_check_as_a_rewrite():
    """The baseline: pasting the original back is rejected for all 36 (the lint failure is the reason the item is queued)."""
    queue, events = sr.read_jsonl(sr.QUEUE), {e["id"]: e for e in sr.read_jsonl(sr.EVENTS_SRC)}
    assert len(queue) == 36
    for q in queue:
        t = json.loads(sr.build_batches([q], list(events.values()))[0][1])
        rejects(t, "lint|unchanged|class", rewritten=events[q["id"]]["statement"])


def test_batch_parts_hold_25_and_11_with_model_haiku_and_distinct_tasks():
    queue, events = sr.read_jsonl(sr.QUEUE), sr.read_jsonl(sr.EVENTS_SRC)
    b = sr.build_batches(queue, events)
    assert [len(v) - 1 for v in b.values()] == [25, 11]
    for lines in b.values():
        h = json.loads(lines[0])
        assert h["model"] == "haiku" and h["task_type"] == sr.TASK and "haiku-" not in lines[0].lower().replace('"model": "haiku"', "")
        assert all(json.loads(l)["input"]["key_nouns"] for l in lines[1:])
    ids = [json.loads(l)["task_id"] for v in b.values() for l in v[1:]]
    assert len(set(ids)) == 36


# ---- ingest ----
def _world(tmp_path, a):
    queue, events = sr.read_jsonl(sr.QUEUE), sr.read_jsonl(sr.EVENTS_SRC)
    paths = sr.write_batches(sr.build_batches(queue, events), tmp_path)
    tasks = [json.loads(l) for p in paths for l in p.read_text().splitlines()[1:]]
    ap = tmp_path / "answers.jsonl"
    ap.write_text("".join(json.dumps(a(t)) + "\n" for t in tasks if a(t)))
    return paths, ap, tasks, events


def test_ingest_changes_only_the_rewritten_statements_and_keeps_the_old_one(tmp_path):
    def ans(t):
        inp = t["input"]
        if inp["id"] != "li119.r5.061":
            return None
        return answer(t, rewritten=GOOD)

    paths, ap, tasks, events = _world(tmp_path, ans)
    dst = tmp_path / "out.jsonl"
    res = sr.ingest(paths, [ap], dst=dst)
    assert res["changed"] == ["li119.r5.061"] and not res["rejected"] and len(res["missing"]) == 35
    out = sr.read_jsonl(dst)
    assert len(out) == len(events)
    for a, b in zip(events, out):
        if a["id"] == "li119.r5.061":
            assert b["statement"] == GOOD and b["provenance"]["previous_statement"] == a["statement"]
            assert {k: v for k, v in b.items() if k not in ("statement", "provenance")} == {k: v for k, v in a.items() if k != "statement"}
        else:
            assert a == b


def test_ingest_leaves_a_failing_rewrite_unapplied_and_names_it(tmp_path):
    def ans(t):
        return answer(t, rewritten="Arthur worked as an accountant and business administration professional preparing statements for clients.") if t["input"]["id"] == "li119.r5.061" else None

    paths, ap, tasks, events = _world(tmp_path, ans)
    res = sr.ingest(paths, [ap], dst=tmp_path / "out.jsonl")
    assert res["changed"] == [] and "li119.r5.061" in res["rejected"]
    assert sr.read_jsonl(tmp_path / "out.jsonl") == events


def test_point_constant_retargets_one_line(tmp_path):
    f = tmp_path / "m.py"
    f.write_text('A = 1\nEVENTS = LI119 / "events_r1_r7_2026-12-11.jsonl"\nB = LI119 / "x"\n')
    sr.point_constant(f, "EVENTS", "events_r1_r7_2026-12-12.jsonl")
    assert f.read_text() == 'A = 1\nEVENTS = LI119 / "events_r1_r7_2026-12-12.jsonl"\nB = LI119 / "x"\n'
    with pytest.raises(ValueError):
        sr.point_constant(f, "NOPE", "y")


def test_key_nouns_skip_the_doubled_verb_and_stop_at_the_class_noun():
    assert sr.key_nouns("Personal service workers", "class_label.doubled_verb: 'works tirelessly working'",
                        "Ethan works tirelessly working as a hospitality service worker managing guest dining.") == ["personal", "hospitality"]
    k = sr.key_nouns("Arts/cultural & creative pros", "class_label.and_or_list: 'as a cultural and creative professional'",
                     "Working his beat as a cultural and creative professional, Marcus conducted interviews.")
    assert "marcus" not in k and "creative" in k


def test_codes_and_labels_are_read_from_the_source_name():
    for name, code, label in [("Eurostat LFS lfsa_eisn2 2023 KxOC2 Financial & insurance professionals", "KxOC2", "Financial & insurance professionals"),
                              ("Eurostat O x OC5 Public safety & protective workers (466.3 per 100k pop)", "OxOC5", "Public safety & protective workers"),
                              ("Eurostat crim_just_job 2022 OC2612A Professional judges", "OC2612A", "Professional judges"),
                              ("BJS National Crime Victimization Survey (Property Victimization, 2023)", None, "Property Victimization")]:
        c = sr.class_of({"notes": {"prevalence": {"source": {"name": name}}}})
        assert (c["code"], c["label"]) == (code, label)
