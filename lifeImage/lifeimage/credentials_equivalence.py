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


def _normalise(e):
    """The entry with its region folded to the vocabulary. The record is `equivalent` when that is a record id ('cred.…', the real report's
    convention, `instrument` then being the report's section label), else `instrument` (an id or alias, `equivalent` being prose)."""
    if not isinstance(e, dict):
        return e
    e = dict(e)
    if isinstance(e.get("region"), str):
        e["region"] = _region(e["region"])
    if isinstance(e.get("equivalent"), str) and e["equivalent"].startswith("cred."):
        e["_label"], e["_describe"], e["instrument"] = e.get("instrument"), e.get("band") or "", e["equivalent"]
    else:
        e["_label"], e["_describe"] = e.get("instrument"), e.get("equivalent")
    return e


def _share(e):
    return e["share_cohort"] if "share_cohort" in e else e["share"]


def _check_entry(e):
    """Reason string if the entry itself is unusable, else None."""
    if not isinstance(e, dict) or not ENTRY_KEYS <= set(e):
        return f"entry lacks {sorted(ENTRY_KEYS - set(e)) if isinstance(e, dict) else 'fields'}"
    if e["region"] not in known_regions():
        return f"unknown region {e['region']!r} (see regions.json)"
    s = _share(e)
    if isinstance(s, bool) or not isinstance(s, (int, float)) or not 0 < s <= 1:
        return "share is outside (0, 1]"
    if "share_global" in e:
        g = e["share_global"]
        if isinstance(g, bool) or not isinstance(g, (int, float)) or not 0 < g <= s:
            return "share_global must be in (0, share_cohort]"
        if not isinstance(e.get("age_source"), str) or not e["age_source"].strip():
            return "age_source (the UN WPP edition) is required with share_global"
    elif "age_source" in e:
        return "age_source given without share_global"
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


def _prevalence(e, cohort):
    host = urlparse(e["sources"][0]).netloc or "source"
    pv = {"share_engaged": float(_share(e)), "basis": _basis(e.get("_label", e["instrument"]), e.get("_describe", e["equivalent"]), e["arithmetic"], e["population"]),
          "cohort": e.get("cohort") or cohort,
          "source": {"kind": "statistic", "name": f"Equivalence report source (provisional): {host}", "url": e["sources"][0], "year": None, "region": e["region"]},
          "confidence": min(float(e["confidence"]), estimate_confidence_cap())}
    if "share_global" in e:
        pv["share_global"], pv["age_source"] = float(e["share_global"]), e["age_source"]
    return pv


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
        rows.append({"instrument": d.get("instrument"), "region": d.get("region"), "action": action, "reason": reason, "warnings": warn,
                     **(meta or {"domains_added": [], "domain_conflicts": [], "note_set": False, "level": None})})

    for e in entries:
        e = _normalise(e)
        bad = _check_entry(e)
        if bad:
            row(e, "rejected", bad)
            continue
        rec = _find(out, e["instrument"])
        if rec is None:
            sk = e.get("record")
            if not sk:
                row(e, "skipped", "unknown instrument and no `record` skeleton to create it from")
                continue
            new = dict(copy.deepcopy(sk), prevalence=_prevalence(e, sk.get("cohort") or "adulthood"))
            new.pop("cohort", None)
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
            row(e, "created", "new record from skeleton", meta)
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
        entry = dict(_prevalence(e, main["cohort"]), region=e["region"])
        regs = copy.deepcopy(reg)
        if idx is None:
            regs.append(entry)
        else:
            regs[idx] = entry
        rec["prevalence_by_region"] = regs
        try:
            validate_credential(rec)
        except ValidationError as ex:
            undo()
            row(e, "rejected", f"resulting record invalid: {ex}")
            continue
        row(e, "created" if idx is None else "updated", "regional estimate", meta)
    return out, rows


def format_table(rows):
    """A fixed-width table of created/updated/skipped/rejected rows: level, domains (+added !conflicts), note, reason."""
    cols = ("action", "instrument", "region", "level", "domains", "note", "reason")

    def cells(r):
        dom = f"+{len(r['domains_added'])}" + (f" !{len(r['domain_conflicts'])}" if r["domain_conflicts"] else "")
        conflict = f" (kept existing channel: {', '.join(r['domain_conflicts'])})" if r["domain_conflicts"] else ""
        return [r["action"], str(r["instrument"]), str(r["region"]), str(r["level"] or "-"), dom, ("yes" if r["note_set"] else "-") + (f" ({len(r['warnings'])} warn)" if r["warnings"] else ""), r["reason"] + conflict]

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
