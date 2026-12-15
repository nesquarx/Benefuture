"""The fine-domain audit (LI.84, task LI5a). No model is run by this tool; the batches it writes go to runners (`prompts/RUNNER.md`).

Usage (from the repository root):
  python3 lifeImage/tools/fine_audit.py run [--no-write]
      audits `data/fine/fine_v0.jsonl` (rules in `lifeimage/fine/audit.py`), writes `data/fine/audit_v1.json`, `audit_v1.md` (counts against the pre-registered predictions in
      `audit_v1_predictions.md`), the proposed `fine_v2_draft.jsonl` and `fine_v1_to_v2_migration.json`, and the `fine_audit.v1` batches (25 tasks each) to the gitignored
      `data/batches/` and a copy with the manifest to `data/answers/fine_audit_v1/inputs/`. v0 is never changed.
  python3 lifeImage/tools/fine_audit.py ingest [--answers-dir DIR]
      validates the answers of the batches (`*.part*.answers.jsonl` in DIR, default `data/batches`), applies the verdicts to the draft and writes `fine_v2_reviewed.jsonl`,
      `fine_v1_to_v2_migration_reviewed.json` and `audit_v1_ingest.json` (the check-sample agreement and the recall-probe rate beside the decisions).
"""
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lifeimage.fine import audit as au  # noqa: E402
from lifeimage.fine import audit_draft as ad  # noqa: E402
from lifeimage.fine import audit_tasks as at  # noqa: E402
from lifeimage.governed import GOVERNED  # noqa: E402

FINE = ROOT / "data" / "fine"
BATCHES = ROOT / "data" / "batches"
INPUTS = ROOT / "data" / "answers" / "fine_audit_v1" / "inputs"
RERUN_MARK = "## Re-run on mapped support"
GOVERNED_KEYS = [k for k in sorted(GOVERNED) if k.startswith("fineaudit.")]

# the pre-registered predictions (`data/fine/audit_v1_predictions.md`): key, label, predicted, low, high
PREDICTIONS = [
    ("historical", "flagged historical", 35, 15, 80),
    ("fictional", "flagged fictional or mythical", 30, 10, 70),
    ("honorific", "flagged honorific, title or award", 45, 25, 80),
    ("meta", "flagged meta (template, Wikimedia, abstract classes)", 40, 20, 90),
    ("class_any", "distinct domains with a class flag", 150, 90, 260),
    ("class_prune", "of these, prune severity (no event support)", 120, 70, 220),
    ("no_support", "domains with no event support", 1200, 1000, 1400),
    ("unparented", "unparented (overlap-only) domains", 99, 99, 99),
    ("resolved", "unparented resolved mechanically", 40, 20, 70),
    ("borderline_parent", "unparented needing review", 59, 29, 79),
    ("name_case", "naming deviations from sentence case", 1080, 900, 1300),
    ("name_struct", "structural naming deviations", 130, 60, 250),
    ("dup_pairs", "near-duplicate fine pairs", 40, 15, 100),
    ("gran_outliers", "granularity outlier parents (high or single child)", 45, 20, 90),
    ("sector_only", "fine domains under a sector only", 90, 40, 160),
]


