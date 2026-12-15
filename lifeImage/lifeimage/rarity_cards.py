"""LI.141(c) / LI.142: the cards a rarity runner sees, built from the registry (lead review of the v3 pilots).

Three kinds of registry figure, each with LI.64 provenance, all computed by code from cached tables:
- `rate`: a sourced class (`rarity_approx.build_pool`) shown as its rate WITHIN the population it was measured on (`share`) and that population (`measured_on`), never the whole-population share a
  subgroup survey converts to. `on_group` is True only when the anchor was measured on the very group a task asks about (children, older people), judged from its stated population, never from its label.
- `total`: the TOTAL aggregates of the planned tables (all tertiary students, all doctoral graduates...), the denominators a composition needs (`share` over the whole population).
- `population`: the share of the EU-27 population in an age or sex group (`candidate_rarity.pop_share`), the conversion every subgroup rate needs.
`figure_registry` in `rarity_derive` serves all three, so a derivation may cite any of them and code checks each id.

Gaming notes. The exploits are a card that steers the runner (guard: figures are chosen by code, by domain overlap and word overlap, in id order), a figure that is not sourced (guard: only registry rows), and an
`on_group` flag set to make a poor anchor look right (guard: it reads the anchor's stated population against a fixed pattern; a label cannot set it)."""
from __future__ import annotations

import json
import re
from functools import lru_cache

from . import candidate_rarity as cr
from . import rarity_approx as ra
from . import rarity_gates as rg
from . import source_first as sf

ON_GROUP = re.compile(r"child|pupil|infant|toddler|early childhood|under (?:1\d)\b|aged (?:[0-9]|1[0-4])\b|older|elderly|over 7\d|aged 7[5-9]|75 and|retire", re.I)
POP_GROUPS = (("total", "all residents of the EU-27"), ("15+", "residents of the EU-27 aged 15 and over"), ("16+", "residents of the EU-27 aged 16 and over"), ("16-74", "residents of the EU-27 aged 16 to 74"),
              ("25-64", "residents of the EU-27 aged 25 to 64"), ("F15+", "women of the EU-27 aged 15 and over"))
POP_YEAR = "2022"


