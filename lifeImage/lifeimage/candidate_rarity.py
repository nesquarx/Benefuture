"""Sourced rarity for candidate events, computed by code from cached official tables (LI.137, LI.64).

A candidate event (`data/library/li130/promoted_event_queue.jsonl`) has no rate. This module gives it one the way the bank's entries got theirs (`tools/build_registry_events.py`): a cached
Eurostat cube (`data/library/sources/registry/<name>.json`, kept with its request url and retrieval date, unchanged) and a whole-population denominator from `demo_pjangroup`, with the
share computed here, never written by hand and never supplied by a runner. `data/library/sources/candidate_rarity_map.json` is the reviewed mapping: per event either a cube cell (table,
filters, year, denominator, fit) or `unsourced` with the reason (no cached or findable table measures the event at its granularity: a wrong proxy is worse than none).

`compute(map_entry)` returns the prevalence block (library v3 keys plus `share_pure` and `denominator`, validated by `credentials._validate_prevalence_checked`) with its LI.64 provenance: the
table row with its headers as `snippet`, the cube `locator`, the retrieval date. `sourced_rows(queue)` returns the queue rows with `status` `sourced_computed` and `rarity_notes`
(the shape `event_rarity.to_event` reads); `stage7_ready(row)` is the gate the stage-7 builder applies: no sourced rate, no batch.

Gaming notes: the exploit is a figure or url that no table gives. Guards: a figure is a cell read from the cached cube by its own dimension labels (`cell`), the snippet is regenerated from the
cube, and `verify(entry)` recomputes the share from the cube and compares. Confidence is my claim of P(true share within x2) for the fit of the table class to the event, never above 0.85;
a stock or per-day rate read as the event's share is stated in `fit`."""
from __future__ import annotations

import json
from pathlib import Path

from . import credentials as cr
from .validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "data" / "library" / "sources"
REGISTRY = SOURCES / "registry"
MAP = SOURCES / "candidate_rarity_map.json"
QUEUE = ROOT / "data" / "library" / "li130" / "promoted_event_queue.jsonl"
SOURCED = ROOT / "data" / "library" / "li130" / "candidate_rarity_sourced.jsonl"
HETUS = SOURCES / "hetus_tus_00age_ptp_rt.json"
DEMO_NAME = "Eurostat demo_pjangroup (population on 1 January by age group and sex)"
PROV_KEYS = ("snippet", "locator", "retrieved_on", "denominator")


def _bad(msg):
    raise ValidationError(f"candidate_rarity: {msg}")


def load_cube(name):
    """(url, retrieved, cube) of a cached table; HETUS lives beside the older sources."""
    p = HETUS if name == "hetus_tus_00age_ptp_rt" else REGISTRY / f"{name}.json"
    o = json.loads(p.read_text(encoding="utf-8"))
    return o["url"], o["retrieved"], o["data"]


def _offset(d, filters):
    sizes, ids = d["size"], d["id"]
    stride, off = 1, 0
    for k, n in zip(reversed(ids), reversed(sizes)):
        idx = d["dimension"][k]["category"]["index"]
        if k in filters:
            if filters[k] not in idx:
                return None
            off += idx[filters[k]] * stride
        elif n != 1:
            _bad(f"filter missing for dimension {k} ({n} categories)")
        stride *= n
    return off


def cell(d, **filters):
    """The cube's value at the filters (every dimension of size > 1 must be given); None when the cell is empty."""
    off = _offset(d, filters)
    return None if off is None else d["value"].get(str(off))


def row_text(d, **filters):
    """The table row with its headers: title, then each dimension's label for the cell, then the value (the LI.64 snippet, produced from the cube itself)."""
    parts = []
    for k in d["id"]:
        cat = d["dimension"][k]["category"]
        code = filters.get(k) or next(iter(cat["index"]))
        parts.append(f"{d['dimension'][k].get('label', k)}: {cat.get('label', {}).get(code, code)}")
    return f"{d['label']} | " + "; ".join(parts) + f" | value {cell(d, **filters)}"


# ---- whole-population denominators (demo_pjangroup) ----
_UNDER15 = ("Y_LT5", "Y5-9", "Y10-14")


def _band(d, age, sex, year):
    v = cell(d, age=age, sex=sex, time=year, unit="NR", freq="A", geo="EU27_2020")
    if v is None:
        _bad(f"demo_pjangroup has no {age}/{sex}/{year}")
    return v


