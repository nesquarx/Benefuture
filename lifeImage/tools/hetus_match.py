#!/usr/bin/env python3
"""Sourced depth from HETUS time use (P.LI140.8): the runner matches an event to an activity, code reads the figure (`lifeimage/sf_hetus.py`).

  python3 tools/hetus_match.py --prompt                 write prompts/hetus_match.v1.md from the cached activity list (the list is the cube's, never hand-copied)
  python3 tools/hetus_match.py --pilot [--n 10]         write data/batches/library/hetus_match.v1.hm1.pilot10[.check].jsonl and the manifest (LI.97: about 10 tasks on depth-held source-first events; the main batch
                                                        and its check variant go to different runners; stratified, one event per table, plausible-match tables first and three expected non-matches as controls)
  python3 tools/hetus_match.py --stage NAME [--n 100]   build the next stage (hm2): depth-held source-first events not yet matched, in batches of about 25 tasks (main and check variant each, LI.126), with a manifest; the item list is
                                                        frozen in data/library/hetus/NAME_items.json (tracked) and never re-sampled. Left out: education events (see is_education), time-use-table events (their activity is the class's own),
                                                        events whose class wording already fixes both figures (frequency and duration), events already matched. Fewer eligible than n: all are taken and the count reported
  python3 tools/hetus_match.py --report                 the held events by what code would read: table-first activities (no runner), matched answers, and the figures they give
  python3 tools/hetus_match.py --check BATCH ANSWERS    validate answers (prints ok or one error per line)

Runners see the statement and focus only: no figure, no rate, no url, no domain. Batch files are gitignored: `git add -f`."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from lifeimage import final_match as fm  # noqa: E402
from lifeimage import sf_depth as sd  # noqa: E402
from lifeimage import sf_hetus as sh  # noqa: E402
from lifeimage import source_first as sf  # noqa: E402

NAME = "hm1"
BATCH = 25  # tasks per runner batch (LI.126: about 25)
FROZEN_DIR = ROOT / "data" / "library" / "hetus"
# education events (another agent builds their depth from programme standards, P.LI140.9): identified by the source table (Eurostat `educ_*`) or the event's domain field
EDUCATION_FIELDS = frozenset({"education", "early_childhood"})
PROMPT = ROOT / "prompts" / f"hetus_match.v{sh.VERSION}.md"  # v1 stays as written; this tool writes the current version only
# pilot strata (lead reading, P.LI140.8): tables whose events a time-use activity plausibly covers, then expected non-matches as negative controls
POSITIVE = ["lfsa_egai2d", "hlth_ehis_pe3e", "ilc_scp07", "ilc_scp27", "isoc_ciegi_ac", "hlth_ehis_ic1e", "hlth_ehis_pe9e"]
NEGATIVE = ["hlth_ehis_am1e", "educ_uoe_grad02_ed58", "hlth_ehis_sk1e"]

TEXT = """# Task: hetus_match (which time-use activity is this event), version 2

You read one statement about one person and say which activity of a fixed list of time-use activities it is, if any. Each task gives `input.statement` (one event about one person) and `input.focus` (how the statement names the person). Use only these instructions and the task. You are classifying: you write no number of minutes, hours, days or people, and no confidence.

## What to answer

- `activity`: the code of the one activity below that the statement's event is (copied exactly, for example `AC321`), or `null`.
- `fit`: `exact` when the activity is what the event is (the event is an ordinary instance of exactly that activity, by its label), `broader` when the activity also covers quite different things or the event is only a part of it (a long outing against one of its stops, a task against the whole working day). Null when `activity` is null.
- `reason`: one line in words saying what in the statement decided it. No digits, no percent sign, no url, no source name, no length of time.
- The verdict is `matched` (activity and fit given) or `none` (both null).

## Rules

- Pick the most specific activity that fits. If the only fit is a broad group or a catch-all, answer `none`, or the group with fit `broader`: a broad group gets no figure, so honesty costs nothing.
- Answer `none` when no activity on the list is what the event is: a state, a status or a one-off administrative step (graduating, holding a qualification, a diagnosis, a booking, a payment) is not a time-use activity, even if time was spent on it.
- An item consumed or done within an activity (a drink, a portion, a piece of fruit with a meal, one task within a working day, one song within a rehearsal) is a part of that activity, not the activity: answer `broader` (or `none`). `exact` is only for an event that is the whole of the activity, for example a whole evening of cleaning or a whole shift at work; the time an activity takes in a day covers all of it, not one item in it.
- Match what the person did in the event, not the setting or the topic: a walk to a shop is not "shopping".
- You are never shown any figure for an activity and must not use one from memory. Choose by meaning alone.
- Judge each task on its own card: no bulk script, no reuse of an earlier answer, no looking at other tasks' answers. The check variant (variant 1) is the same task answered independently; the two must name the same code or no figure is read.

