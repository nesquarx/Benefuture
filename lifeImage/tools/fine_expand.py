"""Fine expansion (LI.86, LI.54, task LI5b): candidate subdomains for the thin coarse fields. No model is run by this tool; the batches go to runners (`prompts/RUNNER.md`).

Usage (from the repository root):
  python3 lifeImage/tools/fine_expand.py run [--no-write]
      reads `data/fine/fine_v2_draft.jsonl`, the coarse seed, the O*NET work activities, the refinement log and the wave-1 gap report (rules in `lifeimage/fine/expand.py`), writes
      `data/fine/expansion_v1.json`, `expansion_v1.md` (measured against `expansion_v1_predictions.md`), `data/events/loop_targets_v1.json` (for the generation loop), the
      `fine_expand.v1` batches to the gitignored `data/batches/` and a copy with the manifest to `data/answers/fine_expand_v1/inputs/`, which also keeps the source files it read in `source/`.
  python3 lifeImage/tools/fine_expand.py ingest [--answers-dir DIR]
      validates the answers (`*.part*.answers.jsonl` in DIR, default `data/batches`), applies accept, rename and reparent to the v2 draft and writes `fine_v2_expanded_draft.jsonl`,
      `fine_v1_to_v2_migration_expanded.json` (the v2 migration plus one `new` row per added domain) and `expansion_v1_ingest.json` (the probes' false-rejection rates).
"""
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lifeimage.fine import expand as ex  # noqa: E402
from lifeimage.governed import GOVERNED, governed  # noqa: E402

FINE = ROOT / "data" / "fine"
EVENTS = ROOT / "data" / "events"
BATCHES = ROOT / "data" / "batches"
INPUTS = ROOT / "data" / "answers" / "fine_expand_v1" / "inputs"
INPUT_FILES = {"fine_v2_draft.jsonl": ex.DRAFT, "seed_v3.jsonl": ex.COARSE, "onet_dwa.jsonl": ex.DWA, "gaps_wave1.json": ex.GAPS,
               "candidates_v1.jsonl": ex.REFINEMENT, "fine_v1_to_v2_migration.json": FINE / "fine_v1_to_v2_migration.json"}
GOVERNED_KEYS = [k for k in sorted(GOVERNED) if k.startswith("fineexpand.")]

# the pre-registered predictions (`data/fine/expansion_v1_predictions.md`): key, label, predicted, low, high
PREDICTIONS = [
    ("zero_children", "coarse fields with zero fine children", 6, 6, 6),
    ("under_k", "coarse fields under k = 3 children", 70, 70, 70),
    ("thin_fields", "thin fields (under k, or event-thin with under 5 children)", 95, 80, 115),
    ("harm_thin", "harm fields that are thin", 15, 8, 25),
    ("dwa_rejected", "DWAs rejected as pure task steps", 940, 626, 1357),
    ("raw", "raw candidates before dedupe", 450, 250, 800),
    ("duplicate_rate", "near-duplicate rate against the v2 draft", 0.12, 0.05, 0.25),
    ("proposed", "candidates proposed", 320, 180, 550),
    ("share_refinement", "share with a refinement source", 0.40, 0.25, 0.55),
    ("share_description", "share with a description source", 0.30, 0.15, 0.45),
    ("share_onet", "share with an O*NET source", 0.15, 0.05, 0.30),
    ("share_gaps", "share with a gap-row source", 0.12, 0.04, 0.25),
    ("zero_children_reached", "zero-child fields with at least one candidate", 5, 4, 6),
    ("batches", "runner batches (25 tasks each)", 13, 8, 22),
]


def measured(c, n_batches):
    return {"zero_children": c["zero_children"], "under_k": c["under_k"], "thin_fields": c["thin_fields"], "harm_thin": c["harm_thin"], "dwa_rejected": c["dwa_rejected_steps"], "raw": c["raw"],
            "duplicate_rate": c["duplicate_rate"], "proposed": c["proposed"], "share_refinement": c["share"]["refinement"], "share_description": c["share"]["description"],
            "share_onet": c["share"]["onet"], "share_gaps": c["share"]["gaps"], "zero_children_reached": c["zero_children_reached"], "batches": n_batches}


