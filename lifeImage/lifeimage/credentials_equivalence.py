"""Equivalence ingest (LI.107): turn an equivalence report's provisional shares into credential records or `prevalence_by_region` entries.

Every figure enters as an estimate: basis "equivalence: EQUIVALENCE_REPORT.md §<instrument>; <equivalent>; <arithmetic>", confidence capped at
`library.estimate_confidence_cap`, `sources[0]` as the prevalence source. A sourced (non-provisional) prevalence is never overwritten: an entry
for the region a record's sourced prevalence already covers is skipped, and an entry for another region is added beside it.

Entry fields: instrument (a record id or alias), band, equivalent, share, population, region, arithmetic, confidence, doubts, sources, and
optionally cohort, domains [{id, channel, reason}] (merged by id; the record keeps its channel on a conflict, reported), note, level (1-3) and `record` (a record skeleton without prevalence, needed only to create a record for an unmatched instrument).
"""
import copy
import re
from urllib.parse import urlparse

from .credentials import (CHANNELS, SCORECARD_KINDS, field_balance, is_provisional, known_domain_ids, known_regions, normalise_alias,
                          note_citation_warnings, validate_credential)
from .library import COHORTS, estimate_confidence_cap
from .validate import ValidationError

REPORT = "EQUIVALENCE_REPORT.md"
ENTRY_KEYS = {"instrument", "band", "equivalent", "share", "population", "region", "arithmetic", "confidence", "doubts", "sources"}


def _basis(inst, equivalent, arithmetic, population, limit=200):
    head = f"equivalence: {REPORT} §{inst}; "
    tail = f"; population: {population}"
    room = limit - len(head) - len(tail)
    body = f"{equivalent}; {arithmetic}"
    if len(body) > room:
        body = body[: max(room - 3, 0)].rstrip() + "..."
    return (head + body + tail)[:limit]


def _region(name):
    """The vocabulary region for a report's region string: itself, or itself without a trailing parenthesis ('European Union (EU-27)')."""
    if name in known_regions():
        return name
    base = re.sub(r"\s*\([^)]*\)\s*$", "", str(name))
    return base if base in known_regions() else name


OPTIONAL_KEYS = ("share_cohort", "share_global", "share_pure", "regional_input_share", "share_global_by_stage", "context_rates", "typical_age", "age_source", "record")
LI110_KEYS = ("share_pure", "share_global_by_stage", "context_rates", "typical_age", "share_cohort", "age_source")


def _normalise(e):
    """The entry with its region folded to the vocabulary and null optional fields dropped. `instrument` names the record the entry is about:
    the skeleton's id when the entry carries a `record` (LI.114: `equivalent` is then the class it maps to, a record id or prose), else the
    given `instrument` when it is a record id in the bank (decided in `ingest`), else `equivalent` when that is a record id ('cred.…', the first
    report's convention, `instrument` then being the report's section label)."""
    if not isinstance(e, dict):
        return e
    e = {k: v for k, v in e.items() if not (k in OPTIONAL_KEYS and v is None)}
    if isinstance(e.get("region"), str):
        e["region"] = _region(e["region"])
    e["_orig"] = e.get("instrument")
    if isinstance(e.get("record"), dict) and isinstance(e["record"].get("id"), str):
        e["_label"], e["_describe"], e["instrument"] = e["record"]["id"], f"class {e.get('equivalent')}", e["record"]["id"]
    elif isinstance(e.get("equivalent"), str) and e["equivalent"].startswith("cred."):
        e["_label"], e["_describe"], e["instrument"] = e.get("instrument"), e.get("band") or "", e["equivalent"]
    else:
        e["_label"], e["_describe"] = e.get("instrument"), e.get("equivalent")
    return e


def _share(e):
    """The cohort share the record's `share_engaged` carries: `share_cohort` when given; for a regional (non-World) entry its
    `regional_input_share` (the regional figure is an input, LI.110), else `share`."""
    if "share_cohort" in e:
        return e["share_cohort"]
    if e.get("region") != "World" and "regional_input_share" in e:
        return e["regional_input_share"]
    return e["share"]


