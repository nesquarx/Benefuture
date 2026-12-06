"""Equivalence ingest (LI.107): turn an equivalence report's provisional shares into credential records or `prevalence_by_region` entries.

Every figure enters as an estimate: basis "equivalence: EQUIVALENCE_REPORT.md §<instrument>; <equivalent>; <arithmetic>", confidence capped at
`library.estimate_confidence_cap`, `sources[0]` as the prevalence source. A sourced (non-provisional) prevalence is never overwritten: an entry
for the region a record's sourced prevalence already covers is skipped, and an entry for another region is added beside it.

Entry fields: instrument (a record id or alias), band, equivalent, share, population, region, arithmetic, confidence, doubts, sources, and
optionally cohort and `record` (a record skeleton without prevalence, needed only to create a record for an unmatched instrument).
"""
import copy
from urllib.parse import urlparse

from .credentials import (SCORECARD_KINDS, is_provisional, known_regions, normalise_alias, validate_credential)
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


def _check_entry(e):
    """Reason string if the entry itself is unusable, else None."""
    if not isinstance(e, dict) or not ENTRY_KEYS <= set(e):
        return f"entry lacks {sorted(ENTRY_KEYS - set(e)) if isinstance(e, dict) else 'fields'}"
    if e["region"] not in known_regions():
        return f"unknown region {e['region']!r} (see regions.json)"
    s = e["share"]
    if isinstance(s, bool) or not isinstance(s, (int, float)) or not 0 < s <= 1:
        return "share is outside (0, 1]"
    c = e["confidence"]
    if isinstance(c, bool) or not isinstance(c, (int, float)) or not 0 <= c <= 1:
        return "confidence is outside [0, 1]"
    src = e["sources"]
    if not isinstance(src, list) or not src or not isinstance(src[0], str) or not src[0].startswith(("http://", "https://")):
        return "no usable source url (sources[0])"
    return None


def _prevalence(e, cohort):
    host = urlparse(e["sources"][0]).netloc or "source"
    return {"share_engaged": float(e["share"]), "basis": _basis(e["instrument"], e["equivalent"], e["arithmetic"], e["population"]),
            "cohort": e.get("cohort") or cohort,
            "source": {"kind": "statistic", "name": f"Equivalence report source (provisional): {host}", "url": e["sources"][0], "year": None, "region": e["region"]},
            "confidence": min(float(e["confidence"]), estimate_confidence_cap())}


def _find(records, inst):
    key = normalise_alias(inst)
    for r in records:
        if r["id"] == inst or any(normalise_alias(n["text"]) == key for n in r["names"]):
            return r
    return None


def ingest(records, entries):
    """(new_records, rows): applies `entries` to a deep copy of `records`; rows are {instrument, region, action, reason} with action one of
    created, updated, skipped (protected or unmatched) or rejected (the entry or the resulting record is invalid)."""
    out = copy.deepcopy(records)
    rows = []

    def row(e, action, reason=""):
        rows.append({"instrument": e.get("instrument") if isinstance(e, dict) else None, "region": e.get("region") if isinstance(e, dict) else None,
                     "action": action, "reason": reason})

    for e in entries:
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
            new = dict(sk, prevalence=_prevalence(e, sk.get("cohort") or "adulthood"))
            new.pop("cohort", None)
            if new.get("kind") in SCORECARD_KINDS:
                new["prevalence"]["band"] = e.get("band")
            try:
                validate_credential(new)
            except ValidationError as ex:
                row(e, "rejected", f"new record invalid: {ex}")
                continue
            if _find(out, new["id"]) or any(normalise_alias(n["text"]) in {normalise_alias(m["text"]) for r in out for m in r["names"]} for n in new["names"]):
                row(e, "skipped", "new record's id or alias already in the bank")
                continue
            out.append(new)
            row(e, "created", "new record from skeleton")
            continue
        main = rec["prevalence"]
        if rec["kind"] in SCORECARD_KINDS and e.get("band") != main.get("band"):
            row(e, "skipped", f"band {e.get('band')!r} differs from the record's band {main.get('band')!r}")
            continue
        if not is_provisional(main) and main["source"]["region"] == e["region"]:
            row(e, "skipped", "sourced prevalence already covers this region; never overwritten")
            continue
        pv = _prevalence(e, main["cohort"])
        reg = rec.setdefault("prevalence_by_region", [])
        idx = next((i for i, x in enumerate(reg) if x["region"] == e["region"]), None)
        if idx is not None and not is_provisional(reg[idx]):
            row(e, "skipped", "sourced regional prevalence; never overwritten")
            if not reg:
                rec.pop("prevalence_by_region")
            continue
        trial = copy.deepcopy(rec)
        entry = dict(pv, region=e["region"])
        if idx is None:
            trial["prevalence_by_region"].append(entry)
        else:
            trial["prevalence_by_region"][idx] = entry
        try:
            validate_credential(trial)
        except ValidationError as ex:
            row(e, "rejected", f"resulting record invalid: {ex}")
            if not rec["prevalence_by_region"]:
                rec.pop("prevalence_by_region")
            continue
        rec["prevalence_by_region"] = trial["prevalence_by_region"]
        row(e, "created" if idx is None else "updated", "regional estimate")
    return out, rows


def format_table(rows):
    """A fixed-width table of created/updated/skipped/rejected rows with their reasons."""
    cols = ("action", "instrument", "region", "reason")
    data = [[str(r[c]) for c in cols] for r in rows]
    w = [max([len(c)] + [len(d[i]) for d in data]) for i, c in enumerate(cols)]
    line = lambda cells: "  ".join(c.ljust(w[i]) for i, c in enumerate(cells)).rstrip()
    return "\n".join([line(cols)] + [line(d) for d in data])
