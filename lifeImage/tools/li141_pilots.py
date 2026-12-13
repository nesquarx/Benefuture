#!/usr/bin/env python3
"""LI.141(c) / LI.142 pilot batches (LI.97: tiny, one batch of about 10 tasks per kind; no runner is run here).

  python3 tools/li141_pilots.py            writes data/batches/library/candidate_event_rarity.v3.{outside10,deriv10}[v1].jsonl

`outside10`: the outside-group approximation (LI.141c): for 10 of the 11 subgroup-denominator bank events, the event restated for the people the survey leaves out, anchors the nearest sourced classes (the
event's own source held out). The runner answers `approximated` (picks) exactly as for LI.139; the answer's share is the whole-population share of outside-group people doing it, which `rarity_gates.normalise_all_age`
adds to the group part (`data/library/li141/outside_approx.json` is written from the ingested answers, never by hand). `deriv10`: the LI.142 derivation pilot, the 10 held-out events of the LI.139 pilot, prompt v3,
whose truth (`li139/pilot10_truth.json`) is the sourced rate the derivations are back-tested against; a runner may answer `derived` or `approximated`. Both variants (LI.126) are written."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lifeimage import event_rarity as er  # noqa: E402
from lifeimage import final_match as fm  # noqa: E402
from lifeimage import rarity_approx as ra  # noqa: E402
from lifeimage import rarity_gates as rg  # noqa: E402
from lifeimage.governed import governed  # noqa: E402

OUT = ROOT / "data" / "batches" / "library"
GROUP_IDS = ["li119.r1.01", "li119.r1.02", "li119.r1.10", "li119.r1.11", "li119.r2.06", "li119.r2.08", "li119.r2.10", "li119.r3.01", "li119.r3.03", "li119.r3.23", "li119.r3.26"]
OUTSIDE_WORDS = {"16-74": "children under sixteen and people over seventy-four", "16+": "children under sixteen", "15+": "children under fifteen", "18+": "children and teenagers under eighteen"}


def outside_items(n=10):
    pool = ra.build_pool()
    evs = {e["id"]: e for e in fm.load_events(fm.EVENTS)}
    items = []
    for i in GROUP_IDS[:n]:
        e = evs[i]
        src = e["notes"]["prevalence"]["source"]["name"]
        g = rg.denominator_group(e["notes"]["prevalence"])
        who = OUTSIDE_WORDS[g[0]]
        own = [a for a in pool if a["source_name"] == src]
        near = ra.nearest(e["statement"], [], [a for a in pool if a["source_name"] != src and a["share_pure"] not in {x["share_pure"] for x in own}], k=governed("rarity.approx.anchors_max") - 2)
        items.append({"id": f"{i}.outside", "statement": f"{e['statement']} (Restated for {who}: how common is this among them, as a share of the whole population?)", "domains": [], "anchors": [ra.runner_view(a) for a in near]})
    return items


def deriv_items():
    return ra.pilot_items(10)[0]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    wrote = []
    for name, items in (("outside10", outside_items()), ("deriv10", deriv_items())):
        for v in (0, 1):
            p = OUT / f"candidate_event_rarity.v3.{name}{'v1' if v else ''}.jsonl"
            p.write_text("\n".join(er.build_batch(items, variant=v, prompt_version=3)) + "\n", encoding="utf-8")
            wrote.append(str(p.relative_to(ROOT)))
    print("\n".join(wrote))


if __name__ == "__main__":
    main()