def _is_world(e):
    return e["region"] == "World"


def _num01(x):
    return not isinstance(x, bool) and isinstance(x, (int, float)) and 0 < x <= 1


def _context_split(e):
    """(context_rates dict for the validator, [(region, share, confidence, url, context)] regional inputs, number of contexts not carried).

    `context_rates` is a list of {context, share, source, confidence}. 'sex/demographic:' fills `demographics`, 'barrier/access:' fills `challenges`;
    'region: <name> (...)' with a name in regions.json becomes a regional input (a `prevalence_by_region` entry); 'stage:' is already in
    `share_global_by_stage`; other contexts are arithmetic inputs, already in the entry's arithmetic text, and are not carried."""
    rates, regions, dropped = {}, [], 0
    for c in e.get("context_rates") or []:
        ctx, kind = str(c.get("context", "")), str(c.get("context", "")).split(":")[0].strip()
        ok = _num01(c.get("share")) and isinstance(c.get("source"), str) and c["source"].strip() and not isinstance(c.get("confidence"), bool) \
            and isinstance(c.get("confidence"), (int, float)) and 0 <= c["confidence"] <= 1
        if not ok:
            dropped += 1
        elif kind in ("sex/demographic", "demographic"):
            rates.setdefault("demographics", {})[ctx.split(":", 1)[1].strip()[:80]] = {"share": float(c["share"]), "source": c["source"][:200], "confidence": float(c["confidence"])}
        elif kind == "barrier/access":
            rates.setdefault("challenges", {})[ctx.split(":", 1)[1].strip()[:80]] = {"share": float(c["share"]), "source": c["source"][:200], "confidence": float(c["confidence"])}
        elif kind == "region":
            name = re.split(r"\s+[(]|\s+per\s", ctx.split(":", 1)[1].strip())[0].strip()
            url = re.search(r"https?://[^\s)]+", c["source"])
            if _region(name) in known_regions() and url:
                regions.append((_region(name), float(c["share"]), float(c["confidence"]), url.group(0), ctx))
            else:
                dropped += 1
        elif kind != "stage":
            dropped += 1
    return rates, regions, dropped


def _check_entry(e):
    """Reason string if the entry itself is unusable, else None."""
    if not isinstance(e, dict) or not ENTRY_KEYS <= set(e):
        return f"entry lacks {sorted(ENTRY_KEYS - set(e)) if isinstance(e, dict) else 'fields'}"
    if e["region"] not in known_regions():
        return f"unknown region {e['region']!r} (see regions.json)"
    s = _share(e)
    if isinstance(s, bool) or not isinstance(s, (int, float)) or not 0 < s <= 1:
        return "share is outside (0, 1]"
    for k in ("share", "share_pure", "regional_input_share"):
        if k in e and not _num01(e[k]):
            return f"{k} is outside (0, 1]"
    if "share_global" in e:
        g = e["share_global"]
        if isinstance(g, bool) or not isinstance(g, (int, float)) or not 0 < g <= s:
            return "share_global must be in (0, share_cohort]"
        if not isinstance(e.get("age_source"), str) or not e["age_source"].strip():
            return "age_source (the UN WPP edition) is required with share_global"
    elif _is_world(e):
        # LI.110: for the World, `share` is the worldwide equivalence-class share (weighted by the UN WPP age distributions)
        if not _num01(e["share"]) or e["share"] > s:
            return "share (the worldwide class share) cannot exceed share_cohort"
        if any(k in e for k in LI110_KEYS) and not (isinstance(e.get("age_source"), str) and e["age_source"].strip()):
            return "age_source (the UN WPP edition that weights the worldwide share) is required for a World entry"
    gs = e.get("share_global_by_stage")
    if gs is not None:
        if not isinstance(gs, dict) or not gs:
            return "share_global_by_stage is a non-empty {stage: share}"
        for st, v in gs.items():
            if st not in COHORTS:
                return f"share_global_by_stage stage {st!r} is not a life stage"
            if not _num01(v):
                return f"share_global_by_stage[{st!r}] is outside (0, 1]"
        if not isinstance(e.get("age_source"), str) or not e["age_source"].strip():
            return "age_source is required with share_global_by_stage"
    if "typical_age" in e:
        ta = e["typical_age"]
        if not (isinstance(ta, dict) and set(ta) == {"value", "source"}):
            return "typical_age is {value, source}"
    c = e["confidence"]
    if isinstance(c, bool) or not isinstance(c, (int, float)) or not 0 <= c <= 1:
        return "confidence is outside [0, 1]"
    src = e["sources"]
    if not isinstance(src, list) or not src or not isinstance(src[0], str) or not src[0].startswith(("http://", "https://")):
        return "no usable source url (sources[0])"
    for d in e.get("domains", []) if isinstance(e.get("domains", []), list) else [None]:
        if not isinstance(d, dict) or not {"id", "channel"} <= set(d) <= {"id", "channel", "reason"}:
            return "domains is a list of {id, channel[, reason]}"
        if d["id"] not in known_domain_ids():
            return f"unknown domain id {d['id']!r} (neither coarse nor fine vocabulary)"
        if d["channel"] not in CHANNELS:
            return f"domain channel {d['channel']!r} is not one of {list(CHANNELS)}"
    if "note" in e and not (isinstance(e["note"], str) and e["note"].strip() and len(e["note"]) <= 600):
        return "note is a non-empty string of at most 600 characters"
    if "level" in e and not (isinstance(e["level"], int) and not isinstance(e["level"], bool) and 1 <= e["level"] <= 3):
        return "level is 1, 2 or 3"
    return None


