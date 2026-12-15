"""LI.70 two-pass extraction: write the runner batches, ingest the answers, judge the pre-registered predictions. No model is run here.

Usage (from the repository root); sets are `controls` (the 32 membership calibration controls) and `snippets` (50 calibration snippets):
  python3 lifeImage/tools/build_two_pass.py pilot                 # pass-1 batches: data/batches/blind.v1.<set>.var{0,1}.part0.jsonl
  python3 lifeImage/tools/build_two_pass.py map [--sets a,b] [--version N]      # pass-2 batches from the validated pass-1 answers: map.v<N>.<set>.var{0,1}.part0.jsonl
  python3 lifeImage/tools/build_two_pass.py ingest [--sets a,b] [--version N] [--merge RULE]   # memberships table, synonym log (data/refinement/synonyms_v1.jsonl), blind_unmatched candidates
  python3 lifeImage/tools/build_two_pass.py judge [--version N] [--gold v0|v1]   # data/gold/two_pass_report[_vN].json against data/gold/two_pass_predictions.md
--version is the pass-2 prompt version (default 2, the hybrid `map.v2`; 1 reproduces `map.v1`); --gold v1 judges against the completed gold (default v1 for version 2, v0 for 1);
--merge is the variant merge rule (support_union, the default, or intersection).
  python3 lifeImage/tools/build_two_pass.py pilot --blind-version 2 --sets controls   # LI.71 `blind.v2` pass-1 batches: blind.v2.controls.var{0,1}.part0.jsonl
  python3 lifeImage/tools/build_two_pass.py label_match           # judge batches (label_match.v1.blind_v2.part*.jsonl) from the validated blind.v2 controls answers
  python3 lifeImage/tools/build_two_pass.py report_v2             # data/gold/blind_v2_report.json against data/gold/blind_v2_predictions.md
  python3 lifeImage/tools/build_two_pass.py pilot --blind-version 3 --sets controls   # LI.72 `blind.v3` pass-1 batches: blind.v3.controls.var{0,1}.part0.jsonl
  python3 lifeImage/tools/build_two_pass.py label_match --blind-version 3   # judge batches label_match.v1.blind_v3.part*.jsonl: in-prompt, held-out and rejected labels
  python3 lifeImage/tools/build_two_pass.py pilot --blind-version 4 --sets controls   # LI.73 `blind.v4` pass-1 batches: blind.v4.controls.var{0,1}.part0.jsonl
  python3 lifeImage/tools/build_two_pass.py label_match --blind-version 4   # judge batches label_match.v1.blind_v4.part*.jsonl (held-out incl. accepted commuter outcomes; rejected ones as negatives)
  python3 lifeImage/tools/build_two_pass.py report_v4             # data/gold/blind_v4_report.json against data/gold/blind_v4_predictions.md
  python3 lifeImage/tools/build_two_pass.py pilot --blind-version 5 --sets controls   # LI.74 blind.v5 controls: the 32 controls plus 8 profile statements (and any fresh author items): blind.v5.controls.var{0,1}.part0.jsonl
  python3 lifeImage/tools/build_two_pass.py pilot --blind-version 5 --sets fresh   # LI.75 fresh held-out items only: blind.v5.fresh.var{0,1}.part0.jsonl (answers join label_match and report_v5 once they exist)
  python3 lifeImage/tools/build_two_pass.py label_match --blind-version 5   # judge batches label_match.v1.blind_v5.part*.jsonl (development set, rejected outcomes, fresh items)
  python3 lifeImage/tools/build_two_pass.py report_v5             # data/gold/blind_v5_report.json against data/gold/blind_v5_predictions.md
  python3 lifeImage/tools/build_two_pass.py pilot --blind-version 6 --sets controls,fresh   # LI.75-76 blind.v6 pass-1 batches (32 controls + 8 profile statements; the 3 fresh items): blind.v6.<set>.var{0,1}.part0.jsonl
  python3 lifeImage/tools/build_two_pass.py label_match --blind-version 6   # judge batches label_match.v1.blind_v6.part*.jsonl (development set, rejected outcomes, fresh items)
  python3 lifeImage/tools/build_two_pass.py report_v6             # data/gold/blind_v6_report.json against data/gold/blind_v6_predictions.md
  python3 lifeImage/tools/build_two_pass.py pilot --blind-version 7 --sets wave1   # blind.v7 (the wave-1 freeze) over the 1,806-statement development catalogue: blind.v7.wave1.var{0,1}.part{n}.jsonl; ingest: tools/domain_refine.py --wave1
  python3 lifeImage/tools/build_two_pass.py label_match --strong   # runner-strength check: label_match.v1.strong_v5.part*.jsonl from the strong answers (`*.strong.answers.jsonl`)
  python3 lifeImage/tools/build_two_pass.py report_strength        # data/gold/runner_strength_report.json: strong against low-effort v5, per item and facet
  python3 lifeImage/tools/build_two_pass.py report_v3             # data/gold/blind_v3_report.json against data/gold/blind_v3_predictions.md
  python3 lifeImage/tools/build_two_pass.py status                # which batch and answers files exist
Order: pilot, run the pass-1 batches, map, run the pass-2 batches, ingest, judge. Batch files are gitignored (data/batches).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lifeimage import gold_judge as gj  # noqa: E402
from lifeimage import two_pass as tp  # noqa: E402
from lifeimage.membership import DEFAULT_OUT  # noqa: E402
from lifeimage.membership_wide import load_controls  # noqa: E402
from lifeimage.refinement import read_log  # noqa: E402

V4_REPORT = ROOT / "data" / "gold" / "membership_wide_calibration_report_v4.json"


def files(task_type, name, version=1):
    batches = sorted(p for p in DEFAULT_OUT.glob(f"{task_type}.v{version}.{name}.var*.part*.jsonl") if not p.name.endswith(".answers.jsonl"))
    return [(p, p.with_name(p.name.replace(".jsonl", ".answers.jsonl"))) for p in batches]


def fresh_pairs(bv):
    """LI.75: the fresh held-out set's (batch, answers) pairs from blind.v5, only those whose answers exist (empty before the fresh runs)."""
    return [(b, a) for b, a in files("blind", "fresh", bv) if a.exists()] if bv >= 5 else []