def judge(m, lo, hi):
    if lo <= m <= hi:
        return "in range"
    gap = (lo / m if m else 99) if m < lo else m / hi if hi else 99
    return "near (within x1.5)" if gap <= 1.5 else "miss"


def fmt(v):
    return f"{v:.0%}" if isinstance(v, float) and v < 1.0 else f"{v:,}"


def report_md(exp, c, meas, tasks, n_batches, targets):
    lines = ["# Fine expansion v1: result (LI.86, LI.54, task LI5b)", "",
             "Rules: `lifeimage/fine/expand.py`; predictions written first in `expansion_v1_predictions.md`; tool `tools/fine_expand.py run`. The v2 draft (`fine_v2_draft.jsonl`) is unchanged; "
             "accepted candidates enter `fine_v2_expanded_draft.jsonl` only through `tools/fine_expand.py ingest`.", "",
             "## Predictions against measurements", "", "| Quantity | Predicted (range) | Measured | Verdict |", "|---|---|---|---|"]
    tally = Counter()
    for key, label, pred, lo, hi in PREDICTIONS:
        v = judge(meas[key], lo, hi)
        tally[v.split(" ")[0]] += 1
        lines.append(f"| {label} | {fmt(pred)} ({fmt(lo)} to {fmt(hi)}) | {fmt(meas[key])} | {v} |")
    lines += ["", f"Tally: {tally['in']} in range, {tally['near']} near, {tally['miss']} miss, of {len(PREDICTIONS)}.", ""]
    miss = [(l, meas[k], p) for k, l, p, lo, hi in PREDICTIONS if judge(meas[k], lo, hi) == "miss"]
    roles = Counter(t["_meta"]["role"] for t in tasks)
    if miss:
        lines += ["Misses: " + "; ".join(f"{l} (measured {fmt(m)} against {fmt(p)})" for l, m, p in miss) + ".", ""]
    lines += ["Lessons:", "",
              "- The two exact predictions (6 fields with no child, 70 under k) were read from the first upstream link as written in the file; the tool counts children by placement, the heaviest upstream link "
              "(LI.72), which moves a few fields (2 with no child, 66 under k). The prediction file keeps its numbers; the counting rule is the tool's.",
              "- The task-step rule is permissive: after the leading verb and the generic nouns, most work activities still hold a word ('Analyze financial information' keeps 'financial'), so 20% are rejected, "
              "not 45%. Precision of what passes is the runners' question, not the rule's; the probe measures the rule's false rejections only.",
              "- The gap rows reach almost nothing: the ATUS and ESCO rows that wave 1 did not match are mostly already domains of the v2 draft (the pool was built from the same lists), and the rest tie to fields that are "
              "not thin. Their share of the proposed list is about 1%, against 12% predicted; O*NET reaches the work fields as predicted and little of the life fields.",
              "- The field descriptions are the largest source (two thirds of the candidates), which the prediction underrated; they guarantee every thin field a candidate, so no field needed an explicit reason, "
              "but their items are single words more often than the other sources (flag `single_word`) and the runners will rename or reject many.",
              "- Design change after the first run (recorded, the verdicts above are against the original prediction): a field was first capped at 6 candidates, which lifted thin fields to 7 to 9 children, past "
              "the median. The cap is now the fill to `fineexpand.target_children` (6) minus the field's children, at least one, which matches the stated aim of lifting to the median and not past it.", ""]
    lines += ["## Candidates by source", "", "| Source | rows | no field | placed under a populated field | raw (thin placement) | duplicate of v2 | proposed (incl. merged) |", "|---|---|---|---|---|---|---|"]
    for s in ex.SOURCES:
        f = exp["funnel"][s]
        lines.append(f"| {s} | {f['rows']:,} | {f.get('no_field', 0):,} | {f.get('placed_elsewhere', 0):,} | {f['raw']:,} | {f.get('duplicate', 0):,} | {f['proposed']:,} |")
    lines += ["", f"{c['proposed']} candidates in {len(set(x['parents'][0]['id'] for x in exp['candidates']))} fields ({c['multi_source']} with more than one source, {c['capped']} more cut by the fill of each field to "
              f"{governed('fineexpand.target_children')} children). Sources named by the task: refinement {c['by_source']['refinement']}, O*NET {c['by_source']['onet']}, gap rows {c['by_source']['gaps']}; "
              f"the fourth, field descriptions, adds {c['by_source']['description']} (a candidate with two sources counts under each).", "",
              "## Thin fields", "",
              f"{c['thin_fields']} thin fields ({c['under_k']} under k = {governed('fineexpand.thin_k')}, {c['gap_thin_added']} more event-thin with under {governed('fineexpand.gap_k')} children): "
              f"{c['fields_reached']} get at least one candidate; of the {c['zero_children']} with no fine child, {c['zero_children_reached']} do. Harm fields: {c['harm_thin']} thin, "
              f"{c['harm_thin_reached']} with a candidate, {c['harm_thin_reason']} with an explicit reason and no candidate.", ""]
    nocand = {f: v for f, v in exp["thin"].items() if v["candidates"] == 0}
    lines += [f"Thin fields with no candidate ({len(nocand)}), each with its reason:", ""]
    for f, v in sorted(nocand.items()):
        lines.append(f"- `{f}` ({v['children']} children{', harm' if v['harm'] else ''}): {v['reason_no_candidate']}")
    after = Counter(min(v["children"] + v["candidates"], 9) for v in exp["thin"].values())
    lines += ["", f"If every candidate were accepted, thin fields would reach: " + ", ".join(f"{k if k < 9 else '9+'} children: {n}" for k, n in sorted(after.items())) + ". Ingest decides what is accepted.", "",
              "## Task-step rule", "",
              f"{c['dwa_rejected_steps']:,} of {c['dwa_total']:,} O*NET work activities ({c['dwa_rejected_share']:.0%}) name a task step and not a domain of activity: "
              + ", ".join(f"`{k}` {v}" for k, v in sorted(Counter(r['rule'] for r in exp['rejected_steps']).items())) + ". The probe in the batches puts "
              f"{roles['probe_step']} of them to the runners (those with a field to name); an `accept` measures a false rejection.", "",
              "## Duplicates", "", f"{c['duplicates']} of {c['raw']} raw candidates ({c['duplicate_rate']:.0%}) match an existing domain at Jaccard {governed('fineexpand.dup_jaccard')} or more; "
              f"{roles['probe_dup']} of them are put to the runners as a probe.", "",
              "## Batches", "", f"{len(tasks)} tasks in {n_batches} batches (`fine_expand.v1.part<n>.jsonl`, {governed('fineexpand.batch_tasks')} tasks each, prompt `prompts/fine_expand.v1.md`): "
              + ", ".join(f"{k} {v}" for k, v in sorted(Counter(t["_meta"]["role"] for t in tasks).items())) + ". Roles live in `data/answers/fine_expand_v1/inputs/fine_expand.v1.manifest.json`.", "",
              "## Generation loop targets", "", f"`data/events/loop_targets_v1.json`: {len(targets['ids']['coarse'])} thin coarse fields, {len(targets['ids']['fine'])} fine domains ({len(targets['pending'])} pending candidates, "
              f"the rest existing v2 domains under a thin field that no wave-1 event reached); read by `tools/generation_loop.py batches --targets`.", "",
              "## Governed thresholds added (`lifeimage/governed.py`)", ""]
    lines += [f"- `{k}` = {GOVERNED[k]['default']}" for k in GOVERNED_KEYS]
    return "\n".join(lines) + "\n"


