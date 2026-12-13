#!/usr/bin/env python3
"""Sourced education depth for classes that name no level (P.LI140.9): the runner picks an ISCED level, code reads the figure (`lifeimage/sf_edu.py`).

  python3 tools/edu_level_match.py --prompt              write prompts/edu_level_match.v1.md (the level list is the module's, never hand-copied)
  python3 tools/edu_level_match.py --pilot [--n 10]      write data/batches/library/edu_level_match.v1.el1.pilot10[.check].jsonl and the manifest (LI.97: 10 tasks, the main batch and its check variant go to
                                                         different runners): the depth-held education events whose class names no level, the five early childhood enrolment classes (a level the runner
                                                         names, expected) then the five teacher classes (a post, not a programme: expected `none`, the negative controls)
  python3 tools/edu_level_match.py --report              the education events held for depth, by what code reads from the class itself and what waits for a runner
  python3 tools/edu_level_match.py --check BATCH ANSWERS validate answers (prints ok or one error per line)

Runners see the statement and focus only: no figure, no duration, no url, no domain. Batch files are gitignored: `git add -f`."""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from lifeimage import final_match as fm  # noqa: E402
from lifeimage import sf_depth as sd  # noqa: E402
from lifeimage import sf_edu as se  # noqa: E402
from lifeimage import source_first as sf  # noqa: E402

NAME = "el1"
PROMPT = ROOT / "prompts" / f"edu_level_match.v{se.VERSION}.md"
POSITIVE = ["educ_uoe_enrp02"]   # early childhood enrolment by age: the level is named by what the statement says (nursery, pre-primary)
NEGATIVE = ["educ_uoe_perp01"]   # teachers by level: a teaching post, not a programme; expected none

TEXT = """# Task: edu_level_match (which level of education is this event), version 1

You read one statement about one person and say which level of education (ISCED 2011) the programme in the event is, if any. Each task gives `input.statement` (one event about one person) and `input.focus` (how the statement names the person). Use only these instructions and the task. You are classifying: you write no number of years, months, credits or people, and no confidence.

## What to answer

- `level`: the code of the one level below that the event's programme is (copied exactly, for example `ED0`), or `null`.
- `fit`: `exact` when the event is an ordinary part of exactly that level's programme, `broader` when the level also covers quite different things or the event is only a small part of it. Null when `level` is null.
- `reason`: one line in words saying what in the statement decided it. No digits, no percent sign, no url, no source name, no length of time.
- The verdict is `matched` (level and fit given) or `none` (both null).

## Rules

- Answer a level only when the event is being enrolled in, following or completing a programme of that level. Working at an education institution (teaching, administering, cleaning), a one-off course that is not a programme, and anything outside formal education is `none`: a teaching post is not a programme.
- A child in a nursery or pre-primary group is early childhood education; the level follows the programme the person is in, never the person's age alone.
- You are never shown any figure for a level and must not use one from memory. Choose by meaning alone.
- Judge each task on its own card: no bulk script, no reuse of an earlier answer, no looking at other tasks' answers. The check variant (variant 1) is the same task answered independently; the two must name the same level or no figure is read.

## The levels (code, label)

{levels}

## Answer

The answer line keeps the usual keys and adds `"level"` (a code above or `null`) and `"fit"` (`exact`, `broader` or `null`), with the verdict `matched` or `none` and a one-line `reason`.

## Worked examples

Statement: "Dropped Lila at the pre-primary room at eight and she stayed until the afternoon." Answer: verdict `matched`; level `ED0`; fit `exact`; reason "a young child in a pre-primary group".

Statement: "Taught the same maths lesson to three classes at the secondary school today." Answer: verdict `none`; level null; fit null; reason "teaching is a post, not a programme the person follows".
"""


def prompt_level_label(code):
    return re.sub(r"\b(secondary|tertiary) education\b", r"\1 level", se.level_labels()[code], flags=re.I)


def build_prompt():
    PROMPT.write_text(TEXT.format(levels="\n".join(f"- `{c}`: {prompt_level_label(c)}" for c in se.LEVEL_CODES)), encoding="utf-8")
    return PROMPT


def held_for_depth():
    from source_depth import held_for_depth as h  # noqa: PLC0415
    return h()


def pilot_ids(ids, specs, n=10, exclude=()):
    """The depth-held events of classes that name no level, positives first then controls, the first by id of each table (up to half of n from the first); events already answered are left out."""
    pool = [i for i in ids if i in specs and i not in exclude]
    half = n // 2
    out = []
    for tables, k in ((POSITIVE, half), (NEGATIVE, n - half)):
        out += [i for i in pool if specs[i]["table"] in tables and i not in out][:k]
    return sorted(out)


def build_pilot(n=10, out=None, name=NAME):
    out = Path(out or fm.STAGE_DIR)
    specs = {s["id"]: s for s in sf.load_specs()}
    ids = pilot_ids(held_for_depth(), specs, n, exclude=set(se.load_answers(out)))
    index = sd._statement_index()
    stem = f"{se.TASK}.v{se.VERSION}.{name}"
    names = {"main": [], "check": []}
    for variant, kind, suffix in ((0, "main", ""), (1, "check", ".check")):
        lines = [json.dumps(se.edu_header(), ensure_ascii=False)] + [json.dumps(se.edu_task(index[i], variant), ensure_ascii=False) for i in ids]
        p = out / f"{stem}.pilot{n}{suffix}.jsonl"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        names[kind].append(p.name)
    man = {"stage": name, "kind": se.TASK, "version": se.VERSION, "prompt": f"prompts/{se.TASK}.v{se.VERSION}.md", "events": ids, "batches": names,
           "note": "LI.97 pilot of a new kind: 10 depth-held education events of classes that name no level (5 early childhood enrolment classes expected to match, 5 teacher classes expected none); the lead reviews the answers before a larger stage"}
    (out / f"{stem}.manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"events": ids, "tables": [specs[i]["table"] for i in ids], "batches": names, "manifest": f"{stem}.manifest.json"}


def report():
    specs = {s["id"]: s for s in sf.load_specs()}
    held = [i for i in held_for_depth() if i in specs and specs[i]["table"].startswith("educ")]
    depths, why = se.event_depths(list(specs.values()))
    by_table = collections.Counter(specs[i]["table"] for i in held)
    return {"education_held_for_depth": len(held), "by_table": dict(by_table), "read_from_the_class_by_code": sum(i in depths for i in held),
            "waits_for_a_runner_level": sum(i not in depths for i in held), "classes_that_could_not_be_read": why}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prompt", action="store_true")
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--check", nargs=2, type=Path, metavar=("BATCH", "ANSWERS"))
    a = ap.parse_args(argv)
    if a.check:
        errs = se.check(a.check[0].read_text(encoding="utf-8").splitlines(), a.check[1].read_text(encoding="utf-8").splitlines())
        print("\n".join(errs) or "ok")
        raise SystemExit(1 if errs else 0)
    if a.prompt:
        print(build_prompt())
    if a.pilot:
        print(json.dumps(build_pilot(a.n), indent=1))
    if a.report:
        print(json.dumps(report(), indent=1))
    if not (a.prompt or a.pilot or a.report):
        ap.print_help()


if __name__ == "__main__":
    main()