## The activities (code, label)

{activities}

## Answer

The answer line keeps the usual keys and adds `"activity"` (a code above or `null`) and `"fit"` (`exact`, `broader` or `null`), with the verdict `matched` or `none` and a one-line `reason`.

## Worked examples

Statement: "I have a glass of orange juice with breakfast every day." Answer: verdict `matched`; activity `AC02`; fit `broader`; reason "a drink within a meal is a part of eating, not the whole of it".

Statement: "Spent the Sunday afternoon scrubbing the bathroom and mopping the hall." Answer: verdict `matched`; activity `AC321`; fit `exact`; reason "cleaning the rooms of the home".

Statement: "Paid the council tax bill online on Friday." Answer: verdict `none`; activity null; fit null; reason "an administrative step is not on the list".
"""


def build_prompt():
    acts = "\n".join(f"- `{c}`: {l}" for c, l in sh.activities())
    PROMPT.write_text(TEXT.format(activities=acts), encoding="utf-8")
    return PROMPT


def held_for_depth():
    from source_depth import held_for_depth as h  # noqa: PLC0415
    return h()


def pilot_ids(ids, specs, n=10, exclude=()):
    """One event per stratum table (positives first, then negatives), the first by id of each; table-first HETUS events and events already matched are left out (their activity needs no runner)."""
    tables = POSITIVE + NEGATIVE
    pool = [i for i in ids if i in specs and not specs[i]["table"].startswith("hetus") and i not in exclude]
    out = []
    for t in tables:
        c = [i for i in pool if specs[i]["table"] == t]
        if c and len(out) < n:
            out.append(c[0])
    rest = [i for i in pool if i not in out]
    out += rest[: n - len(out)]
    return sorted(out)


def is_education(spec):
    """True for an education event: its source table or dataset is an Eurostat `educ_*` one, or its domain field is education or early childhood."""
    return str(spec.get("table", "")).startswith("educ_") or str(spec.get("dataset", "")).startswith("educ_") or spec.get("field") in EDUCATION_FIELDS


def stage_eligible(ids, specs, exclude=()):
    """Sorted ids of source-first events a stage may take: depth-held, not education, not a time-use-table event (its activity is the class's), the wording not fixing both figures, not already matched."""
    def both_fixed(s):
        d = sd.code_depth(s)
        return "frequency" in d and "duration" in d
    return sorted({i for i in ids if i in specs and i not in exclude and not is_education(specs[i]) and not specs[i]["table"].startswith("hetus") and not both_fixed(specs[i])})


def stage_ids(ids, specs, n=100, exclude=()):
    """The first `n` eligible events in id order (deterministic; no sampling)."""
    return stage_eligible(ids, specs, exclude)[:n]


def split_batches(ids, size=BATCH):
    """Consecutive batches of about `size` (the count is the nearest whole number of batches, sizes differing by at most one)."""
    k = max(1, round(len(ids) / size))
    q, r = divmod(len(ids), k)
    out, at = [], 0
    for j in range(k):
        m = q + (j < r)
        out.append(ids[at:at + m])
        at += m
    return [b for b in out if b]


def build_stage(name, n=100, out=None, frozen=None, held=None, specs=None, index=None, exclude=None):
    """Writes the stage's batches (`hetus_match.v1.NAME.partK[.check].jsonl`) and manifest. The item list is frozen in `frozen` on the first build (default data/library/hetus/NAME_items.json) and read back after, so a later
    change of the bank or the pools never re-samples a built stage. Returns the eligible count, the number taken, the events, the batch names and the manifest name."""
    out = Path(out or fm.STAGE_DIR)
    frozen = Path(frozen or FROZEN_DIR / f"{name}_items.json")
    if specs is None:
        specs = {s["id"]: s for s in sf.load_specs()}
    if frozen.exists():
        doc = json.loads(frozen.read_text(encoding="utf-8"))
        ids, eligible = doc["events"], doc["eligible"]
    else:
        held = held_for_depth() if held is None else held
        exclude = set(sh.load_answers(out)) if exclude is None else exclude
        eligible = len(stage_eligible(held, specs, exclude))
        ids = stage_ids(held, specs, n, exclude)
        frozen.parent.mkdir(parents=True, exist_ok=True)
        frozen.write_text(json.dumps({"stage": name, "n": n, "eligible": eligible, "events": ids, "rule": "depth-held source-first events, not education (table educ_* or domain education/early_childhood), not a time-use table, wording not fixing both figures, not already matched; id order"}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    index = index if index is not None else sd._statement_index()
    stem = f"{sh.TASK}.v{sh.VERSION}.{name}"
    names = {"main": [], "check": []}
    for k, part in enumerate(split_batches(ids), 1):
        for variant, kind, suffix in ((0, "main", ""), (1, "check", ".check")):
            lines = [json.dumps(sh.hetus_header(), ensure_ascii=False)] + [json.dumps(sh.hetus_task(index[i], variant), ensure_ascii=False) for i in part]
            p = out / f"{stem}.part{k}{suffix}.jsonl"
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
            names[kind].append(p.name)
    man = {"stage": name, "kind": sh.TASK, "version": sh.VERSION, "prompt": f"prompts/{sh.TASK}.v{sh.VERSION}.md", "events": ids, "batches": names,
           "note": f"LI.97 stage after the 10-task pilot (hm1): {len(ids)} depth-held source-first events (eligible {eligible}), batches of about {BATCH} with a check variant (LI.126) for different runners; education left out (P.LI140.9)"}
    (out / f"{stem}.manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"eligible": eligible, "taken": len(ids), "events": ids, "batches": names, "manifest": f"{stem}.manifest.json"}


def build_pilot(n=10, out=None, name=NAME):
    out = Path(out or fm.STAGE_DIR)
    specs = {s["id"]: s for s in sf.load_specs()}
    ids = pilot_ids(held_for_depth(), specs, n, exclude=set(sh.load_answers(out)))
    index = sd._statement_index()
    stem = f"{sh.TASK}.v{sh.VERSION}.{name}"
    names = {"main": [], "check": []}
    for variant, kind, suffix in ((0, "main", ""), (1, "check", ".check")):
        lines = [json.dumps(sh.hetus_header(), ensure_ascii=False)] + [json.dumps(sh.hetus_task(index[i], variant), ensure_ascii=False) for i in ids]
        p = out / f"{stem}.pilot{n}{suffix}.jsonl"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        names[kind].append(p.name)
    man = {"stage": name, "kind": sh.TASK, "version": sh.VERSION, "prompt": f"prompts/{sh.TASK}.v{sh.VERSION}.md", "events": ids, "batches": names,
           "note": "LI.97 pilot of a new kind: 10 depth-held source-first events, stratified (plausible-match tables, then expected non-matches as controls); the lead reviews the answers before a larger stage"}
    (out / f"{stem}.manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"events": ids, "tables": [specs[i]["table"] for i in ids], "batches": names, "manifest": f"{stem}.manifest.json"}


def report():
    specs = sf.load_specs()
    ids = set(held_for_depth())
    matches = sh.event_matches(specs=specs)
    tf = sh.table_first(specs)
    rows = {"held_for_depth": len(ids), "table_first": sum(i in tf for i in ids), "table_first_exact": sum(tf[i][1] == "exact" for i in ids if i in tf),
            "matched_by_runner": sum(i in matches and i not in tf for i in ids)}
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prompt", action="store_true")
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--stage", metavar="NAME")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--n", type=int, default=None)
    ap.add_argument("--check", nargs=2, type=Path, metavar=("BATCH", "ANSWERS"))
    a = ap.parse_args(argv)
    if a.check:
        errs = sh.check(a.check[0].read_text(encoding="utf-8").splitlines(), a.check[1].read_text(encoding="utf-8").splitlines())
        print("\n".join(errs) or "ok")
        raise SystemExit(1 if errs else 0)
    if a.prompt:
        print(build_prompt())
    if a.pilot:
        print(json.dumps(build_pilot(a.n or 10), indent=1))
    if a.stage:
        r = build_stage(a.stage, a.n or 100)
        print(json.dumps({k: v for k, v in r.items() if k != "events"}, indent=1))
    if a.report:
        print(json.dumps(report(), indent=1))
    if not (a.prompt or a.pilot or a.report or a.stage):
        ap.print_help()


if __name__ == "__main__":
    main()
