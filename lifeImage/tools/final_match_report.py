"""LI.122 final-match measures of a stage (read only). Agreement with `intended_domains` is agreement with the generator's INTENT, not with gold.

  python3 tools/final_match_report.py --stage stage1 [--source events|candidates]

Prints: agreement of the chosen coarse domains with the generator's intent, check-variant agreement, admitted vs candidates, map_ready counts before and after, proposals and promotions, field balance.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lifeimage import bank_v4 as b  # noqa: E402
from lifeimage import final_match as fm  # noqa: E402
from lifeimage import sf_depth as sd  # noqa: E402


def stage_report(stage, source="events", builder=None, version=fm.VERSION):
    builder = builder or fm.Builder()
    entries = None
    if source == "candidates":
        from build_final_match_batches import candidate_entries
        entries = candidate_entries()
    events = fm.load_events(fm.EVENT_SOURCES[source]) if source in ("candidate_events", "source_first") else None
    sources, mains, checks = fm.load_stage(stage, events=events, entries=entries, version=version)
    sources = sd.enrich(sources)  # depth the source's wording fixes, or a validated `source_depth` answer: added to the notes after the match, so no matcher input changes
    try:  # an action reviewed one stage's match: a later stage's report never applies it (it lapses)
        matched = {i: fm.stage_order(stage) for i in mains}
    except fm.ValidationError:  # a scratch stage name with no global number
        matched = None
    res = fm.ingest(sources, mains, checks, parents_of=builder.fine_parents, actions=fm.load_review_actions(), matched_stage=matched)
    rep = fm.report(sources, mains, checks, res, bank=b.load(b.V4), sector_of=builder.sector_of, cards=builder.cards)
    return sources, mains, checks, res, rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True)
    ap.add_argument("--version", type=int, default=fm.NEXT_STAGE_VERSION)
    ap.add_argument("--source", choices=("events", "candidates", "candidate_events", "source_first"), default="events")
    a = ap.parse_args()
    print(json.dumps(stage_report(a.stage, a.source, version=a.version)[4], indent=1, ensure_ascii=False))
