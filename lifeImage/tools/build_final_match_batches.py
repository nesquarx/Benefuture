"""LI.122 final-match stage batches: Haiku runner batches (about 25 tasks each) and their check-variant batches, plus a manifest.

  python3 tools/build_final_match_batches.py --stage stage1 --n 10                      10 events from the 54 (LI.119), spanning sectors
  python3 tools/build_final_match_batches.py --stage cand1 --n 25 --source candidates   the second input set: below-floor bank candidates (v3 text and prevalence are their notes)

Writes data/batches/library/final_match.v1.<stage>[.partN][.check].jsonl and final_match.v1.<stage>.manifest.json (the selected ids, their sectors, and the exact validate and ingest commands).
The batches carry the rarity research notes (the final matcher is the only step that reads them) and never the generator's `intended_domains`. Run nothing here: a stage runs only on the lead's go.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lifeimage import bank_v4 as b  # noqa: E402
from lifeimage import final_match as fm  # noqa: E402


def candidate_entries():
    seen, out = set(), []
    for c in b.load(b.CANDIDATES):
        if c["field"] == "entry" and c["id"] not in seen:
            seen.add(c["id"])
            out.append(c["value"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--version", type=int, default=fm.NEXT_STAGE_VERSION, help="prompt version (default: the next-stage version; stages built on 2 stay on 2)")
    ap.add_argument("--source", choices=("events", "candidates"), default="events")
    ap.add_argument("--events", default=str(fm.EVENTS), help="events jsonl path")
    ap.add_argument("--blind-batch", default=str(fm.BLIND_BATCH), help="blind v12 batch jsonl path")
    ap.add_argument("--blind-answers", default=str(fm.BLIND_ANSWERS), help="blind v12 answers jsonl path")
    ap.add_argument("--out", default=str(fm.STAGE_DIR))
    ap.add_argument("--exclude", nargs="*", default=[], help="stage manifests whose events are left out (events already matched)")
    ap.add_argument("--rematch", nargs="*", default=[], help="event ids kept in the pool although an excluded manifest names them (re-matched on revised notes)")
    ap.add_argument("--only", nargs="*", default=None, help="event ids: the pool is restricted to them (an id missing from the events is an error)")
    a = ap.parse_args(argv)
    builder = fm.Builder(version=a.version)
    if a.source == "events":
        pool = [fm.source_from_event(e) for e in fm.load_events(a.events)]
        blind = fm.load_blind(a.blind_batch, a.blind_answers)
    else:
        pool = [fm.source_from_entry(e) for e in candidate_entries()]
        blind = {}
    used = {e["id"] for m in a.exclude for e in json.loads(Path(m).read_text())["events"]} - set(a.rematch)
    pool = [s for s in pool if s["id"] not in used]
    if a.only is not None:
        missing = sorted(set(a.only) - {s["id"] for s in pool})
        if missing:
            sys.exit(f"--only names ids not in the pool: {missing}")
        pool = [s for s in pool if s["id"] in set(a.only)]
    chosen = fm.select_stage(pool, builder, a.n)
    paths = fm.write_stage(chosen, blind, builder, a.stage, a.out, version=a.version)
    def rel(p):
        try:
            return str(Path(p).resolve().relative_to(fm.ROOT))
        except ValueError:  # a scratch output directory outside the project
            return str(Path(p).resolve())
    tools = "python3 tools/final_match_ingest.py"
    man = {"stage": a.stage, "source": a.source, "model": fm.MODEL, "prompt": f"prompts/final_match.v{a.version}.md", "version": a.version,
           "events": [{"id": s["id"], "sector": builder.sector_of(s["intended_domains"][0]["id"]) if s["intended_domains"] else "unplaced"} for s in chosen],
           "batches": {"main": [rel(p) for p in paths["main"]], "check": [rel(p) for p in paths["check"]]},
           "validate": [f"cd lifeImage && python -c \"import sys; from lifeimage.validate import validate_answers as v; b=open(sys.argv[1]).read().splitlines(); a=open(sys.argv[2]).read().splitlines(); "
                        f"e=v(b,a); print('\\n'.join(e) or 'ok')\" {rel(p)} {rel(p)[:-len('.jsonl')]}.answers.jsonl" for p in paths["main"] + paths["check"]],
           "ingest": f"cd lifeImage && {tools} --stage {a.stage} --version {a.version} --source {a.source}            # dry run: prints the report, writes nothing\n"
                     f"cd lifeImage && {tools} --stage {a.stage} --version {a.version} --source {a.source} --write    # writes the bank, candidates, proposals and the stage report",
           "report": f"cd lifeImage && python3 tools/final_match_report.py --stage {a.stage} --version {a.version} --source {a.source}"}
    (Path(a.out) / f"{fm.TASK}.v{a.version}.{a.stage}.manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"tasks": len(chosen), "main": man["batches"]["main"], "check": man["batches"]["check"], "sectors": len({e["sector"] for e in man["events"]})}))


if __name__ == "__main__":
    main()
