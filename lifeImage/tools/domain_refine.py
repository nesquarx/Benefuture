"""LI.76 the refinement feed: validated blind answers (blind.v5 and later) refine the domain maps. No model is run here, and nothing enters memberships.

Usage (from the repository root):
  python3 lifeImage/tools/domain_refine.py [--wave1 | --blind-version 5[,6,7]] [--sets controls,fresh] [--corpus NAME] [--answers-dir DIR] [--out-dir DIR] [--no-synonym-log] [--dry-run]

Reads the validated answers `blind.v<N>.<set>.var*.part*.answers.jsonl` in the answers directory (default `data/batches`, gitignored) and writes, into the refinement
directory (default `data/refinement`):
  candidates_v1.jsonl (+ summary_v1.json)   the refinement log (LI.68) with the new sources `blind_frequency` (a blind label's frequency per facet, its world frequency and
                                            the domains it matches) and `leaf_candidate` (a label matching no domain, seen on at least `refine.leaf_min_count` items, with
                                            its proposed parent: the strongest co-occurring existing domain); the earlier records of the same corpus are replaced
  label_cooccurrence_v1.json                label pairs and domain pairs within events, the input to the LI.60 placement clean-up
  blind_synonym_candidates_v1.jsonl         blind labels matching an existing domain label or alias (exact or normalised)
`--wave1` is `--blind-version 7 --sets wave1 --corpus wave1.blind.v7`: the validated `blind.v7.wave1.var*.part*.answers.jsonl` over the wave-1 development catalogue (each event
record also carries its `quantities` and competence `hints`).
Proposals for review, never into memberships. `--dry-run` prints the counts and writes nothing. The corpus name defaults to `blind.v<versions>`.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lifeimage import domain_refine as dr  # noqa: E402
from lifeimage import two_pass as tp  # noqa: E402
from lifeimage.membership import DEFAULT_OUT  # noqa: E402
from lifeimage.refinement import read_log  # noqa: E402


def answer_pairs(answers_dir, versions, sets):
    """The (batch, answers) pairs, with answers present, of the blind versions and sets named."""
    pairs = []
    for v in versions:
        for s in sets:
            for b in sorted(Path(answers_dir).glob(f"blind.v{v}.{s}.var*.part*.jsonl")):
                a = b.with_name(b.name.replace(".jsonl", ".answers.jsonl"))
                if not b.name.endswith(".answers.jsonl") and a.exists():
                    pairs.append((b, a))
    return pairs


def summary(res):
    pair = lambda t: f"{t[0]} ~ {t[1]}: {t[2]}"
    return {"corpus": res["corpus"], "prompt_versions": res["prompt_versions"], "events": res["corpus_events"], "items": res["corpus_items"],
            "labels_per_facet": {rel: len(v) for rel, v in res["frequency"].items()}, "distinct_labels": len(res["world_frequency"]),
            "synonym_candidates": len(res["synonyms"]), "synonym_candidates_new_alias": sum(1 for s in res["synonyms"] if s["new_alias"]),
            "leaf_candidates": len(res["leaves"]), "leaf_candidates_with_parent": sum(1 for l in res["leaves"] if l["parent"]),
            "domain_pairs": len(res["cooccurrence"]["domain_pairs"]), "label_pairs": len(res["cooccurrence"]["label_pairs"]),
            "top_label_pairs": [pair(t) for t in res["cooccurrence"]["label_pairs"][:10]],
            "top_domain_pairs": [pair(t) for t in res["cooccurrence"]["domain_pairs"][:10]]}


if __name__ == "__main__":
    args = sys.argv[1:]
    opts = {}
    for flag in ("--blind-version", "--sets", "--corpus", "--answers-dir", "--out-dir"):
        if flag in args:
            i = args.index(flag)
            opts[flag] = args[i + 1]
            del args[i:i + 2]
    dry, use_log = "--dry-run" in args, "--no-synonym-log" not in args
    if "--wave1" in args:
        opts = {"--blind-version": "7", "--sets": "wave1", "--corpus": "wave1.blind.v7", **opts}
    if set(args) - {"--dry-run", "--no-synonym-log", "--wave1"}:
        sys.exit(__doc__)
    versions = [int(v) for v in opts.get("--blind-version", "5").split(",")]
    sets = opts.get("--sets", "controls,fresh").split(",")
    pairs = answer_pairs(opts.get("--answers-dir", DEFAULT_OUT), versions, sets)
    if not pairs:
        sys.exit(f"no validated blind answers for versions {versions}, sets {sets} in {opts.get('--answers-dir', DEFAULT_OUT)}")
    events = dr.collect_events(pairs)
    res = dr.refine(events, tp.load_domain_cards(), corpus=opts.get("--corpus", "blind.v" + "+".join(map(str, versions))),
                    synonym_log=read_log(tp.SYNONYMS) if use_log else None)
    print(json.dumps(summary(res), indent=1, sort_keys=True))
    if not dry:
        for p in dr.write(res, opts.get("--out-dir", dr.REFINEMENT_DIR)):
            print("wrote", p)