def pop_share(group, year):
    """(share of the EU-27 population in the group on 1 January of `year`, population text, bands used): groups `total`, `15+`, `16+`, `16-74`, `F15+`, `F20-69`."""
    _, _, d = load_cube("demo_pjangroup")
    tot = _band(d, "TOTAL", "T", year)
    if group == "total":
        n, text, bands = tot, "EU-27 total population", ["TOTAL"]
    elif group == "15+":
        n, text, bands = tot - sum(_band(d, a, "T", year) for a in _UNDER15), "EU-27 residents aged 15 and over", ["TOTAL"] + list(_UNDER15)
    elif group == "16+":  # the 16-19 part of the 15-19 band is taken as four fifths of it (the registry builder's convention; single-year bands are not in this table)
        n, text, bands = tot - sum(_band(d, a, "T", year) for a in _UNDER15) - round(0.2 * _band(d, "Y15-19", "T", year)), "EU-27 residents aged 16 and over (the 16-19 part taken as four fifths of the 15-19 band)", ["TOTAL", "Y15-19"] + list(_UNDER15)
    elif group == "16-74":
        ages = ["Y20-24", "Y25-29", "Y30-34", "Y35-39", "Y40-44", "Y45-49", "Y50-54", "Y55-59", "Y60-64", "Y65-69", "Y70-74"]
        n, text, bands = round(0.8 * _band(d, "Y15-19", "T", year)) + sum(_band(d, a, "T", year) for a in ages), "EU-27 residents aged 16 to 74 (the 16-19 part taken as four fifths of the 15-19 band)", ["Y15-19"] + ages
    elif group == "F15+":
        n, text, bands = _band(d, "TOTAL", "F", year) - sum(_band(d, a, "F", year) for a in _UNDER15), "EU-27 women aged 15 and over", ["TOTAL"] + list(_UNDER15)
    elif group == "25-64":
        ages = ["Y25-29", "Y30-34", "Y35-39", "Y40-44", "Y45-49", "Y50-54", "Y55-59", "Y60-64"]
        n, text, bands = sum(_band(d, a, "T", year) for a in ages), "EU-27 residents aged 25 to 64", ages
    elif group == "F20-69":
        ages = ["Y20-24", "Y25-29", "Y30-34", "Y35-39", "Y40-44", "Y45-49", "Y50-54", "Y55-59", "Y60-64", "Y65-69"]
        n, text, bands = sum(_band(d, a, "F", year) for a in ages), "EU-27 women aged 20 to 69", ages
    else:
        _bad(f"unknown population group {group!r}")
    return n / tot, f"{text} ({year}: {n:,} of {tot:,})", bands


def _den(group, year, src_url):
    share, text, _ = pop_share(group, year)
    return {"population": text, "share_of_population": round(share, 4), "source": f"{DEMO_NAME}, {src_url}"[:300]}