def _jl(p):
    import pathlib
    return [json.loads(l) for l in pathlib.Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


@lru_cache(maxsize=1)
def _rate_sources():
    """{event id: (rate within its population, population text)} from the bank rows' own prevalence, the source-first specs and the candidate sourced rows."""
    out = {}
    for e in _jl(ra.BANK):
        pv = e["prevalence"]
        g = rg.denominator_group(dict(pv, cohort="adulthood"))
        out[e["id"]] = (pv["share_engaged"], f"people aged {g[0]}" if g and pv["share_engaged"] != e["rarity"]["share_pure"] else "the whole population")
    for s in rg._specs().values():
        for c in (s["prevalence"].get("context_rates") or {}).values():
            if isinstance(c, dict) and "subpopulation_rate" in c:
                out[s["id"]] = (c["subpopulation_rate"]["share"], s["prevalence"]["denominator"]["population"].split(" (")[0])
    return out


def _share(x):
    return float(f"{x:.6g}")


@lru_cache(maxsize=1)
def rate_cards():
    cards = []
    for a in ra.build_pool():
        rate, on = _rate_sources().get(a["provenance"]["ref"], (a["share_pure"], "the whole population"))
        cards.append({"id": a["id"], "label": a["label"], "share": _share(rate), "measured_on": on, "on_group": bool(ON_GROUP.search(on)), "kind": "rate", "domains": a["domains"], "whole_share": a["share_pure"],
                      "source_name": a["source_name"], "provenance": a["provenance"]})
    return cards


@lru_cache(maxsize=1)
def total_cards():
    """The TOTAL class of each planned table, computed like any class (`candidate_rarity.compute`) from the plan's own filters and its latest year."""
    out = []
    plan = sf.load_plan()
    for tp in plan["tables"]:
        _, _, d = cr.load_cube(tp["cache"])
        dims = sf.class_dims(tp, d)
        for key in ([dict(zip(dims, c)) for c in __import__("itertools").product(*(["TOTAL"] if "TOTAL" in d["dimension"][k]["category"]["index"] else [] for k in dims))] if dims else []):
            base = {**tp["fixed"], **key}
            ys = sf._years(d, tp, base)
            if not ys:
                continue
            m = {"table": tp["table"], "cache": tp["cache"], "kind": tp["kind"], "filters": {**base, "time": ys[0]}, "population": tp["population"], "year": ys[0], "confidence": tp["confidence"],
                 "stock_or_flow": tp["stock_or_flow"], "fit": tp["fit"]}
            if tp.get("scale"):
                m["scale"] = tp["scale"]
            try:
                c = cr.compute(m)
            except Exception:  # noqa: BLE001 - a total with no usable cell is simply not offered
                continue
            out.append({"id": "tt." + sf.spec_id(sf.class_id(tp, key)).split(".")[-1], "label": ("total over every class of the table, everyone who " + tp["what"].format(label="any class").split(": ")[0].replace("any class", "").strip(" :,")).rstrip()[:200], "share": c["share_pure"], "measured_on": "the whole population", "on_group": False,
                        "kind": "total", "domains": [], "whole_share": c["share_pure"], "source_name": c["prevalence"]["source"]["name"],
                        "provenance": {"source": c["prevalence"]["source"], "locator": c["locator"], "retrieved_on": c["retrieved_on"], "snippet": c["snippet"], "confidence": c["prevalence"]["confidence"], "ref": sf.class_id(tp, key)}})
    return out


@lru_cache(maxsize=1)
def population_cards():
    out = []
    for g, text in POP_GROUPS:
        s, desc, _ = cr.pop_share(g, POP_YEAR)
        out.append({"id": f"pg.{g}", "label": text, "share": _share(s), "measured_on": "the EU-27 population", "on_group": False, "kind": "population", "domains": [], "whole_share": _share(s), "source_name": "Eurostat demo_pjangroup",
                    "provenance": {"source": {"kind": "statistic", "name": "Eurostat demo_pjangroup", "url": cr.load_cube("demo_pjangroup")[0], "year": int(POP_YEAR), "region": "EU-27"}, "basis": desc, "confidence": 0.95, "ref": f"pg.{g}"}})
    return out


def registry():
    """{id: card} of every figure a runner may cite."""
    return {c["id"]: c for c in rate_cards() + total_cards() + population_cards()}


def view(c):
    """What a runner sees of a figure: id, label, share, measured_on, on_group, kind (never provenance or the whole-population conversion)."""
    return {k: c[k] for k in ("id", "label", "share", "measured_on", "on_group", "kind")}


def on_group_anchors(group_text):
    """Rate cards whose own population is the outside group (children, older people)."""
    return [c for c in rate_cards() if c["on_group"]]


def derivation_cards(item, k=8):
    """The figures a derivation task shows for an event: the nearest rate classes (the event's own source held out, as in the back-test), the totals whose words overlap the statement (at most 2), and the population groups
    (all residents, 15 and over, and women when the statement is about one). Chosen by code in id order."""
    pool = [c for c in rate_cards() if c["source_name"] != item.get("hold_out") and c["whole_share"] != item.get("hold_out_share")]
    near = ra.nearest(item["statement"], item["domains"], pool, k=k)
    tok = ra._tokens(item["statement"])
    tot = sorted(((-len(tok & ra._tokens(t["label"])), t["id"], t) for t in total_cards() if t["source_name"] != item.get("hold_out")), key=lambda x: x[:2])
    totals = [t for n, _, t in tot[:2] if n < 0]
    female = bool(re.search(r"\b(she|her|woman|women|mother|girl)\b", item["statement"], re.I))
    pops = [c for c in population_cards() if c["id"] in ("pg.total", "pg.15+") or (female and c["id"] == "pg.F15+")]
    return [view(c) for c in sorted(near + totals + pops, key=lambda c: c["id"])]