def _merge_meta(rec, e):
    """Union the entry's domains into the record's by id (the record's channel wins a conflict), set note and level; returns the report fields."""
    have = {d["id"]: d for d in rec["domains"]}
    added, conflicts = [], []
    for d in e.get("domains", []):
        if d["id"] in have:
            if have[d["id"]]["channel"] != d["channel"]:
                conflicts.append(d["id"])
            if "reason" in d and "reason" not in have[d["id"]]:
                have[d["id"]]["reason"] = d["reason"]
        else:
            nd = {k: d[k] for k in ("id", "channel", "reason") if k in d}
            rec["domains"].append(nd)
            have[d["id"]] = nd
            added.append(d["id"])
    if "note" in e:
        rec["note"] = e["note"]
    if "level" in e:
        rec["level"] = e["level"]
    return {"domains_added": added, "domain_conflicts": conflicts, "note_set": "note" in e, "level": e.get("level")}


def _prevalence(e, cohort, rates=None, regional=False):
    """The prevalence the entry states. World entries (and entries with an explicit `share_global`) carry the worldwide class share as
    `share_global` with its `age_source`; a regional entry's figure is an input (`share_engaged`) and never a global share. `regional=True` builds a
    `prevalence_by_region` entry: class-level extras (stage shares, context rates, typical age) belong to the record's main prevalence."""
    host = urlparse(e["sources"][0]).netloc or "source"
    pv = {"share_engaged": float(_share(e)), "basis": _basis(e.get("_label", e["instrument"]), e.get("_describe", e["equivalent"]), e["arithmetic"], e["population"]),
          "cohort": e.get("cohort") or cohort,
          "source": {"kind": "statistic", "name": f"Equivalence report source (provisional): {host}", "url": e["sources"][0], "year": None, "region": e["region"]},
          "confidence": min(float(e["confidence"]), estimate_confidence_cap())}
    if "share_global" in e:
        pv["share_global"], pv["age_source"] = float(e["share_global"]), e["age_source"]
    elif _is_world(e) and e.get("age_source"):
        pv["share_global"], pv["age_source"] = float(e["share"]), e["age_source"]
    if "regional_input_share" in e:
        pv["regional_input_share"] = float(e["regional_input_share"])
    if not regional:
        if "share_pure" in e:
            pv["share_pure"] = float(e["share_pure"])
        if "share_global_by_stage" in e:
            pv["share_global_by_stage"] = {k: float(v) for k, v in e["share_global_by_stage"].items()}
            pv["age_source"] = e["age_source"]
        if rates:
            pv["context_rates"] = rates
        if "typical_age" in e:
            pv["typical_age"] = copy.deepcopy(e["typical_age"])
    return pv