def run(write=True):
    cards = ex.read_jsonl(ex.DRAFT)
    coarse = {c["id"]: c for c in ex.read_jsonl(ex.COARSE)}
    gaps = json.loads(ex.GAPS.read_text(encoding="utf-8"))
    exp = ex.build(cards, coarse, gaps)
    c = ex.counts(exp)
    tasks = ex.build_tasks(exp, cards, coarse)
    parts, manifest = ex.build_batches(tasks)
    targets = ex.loop_targets(exp, cards, coarse, gaps)
    meas = measured(c, len(parts))
    out = {"version": 1, "source": "data/fine/fine_v2_draft.jsonl", "governed": {k: GOVERNED[k]["default"] for k in GOVERNED_KEYS}, "counts": c, "funnel": exp["funnel"], "thin": exp["thin"],
           "candidates": exp["candidates"], "rejected_steps": exp["rejected_steps"], "dropped_duplicates": exp["dropped"], "capped": exp["capped"],
           "tasks": {"total": len(tasks), "by_role": dict(sorted(Counter(t["_meta"]["role"] for t in tasks).items())), "batches": len(parts)}}
    if write:
        (FINE / "expansion_v1.json").write_text(json.dumps(out, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        (FINE / "expansion_v1.md").write_text(report_md(exp, c, meas, tasks, len(parts), targets), encoding="utf-8")
        (EVENTS / "loop_targets_v1.json").write_text(json.dumps(targets, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        if INPUTS.exists():
            shutil.rmtree(INPUTS)
        for d in (BATCHES, INPUTS):
            ex.write_batches(parts, manifest, d)
        (INPUTS / "source").mkdir(parents=True, exist_ok=True)
        for name, src in INPUT_FILES.items():
            shutil.copyfile(src, INPUTS / "source" / name)
    print(json.dumps({"counts": c, "tasks": out["tasks"]}, indent=1, sort_keys=True))
    return exp, tasks


def ingest(answers_dir):
    snap = ex.load_snapshot()   # the inputs the batches were built from, not the live files
    cards, coarse = snap["cards"], snap["coarse"]
    exp = json.loads((FINE / "expansion_v1.json").read_text(encoding="utf-8"))
    manifest = json.loads((INPUTS / f"{ex.TASK}.v{ex.VERSION}.manifest.json").read_text(encoding="utf-8"))
    answers, errors, missing = ex.read_answers(BATCHES if answers_dir is None else answers_dir)
    if errors:
        sys.exit("invalid answers: " + " | ".join(errors))
    decisions, probes = {}, {"probe_step": Counter(), "probe_dup": Counter()}
    main_verdicts = Counter()
    for tid, a in sorted(answers.items()):
        m = manifest.get(tid)
        if m is None:
            continue
        if m["role"] == "main":
            decisions[m["key"]] = a
            main_verdicts[a["verdict"].split(":")[0]] += 1
        else:
            probes[m["role"]][a["verdict"].split(":")[0]] += 1
    draft, rows, rep = ex.apply_expansion(cards, snap["migration_rows"], exp, decisions, coarse)
    from lifeimage.fine.audit_draft import graph_problems
    from lifeimage.validate import validate_card
    problems = [p for p in graph_problems(draft, [r for r in rows if r["action"] != "new"], coarse)]
    for c in draft[len(cards):]:
        try:
            validate_card(c)
        except Exception as e:  # noqa: BLE001
            problems.append(f"{c['id']}: {e}")
    if problems:
        sys.exit("expanded draft problems: " + "; ".join(problems[:5]))
    thin_after = Counter()
    kids = ex.children(draft)
    for f in exp["thin"]:
        thin_after["still_thin" if len(kids.get(f, [])) < governed("fineexpand.thin_k") else "lifted"] += 1
    report = {"answered_tasks": len(answers), "batches_without_answers": missing, "main_verdicts": dict(sorted(main_verdicts.items())), "accepted": rep["accepted"],
              "probe_step_verdicts": dict(sorted(probes["probe_step"].items())), "probe_dup_verdicts": dict(sorted(probes["probe_dup"].items())),
              "probe_step_false_rejection": round(probes["probe_step"]["accept"] / max(1, sum(probes["probe_step"].values())), 4),
              "probe_dup_false_rejection": round(probes["probe_dup"]["accept"] / max(1, sum(probes["probe_dup"].values())), 4),
              "thin_fields_after": dict(sorted(thin_after.items())), "draft_domains": len(draft), "new_ids": [r["new"] for r in rows if r["action"] == "new"]}
    (FINE / "fine_v2_expanded_draft.jsonl").write_text("".join(json.dumps(c, sort_keys=True, ensure_ascii=False) + "\n" for c in draft), encoding="utf-8")
    (FINE / "fine_v1_to_v2_migration_expanded.json").write_text(json.dumps({"version": 1, "source": "fine_v0.jsonl", "target": "fine_v2_expanded_draft.jsonl", "status": "proposed",
                                                                            "counts": dict(sorted(Counter(r["action"] for r in rows).items())), "rows": rows},
                                                                           indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    (FINE / "expansion_v1_ingest.json").write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=1, sort_keys=True))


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
