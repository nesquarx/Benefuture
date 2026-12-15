"""LI.122 ingest of a final-match stage: validates the answers beside the batches, builds v4 records, admits by the floor `bank.admit_confidence` (LI.121), logs proposals.

  python3 tools/final_match_ingest.py --stage stage1                 dry run: prints the stage report, writes nothing
  python3 tools/final_match_ingest.py --stage stage1 --write         writes:
      admitted entry-born records   -> data/library/event_types_v4_events.jsonl   (events: no frequency or duration, so never depth-complete)
      admitted full entries         -> data/library/event_types_v4.jsonl          (the second input set; replaced by id)
      below-floor fields / entries  -> data/library/bank_v4_candidates.jsonl      (replaced by id and field; reasons kept)
      new_domains, promotions       -> data/library/domain_proposals.jsonl        (a log; never the canonical domain files)
      the stage report              -> data/library/final_match_<stage>_report.json
  python3 tools/final_match_ingest.py --all --write                  rebuilds the whole bank (same files): replays every stage that has a manifest and answers, of every prompt version, in the global stage order (`fm.stage_order`: stage number, then version, then name; v1 and v2 stages, then v3 stage 7, then the source-first rounds);
      an event matched in several stages keeps the latest stage's answer (entry, candidates, proposals); review actions apply once, to the merged result; one report per stage.
      Deterministic: a rerun gives identical bytes. Rules added later reach every stage's entries through it.

A single-stage `--write` refuses when a later stage of the same version holds any of its events (it would overwrite that stage's answer): use `--all --write`. Dry runs are unrestricted.
Degraded substitutions are printed loudly, once per kind.
"""
import argparse
import json
import re
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_match_report import stage_report  # noqa: E402
from lifeimage import bank_v4 as b  # noqa: E402
from lifeimage import final_match as fm  # noqa: E402


def _manifests(version=None):
    """The batch manifests (of the prompt versions up to `version`, or all), as dicts {version, order, stage, source}, in replay order. The order rule (`fm.stage_order`): the stage's global number
    (the manifest's `order`, else read from its name: `stage<N>` is N, `stage6r` is 6, `sf<K>` is 7 + K), then the prompt version, then the name. Later stages re-match earlier stages' events whatever
    the prompt version, so v1 and v2 stages replay first, then v3 stage 7, then the source-first rounds."""
    found = []
    for p in fm.STAGE_DIR.glob(f"{fm.TASK}.v*.*.manifest.json"):
        v = int(re.search(r"\.v(\d+)\.", p.name).group(1))
        if version is None or v <= version:
            m = json.loads(p.read_text(encoding="utf-8"))
            found.append({"version": v, "order": int(m["order"]) if "order" in m else fm.stage_order(m["stage"]), "stage": m["stage"], "source": m.get("source", "events")})
    return sorted(found, key=lambda x: (x["order"], x["version"], x["stage"]))


def stages_of(version):
    """[(stage name, source kind)] of the manifests up to `version`, in replay order."""
    return [(x["stage"], x["source"]) for x in _manifests(version)]


def latest_version():
    return max((x["version"] for x in _manifests()), default=fm.VERSION)


def _replace(path, rows, key, drop=()):
    """Rewrites `path`: its rows whose key is in `drop` or among the new rows leave, the new rows follow the rest."""
    old = b.load(path) if Path(path).exists() else []
    new = {key(r) for r in rows}
    Path(path).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in [r for r in old if key(r) not in new and key(r) not in drop] + rows), encoding="utf-8")


def _load(path):
    return b.load(path) if Path(path).exists() else []


