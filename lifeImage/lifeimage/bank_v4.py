"""Bank schema v4 (LI.120): an event-type entry carries everything needed to draw it onto the map.

v4 entry = every v3 field, plus
  roles[*].agency_mix, .weight_basis (`agency_mix.py`); a role migrated from v3's single agency is one entry of weight 1, basis `production_share`,
      marked `migrated: true` (nothing was judged; a mix beyond migration is a later reading);
  domains  [{id, channel, weight, reason}] at coarse and fine level (angle, colour, spread): ids from the vocabularies `credentials.py` checks, weights
      in (0, 1] summing to 1 per level present; `[]` means not yet mapped (a gap, never a guess);
  rarity   {share_pure, share_global_by_stage?, share_by_relative_age?, share_by_birth_cohort?, share_by_prior_experience?, context_rates?, typical_age?}
      validated by the credentials validators (against the entry's own prevalence block: cohort, basis, source);
  provenance {sources, confidence, notes?}; `notes` are the final matcher's research notes (LI.119-120), stored here and never shown to the blind
      extractor, the statement writer, the task builders or the deterministic extractor: those read `blind_view(entry)` or check `assert_notes_absent`.
`map_ready(entry)` reports which map inputs an entry has: angle and colour (a domain at either level), radius (rarity.share_pure), depth (frequency, duration)."""
import copy
import json
from pathlib import Path

from . import credentials as cr
from .agency_mix import TOL, validate_agency_mix, validate_weight_basis
from .library import _line, _num, validate_event_type_v3
from .validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
V3 = ROOT / "data" / "library" / "event_types_v3.jsonl"
V4 = ROOT / "data" / "library" / "event_types_v4.jsonl"
GAPS = ROOT / "data" / "library" / "bank_v4_gaps.json"
V4_ENTRY_KEYS = ("domains", "rarity", "provenance")
V4_OPTIONAL_KEYS = ("unassigned_weight", "bank_id", "rarity_tier")  # `unassigned_weight` {level: weight}: what a level's dropped domains held (LI.124 bank write); `bank_id`: the stable bank id
V3_ROLE_KEYS = ("role", "agency", "who")
ROLE_V4_KEYS = ("agency_mix", "weight_basis", "migrated")
DOMAIN_KEYS = {"id", "channel", "weight", "reason"}  # optional: confidence (LI.121: below the admission floor a domain is a candidate)
CANDIDATES = ROOT / "data" / "library" / "bank_v4_candidates.jsonl"
RARITY_OPTIONAL = ("share_global_by_stage", "share_by_relative_age", "share_by_birth_cohort", "share_by_prior_experience", "context_rates", "typical_age")
MAP_INPUTS = ("angle", "colour", "radius", "depth")


def _bad(msg):
    raise ValidationError(f"bank v4: {msg}")


def domain_level(domain_id):
    return "fine" if domain_id.startswith("f.") else "coarse"


def v3_view(entry):
    """The entry as v3 stores it (v4 additions removed)."""
    e = {k: v for k, v in entry.items() if k not in V4_ENTRY_KEYS and k not in V4_OPTIONAL_KEYS}
    e["roles"] = [{k: v for k, v in r.items() if k in V3_ROLE_KEYS} for r in entry["roles"]]
    return e


def validate_unassigned(unassigned, domains, name="entry"):
    """`unassigned_weight` is {coarse|fine: weight in (0, 1]}: the weight of the level's domains that did not survive confirmation or a gate, never renormalised onto the survivors. Per level, the
    survivors' weights plus the unassigned weight sum to 1; a level with no surviving domain carries 1."""
    if unassigned in (None, {}):
        return {}
    if not isinstance(unassigned, dict) or not set(unassigned) <= {"coarse", "fine"}:
        _bad(f"{name}: unassigned_weight is {{coarse?, fine?}}")
    for lv, w in unassigned.items():
        if not _num(w, 0, 1) or not w > 0:
            _bad(f"{name}: unassigned_weight.{lv} is a number in (0, 1]")
        have = sum(d["weight"] for d in domains if domain_level(d["id"]) == lv)
        if abs(have + w - 1) > TOL:
            _bad(f"{name}: {lv} domain weights {have} plus unassigned_weight {w} must sum to 1")
    return unassigned