def _context_regions(e, regions, main_region, have):
    """prevalence_by_region entries for the entry's regional contexts, skipping regions already held (never overwritten) or the main one."""
    out = []
    for name, share, conf, url, ctx in regions:
        if name in have or name == main_region or any(o["region"] == name for o in out):
            continue
        host = urlparse(url).netloc or "source"
        out.append({"share_engaged": share, "basis": _basis(e.get("_label", e["instrument"]), ctx, "sourced regional base rate (context_rates)", e["population"]),
                    "cohort": e.get("cohort") or "all", "confidence": min(conf, estimate_confidence_cap()), "region": name,
                    "source": {"kind": "statistic", "name": f"Equivalence report source (provisional): {host}", "url": url, "year": None, "region": name}})
    return out


def _add_class_extras(main, e, rates):
    """Add-only: class-level fields the record's main prevalence lacks (its sourced numbers are never overwritten). World entries also give the
    pure share and, when it fits under the cohort share, the global share. Returns the names added."""
    added = []
    full = _prevalence(e, main["cohort"], rates)
    keys = ["share_global_by_stage", "context_rates", "typical_age"] + (["share_pure"] if _is_world(e) else [])
    for k in keys:
        if k in full and k not in main:
            main[k] = full[k]
            added.append(k)
    if _is_world(e) and "share_global" in full and "share_global" not in main and full["share_global"] <= main["share_engaged"]:
        main["share_global"] = full["share_global"]
        added.append("share_global")
    if added and "age_source" in full and "age_source" not in main:
        main["age_source"] = full["age_source"]
    return added


def _find(records, inst):
    key = normalise_alias(inst)
    for r in records:
        if r["id"] == inst or any(normalise_alias(n["text"]) == key for n in r["names"]):
            return r
    return None