def _write(res, reps, version, ids, builder):
    """Writes `res`, the whole verdict on the events `ids`: their old rows (entry, held entry, field candidates) leave the bank files and the candidates first, then the result's rows enter."""
    ev_rows = [e for e in res.admitted if "placeholders" not in e]
    full = [e for e in res.admitted if "placeholders" in e]
    for path, rows in ((fm.EVENTS_V4, ev_rows), (b.V4, full)):
        if rows or Path(path).exists():
            _replace(path, rows, lambda r: r["task_id"], {r["task_id"] for r in _load(path) if r["task_id"] in ids})
    _replace(b.CANDIDATES, res.candidates, lambda r: (r["id"], r["field"]), {(r["id"], r["field"]) for r in _load(b.CANDIDATES) if r["id"] in ids})
    fm.append_proposals(fm.PROPOSALS, res.proposals, builder.cards)
    if res.review_lapsed or version > 1:  # the loud list of review actions a later stage's re-match superseded (never applied to the new match)
        (fm.ROOT / "data" / "library" / f"final_match_v{version}_review_lapsed.json").write_text(json.dumps(res.review_lapsed, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for old in (fm.ROOT / "data" / "library").glob("final_match_v*_review_lapsed.json"):  # one lapsed list per rebuild: an older version's file is stale
        if old.name != f"final_match_v{version}_review_lapsed.json":
            old.unlink()
    for (v, stage), rep in reps.items():
        out = fm.ROOT / "data" / "library" / (f"final_match_{stage}_report.json" if v == 1 else f"final_match_v{v}_{stage}_report.json")
        out.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _rerun_holds(mains, rerun_answered):
    """Holds for the events whose stage 6 answer was given on a wrong input (`fm.RERUN_IDS`) until a later `stage6r` answer replaces it: the void answer never enters the bank. A hold carries no stage, so
    it never lapses by itself; the rerun's answer makes the event's latest match stage6r, and the hold is then not issued."""
    if not fm.RERUN_IDS.exists():
        return []
    why = json.loads(fm.RERUN_IDS.read_text(encoding="utf-8"))
    return [{"id": i, "action": "hold", "reason": f"stage 6 answer void, awaiting the stage6r rerun: {r}", "reviewer": "lead", "review": "data/library/li119/stage6_rerun_ids.json"}
            for i, r in why.items() if i in mains and i not in rerun_answered]


def rebuild(version, builder, write=False):
    """Replays every stage with answers, of the prompt versions up to `version`, in the global stage order (`_manifests`). An event matched in several stages keeps the latest stage's main and check
    answers, so its candidates and proposals are that stage's alone, whatever its prompt version; the review actions apply once, to the merged result (an action reviewed one stage's match and lapses,
    loudly, when a later stage re-matched the event: LI.132). Returns (result, {(version, stage): that stage's own report})."""
    sources, mains, checks, reps, matched, rerun_answered = {}, {}, {}, {}, {}, set()
    for x in _manifests(version):
        stage, v = x["stage"], x["version"]
        s, m, c, _, rep = stage_report(stage, x["source"], builder, v)
        if not m:
            continue
        reps[(v, stage)] = rep
        for e in s:
            if e["id"] in m or e["id"] not in sources:
                sources[e["id"]] = e
        for i in m:
            mains[i] = m[i]
            matched[i] = x["order"]
            if stage.endswith("r"):  # stage6r: the rerun of stage 6 events whose input was wrong
                rerun_answered.add(i)
            checks.pop(i, None)
            if i in c:
                checks[i] = c[i]
    actions = fm.load_review_actions() + _rerun_holds(mains, rerun_answered)
    res = fm.ingest(list(sources.values()), mains, checks, parents_of=builder.fine_parents, actions=actions, matched_stage=matched)
    if write:
        _write(res, reps, version, set(sources), builder)
    return res, reps


def _warn_degraded(res):
    for kind in dict.fromkeys(d["mechanism"] for d in res.degraded):
        warnings.warn(f"DEGRADED {kind}: " + "; ".join(d["reason"] for d in res.degraded if d["mechanism"] == kind)[:300])


def _later_holders(stage, mine, version):
    """The later stages (in replay order, of any prompt version) that hold an answer for any of the events `mine`."""
    plan = _manifests()
    at = next((i for i, x in enumerate(plan) if x["stage"] == stage and x["version"] == version), None)
    out = []
    for x in plan[at + 1:] if at is not None else []:
        s, m, _ = fm.load_stage(x["stage"], version=x["version"], events=None if x["source"] in ("events", "candidates") else fm.load_events(fm.EVENT_SOURCES[x["source"]]))
        if mine & {e["id"] for e in s if e["id"] in m}:
            out.append(x["stage"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--stage")
    g.add_argument("--all", action="store_true", help="rebuild the whole bank from every stage's answers, in stage order")
    ap.add_argument("--source", choices=("events", "candidates", "candidate_events", "source_first"), default="events")
    ap.add_argument("--version", type=int, default=None, help="prompt version (default: the next-stage version with --stage; with --all, replays every version up to it, default the latest with manifests)")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    version = a.version if a.version is not None else (latest_version() if a.all else fm.NEXT_STAGE_VERSION)
    builder = fm.Builder(version=version)
    if a.all:
        res, reps = rebuild(version, builder, a.write)
        _warn_degraded(res)
        print(json.dumps({f"v{v}.{st}": r for (v, st), r in reps.items()}, indent=1, ensure_ascii=False))
        return
    sources, mains, checks, res, rep = stage_report(a.stage, a.source, builder, version)
    _warn_degraded(res)
    if a.write:
        mine = {s["id"] for s in sources if s["id"] in mains}
        later = _later_holders(a.stage, mine, version)
        if later:
            sys.exit(f"refusing to write {a.stage}: later stage(s) {', '.join(later)} hold some of its events, and a single-stage write would overwrite their answers. Run `--all --write` to replay every stage in order.")
        _write(res, {(version, a.stage): rep}, version, mine, builder)
    print(json.dumps(rep, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