def validate_domains(domains, name="entry", unassigned=None):
    if not isinstance(domains, list):
        _bad(f"{name}: domains is a list ([] when not yet mapped)")
    by_level = {}
    for d in domains:
        if not isinstance(d, dict) or not DOMAIN_KEYS <= set(d) <= DOMAIN_KEYS | {"confidence"}:
            _bad(f"{name}: each domain is {{id, channel, weight, reason[, confidence]}}")
        if "confidence" in d and not _num(d["confidence"], 0, 1):
            _bad(f"{name}: domain confidence is a number in [0, 1]")
        if d["id"] not in cr.known_domain_ids():
            _bad(f"{name}: domain id {d['id']!r} is in neither the coarse nor the fine vocabulary")
        if d["channel"] not in cr.CHANNELS:
            _bad(f"{name}: domain channel is one of {list(cr.CHANNELS)}")
        if not _num(d["weight"], 0, 1) or not d["weight"] > 0:
            _bad(f"{name}: domain weight is a number in (0, 1]")
        if not _line(d["reason"], 300):
            _bad(f"{name}: domain reason is one non-empty line")
        by_level.setdefault(domain_level(d["id"]), []).append(d)
    un = validate_unassigned(unassigned, domains, name)
    for level, ds in by_level.items():
        if len({d["id"] for d in ds}) != len(ds):
            _bad(f"{name}: {level} domains repeat an id")
        if level not in un and abs(sum(d["weight"] for d in ds) - 1) > TOL:
            _bad(f"{name}: {level} domain weights must sum to 1, not {sum(d['weight'] for d in ds)}")
    return domains


def validate_rarity(rarity, entry, name="entry"):
    if not isinstance(rarity, dict) or "share_pure" not in rarity or not set(rarity) <= {"share_pure", *RARITY_OPTIONAL}:
        _bad(f"{name}: rarity is {{share_pure, optional {', '.join(RARITY_OPTIONAL)}}}")
    cr._validate_prevalence_checked(dict(entry["prevalence"], **rarity))  # the credentials validators, over the entry's own cohort, basis and source
    return rarity


RARITY_TIERS = ("sourced", "approximated")


def validate_rarity_tier(entry, name="entry"):
    """`rarity_tier` (LI.139) is `sourced` or `approximated`; absent reads as sourced. An approximated entry's prevalence source is kind `approximation` and no other is; the derivation is in the entry's
    notes line (`rarity_approx.notes_line`), not in a structured field."""
    tier = entry.get("rarity_tier", "sourced")
    if tier not in RARITY_TIERS:
        _bad(f"{name}: rarity_tier is one of {list(RARITY_TIERS)}")
    kind = entry["prevalence"]["source"]["kind"]
    if (tier == "approximated") != (kind == "approximation"):
        _bad(f"{name}: rarity_tier {tier!r} does not match the prevalence source kind {kind!r} (an approximated entry's source is an approximation, and only it)")
    return tier


def validate_provenance(pv, name="entry"):
    if not isinstance(pv, dict) or not {"sources", "confidence"} <= set(pv) <= {"sources", "confidence", "notes", "review"}:
        _bad(f"{name}: provenance is {{sources, confidence[, notes]}}")
    if not _num(pv["confidence"], 0, 1):
        _bad(f"{name}: provenance.confidence is a number in [0, 1]")
    if not isinstance(pv["sources"], list) or not pv["sources"]:
        _bad(f"{name}: provenance.sources is a non-empty list of sources")
    for s in pv["sources"]:
        cr._validate_source(s, pv["confidence"])
    if "notes" in pv and not (isinstance(pv["notes"], str) and pv["notes"].strip()):
        _bad(f"{name}: provenance.notes is non-empty text")
    for rv in pv.get("review", []):
        if not isinstance(rv, dict) or set(rv) != {"field", "old", "new", "reason", "reviewer"}:
            _bad(f"{name}: provenance.review is a list of {{field, old, new, reason, reviewer}}")
    return pv