def strong_pairs(bv=5):
    """Runner-strength check: (batch, strong answers) pairs for the fresh items and the two development controls (filtered `strongctl` batches)."""
    out = []
    for v in (0, 1):
        for batch, ans in ((f"blind.v{bv}.fresh.var{v}.part0.jsonl", f"blind.v{bv}.fresh.var{v}.part0.strong.answers.jsonl"),
                           (f"blind.v{bv}.strongctl.var{v}.part0.jsonl", f"blind.v{bv}.controls.var{v}.part0.strong.answers.jsonl")):
            out.append((DEFAULT_OUT / batch, DEFAULT_OUT / ans))
    return out


def judged_pairs(pattern):
    """(task, answer) pairs of the judged `label_match` batches matching `pattern` (the batch files, answers beside them)."""
    batch_files = sorted(p for p in DEFAULT_OUT.glob(pattern) if not p.name.endswith(".answers.jsonl"))
    out = []
    for bp, ap in need([(p, p.with_name(p.name.replace(".jsonl", ".answers.jsonl"))) for p in batch_files], "label_match"):
        tasks = {json.loads(l)["task_id"]: json.loads(l) for l in bp.read_text(encoding="utf-8").splitlines()[1:]}
        out += [(tasks[json.loads(l)["task_id"]], json.loads(l)) for l in ap.read_text(encoding="utf-8").splitlines()]
    return out


