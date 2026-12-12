#!/usr/bin/env python3
"""The source-first round (LI.137, LI.64): audit the cached tables against the bank, build specs, drafting batches and the dispatch manifest.

  python3 tools/source_first.py --audit                 write data/library/li130/source_first_audit.json and print the counts (classes by field and table: used, held back, unused usable, excluded)
  python3 tools/source_first.py --specs                 write data/library/li130/source_first_specs.jsonl: a spec per unused usable class (share computed from the cube, snippet, locator, retrieval date, denominator)
  python3 tools/source_first.py --batches               write data/batches/library/source_statement.v1.sf1.{pilot10,s100.partN,s500.partN}.jsonl (the drafting kind, tasks of about 25) and the dispatch manifest
  python3 tools/source_first.py --check BATCH ANSWERS   validate drafting answers (prints ok or one error per line)
  python3 tools/source_first.py --events                join the answered drafting batches to the specs: writes data/library/li130/source_first_events.jsonl and blind.v12.sf1.partN.jsonl
  python3 tools/source_first.py --final-match           build final_match.v3.sf1.partN[.check].jsonl once every event has a blind answer (blocked, writing nothing, until then)
  python3 tools/source_first.py --report                the arithmetic: usable classes, the expected bank yield at stage 6's admission rate, and the gap to 500

Runners never see data/gold/ or label_match.py, a rate, a url or a domain. Batch files are gitignored: `git add -f`."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lifeimage import source_first as sf  # noqa: E402

STAGE6_ADMISSION = 61 / 100  # stage 6: 65 of 106 admitted (LI.132 review)
TARGET = 500
EVENTS = sf.LI130 / "source_first_events.jsonl"
DISPATCH = sf.BATCHES / "source_first.dispatch.json"
FIRST_SET_STAGE7 = ("final_match.v3.stage7.jsonl", "final_match.v3.stage7.check.jsonl")


def _count(path):
    return sum(1 for l in Path(path).read_text(encoding="utf-8").splitlines()[1:] if l.strip())


def dispatch(done):
    """The manifest one dispatcher follows: the first set (the 8 stage-7 tasks with their check variant, and the 10-task pilot of the new drafting kind), then the later phases, each gated."""
    first = [{"name": n, "kind": "final_match", "tasks": _count(sf.BATCHES / n), "note": "stage 7: the 8 sourced candidate events (LI.137)"} for n in FIRST_SET_STAGE7]
    pilot = f"{sf.TASK}.v{sf.VERSION}.{sf.ROUND}.pilot10.jsonl"
    first.append({"name": pilot, "kind": sf.TASK, "tasks": done[pilot], "note": "LI.97: a new kind starts with about 10 tasks; the lead reviews the 10 statements before the next stage"})
    later = [
        {"phase": "s100", "after": "lead review of the pilot10 answers (a statement that drifts from its class text is a prompt defect)", "batches": [{"name": n, "tasks": c} for n, c in done.items() if ".s100." in n]},
        {"phase": "s500", "after": "lead review of s100", "batches": [{"name": n, "tasks": c} for n, c in done.items() if ".s500." in n]},
        {"phase": "blind", "after": "python3 tools/source_first.py --events (validates the drafts, writes blind.v12.sf1.partN.jsonl); run them, then python3 tools/source_first.py --final-match"},
        {"phase": "final_match", "after": "every sf1 event has a blind answer: final_match.v3.sf1.partN[.check].jsonl, ingested with tools/final_match_ingest.py like stage 7"}]
    return {"purpose": "one Haiku dispatcher session runs the first set (stage 7 and the pilot) following .claude/agents/lifeimage-dispatcher.md; later phases wait on the lead (LI.97, LI.122)",
            "runner_rules": "runners are never shown data/gold/ or label_match.py; each batch is about 25 tasks or fewer", "first_set": first, "later_phases": later,
            "answers": "each runner writes <batch>.answers.jsonl beside its batch; check with python3 tools/source_first.py --check (source_statement) or the usual final-match check"}


def report():
    a = sf.audit()
    n = a["unused_usable"]
    bank = len(sf._jl(sf.BANK))
    exp = round(n * STAGE6_ADMISSION)
    print(json.dumps({k: v for k, v in a.items() if k in ("classes", "used", "held_back", "unused_usable", "excluded", "priority_fields_unused_usable", "held_back_tables")}, indent=1))
    print(f"bank entries now {bank}; usable new classes {n}; expected new entries at the stage-6 admission rate {STAGE6_ADMISSION:.0%}: {exp}; bank after this round about {bank + exp}; gap to {TARGET}: {max(0, TARGET - bank - exp)}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--specs", action="store_true")
    ap.add_argument("--batches", action="store_true")
    ap.add_argument("--check", nargs=2, type=Path, metavar=("BATCH", "ANSWERS"))
    ap.add_argument("--events", action="store_true")
    ap.add_argument("--final-match", action="store_true")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args(argv)
    if a.audit:
        au = sf.audit()
        sf.AUDIT.write_text(json.dumps(au, indent=1, ensure_ascii=False, sort_keys=False) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in au.items() if k not in ("excluded_rows", "used_rows", "by_table")}, indent=1))
    if a.specs:
        specs = sf.build_specs()
        sf.write_specs(specs)
        print(f"{len(specs)} specs -> {sf.SPECS.name}")
    if a.batches:
        specs = sf.load_specs()
        done = sf.write_draft_batches(specs)
        DISPATCH.write_text(json.dumps(dispatch(done), indent=1) + "\n", encoding="utf-8")
        print(json.dumps(done, indent=1))
    if a.check:
        errs = sf.check_drafts(a.check[0].read_text(encoding="utf-8").splitlines(), a.check[1].read_text(encoding="utf-8").splitlines())
        print("\n".join(errs) or "ok")
        raise SystemExit(1 if errs else 0)
    if a.events:
        specs = {s["id"]: s for s in sf.load_specs()}
        pairs = [(b, b.with_name(b.stem + ".answers.jsonl")) for b in sorted(sf.BATCHES.glob(f"{sf.TASK}.v{sf.VERSION}.{sf.ROUND}.*.jsonl")) if not b.name.endswith(".answers.jsonl")]
        pairs = [(b, an) for b, an in pairs if an.exists()]
        drafts = sf.load_drafts(pairs)
        events = sf.events_from_drafts([specs[i] for i in sorted(drafts)], drafts)
        EVENTS.write_text("".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in events), encoding="utf-8")
        print(f"{len(events)} events of {len(specs)} specs; blind batches:", sf.write_blind_batches(events))
    if getattr(a, "final_match"):
        r = sf.build_final_match(sf._jl(EVENTS))
        print(json.dumps(r, indent=1))
        if "blocked" in r:
            raise SystemExit(2)
    if a.report:
        report()
    if not any(vars(a).values()):
        ap.print_help()


if __name__ == "__main__":
    main()