def validate_event_type_v4(entry):
    if not isinstance(entry, dict):
        _bad("entry is not an object")
    name = entry.get("task_id", entry.get("name", "entry"))
    for k in V4_ENTRY_KEYS:
        if k not in entry:
            _bad(f"{name}: missing {k}")
    for r in entry["roles"]:
        for k in ROLE_V4_KEYS[:2]:
            if k not in r:
                _bad(f"{name}: role {r.get('role')!r} is missing {k}")
        if not set(r) <= set(V3_ROLE_KEYS + ROLE_V4_KEYS):
            _bad(f"{name}: role {r['role']!r} has unknown keys")
        validate_agency_mix(r["agency_mix"], r["agency"], f"{name}/{r['role']}")
        validate_weight_basis(r["weight_basis"], f"{name}/{r['role']}")
        if "migrated" in r and r["migrated"] is not True:
            _bad(f"{name}: role.migrated is true or absent")
    validate_rarity_tier(entry, name)
    validate_event_type_v3(v3_view(entry))
    validate_domains(entry["domains"], name, entry.get("unassigned_weight"))
    validate_rarity(entry["rarity"], entry, name)
    validate_provenance(entry["provenance"], name)
    return entry


def migrate_v3(et):
    """A v3 entry as v4, carrying only what v3 holds: single agencies become one-entry mixes, `prevalence.share_engaged` (a share of the named cohort)
    becomes `rarity.share_pure`, the prevalence and frequency sources become `provenance.sources`; domains stay empty (v3 has none)."""
    e = copy.deepcopy(et)
    for r in e["roles"]:
        r["agency_mix"] = [{"agency": r["agency"], "weight": 1, "scope": "the event"}]
        r["weight_basis"] = "production_share"
        r["migrated"] = True
    pv = et["prevalence"]
    sources = [copy.deepcopy(pv["source"])]
    dp = et["frequency"].get("daily_participation")
    if dp:
        sources.append(copy.deepcopy(dp["source"]))
    e["domains"] = []
    e["rarity"] = {"share_pure": pv["share_engaged"]}
    e["provenance"] = {"sources": sources, "confidence": pv["confidence"]}
    return e


def map_placed_by(entry):
    """Which level places the entry on the map (angle, colour): "fine" when it has a fine domain (fine preferred), else "coarse", else None."""
    levels = {domain_level(d["id"]) for d in entry.get("domains") or [] if isinstance(d, dict) and "id" in d}
    return "fine" if "fine" in levels else "coarse" if "coarse" in levels else None


def map_ready(entry):
    """{angle, colour, radius, depth}: which map inputs the entry carries. Angle and colour need at least one domain at either level (`map_placed_by` says which placed it; fine preferred, since a level
    keeps only its confirmed domains); radius needs `rarity.share_pure`; depth needs frequency (per, typical) and duration (value, unit)."""
    dom = map_placed_by(entry) is not None
    r = entry.get("rarity")
    fr, du = entry.get("frequency"), entry.get("duration")
    depth = (isinstance(fr, dict) and "per" in fr and "typical" in fr and isinstance(du, dict) and "value" in du and "unit" in du)
    return {"angle": dom, "colour": dom, "radius": isinstance(r, dict) and "share_pure" in r, "depth": bool(depth)}


def map_ready_counts(entries):
    out = {k: 0 for k in MAP_INPUTS}
    out["complete"] = 0
    for e in entries:
        m = map_ready(e)
        for k in MAP_INPUTS:
            out[k] += m[k]
        out["complete"] += all(m.values())
    out["entries"] = len(entries)
    return out