def measure(audit):
    d = audit["domains"]

    def has(x, rule_prefix):
        return any(f["rule"].startswith(rule_prefix) for f in x["flags"])
    cls = lambda x, names: any(c in x["classes"] for c in names)
    class_any = [x for x in d.values() if x["classes"]]
    unp = [x for x in d.values() if has(x, "parent.unparented")]
    g = audit["granularity"]
    return {
        "historical": sum(cls(x, ["historical"]) for x in d.values()),
        "fictional": sum(cls(x, ["fictional"]) for x in d.values()),
        "honorific": sum(cls(x, ["honorific", "title"]) for x in d.values()),
        "meta": sum(cls(x, ["meta"]) for x in d.values()),
        "irrelevant": sum(cls(x, ["irrelevant"]) for x in d.values()),
        "class_any": len(class_any),
        "class_prune": sum(x["verdict"] == "prune" for x in class_any),
        "no_support": sum(x["support"] == 0 for x in d.values()),
        "unparented": len(unp),
        "resolved": sum(x["resolution"] is not None for x in unp),
        "borderline_parent": sum(x["resolution"] is None and x["verdict"] != "prune" for x in unp),
        "unparented_pruned": sum(x["verdict"] == "prune" for x in unp),
        "name_case": sum(has(x, "name.case") for x in d.values()),
        "name_struct": sum(any(f["rule"] in ("name.inversion", "name.paren", "name.abbrev", "name.long") for f in x["flags"]) for x in d.values()),
        "dup_pairs": len(audit["duplicates"]["fine_pairs"]),
        "dup_pairs_identical": sum(p["identical"] for p in audit["duplicates"]["fine_pairs"]),
        "restates_coarse": len(audit["duplicates"]["restates_coarse"]),
        "gran_outliers": len(g["high"]) + len(g["single"]),
        "gran_high": len(g["high"]),
        "gran_single": len(g["single"]),
        "sector_only": sum(has(x, "parent.sector_only") for x in d.values()),
        "sector_only_resolved": sum(has(x, "parent.sector_only") and x["resolution"] is not None for x in d.values()),
        "verdicts": dict(sorted(Counter(x["verdict"] for x in d.values()).items())),
        "coarse_merge_proposals": len(audit["coarse_merge_proposals"]),
    }


def judge(measured, lo, hi):
    if lo <= measured <= hi:
        return "in range"
    gap = lo / measured if measured < lo else measured / hi if hi else 99
    return "near (within x1.5)" if measured and gap <= 1.5 else "miss"