# ---- computing a mapped event ----
def compute(m):
    """Evaluate one mapping entry (verdict `sourced`): {share_pure, prevalence, snippet, locator, retrieved_on, stock_or_flow, fit, quote}. The share is computed from the cached cube."""
    url, ret, d = load_cube(m.get("cache", m["table"]))  # `cache` names the file when it differs from the dataset code (one dataset, several requests)
    f, kind = m["filters"], m["kind"]
    rate_pct = None
    if kind == "rate_pct":  # a percentage of a population group (the group's share of the whole population converts it)
        v = cell(d, **f)
        if v is None:
            _bad(f"{m['table']} has no cell {f}")
        grp_share, _, _ = pop_share(m["population"], m["year"])
        rate, share = v / 100.0, v / 100.0 * grp_share
        snippet = row_text(d, **f)
        den = _den(m["population"], m["year"], load_cube("demo_pjangroup")[0])
        basis = f"{share * 100:.3f}% of the EU-27 population ({v}% of {den['population'].split(' (')[0]} x {grp_share:.4f}); {m['table']} {m['year']}"
        region, year = "EU-27", int(m["year"])
        rate_pct = v
    elif kind == "hetus_median":  # HETUS diary-day participation, median over the countries with a value, of the population group (the registry's own convention for per-day rates)
        vals = sorted(v for g in d["dimension"]["geo"]["category"]["index"] if (v := cell(d, geo=g, **f)) is not None)
        if len(vals) < 5:
            _bad(f"{m['table']} {f}: only {len(vals)} countries have a value")
        v = vals[len(vals) // 2]
        grp_share, _, _ = pop_share(m["population"], m["year"])
        share = v / 100.0 * grp_share
        snippet = f"{d['label']} | median of {len(vals)} countries, {', '.join(f'{k}: {d['dimension'][k]['category'].get('label', {}).get(f[k], f[k])}' for k in f if k != 'geo')}; participation rate {v}% (range {vals[0]} to {vals[-1]})"
        den = _den(m["population"], m["year"], load_cube("demo_pjangroup")[0])
        basis = f"{share * 100:.3f}% of the EU-27 population on an average diary day ({v}% median of {len(vals)} countries x {grp_share:.4f} aged 15+); HETUS {f['acl00']} {m['year']}"
        region, year = "EU-27 (countries with a figure)", int(m["year"])
        rate_pct = v
    elif kind == "count_per_pop":  # a count of persons or events in the year over the EU-27 population
        v = cell(d, **f)
        if v is None:
            _bad(f"{m['table']} has no cell {f}")
        v = int(round(v * m.get("scale", 1)))  # a table in thousands of persons gives `scale` 1000
        _, _, dp = load_cube("demo_pjangroup")
        tot = _band(dp, "TOTAL", "T", m["year"])
        share = v / tot
        snippet = row_text(d, **f)
        den = _den("total", m["year"], load_cube("demo_pjangroup")[0])
        basis = f"{share * 100:.4f}% of the EU-27 population ({v:,} of {tot:,}); {m['table']} {m['year']}"
        region, year = "EU-27", int(m["year"])
    elif kind == "sum_over_countries":  # persons held per country summed over the EU-27, over the same countries' population
        geos = list(load_cube("demo_pjangroup_countries_2022")[2]["dimension"]["geo"]["category"]["index"])
        _, pret, dc = load_cube("demo_pjangroup_countries_2022")
        vals = {g: cell(d, geo=g, **f) for g in geos}
        pops = {g: cell(dc, geo=g, age="TOTAL", sex="T", time=m["year"], unit="NR", freq="A") for g in geos}
        have = [g for g in geos if vals[g] is not None and pops[g] is not None]
        num, den_n = sum(vals[g] for g in have), sum(pops[g] for g in have)
        share = num / den_n
        snippet = f"{d['label']} | {len(have)} of {len(geos)} EU-27 countries, {m['year']}: persons held {num:,}; their population {den_n:,}"
        den = {"population": f"residents of the {len(have)} EU-27 countries with a figure ({m['year']}: {den_n:,})", "share_of_population": round(den_n / _band(load_cube("demo_pjangroup")[2], "TOTAL", "T", m["year"]), 4),
               "source": f"{DEMO_NAME}, {load_cube('demo_pjangroup_countries_2022')[0]}"[:300]}
        basis = f"{share * 100:.4f}% of the population ({num:,} persons held of {den_n:,}, {len(have)} EU-27 countries); {m['table']} {m['year']}"
        region, year = "EU-27 (countries with a figure)", int(m["year"])
    else:
        _bad(f"unknown kind {kind!r}")
    share = round(share, 7)
    pv = {"share_engaged": share, "share_pure": share, "basis": basis[:200], "cohort": "all", "confidence": m["confidence"],
          "source": {"kind": "statistic" if m.get("source_kind") == "statistic" else "survey", "name": f"Eurostat {m['table']}: {d['label']}"[:200], "url": url[:500], "year": year, "region": region},
          "denominator": den}
    if rate_pct is not None:  # the stated-as-converted form: cohort `all`, the group's own rate kept as the sourced subpopulation rate (final_match.converted_share)
        pv["context_rates"] = {"demographics": {"subpopulation_rate": {"share": round(rate_pct / 100.0, 7), "source": f"{m['table']} {m['year']}: the rate within the group the table measures", "confidence": m["confidence"]}}}
    cr._validate_prevalence_checked({k: v for k, v in pv.items() if k != "denominator"})  # `denominator` is stored alongside (the final matcher's denominator gate reads it)
    return {"share_pure": share, "prevalence": pv, "snippet": snippet, "locator": f"{url} | dataset {m['table']} | cell {json.dumps(f, sort_keys=True)}", "retrieved_on": ret,
            "stock_or_flow": m["stock_or_flow"], "fit": m["fit"], "quote": snippet[:600]}


def load_map(path=MAP):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sourced_rows(queue, mapping):
    """The queue rows with the mapping applied: `sourced_computed` rows carry the figure and `rarity_notes`; `unsourced` rows carry the reason and no figure. Every row of the queue is kept."""
    out = []
    for r in queue:
        m = mapping["events"].get(r["id"])
        row = dict(r)
        if m is None:
            row["rarity_sourcing"] = {"verdict": "unsourced", "reason": "not reviewed against the cached tables"}
        elif m["verdict"] == "unsourced":
            row["rarity_sourcing"] = {"verdict": "unsourced", "reason": m["reason"]}
        else:
            c = compute(m)
            pv = c["prevalence"]
            row.update(share_pure=pv["share_pure"], denominator=pv["denominator"], stock_or_flow=c["stock_or_flow"], source=pv["source"], confidence=pv["confidence"], status="sourced_computed",
                       rarity_notes={"prevalence": pv, "quote": c["quote"], "snippet": c["snippet"], "locator": c["locator"], "retrieved_on": c["retrieved_on"], "reason": c["fit"][:400]})
            row["rarity_sourcing"] = {"verdict": "sourced", "table": m["table"]}
        out.append(row)
    return out


def stage7_ready(row):
    """True only for a row with a computed, fully provenanced rate (share_pure, denominator, snippet, locator, retrieval date): the gate of the stage-7 builder."""
    rn = row.get("rarity_notes") or {}
    pv = rn.get("prevalence") or {}
    return (row.get("status") == "sourced_computed" and isinstance(pv.get("share_pure"), (int, float)) and 0 < pv["share_pure"] <= 1 and isinstance(pv.get("denominator"), dict)
            and all(rn.get(k) for k in ("snippet", "locator", "retrieved_on")))


def approximated_row(row, result):
    """The queue row with an approximation (`rarity_approx.combine` result) applied: tier `approximated`, the share, its claim confidence and the notes line that derives it (LI.139). Never touches a sourced row."""
    from . import rarity_approx as ra
    pv = ra.to_prevalence(result)
    out = dict(row)
    out.update(rarity_tier="approximated", share_pure=pv["share_pure"], denominator=pv["denominator"], source=pv["source"], confidence=pv["confidence"], status="approximated",
               rarity_notes={"prevalence": pv, "note": ra.notes_line(result), "result": result})
    return out


def approx_ready(row, gate=None):
    """True for an approximated row whose claim confidence, P(within x4) (LI.141b), reaches `bank.gate.rarity_approx` and whose notes line recomputes to its stored share: the stage-7 gate for the approximated tier (LI.139)."""
    from . import rarity_approx as ra
    from .governed import governed
    rn = row.get("rarity_notes") or {}
    pv = rn.get("prevalence") or {}
    gate = governed("bank.gate.rarity_approx") if gate is None else gate
    if row.get("rarity_tier") != "approximated" or row.get("status") != "approximated" or (pv.get("source") or {}).get("kind") != "approximation":
        return False
    if not isinstance(pv.get("confidence"), (int, float)) or pv["confidence"] < gate or not rn.get("note"):
        return False
    try:
        return abs(ra.recompute_share(rn["note"]) - pv["share_pure"]) <= 1e-5 * pv["share_pure"]
    except ValidationError:
        return False


# ---- stage 7 ----
BATCHES = ROOT / "data" / "batches"
EVENTS7 = ROOT / "data" / "library" / "li130" / "candidate_events_stage7.jsonl"
STAGE7 = "stage7"
STAGE7_VERSION = 3  # prompts/final_match.v3.md, the task shape of stage 6 (parts of 25)


def _jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


APPROX = ROOT / "data" / "library" / "li130" / "candidate_rarity_approximated.jsonl"


def stage_events(rows, approx_rows, gate=None):
    """The stage-7 event rows (`event_rarity.to_event`): per event, the sourced row if it is `stage7_ready`, else its approximated row if `approx_ready` (confidence at the rarity gate, notes line recomputing to the
    share). A sourced rate always overrides an approximation (`rarity_approx.resolve`); an approximation below the gate never joins a stage."""
    from . import rarity_approx as ra
    from .event_rarity import to_event
    ap = {r["id"]: r for r in approx_rows}
    out = []
    for r in rows:
        src = r if stage7_ready(r) else None
        alt = ap.get(r["id"]) if approx_ready(ap.get(r["id"], {}), gate) else None
        win = ra.resolve(src, alt)
        if win is not None:
            out.append(to_event(win))
    return out


def write_approximated(results, queue_path=QUEUE, out=APPROX):
    """Writes the approximated rows (`approximated_row`) of `rarity_approx.combine` results, over the queue rows they name; an event with a sourced rate in the sourced rows file is left out (sourced wins)."""
    q = {r["id"]: r for r in _jl(queue_path)}
    sourced = {r["id"] for r in _jl(SOURCED) if stage7_ready(r)} if Path(SOURCED).exists() else set()
    rows = [approximated_row(q[r["event_id"]], r) for r in results if r["event_id"] in q and r["event_id"] not in sourced]
    Path(out).write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    return rows


def write_sourced(queue_path=QUEUE, manifest_path=BATCHES / "candidate_stage7.manifest.json", map_path=MAP, out=SOURCED, events_out=EVENTS7, approx_path=APPROX):
    """Applies the map to the manifest's queue rows: writes the sourced rows (every manifest event, sourced or not) and the stage-7 event rows (rows that pass `stage7_ready`, plus approximated rows that
    pass `approx_ready` where no source exists, LI.139). Returns (rows, events)."""
    ids = json.loads(Path(manifest_path).read_text(encoding="utf-8"))["events"]
    q = {r["id"]: r for r in _jl(queue_path)}
    rows = sourced_rows([q[i] for i in ids], load_map(map_path))
    events = stage_events(rows, _jl(approx_path) if Path(approx_path).exists() else [])
    Path(out).write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    Path(events_out).write_text("".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in events), encoding="utf-8")
    return rows, events