def blind_view(entry):
    """The entry with the matcher's notes removed: what any extractor, writer or task builder may read."""
    e = copy.deepcopy(entry)
    if isinstance(e.get("provenance"), dict):
        e["provenance"].pop("notes", None)
    return e


def assert_notes_absent(task_input, entry):
    """Raises if the entry's research notes appear anywhere in a task input (the guard of the blind/writer builders and the deterministic extractor)."""
    notes = (entry.get("provenance") or {}).get("notes")
    if notes and notes in json.dumps(task_input, ensure_ascii=False):
        raise ValidationError("task input carries provenance.notes: the final matcher's notes never reach a blind task")
    return task_input


def admit_floor():
    from .governed import governed
    return governed("bank.admit_confidence")


GATES = ("domain", "rarity", "relations", "depth")


def gates(floor=None):
    """{claim: least confidence} of the LI.124 gates (`bank.gate.*`); an explicit `floor` (the deprecated single floor) overrides all four."""
    from .governed import governed
    return {k: (governed(f"bank.gate.{k}") if floor is None else floor) for k in GATES}


def admit_gated(entry, gt=None):
    """(bank entry or None, candidate rows) under the claim-specific gates (LI.124): a domain below `gate.domain` leaves the entry as a candidate with its reason; the others stay with their original weights
    (never renormalised) and the weight the leavers held is recorded per level as `unassigned_weight` (added to any the entry already carries). A level is absent only when no domain in it survives. The entry needs at
    least one domain (fine or coarse) left and `rarity.share_pure`, whose confidence the caller has gated against `gate.rarity`, else it is wholly a candidate. The entry's own `provenance.confidence` names no claim and is not gated."""
    gt = gates() if gt is None else gt
    e, out, keep = copy.deepcopy(entry), [], []
    un = dict(e.get("unassigned_weight") or {})
    for d in e["domains"]:
        c = d.get("confidence")
        if c is None or c < gt["domain"]:
            lv = domain_level(d["id"])
            out.append(_cand(entry, f"domains.{lv}", d, c, f"domain confidence {c} is below the gate bank.gate.domain {gt['domain']}"))
            un[lv] = round(un.get(lv, 0) + d["weight"], 9)
        else:
            keep.append(d)
    e["domains"] = keep
    e.pop("unassigned_weight", None)
    if un:
        e["unassigned_weight"] = un
    if not keep or "share_pure" not in (e.get("rarity") or {}):
        out.append(_cand(entry, "entry", entry, (entry.get("provenance") or {}).get("confidence"),
                         "an entry needs at least one domain at or above bank.gate.domain and rarity.share_pure at or above bank.gate.rarity"))
        return None, out
    return e, out


def _cand(entry, field, value, confidence, reason):
    return {"id": entry.get("task_id", entry.get("name")), "field": field, "value": value, "confidence": confidence, "reason": reason,
            "sources": (entry.get("provenance") or {}).get("sources", [])}


