"""`label_map.v1` (LI.77): map a mapped wave's blind labels onto domains. No model is run by this tool; the batches it writes go to runners (`prompts/RUNNER.md`).

Usage (from the repository root):
  python3 lifeImage/tools/label_map.py prepare [--wave 1] [--answers-dir DIR] [--out DIR] [--no-write]
      the label set, the shortlists, the shortlist recall on the known exact synonyms, the main batches `label_map.v1.wave<n>.part*.jsonl` (25 tasks each) and the check batches
      `label_map.v1.wave<n>.check.part*.jsonl` (10% of the labels, variant 1), and the record `data/refinement/label_map_prepare_v1.json`
  python3 lifeImage/tools/label_map.py ingest [--wave 1] [--answers-dir DIR] [--refinement-dir DIR] [--synonyms PATH]
      validates the answers of the main batches, merges them into the synonym log, the refinement log and the per-event domain view, measures the check-sample agreement and the mapped
      coverage against the pre-registered predictions (`data/refinement/label_map_predictions.md`), and writes `data/refinement/label_map_measured_v1.json`

The wave-1 answers (`blind.v7.wave1.var0.part*.answers.jsonl`) are gitignored; the default answers directory is `data/batches`.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lifeimage import label_map as lm  # noqa: E402
from lifeimage import two_pass as tp  # noqa: E402
from lifeimage.fine.cards import load_fine, placement_parents  # noqa: E402
from lifeimage.governed import governed  # noqa: E402
from lifeimage.membership import DEFAULT_OUT  # noqa: E402
from lifeimage.refinement import read_log  # noqa: E402
from lifeimage.validate import norm_label  # noqa: E402

REFINEMENT = ROOT / "data" / "refinement"
PREPARE = REFINEMENT / "label_map_prepare_v1.json"
MEASURED = REFINEMENT / "label_map_measured_v1.json"
BASELINE = {"fields_reached": 221, "pair_support_2plus_share": 0.020}
TARGET = {"fields_reached": 240, "pair_support_2plus_share": 0.05, "agreement_top": 0.70}


def blind_pairs(answers_dir, wave):
    pairs = []
    for b in sorted(Path(answers_dir).glob(f"blind.v7.wave{wave}.var0.part*.jsonl")):
        a = b.with_name(b.name.replace(".jsonl", ".answers.jsonl"))
        if not b.name.endswith(".answers.jsonl") and a.exists():
            pairs.append((b, a))
    return pairs


def known_cases(stats, path=REFINEMENT / "blind_synonym_candidates_v1.jsonl"):
    """The known exact (and normalised) matches of the corpus as recall cases: the label, its gloss, the matched domain and the text to hide."""
    by = {}
    for (rel, n), s in sorted(stats.items()):
        if n not in by or len(s["items"]) > len(by[n]["items"]):
            by[n] = s
    cases = []
    for l in open(path, encoding="utf-8"):
        r = json.loads(l)
        s = by.get(r["label"])
        if s:
            cases.append({"label": s["label"], "gloss": s["gloss"], "domain": r["domain"], "hide": s["label"], "kind": r["kind"]})
    return cases


def prepare(wave, answers_dir, out_dir, write=True):
    pairs = blind_pairs(answers_dir, wave)
    if not pairs:
        sys.exit(f"no validated blind.v7.wave{wave}.var0 answers in {answers_dir}")
    events, stats = lm.collect(pairs)
    cards = tp.load_domain_cards()
    labels = lm.label_set(stats, cards)
    sl = lm.Shortlister(cards)
    cases = known_cases(stats)
    recall = {f"top{k}+{p}parents": {kk: v for kk, v in lm.shortlist_recall(sl, cases, k=k, parents=p).items() if kk in ("recall", "recall_with_parents", "recall_field", "hits", "n")}
              for k, p in ((10, 0), (10, governed("labelmap.parent_candidates")), (15, 0))}
    short = {(s["facet"], s["norm"]): sl.shortlist(s["label"], s["gloss"]) for s in labels}
    nocand = [s for s in labels if not short[(s["facet"], s["norm"])]]  # no domain shares a word with the label or its gloss: no task (a task needs a shortlist id), read as none
    labels = [s for s in labels if short[(s["facet"], s["norm"])]]
    check = lm.check_sample(labels)
    logged = {norm_label(r["label"]) for r in read_log(tp.SYNONYMS)}
    main_parts = lm.build_batches(labels, short, variant=0)
    check_parts = lm.build_batches(check, short, variant=lm.CHECK_VARIANT)
    n_all = len(labels) + len(nocand)
    rec = {"wave": wave, "corpus": {"events": len(events), "distinct_facet_labels": len(stats), "distinct_labels": len({n for _, n in stats})},
           "labelmap.min_count": governed("labelmap.min_count"), "labels": n_all, "labels_by_facet": dict(sorted(Counter(s["facet"] for s in labels + nocand).items())),
           "labels_already_in_synonym_log": sum(1 for s in labels if s["norm"] in logged), "labels_without_candidates": [f"{s['facet']}:{s['label']}" for s in nocand],
           "shortlist_size": governed("labelmap.shortlist_size"), "parent_candidates": governed("labelmap.parent_candidates"),
           "recall_cases": len(cases), "recall": recall, "batches": {"main": len(main_parts), "tasks": len(labels), "check": len(check_parts), "check_tasks": len(check)},
           "model": lm.MODEL, "prompt": f"{lm.TASK}.v{lm.VERSION}"}
    if write:
        lm.write_batches(main_parts, f"wave{wave}", out_dir)
        lm.write_batches(check_parts, f"wave{wave}.check", out_dir)
        PREPARE.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(rec, indent=1, sort_keys=True))
    return rec


def ingest(wave, answers_dir, refinement_dir, synonyms):
    pairs = blind_pairs(answers_dir, wave)
    events, stats = lm.collect(pairs)
    cards = tp.load_domain_cards()
    d = Path(answers_dir)

    def answered(pattern):
        out = []
        for b in sorted(d.glob(pattern)):
            a = b.with_name(b.name.replace(".jsonl", ".answers.jsonl"))
            if not b.name.endswith(".answers.jsonl") and a.exists():
                out.append((b, a))
        return out
    main = lm.read_results(answered(f"label_map.v1.wave{wave}.part*.jsonl"))
    check = lm.read_results(answered(f"label_map.v1.wave{wave}.check.part*.jsonl"))
    for r in main:
        s = stats.get((r["facet"], r["norm"]))
        if s:
            r["items"], r["events"] = len(s["items"]), s["events"]
    from lifeimage import domain_refine as dr
    from lifeimage import gaps as g
    log = [r for r in read_log(synonyms) if any(not c.startswith("label_map|") for c in r["cells"])]  # the pass-2 log without this mapping pass's own cells (a re-ingest stays a fair baseline)
    base = g.resolve_events(dr.collect_events(pairs), cards, log)  # exact and normalised matches and the pass-2 log
    res = lm.ingest(main, events, cards, directory=refinement_dir, synonyms_path=synonyms)
    mapping = lm.mapping_from_results(main)
    view = lm.event_domains(events, mapping)
    fine = load_fine()
    ups = {c["id"]: [p for p, _ in placement_parents(c)[0]] for c in fine}
    fields = sorted(c["id"] for c in cards if c["id"].startswith("c."))
    before = lm.coverage({}, fields, ups, base=base)
    after = lm.coverage(view, fields, ups, base=base)
    strict = lm.coverage(view, fields, ups, base=base, min_weight=0.1)
    ag = lm.agreement(main, check)
    out = {"counts": res["counts"], "agreement": ag, "coverage_before": {k: before[k] for k in ("reached", "share_support_2plus", "pairs_observed")},
           "coverage_after": {k: after[k] for k in ("reached", "share_support_2plus", "pairs_observed")},
           "coverage_after_event_weight_over_0.1": {k: strict[k] for k in ("reached", "share_support_2plus", "pairs_observed")},
           "fields_only": {"before": before["fields_only"], "after": after["fields_only"], "after_event_weight_over_0.1": strict["fields_only"]}, "still_unreached": after["unreached"],
           "predictions": {"fields_reached_ge_240": after["reached"] >= TARGET["fields_reached"], "pair_support_2plus_ge_5pct": after["share_support_2plus"] >= TARGET["pair_support_2plus_share"],
                           "agreement_top_ge_70pct": ag["top"] >= TARGET["agreement_top"]}}
    (Path(refinement_dir) / MEASURED.name).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1, sort_keys=True))
    return out


def main(argv):
    a = list(argv)
    if not a or a[0] not in ("prepare", "ingest"):
        sys.exit(__doc__)
    cmd, opts = a[0], {"--wave": "1", "--answers-dir": str(DEFAULT_OUT), "--out": str(DEFAULT_OUT), "--refinement-dir": str(REFINEMENT), "--synonyms": str(tp.SYNONYMS)}
    write = "--no-write" not in a
    rest = [x for x in a[1:] if x != "--no-write"]
    for i in range(0, len(rest), 2):
        if rest[i] not in opts:
            sys.exit(__doc__)
        opts[rest[i]] = rest[i + 1]
    if cmd == "prepare":
        prepare(int(opts["--wave"]), opts["--answers-dir"], opts["--out"], write)
    else:
        ingest(int(opts["--wave"]), opts["--answers-dir"], opts["--refinement-dir"], opts["--synonyms"])


if __name__ == "__main__":
    main(sys.argv[1:])