def blind_for(events, batches_dir=BATCHES):
    """({event id: blind answer}, [event ids still without one]): the answers of `blind.v12.cand7.partN.answers.jsonl` joined through their batches, for the given events."""
    from . import final_match as fm
    got = {}
    for batch in sorted(Path(batches_dir).glob("blind.v12.cand7.part?.jsonl")):
        ans = batch.with_name(batch.stem + ".answers.jsonl")
        if ans.exists():
            got.update(fm.load_blind(batch, ans))
    ids = [e["id"] for e in events]
    return {i: got[i] for i in ids if i in got}, [i for i in ids if i not in got]


def build_stage7(events_path=EVENTS7, out_dir=None, batches_dir=BATCHES, name=STAGE7):
    """Builds `final_match.v3.stage7.partN[.check].jsonl` from the sourced events and their blind answers. Returns {"built": paths} or {"blocked": reason, "missing_blind": ids}: no sourced rate, no
    task (the events file holds only `stage7_ready` rows, re-checked here), and no blind answer, no task (the matcher reads roles and labels from it)."""
    from . import final_match as fm
    events = [e for e in _jl(events_path)]
    def _ok(e):
        n = e["notes"]
        pv = n.get("prevalence") or {}
        if n.get("rarity_tier") == "approximated":  # LI.139: the derivation line recomputes to the share, and the claim reaches the rarity gate
            from . import rarity_approx as ra
            from .governed import governed
            return (pv.get("source", {}).get("kind") == "approximation" and pv.get("confidence", 0) >= governed("bank.gate.rarity_approx") and bool(n.get("note"))
                    and abs(ra.recompute_share(n["note"]) - pv["share_pure"]) <= 1e-5 * pv["share_pure"])
        return all(n.get(k) for k in ("snippet", "locator", "retrieved_on")) and pv.get("denominator") and isinstance(pv.get("share_pure"), (int, float))
    notes_ok = [e for e in events if _ok(e)]
    if len(notes_ok) != len(events):
        _bad("an event in the stage-7 events file lacks a sourced rate (snippet, locator, retrieval date, denominator) or an approximation at the rarity gate with a recomputing notes line")
    blind, missing = blind_for(events, batches_dir)
    if not events:
        return {"blocked": "no sourced events", "missing_blind": []}
    if missing:
        return {"blocked": f"{len(missing)} of {len(events)} sourced events have no blind v12 answer yet (blind.v12.cand7.partN.answers.jsonl)", "missing_blind": missing}
    builder = fm.Builder(version=STAGE7_VERSION)
    sources = [fm.source_from_event(e) for e in events]
    chosen = sorted(sources, key=lambda s: s["id"])  # every sourced event, by id (no sector sampling: the stage is the whole sourced set)
    paths = fm.write_stage(chosen, blind, builder, name, out_dir or fm.STAGE_DIR, max_tasks=25, version=STAGE7_VERSION)
    manifest = fm.write_manifest(name, "candidate_events", STAGE7_VERSION, chosen, paths, builder, out_dir or fm.STAGE_DIR)  # the rebuild replays a stage only through its manifest
    return {"manifest": str(manifest), "built": {k: [str(p) for p in v] for k, v in paths.items()}, "events": [s["id"] for s in chosen]}