def admit(entry, floor=None):
    """(bank entry or None, candidate rows) under the admission floor `bank.admit_confidence` (LI.121). An entry with no stated or a below-floor
    `provenance.confidence` is wholly a candidate; otherwise a domain (or a `rarity.context_rates` label) below the floor leaves the entry and becomes a
    candidate row, and a domain level whose remaining weights no longer sum to 1 leaves whole (never renormalised: that would invent weights).
    Candidate rows are {id, field, value, confidence, reason, sources}, the shape the later refinement mechanism reads."""
    floor = admit_floor() if floor is None else floor
    conf = (entry.get("provenance") or {}).get("confidence")
    if isinstance(conf, bool) or not isinstance(conf, (int, float)):
        return None, [_cand(entry, "entry", entry, None, "no stated confidence: a candidate, not a bank entry")]
    if conf < floor:
        return None, [_cand(entry, "entry", entry, conf, f"provenance.confidence {conf} is below the admission floor {floor}")]
    e, out = copy.deepcopy(entry), []
    keep = []
    for d in e["domains"]:
        c = d.get("confidence")
        if c is not None and c < floor:
            out.append(_cand(entry, f"domains.{domain_level(d['id'])}", d, c, f"domain confidence {c} is below the admission floor {floor}"))
        else:
            keep.append(d)
    for level in {domain_level(d["id"]) for d in e["domains"]}:
        ds = [d for d in keep if domain_level(d["id"]) == level]
        if ds and len(ds) != len([d for d in e["domains"] if domain_level(d["id"]) == level]) and abs(sum(d["weight"] for d in ds) - 1) > TOL:
            out.append(_cand(entry, f"domains.{level}", ds, None, f"the {level} weights no longer sum to 1 after dropping below-floor domains; not renormalised"))
            keep = [d for d in keep if domain_level(d["id"]) != level]
    e["domains"] = keep
    cr_ = e["rarity"].get("context_rates")
    if cr_:
        kept = {}
        for key, labels in cr_.items():
            ok = {l: v for l, v in labels.items() if v["confidence"] >= floor}
            for l, v in labels.items():
                if l not in ok:
                    out.append(_cand(entry, f"rarity.context_rates.{key}.{l}", v, v["confidence"], f"context rate confidence {v['confidence']} is below the admission floor {floor}"))
            if ok:
                kept[key] = ok
        if kept:
            e["rarity"]["context_rates"] = kept
        else:
            del e["rarity"]["context_rates"]
    return e, out


def admit_bank(entries, floor=None):
    """(admitted entries, candidate rows) over a list of migrated entries; order kept."""
    bank, cands = [], []
    for en in entries:
        e, c = admit(en, floor)
        if e is not None:
            bank.append(e)
        cands += c
    return bank, cands


def gap_report(entries, candidates=()):
    """Exact counts of what the bank still lacks, with the loud `degraded` substitutions of the migration and the candidates held out (LI.121)."""
    n = len(entries)
    migrated = sum(1 for e in entries for r in e["roles"] if r.get("migrated"))
    roles = sum(len(e["roles"]) for e in entries)
    missing = {"domains": sum(1 for e in entries if not e["domains"]),
               "agency_mix_beyond_migration": sum(1 for e in entries if all(r.get("migrated") for r in e["roles"])),
               "roles_migrated_single_agency": migrated, "roles": roles,
               "provenance_notes": sum(1 for e in entries if "notes" not in e["provenance"])}
    for k in RARITY_OPTIONAL:
        missing[f"rarity.{k}"] = sum(1 for e in entries if k not in e["rarity"])
    degraded = []
    cand_entries = {c["id"] for c in candidates if c["field"] == "entry"}
    if candidates:
        degraded.append({"mechanism": "admission floor bank.admit_confidence", "substitute": "candidates file, not the bank",
                         "entries": len(cand_entries), "reason": f"{len(candidates)} candidate rows below the floor or without stated confidence"})
    if missing["domains"]:
        degraded.append({"mechanism": "domains (angle, colour)", "substitute": "none: empty list, not drawable", "entries": missing["domains"],
                         "reason": "v3 carries no domains and the repo holds no deterministic event-type to domain mapping (hetus_map maps types to survey rows, not domains)"})
    if migrated:
        degraded.append({"mechanism": "agency_mix", "substitute": "single-agency mix of weight 1, basis production_share, migrated true", "entries": missing["agency_mix_beyond_migration"],
                         "reason": "v3 records one agency per role; no mix was judged"})
    degraded.append({"mechanism": "rarity", "substitute": "share_pure from prevalence.share_engaged (share of the named cohort); privileged inputs absent", "entries": n,
                     "reason": "v3 holds the cohort share only; global, relative-age, birth-cohort, experience, context rates and typical age are unsourced"})
    return {"bank": "event_types_v4", "entries": n, "floor": admit_floor(), "candidates": {"rows": len(candidates), "entries": len(cand_entries)},
            "missing": missing, "degraded": degraded}


def load(path=V4):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