def ingest(records, entries):
    """(new_records, rows): applies `entries` to a deep copy of `records`; rows are {instrument, region, action, reason, level, domains_added,
    domain_conflicts, note_set} with action one of created, updated, skipped (protected or unmatched) or rejected (the entry or the resulting
    record is invalid). Domains, note and level merge into a matched record even when its prevalence is protected."""
    out = copy.deepcopy(records)
    rows = []

    def row(e, action, reason="", meta=None):
        d = e if isinstance(e, dict) else {}
        warn = note_citation_warnings(d["note"], d.get("sources") or []) if isinstance(d.get("note"), str) else []
        no_age = d.get("region") == "World" and not (isinstance(d.get("age_source"), str) and d["age_source"].strip())  # LI.116: accepted, flagged until backfilled
        rows.append({"instrument": d.get("instrument"), "region": d.get("region"), "action": action, "reason": reason, "warnings": warn, "missing_age_source": no_age,
                     **(meta or {"domains_added": [], "domain_conflicts": [], "note_set": False, "level": None})})

    for e in entries:
        e = _normalise(e)
        bad = _check_entry(e)
        if bad:
            row(e, "rejected", bad)
            continue
        if not e.get("record") and _find(out, e["_orig"] or "") is not None:
            e["instrument"] = e["_orig"]  # the entry names an existing record by its own id
        rec = _find(out, e["instrument"])
        if rec is None:
            sk = e.get("record")
            if not sk:
                row(e, "skipped", "unknown instrument and no `record` skeleton to create it from")
                continue
            rates, regs_in, dropped = _context_split(e)
            new = dict(copy.deepcopy(sk), prevalence=_prevalence(e, sk.get("cohort") or "adulthood", rates))
            new.pop("cohort", None)
            extra = _context_regions(e, regs_in, e["region"], set())
            if extra:
                new["prevalence_by_region"] = extra
            if new.get("kind") in SCORECARD_KINDS:
                new["prevalence"]["band"] = e.get("band")
            meta = _merge_meta(new, e)
            try:
                validate_credential(new)
            except ValidationError as ex:
                row(e, "rejected", f"new record invalid: {ex}")
                continue
            if _find(out, new["id"]) or any(normalise_alias(n["text"]) in {normalise_alias(m["text"]) for r in out for m in r["names"]} for n in new["names"]):
                row(e, "skipped", "new record's id or alias already in the bank")
                continue
            out.append(new)
            row(e, "created", "new record from skeleton" + (f"; {dropped} context rates not carried" if dropped else ""), meta)
            continue
        saved = copy.deepcopy(rec)
        meta = _merge_meta(rec, e)

        def undo():
            rec.clear()
            rec.update(saved)

        main = rec["prevalence"]
        if rec["kind"] in SCORECARD_KINDS and e.get("band") != main.get("band"):
            row(e, "skipped", f"band {e.get('band')!r} differs from the record's band {main.get('band')!r}", meta)
            continue
        if not is_provisional(main) and main["source"]["region"] == e["region"]:
            row(e, "skipped", "sourced prevalence already covers this region; never overwritten", meta)
            continue
        reg = rec.get("prevalence_by_region", [])
        idx = next((i for i, x in enumerate(reg) if x["region"] == e["region"]), None)
        if idx is not None and not is_provisional(reg[idx]):
            row(e, "skipped", "sourced regional prevalence; never overwritten", meta)
            continue
        rates, regs_in, dropped = _context_split(e)
        entry = dict(_prevalence(e, main["cohort"], regional=True), region=e["region"])
        regs = copy.deepcopy(reg)
        if idx is None:
            regs.append(entry)
        else:
            regs[idx] = entry
        regs += _context_regions(e, regs_in, main["source"]["region"] if not is_provisional(main) else None, {x["region"] for x in regs})
        rec["prevalence_by_region"] = regs
        added = _add_class_extras(main, e, rates)
        try:
            validate_credential(rec)
        except ValidationError as ex:
            undo()
            row(e, "rejected", f"resulting record invalid: {ex}")
            continue
        row(e, "created" if idx is None else "updated", "regional estimate" + (f"; class fields added: {', '.join(added)}" if added else "") + (f"; {dropped} context rates not carried" if dropped else ""), meta)
    return out, rows


def format_table(rows):
    """A fixed-width table of created/updated/skipped/rejected rows: level, domains (+added !conflicts), note, reason."""
    cols = ("action", "instrument", "region", "level", "domains", "note", "reason")

    def cells(r):
        dom = f"+{len(r['domains_added'])}" + (f" !{len(r['domain_conflicts'])}" if r["domain_conflicts"] else "")
        conflict = f" (kept existing channel: {', '.join(r['domain_conflicts'])})" if r["domain_conflicts"] else ""
        return [r["action"], str(r["instrument"]), str(r["region"]), str(r["level"] or "-"), dom, ("yes" if r["note_set"] else "-") + (f" ({len(r['warnings'])} warn)" if r["warnings"] else ""), r["reason"] + conflict + ("; NO age_source (LI.116 backfill pending)" if r.get("missing_age_source") else "")]

    data = [cells(r) for r in rows]
    w = [max([len(c)] + [len(d[i]) for d in data]) for i, c in enumerate(cols)]
    line = lambda cs: "  ".join(c.ljust(w[i]) for i, c in enumerate(cs)).rstrip()
    return "\n".join([line(cols)] + [line(d) for d in data])


def format_field_balance(records, limit=0.25):
    """Records by coarse field (first domain), flagging any field above `limit`."""
    b = field_balance(records, limit)
    lines = [f"Field balance ({len(records)} records, coarse field of the first domain; flag above {limit:.0%}):"]
    for f, c in b["counts"].items():
        lines.append(f"  {f:<28} {c:>4}  {b['share'][f]:>6.1%}" + ("  FLAG" if f in b["flagged"] else ""))
    if b["unknown"]:
        lines.append(f"  (no coarse field found for {b['unknown']} records)")
    return "\n".join(lines)
