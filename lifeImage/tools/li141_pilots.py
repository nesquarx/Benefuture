#!/usr/bin/env python3
"""LI.141(c) / LI.142 pilot batches, version 4 (lead review of the v3 pilots; LI.97: tiny, 10 tasks per batch and a check variant each; no runner is run here).

  python3 tools/li141_pilots.py --freeze            writes data/library/li141/pilot_items_v4.json (the 10 + 10 items, chosen once from the registry; reviewed, then never re-sampled)
  python3 tools/li141_pilots.py --out DIR           builds the four batches into DIR from the frozen items
  python3 tools/li141_pilots.py --tracked           builds them into data/batches/library/ (the tracked files; never done by a test)

`outside10`: for 10 of the 11 subgroup-denominator bank events, a task for the rate WITHIN the outside group (a share of that group; `target` names it and its share of the population); the anchors are the registry's rates
shown within their own measured population, and `on_group` says which are measured on the group itself (none are: the registry holds no rate measured on children or on people over 74). Code multiplies the answer
by the group's population share (`rarity_gates.checked_outside_part`) and refuses one above the group's share. `deriv10`: the 10 held-out events of the LI.139 pilot; the card offers registry rates, the totals whose words
overlap the statement and the population groups; `data/library/li141/derivation_cards_report.json` says which events have figures that could compose, and which have none.

Determinism: the items are frozen in a tracked file, ordered by id; a build reads only that file and the prompt, so a later change of the bank or the anchor pool cannot rewrite a built batch (the v3 pilots were
rewritten with different task ids when the pool moved). The builder writes nowhere unless told where."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lifeimage import event_rarity as er  # noqa: E402
from lifeimage import final_match as fm  # noqa: E402
from lifeimage import rarity_approx as ra  # noqa: E402
from lifeimage import rarity_cards as rc  # noqa: E402
from lifeimage import rarity_gates as rg  # noqa: E402
from lifeimage.governed import governed  # noqa: E402

TRACKED = ROOT / "data" / "batches" / "library"
FROZEN = ROOT / "data" / "library" / "li141" / "pilot_items_v4.json"
REPORT = ROOT / "data" / "library" / "li141" / "derivation_cards_report.json"
VERSION = 4
GROUP_IDS = ["li119.r1.01", "li119.r1.02", "li119.r1.10", "li119.r1.11", "li119.r2.06", "li119.r2.08", "li119.r2.10", "li119.r3.01", "li119.r3.03", "li119.r3.23", "li119.r3.26"]


def outside_items(n=10):
    evs = {e["id"]: e for e in fm.load_events(fm.EVENTS)}
    cards = rc.rate_cards()
    items = []
    for i in GROUP_IDS[:n]:
        e, g = evs[i], rg.outside_group_of(i)
        src = e["notes"]["prevalence"]["source"]["name"]
        pool = [c for c in cards if c["source_name"] != src]
        near = sorted(ra.nearest(e["statement"], [], pool, k=governed("rarity.approx.anchors_max") - 2), key=lambda c: c["id"])
        items.append({"id": f"{i}.outside", "statement": e["statement"], "domains": [], "anchors": [rc.view(c) for c in near],
                      "target": {"kind": "share_within_group", "group": g["who"], "group_share_of_population": round(g["outside_share"], 4)}})
    return items


def deriv_items():
    truth = json.loads((ROOT / "data" / "library" / "li139" / "pilot10_truth.json").read_text(encoding="utf-8"))  # the LI.139 pilot's 10 events and their sourced truth (fixed, never re-sampled)
    seen = {}
    for name in ("candidate_event_rarity.v3.deriv10.jsonl",):  # their statements and domains, as the v3 pilot showed them
        for l in (TRACKED / name).read_text(encoding="utf-8").splitlines()[1:]:
            t = json.loads(l)["input"]
            seen[t["event_id"]] = {"id": t["event_id"], "statement": t["statement"], "domains": t["domains"]}
    items = [seen[i] for i in sorted(truth)]
    out, events = [], {}
    for it in items:
        t = truth[it["id"]]
        item = {"id": it["id"], "statement": it["statement"], "domains": it["domains"], "hold_out": t["source"], "hold_out_share": t["share"]}
        cards = rc.derivation_cards(item)
        out.append({"id": it["id"], "statement": it["statement"], "domains": it["domains"], "anchors": cards, "target": {"kind": "share_of_population"}})
        events[it["id"]] = _composable(it["statement"], cards)
    return out, events


def _composable(statement, cards):
    """What the card offers for a composition, by kind, and whether anything on it could compose: a total next to a rate of the same family (shared content words), or a rate measured on a subgroup next to the population
    group figure that converts it. A judgement of the card's structure, not of the runner's answer."""
    kinds = {k: [c["id"] for c in cards if c["kind"] == k] for k in ("rate", "total", "population")}
    tok = ra._tokens(statement)
    fam = [c["id"] for c in cards if c["kind"] == "total" and len(tok & ra._tokens(c["label"])) >= 2]
    sub = [c["id"] for c in cards if c["kind"] == "rate" and c["measured_on"] != "the whole population"]
    comp = bool(fam and kinds["rate"]) or bool(sub and any(p != "pg.total" for p in kinds["population"]))
    why = ("a total of the event's own family and a rate to compose with it" if fam and kinds["rate"] else
           "a subgroup rate and the population group that converts it" if sub and any(p != "pg.total" for p in kinds["population"]) else
           "nothing composes: no total of the event's family, and no subgroup rate with its population conversion")
    return {"figures": {k: len(v) for k, v in kinds.items()}, "totals_of_the_family": fam, "subgroup_rates": sub, "composable": comp, "why": why}


def freeze():
    deriv, events = deriv_items()
    out = outside_items()
    FROZEN.parent.mkdir(parents=True, exist_ok=True)
    FROZEN.write_text(json.dumps({"outside10": out, "deriv10": deriv}, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    on_group = sum(any(a["on_group"] for a in it["anchors"]) for it in out)
    n = sum(e["composable"] for e in events.values())
    REPORT.write_text(json.dumps({"events": events, "summary": {"events": len(events), "composable": n, "none_compose": len(events) - n,
                                                                "outside_tasks_with_anchor_measured_on_the_group": on_group, "outside_tasks": len(out),
                                                                "registry_rates_measured_on_children_or_older_people": len(rc.on_group_anchors("")),
                                                                "note": "Judged from the card's structure; the runners decide whether a derivation holds."}}, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {"outside_on_group": on_group, "composable": n}


def main(out=None, tracked=False):
    if out is None and not tracked:
        raise SystemExit("give --out DIR, or --tracked to rewrite the tracked batches (never from a test)")
    dest = TRACKED if out is None else Path(out)
    dest.mkdir(parents=True, exist_ok=True)
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    wrote = []
    for name in ("outside10", "deriv10"):
        items = sorted(frozen[name], key=lambda i: i["id"])
        for v in (0, 1):
            p = dest / f"candidate_event_rarity.v{VERSION}.{name}{'v1' if v else ''}.jsonl"
            p.write_text("\n".join(er.build_batch(items, variant=v, prompt_version=VERSION)) + "\n", encoding="utf-8")
            wrote.append(str(p))
    return wrote


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--tracked", action="store_true")
    a = ap.parse_args()
    if a.freeze:
        print(freeze())
    else:
        print("\n".join(main(a.out, a.tracked)))