def report_md(counts, calib, audit, tasks, rows, draft):
    lines = ["# Fine audit v1: result (LI.84, task LI5a)", "",
             "Rules: `lifeimage/fine/audit.py`; predictions written first in `audit_v1_predictions.md`; tool `tools/fine_audit.py run`. v0 (`fine_v0.jsonl`, 1,634 domains) is unchanged; the draft is `fine_v2_draft.jsonl` with `fine_v1_to_v2_migration.json`.",
             "", "## Predictions against measurements", "", "| Quantity | Predicted (range) | Measured | Verdict |", "|---|---|---|---|"]
    verdicts = Counter()
    for key, label, pred, lo, hi in PREDICTIONS:
        v = judge(counts[key], lo, hi)
        verdicts[v.split(" ")[0]] += 1
        lines.append(f"| {label} | {pred} ({lo} to {hi}) | {counts[key]:,} | {v} |")
    lines += ["", f"Tally: {verdicts['in']} in range, {verdicts['near']} near, {verdicts['miss']} miss, of {len(PREDICTIONS)}.", ""]
    misses = [(label, counts[key], pred) for key, label, pred, lo, hi in PREDICTIONS if judge(counts[key], lo, hi) == "miss"]
    if misses:
        lines += ["Lessons from the misses: " + "; ".join(f"{l} ({m:,} against {p:,})" for l, m, p in misses) + ". "
                  "The data held far fewer historical, fictional and title domains than expected: the pool's Wikidata classes are mostly modern concepts, and the noise is of other kinds "
                  "(record classes such as awards and works, science objects, weakly placed concepts), which the rules catch only in part. The recall probe in the batches measures what they miss.", ""]
    lines += ["## What the draft does", "",
              f"- Verdicts over the {sum(counts['verdicts'].values()):,} v0 domains: " + ", ".join(f"{k} {v}" for k, v in counts["verdicts"].items()) + " (`merge` is a mechanical identical-name merge; `review` goes to the runners).",
              f"- Migration rows: " + ", ".join(f"{k} {v}" for k, v in sorted(Counter(r['action'] for r in rows).items())) + f"; {sum(r['status'] == 'pending_review' for r in rows)} of the kept domains await a runner verdict. The draft holds {len(draft):,} domains.",
              f"- Parents: {counts['unparented']} unparented, of which {counts['resolved']} resolved mechanically and {counts['unparented_pruned']} pruned by a class rule; {counts['sector_only']} under a sector only, of which {counts['sector_only_resolved']} resolved. "
              f"Hold-out of the same evidence on the parented domains with the placement hidden: precision {calib['precision']} at coverage {calib['coverage']} ({calib['resolved']} of {calib['n']} resolved, {calib['correct']} correct), at the governed thresholds.",
              f"- Granularity: {audit['granularity']['median']} median fine children per coarse field (Q1 {audit['granularity']['q1']}, Q3 {audit['granularity']['q3']}, fence {audit['granularity']['fence']}); {counts['gran_high']} crowded fields, {counts['gran_single']} with one child. Per-sector means in `audit_v1.json` (`granularity.sectors`).",
              f"- Duplicates: {counts['dup_pairs']} near-duplicate fine pairs ({counts['dup_pairs_identical']} identical word sets, merged), {counts['restates_coarse']} fine domains restating a coarse field; {counts['coarse_merge_proposals']} coarse duplicate candidates (the weak-association scrutiny list) as merge proposals, none applied.",
              f"- Naming: {counts['name_case']:,} labels not in sentence case (proposed `label` in the draft; the v0 label stays as an alias when it differs by more than case), {counts['name_struct']} with a structural deviation (comma inversion, parenthetical, abbreviation, over {au.governed('fineaudit.max_label_words')} words) recorded in `audit_v1.json` (`naming`) and not rewritten. Ids are unchanged (they are order-free slugs by design).",
              "", "## Batches", "",
              f"{len(tasks)} tasks in {-(-len(tasks) // at.MAX_TASKS)} batches (`fine_audit.v1.part<n>.jsonl`, 25 tasks each, prompt `prompts/fine_audit.v1.md`): " + ", ".join(f"{k} {v}" for k, v in sorted(Counter(f"{t['_meta']['role']}/{t['_meta']['question']}" for t in tasks).items())) + ". "
              "The check sample (`check`) and the recall probe (`probe`) are mixed into the same batches; `data/answers/fine_audit_v1/inputs/fine_audit.v1.manifest.json` records each task's role for `ingest`.",
              "", "## Governed thresholds added (`lifeimage/governed.py`)", ""]
    lines += [f"- `{k}` = {GOVERNED[k]['default']}" for k in GOVERNED_KEYS]
    lines += ["", "## Class flags by rule", ""]
    rc = Counter(f["rule"] for x in audit["domains"].values() for f in x["flags"] if f["rule"].startswith(("cls.", "dup.", "parent.")))
    lines += [f"- `{r}`: {n}" for r, n in sorted(rc.items())]
    lines += ["", "Review of the keyword rules by a hand sample is the job of the check sample and the probe; `cls.fictional.fiction` caught `f.witchcraft` (a belief, arguably real), which is the kind of error the runner is there to catch.", ""]
    return "\n".join(lines) + "\n"