def need(pairs, what):
    missing = [a.name for _, a in pairs if not a.exists()]
    if not pairs or missing:
        sys.exit(f"{what} answers missing: {missing or 'no batch files'}")
    return pairs


if __name__ == "__main__":
    args = sys.argv[1:]
    sets = ["controls", "snippets"]
    opts = {}
    for flag in ("--version", "--gold", "--merge", "--blind-version"):
        if flag in args:
            i = args.index(flag)
            opts[flag] = args[i + 1]
            del args[i:i + 2]
    version = int(opts.get("--version", tp.LATEST_MAP_VERSION))
    gold = opts.get("--gold", "v1" if version >= 2 else "v0")
    merge = opts.get("--merge")
    if "--sets" in args:
        i = args.index("--sets")
        sets = args[i + 1].split(",")
        del args[i:i + 2]
    cmd = args[0] if args else ""
    if cmd == "pilot":
        bv = int(opts.get("--blind-version", tp.BLIND_VERSION))
        for p in tp.pilot_blind_batches(DEFAULT_OUT, bv, sets=sets if "--sets" in sys.argv else None):
            print(p.relative_to(ROOT), len(p.read_text(encoding="utf-8").splitlines()) - 1, "tasks")
    elif cmd == "map":
        cards = tp.load_domain_cards()
        for name in sets:
            for p in tp.write_map_batches(name, tp.build_map_batches(need(files("blind", name), "pass-1"), cards, prompt_version=version), DEFAULT_OUT, version):
                print(p.relative_to(ROOT), len(p.read_text(encoding="utf-8").splitlines()) - 1, "tasks")
    elif cmd == "ingest":
        blind = [pr for n in sets for pr in need(files("blind", n), "pass-1")]
        mapped = [pr for n in sets for pr in need(files("map", n, version), "pass-2")]
        rows = tp.ingest_two_pass(blind, mapped, tp.table_path(version), escalation_path=tp.escalation_path(version), merge=merge)
        print(json.dumps({"items": len(rows), "escalated": sum(r["escalate"] for r in rows),
                          "synonyms": len(read_log(tp.SYNONYMS)), "candidates": sum(1 for c in read_log(tp.REFINEMENT_DIR / "candidates_v1.jsonl") if c["source"] == "blind_unmatched")}))
    elif cmd == "judge":
        blind, mapped = need(files("blind", "controls"), "pass-1"), need(files("map", "controls", version), "pass-2")
        v4 = json.loads(V4_REPORT.read_text(encoding="utf-8"))["recall_required"]
        controls = load_controls(gj.CONTROLS_V1) if gold == "v1" else load_controls()
        rep = tp.two_pass_report(controls, tp.answers_by_item(blind), tp.answers_by_item(mapped), synonyms=read_log(tp.SYNONYMS),
                                 candidates=read_log(tp.REFINEMENT_DIR / "candidates_v1.jsonl"), v4_recall=v4, complete_gold=gold == "v1")
        tp.report_path(version).write_text(json.dumps(rep, indent=1, sort_keys=True, default=list) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in rep.items() if k != "median_listed"}, indent=1, sort_keys=True))
    elif cmd == "label_match":
        from lifeimage import label_match as lm
        bv = int(opts.get("--blind-version", 2))
        strong = "--strong" in args
        if strong:
            bv = 5
        pairs = need(strong_pairs(bv), "strong blind.v5") if strong else need(files("blind", "controls", bv), f"blind.v{bv}") + fresh_pairs(bv)
        have = {k for k in tp.answers_by_item(pairs)}
        kw = {"authors": {k: v for k, v in {**lm.AUTHOR_LABELS, **lm.held_out(bv)}.items() if k in have or k not in lm.HELD_OUT_FRESH}, "negatives": lm.NEGATIVE_LABELS} if bv >= 3 else {}
        if strong:
            kw["authors"] = {k: v for k, v in kw["authors"].items() if k in have}
        for p in lm.write_label_match_batches("strong_v5" if strong else f"blind_v{bv}", lm.build_label_match_batches(pairs, **kw), DEFAULT_OUT):
            print(p.relative_to(ROOT), len(p.read_text(encoding="utf-8").splitlines()) - 1, "tasks")
    elif cmd == "report_strength":
        from lifeimage import runner_strength as rs
        rep = rs.compare(judged_pairs("label_match.v1.blind_v5.part*.jsonl"), judged_pairs("label_match.v1.strong_v5.part*.jsonl"))
        (ROOT / "data" / "gold" / "runner_strength_report.json").write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(rep, indent=1, sort_keys=True))
    elif cmd in ("report_v3", "report_v4", "report_v5", "report_v6"):
        bv = int(cmd[-1])
        blind = tp.answers_by_item(need(files("blind", "controls", bv), f"blind.v{bv}") + fresh_pairs(bv))
        judged = []
        batch_files = sorted(p for p in DEFAULT_OUT.glob(f"label_match.v1.blind_v{bv}.part*.jsonl") if not p.name.endswith(".answers.jsonl"))
        for bp, ap in need([(p, p.with_name(p.name.replace(".jsonl", ".answers.jsonl"))) for p in batch_files], "label_match"):
            b, a = bp.read_text(encoding="utf-8").splitlines(), ap.read_text(encoding="utf-8").splitlines()
            tasks = {json.loads(l)["task_id"]: json.loads(l) for l in b[1:]}
            judged += [(tasks[json.loads(l)["task_id"]], json.loads(l)) for l in a]
        rep = {3: tp.blind_v3_report, 4: tp.blind_v4_report, 5: tp.blind_v5_report, 6: tp.blind_v6_report}[bv](blind, judged)
        (ROOT / "data" / "gold" / f"blind_v{bv}_report.json").write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(rep, indent=1, sort_keys=True))
    elif cmd == "report_v2":
        from lifeimage import label_match as lm
        blind = tp.answers_by_item(need(files("blind", "controls", 2), "blind.v2"))
        judged = []
        batch_files = sorted(p for p in DEFAULT_OUT.glob("label_match.v1.blind_v2.part*.jsonl") if not p.name.endswith(".answers.jsonl"))
        for bp, ap in need([(p, p.with_name(p.name.replace(".jsonl", ".answers.jsonl"))) for p in batch_files], "label_match"):
            b, a = bp.read_text(encoding="utf-8").splitlines(), ap.read_text(encoding="utf-8").splitlines()
            tasks = {json.loads(l)["task_id"]: json.loads(l) for l in b[1:]}
            judged += [(tasks[json.loads(l)["task_id"]], json.loads(l)) for l in a]
        rep = tp.blind_v2_report(blind, judged)
        (ROOT / "data" / "gold" / "blind_v2_report.json").write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(rep, indent=1, sort_keys=True))
    elif cmd == "status":
        for t in ("blind", "map"):
            for n in ("controls", "snippets"):
                pairs = files(t, n, version if t == "map" else 1)
                print(t, n, [(b.name, a.exists()) for b, a in pairs])
        print("blind.v2 controls", [(b.name, a.exists()) for b, a in files("blind", "controls", 2)])
        print("blind.v3 controls", [(b.name, a.exists()) for b, a in files("blind", "controls", 3)])
        print("blind.v4 controls", [(b.name, a.exists()) for b, a in files("blind", "controls", 4)])
        print("blind.v5 controls", [(b.name, a.exists()) for b, a in files("blind", "controls", 5)])
        print("blind.v5 fresh", [(b.name, a.exists()) for b, a in files("blind", "fresh", 5)])
        print("blind.v6 controls", [(b.name, a.exists()) for b, a in files("blind", "controls", 6)])
        print("blind.v6 fresh", [(b.name, a.exists()) for b, a in files("blind", "fresh", 6)])
    else:
        sys.exit(__doc__)