def run(write=True):
    cards = au.load_cards()
    coarse = au.load_coarse()
    sup, pairs = au.load_support()
    audit = au.run_audit(cards, coarse, sup, pairs)
    calib = au.calibrate_parent(cards, coarse, pairs)
    counts = measure(audit)
    draft, rows = ad.apply_audit(cards, audit)
    problems = ad.graph_problems(draft, rows, coarse)
    if problems:
        sys.exit("draft problems: " + "; ".join(problems[:5]))
    tasks = at.build_tasks(cards, coarse, audit, sup)
    parts, manifest = at.build_batches(tasks)
    slim = {i: {k: v for k, v in x.items() if k != "flags"} | {"flags": [f for f in x["flags"] if f["severity"] != "info"],
                                                              "info": sorted(f["rule"] for f in x["flags"] if f["severity"] == "info")}
            for i, x in audit["domains"].items() if any(f["severity"] != "info" for f in x["flags"])}
    naming = [{"id": i, "label": x["label"], "label_v2": au.label_v2(x["label"]), "rules": sorted(f["rule"] for f in x["flags"] if f["class"] == "naming")}
              for i, x in sorted(audit["domains"].items()) if any(f["class"] == "naming" for f in x["flags"])]
    gran = {k: v for k, v in audit["granularity"].items() if k != "children"}
    out = {"version": 1, "source": "data/fine/fine_v0.jsonl", "governed": {k: GOVERNED[k]["default"] for k in GOVERNED_KEYS}, "parent_calibration": calib, "counts": counts,
           "domains": slim, "naming": naming, "duplicates": audit["duplicates"], "granularity": gran, "coarse_merge_proposals": audit["coarse_merge_proposals"],
           "tasks": {"total": len(tasks), "by_role_question": dict(sorted(Counter(f"{t['_meta']['role']}/{t['_meta']['question']}" for t in tasks).items())), "batches": len(parts)}}
    if write:
        (FINE / "audit_v1.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        md = FINE / "audit_v1.md"
        keep = ""
        if md.exists() and RERUN_MARK in md.read_text(encoding="utf-8"):   # the hand-written re-run record survives a regeneration
            keep = "\n" + RERUN_MARK + md.read_text(encoding="utf-8").split(RERUN_MARK, 1)[1]
        md.write_text(report_md(counts, calib, audit, tasks, rows, draft) + keep, encoding="utf-8")
        (FINE / "fine_v2_draft.jsonl").write_text("".join(json.dumps(c, sort_keys=True, ensure_ascii=False) + "\n" for c in draft), encoding="utf-8")
        (FINE / "fine_v1_to_v2_migration.json").write_text(json.dumps({"version": 1, "source": "fine_v0.jsonl", "target": "fine_v2_draft.jsonl", "status": "proposed",
                                                                         "counts": dict(sorted(Counter(r["action"] for r in rows).items())), "rows": rows}, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        for d in (BATCHES, INPUTS):
            if d.exists() and d == INPUTS:
                shutil.rmtree(d)
            at.write_batches(parts, manifest, d)
    print(json.dumps({k: v for k, v in counts.items()}, indent=1, sort_keys=True))
    print(json.dumps(out["tasks"], sort_keys=True), "draft", len(draft))
    return audit, rows, tasks


def ingest(answers_dir):
    cards = au.load_cards()
    coarse = au.load_coarse()
    sup, pairs = au.load_support()
    audit = au.run_audit(cards, coarse, sup, pairs)
    manifest = json.loads((INPUTS / f"{at.TASK}.v{at.VERSION}.manifest.json").read_text(encoding="utf-8"))
    verdicts, errors, missing = at.read_answers(BATCHES if answers_dir is None else answers_dir, None)
    if errors:
        sys.exit("invalid answers: " + " | ".join(errors))
    decisions, check, probe, coarse_merges = at.decisions_from(verdicts, manifest)
    draft, rows = ad.apply_audit(cards, audit, decisions)
    problems = ad.graph_problems(draft, rows, coarse)
    if problems:
        sys.exit("reviewed draft problems: " + "; ".join(problems[:5]))
    rep = {"answered_tasks": len(verdicts), "batches_without_answers": missing, "decisions": dict(sorted(Counter(f"{k}:{v.split(':')[0]}" for (k, _), v in decisions.items()).items())),
           "check_sample": check, "recall_probe": probe, "coarse_merge_verdicts": dict(sorted(Counter(v.split(":")[0] for v in coarse_merges.values()).items())),
           "coarse_merges": {k: v for k, v in sorted(coarse_merges.items()) if v != "keep_separate"},
           "migration": dict(sorted(Counter(r["action"] for r in rows).items())), "pending_after": sum(r["status"] == "pending_review" for r in rows), "draft_domains": len(draft)}
    (FINE / "fine_v2_reviewed.jsonl").write_text("".join(json.dumps(c, sort_keys=True, ensure_ascii=False) + "\n" for c in draft), encoding="utf-8")
    (FINE / "fine_v1_to_v2_migration_reviewed.json").write_text(json.dumps({"version": 1, "status": "reviewed", "counts": rep["migration"], "rows": rows}, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    (FINE / "audit_v1_ingest.json").write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(rep, indent=1, sort_keys=True))


def main(argv):
    a = list(argv)
    if not a or a[0] not in ("run", "ingest"):
        sys.exit(__doc__)
    if a[0] == "run":
        run(write="--no-write" not in a)
    else:
        ingest(a[a.index("--answers-dir") + 1] if "--answers-dir" in a else None)


if __name__ == "__main__":
    main(sys.argv[1:])
