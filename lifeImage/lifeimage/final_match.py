"""LI.122 the final matcher: the ONLY step that reads rarity research notes (LI.119). It creates bank v4 values (LI.120) for events and for existing entries, admits them only at or above the
the claim-specific gates `bank.gate.*` (LI.124; the single floor `bank.admit_confidence` is a deprecated alias), and proposes domains the map may grow by.

Flow. A source (a generated event with its notes and blind extraction, or an existing entry with its v3 text and prevalence as notes) -> `Builder.task`: statement, focus, notes, the blind labels,
the roles and a SHORTLIST of candidate domains (`finalmatch.shortlist_k` per level: the deterministic extractor's top domains read from the statement alone, domains matched from the blind labels,
and the generator's `intended_domains`, padded with statement-similar domains, ordered by a hash of event, variant and id: nothing marks a domain's source). A Haiku runner answers (prompt
`prompts/final_match.v1.md`); `validate_final_match_answer` checks it (shortlist-only ids, weights, rarity figures copied from the notes, caps); `ingest` builds v4 records and admits by the floor;
below-floor fields and entries go to the candidates file with reasons, `new_domains` go to the proposals log (`data/library/domain_proposals.jsonl`), never into the canonical domain files.

Gaming notes (each plausible exploit, and its guard):
- inflated confidence: an entry's confidence is capped by the confidence of the notes it rests on and is the minimum over the main and the check variant; a rarity figure must be copied from a path in the
  notes (value-checked), so an unsourced number cannot be written; domain confidences below the floor leave the entry, never renormalised.
- the runner guesses the generator's intent: intended ids are in the shortlist unmarked, mixed with supported and statement-similar ids, order a hash; the agreement with intent is a measure of the
  generator (it is not gold), never an input to admission.
- proposing many domains: at most `finalmatch.max_new_domains` per answer (the answer is rejected, not truncated), a proposal naming a shortlist label is rejected, and a proposal counts only when the
  same event's second variant proposes a matching label under the same parent (`promote`) and the deterministic `domain_refine` matcher finds no existing domain for it.
- copying the notes into reasons: reasons are one line each and never read by any rule; only fields count.
Residual: two variants of one model share their blind spots, so agreement is not independence; promotion only marks a proposal in the log, adopting a domain stays an author-gated step."""
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import bank_v4 as b
from . import credentials as cr
from .agency_mix import heaviest, validate_agency_mix, validate_weight_basis
from .canonical import canonical_json, content_hash
from .governed import governed
from .validate import ValidationError, norm_label

ROOT = Path(__file__).resolve().parent.parent
TASK = "final_match"
VERSION = 1
MODEL = "haiku-subagent-low"
NEXT_STAGE_VERSION = 3  # prompt for stages not yet built (v3 adds the LI.114 relation conventions); existing stage batches stay on 2
LI119 = ROOT / "data" / "library" / "li119"
EVENTS = LI119 / "events_r1_r7_2026-12-12.jsonl"
BLIND_BATCH = LI119 / "blind_v12_r1_r7_batch.jsonl"
BLIND_ANSWERS = LI119 / "blind_v12_r1_r7_2026-12-13_answers.jsonl"
STAGE_DIR = ROOT / "data" / "batches" / "library"
PROPOSALS = ROOT / "data" / "library" / "domain_proposals.jsonl"
# The event files a stage's manifest `source` names (read at call time). `events`: the generator's events (the default, loaded by `load_stage` itself); `candidate_events`: stage 7's sourced candidate
# events (LI.137); `source_first`: the source-first round's events (`tools/source_first.py`). `candidates` is the second input set of bank entries, not an events file.
EVENT_SOURCES = {"events": EVENTS, "candidate_events": ROOT / "data" / "library" / "li130" / "candidate_events_stage7.jsonl", "source_first": ROOT / "data" / "library" / "li130" / "source_first_events.jsonl"}
RERUN_IDS = LI119 / "stage6_rerun_ids.json"  # {event id: why its stage 6 answer is void}: the rebuild holds these events until a `stage6r` answer exists
EVENTS_V4 = ROOT / "data" / "library" / "event_types_v4_events.jsonl"
REVIEW_ACTIONS = ROOT / "data" / "library" / "reviews" / "review_actions.jsonl"
PROMPTS = ROOT / "prompts"
RELATIONS = ("form", "content", "outcome", "setting", "competence")
RARITY_FIELDS = ("share_pure", "typical_age", "share_global_by_stage", "share_by_relative_age", "share_by_birth_cohort", "share_by_prior_experience")
ANSWER_KEYS_V2 = {"no_fine_fits", "no_fine_reason", "frequency", "duration"}
DEPTH_FIELDS = {"frequency": ("per", "typical"), "duration": ("value", "unit")}  # the notes' figure and the parts of it the bank keeps (depth); `duration_basis` / `frequency.basis` is its named source
ANSWER_KEYS = {"task_id", "task_type", "input_hash", "variant", "model", "prompt_version", "verdict", "reason", "domains", "roles", "rarity", "confidence", "new_domains"}
MAX_ROLES = 6
DESC_CHARS = 160
EVENT_PREV_KEYS = ("share_engaged", "basis", "cohort", "confidence", "source", "age_source")


def _rd(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def load_events(path=EVENTS):
    return _rd(path)


def load_blind(batch=BLIND_BATCH, answers=BLIND_ANSWERS):
    """{event id: validated blind answer} joined through the batch task's `item.id`."""
    item = {t["task_id"]: t["input"]["item"]["id"] for t in _rd(batch)[1:]}
    return {item[a["task_id"]]: a for a in _rd(answers)}


# ---- sources ----
def source_from_event(ev):
    return {"id": ev["id"], "kind": "event", "statement": ev["statement"], "focus": ev.get("focus"), "notes": ev["notes"], "intended_domains": ev.get("intended_domains", []),
            "roles": None}


def source_from_entry(entry):
    """A bank entry (v3, or v4 as migrated) as a source: its summary is the statement and its v3 text and prevalence are the notes (the second input set)."""
    e4 = entry if "rarity" in entry else b.migrate_v3(entry)
    notes = {"v3_text": {k: e4[k] for k in ("name", "area", "summary", "setting_hint", "variants_note") if k in e4}
             | {"roles": [{"role": r["role"], "who": r["who"]} for r in e4["roles"]]},
             "prevalence": e4["prevalence"], "frequency": e4["frequency"], "duration": e4["duration"]}
    return {"id": e4["task_id"], "kind": "entry", "statement": e4["summary"], "focus": e4["roles"][0]["who"], "notes": notes, "intended_domains": [],
            "roles": [r["role"] for r in e4["roles"]], "entry": e4}


def blind_event(source):
    """What the blind and deterministic extractors may read: id, text, focus. Never notes, never intent."""
    return {"id": source["id"], "text": source["statement"], "focus": source.get("focus")}


def notes_texts(source):
    n = source["notes"]
    out = [x for x in (n.get("note"), (n.get("prevalence") or {}).get("basis")) if isinstance(x, str) and x.strip()]
    return out


def _is_name(role):
    """A personal name given as a role: one capitalised word with lower-case letters after it (Soren, Beatrice); role labels are lower case, and acronyms (ICT) are not names."""
    return isinstance(role, str) and role.isalpha() and role.istitle()


def _roles(source, blind):
    if source.get("roles"):
        return list(source["roles"])[:MAX_ROLES]
    parts = [(p, e) for e in (blind or {}).get("events", []) for p in e["relational"]["participants"]]
    # a rerun on a statement that names its actor can give the name as the participant's role: the event's layer role (the occupation) stands in for it
    named = [(dict(p, role=e["layers"]["role"]) if _is_name(p["role"]) else p) for p, e in parts]
    foc = [p["role"] for p in named if p.get("focus")] or [p["role"] for p in named]
    out = list(dict.fromkeys(foc or [e["layers"]["role"] for e in (blind or {}).get("events", [])]))
    return out[:MAX_ROLES]


def blind_payload(ans, per_relation=5):
    """The blind extraction's labels, layers and participants, compact; None when the source has none."""
    if not ans:
        return None
    out = []
    for e in ans["events"]:
        lab = {rel: [{"label": x["label"], "weight": x["weight"], "gloss": x["gloss"]} for x in (e["blind"].get(rel) or []) if x["weight"] > 0 and x["label"] != "unknown"][:per_relation]
               for rel in RELATIONS}
        lay = {k: e["layers"].get(k) for k in ("agency", "agency_mix", "weight_basis", "role", "purpose", "sub_skill")}
        out.append({"text": e["text"], "mode": e.get("mode"), "layers": lay, "participants": e["relational"]["participants"], "labels": lab})
    return out


def _label_pairs(ans):
    out = []
    for e in (ans or {}).get("events", []):
        for rel in RELATIONS:
            out += [(x["label"], x["gloss"]) for x in (e["blind"].get(rel) or []) if x["weight"] > 0 and x["label"] != "unknown"]
    return out


# ---- the shortlist and the task ----
class Builder:
    """Shortlists and tasks over the domain cards. `ex` (the deterministic extractor) is built on first use."""

    def __init__(self, cards=None, ex=None, root=ROOT, version=VERSION, expand_fine_children=True):
        # expand_fine_children: fines under the top coarse candidates join the shortlist support (`finalmatch.expand_*`); off only to reproduce batches built before it existed.
        self.version = version  # 2 and later: sector ids stay off the shortlist (a sector is not a coarse domain)
        self.expand_fine_children = expand_fine_children
        from .domain_refine import domain_index
        from .label_map import Shortlister
        from .render.basemap import load_all_cards
        self.cards = cards if cards is not None else load_all_cards(root)
        self._ex, self.root = ex, root
        self.sl = Shortlister(self.cards)
        self.index = domain_index(self.cards)
        self.by_id = {c["id"]: c for c in self.cards}

    @property
    def ex(self):
        if self._ex is None:
            from .det_extract import build_default
            self._ex = build_default(self.root)
        return self._ex

    def level(self, did):
        return self.by_id[did].get("level", "coarse")

    def sector_of(self, did):
        for _ in range(4):
            if did is None or did.startswith("s."):
                return did
            did = self.sl.parents.get(did)
        return "unplaced"

    def support(self, source, blind):
        """{domain: support}: the deterministic extractor's top domains (statement text alone), exact or alias matches of the blind labels, and for a label with none its most similar domain."""
        from .domain_refine import match_label
        be = blind_event(source)
        for nt in notes_texts(source):
            b.assert_notes_absent(be, {"provenance": {"notes": nt}})
        sup = {}
        r = self.ex.extract(be["text"], top=governed("finalmatch.det_top_k"))
        for lv in ("coarse", "fine"):
            for rank, (d, _) in enumerate(r[lv]):
                sup[d] = sup.get(d, 0.0) + 1.0 / (rank + 1)
        for label, gloss in _label_pairs(blind):
            m = match_label(norm_label(label), {label}, self.index)
            if m:
                for d in m:
                    sup[d] = sup.get(d, 0.0) + 1.0
            else:
                top = self.sl.ranked(label, gloss)[:1]
                if top:
                    sup[top[0][1]] = sup.get(top[0][1], 0.0) + 0.5
        if self.expand_fine_children:
            top_c = sorted([d for d in sup if self.level(d) == "coarse"], key=lambda x: (-sup[x], x))[:governed("finalmatch.expand_top_coarse")]
            if top_c:
                parts = [be["text"]] + [x["label"] for e in (blind or {}).get("events", [])
                                        for rel in ("form", "setting") for x in (e["blind"].get(rel) or [])
                                        if x["weight"] > 0 and x["label"] != "unknown"]
                ranked_f = [(sc, d) for sc, d in self.sl.ranked(" ".join(parts), "") if sc > 0 and self.level(d) == "fine"]
                for c in top_c:
                    hit = next((d for _, d in ranked_f if any(p == c for p, _ in self.fine_parents(d))), None)
                    if hit:
                        sup[hit] = sup.get(hit, 0.0) + governed("finalmatch.expand_bonus")
                top_sec = self.sector_of(top_c[0])
                for d in [d for _, d in ranked_f if not self.fine_parents(d) and self.sector_of(d) == top_sec][:governed("finalmatch.expand_sector_fines")]:
                    sup[d] = sup.get(d, 0.0) + governed("finalmatch.expand_bonus")
        return sup

    def shortlist(self, source, blind=None, variant=0, k=None):
        """Entries {id, label, level, parent, description} of at most `k` domains per level, ordered by a hash of (source id, variant, domain id) alone: nothing says which ids came from the
        extractor, the blind labels, padding or the generator's intent. Intended domains are always in (so the agreement with intent is defined); the rest is filled by support, then by similarity."""
        k = governed("finalmatch.shortlist_k") if k is None else k
        sup = self.support(source, blind)
        intended = [d["id"] for d in source.get("intended_domains") or [] if d["id"] in self.by_id]
        ranked_text = None
        chosen = []
        for lv in (("fine", "coarse") if self.version >= 2 else ("coarse", "fine")):
            part = [d for d in dict.fromkeys(intended) if self.level(d) == lv and self._listable(d)][:k]
            for d in sorted(sup, key=lambda x: (-sup[x], x)):
                if len(part) < k and self.level(d) == lv and d not in part and self._listable(d):
                    part.append(d)
            if len(part) < k:
                ranked_text = ranked_text or [d for _, d in self.sl.ranked(source["statement"], "")]
                for d in ranked_text:
                    if len(part) >= k:
                        break
                    if self.level(d) == lv and d not in part and self._listable(d):
                        part.append(d)
            chosen += part
        if self.version >= 2:  # fine first; the chosen fines' known parents join the coarse candidates, unmarked (parentage is soft membership, never required)
            for d in [d for d in chosen if self.level(d) == "fine"]:
                chosen += [p for p, _ in self.fine_parents(d) if p not in chosen]
        order = sorted(chosen, key=lambda d: ((self.level(d) != "fine") if self.version >= 2 else 0, hashlib.sha256(f"{source['id']}:{variant}:{d}".encode()).hexdigest()))
        return [self._entry(d) for d in order]

    def fine_parents(self, did):
        """[(coarse id, weight)] heaviest first: the fine domain's placement (upstream) parents that are coarse domains (never a sector), weights summing to 1."""
        from .fine.cards import placement_parents
        c = self.by_id[did]
        ps = [(i, w) for i, w in (placement_parents(c)[0] if c.get("links") else []) if i in self.by_id and not i.startswith("s.") and w > 0]
        tot = sum(w for _, w in ps)
        return [(i, w / tot) for i, w in ps] if tot else []

    def _listable(self, did):
        return self.version < 2 or not did.startswith("s.")

    def _entry(self, did):
        c, p = self.by_id[did], self.sl.parents.get(did)
        return {"id": did, "label": c["label"], "level": c.get("level", "coarse"), "parent": {"id": p, "label": self.by_id[p]["label"]} if p else None,
                "description": (c.get("description") or "")[:DESC_CHARS]}

    def task(self, source, blind=None, variant=0):
        """The task dict (task card schema) of a source. The input hash is that of the input with the shortlist sorted by id, so every variant of a source shares it."""
        sl = self.shortlist(source, blind, variant)
        base = {"id": source["id"], "statement": source["statement"], "focus": source.get("focus"), "notes": source["notes"], "blind": blind_payload(blind),
                "roles": _roles(source, blind), "shortlist": sorted(sl, key=lambda c: c["id"])}
        h = content_hash(base)
        return {"kind": "task", "task_id": f"{h[:16]}-v{variant}", "task_type": TASK, "prompt_version": self.version, "input_hash": h, "variant": variant, "k": 1,
                "input": dict(base, shortlist=sl), "allowed_verdicts": ["matched"]}


def read_prefix(prompts_dir=PROMPTS, version=VERSION):
    return (Path(prompts_dir) / f"{TASK}.v{version}.md").read_text(encoding="utf-8")


def batch_lines(tasks, model=MODEL, prompts_dir=PROMPTS, version=VERSION):
    header = json.dumps({"kind": "header", "task_type": TASK, "model": model, "prompt_version": version, "prefix": read_prefix(prompts_dir, version)}, sort_keys=True, ensure_ascii=False)
    return [header] + [canonical_json(t) for t in tasks]


def check_sample(sources, share=None):
    """Sources of the check variant: `finalmatch.check_share` of them (all at stage scale), drawn by a hash of the id, in the input order."""
    share = governed("finalmatch.check_share") if share is None else share
    n = max(1, round(len(sources) * share)) if sources else 0
    pick = {s["id"] for s in sorted(sources, key=lambda s: hashlib.sha256(s["id"].encode()).hexdigest())[:n]}
    return [s for s in sources if s["id"] in pick]


# ---- the validator ----
def _conf(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 1


def _line(x, n=300):
    return isinstance(x, str) and bool(x.strip()) and "\n" not in x and len(x) <= n


def _resolve(notes, path):
    cur = notes
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            raise KeyError(path)
        cur = cur[part]
    return cur


def _sourced_depth(notes, key):
    """The notes' frequency or duration as `{from, value}` when they carry it with its parts, a named source and a confidence, else None."""
    src = notes.get(key)
    named = src.get("basis") if key == "frequency" and isinstance(src, dict) else notes.get("duration_basis")
    parts = DEPTH_FIELDS[key]
    if not isinstance(src, dict) or not all(k in src for k in parts) or not _line(named) or not _conf(src.get("confidence")):
        return None
    return {"from": key, "value": {k: src[k] for k in parts}}


def expand_named(notes, answer, fill_depth=False):
    """(answer', errors): the answer with the notes fields it NAMES expanded to `{from, value}` (LI.124 bank write: the runner names the notes fields that apply and never copies a value, since copies were
    mangled: typical_age `{value, source}` written as a bare number, frequency and duration dropped). `rarity` is a list of notes paths (the key is the path's last segment; `share_engaged` is `share_pure`) and
    `frequency` / `duration` are their own names; answers that still carry values pass through (their values are verified as before). `fill_depth` also takes a frequency or duration the answer leaves out when
    the notes source it (a named basis and a confidence): they are single figures of the event's notes, with nothing for the runner to choose. `errors` is a list of `(field, reason)`. The input is not modified."""
    out, errs = dict(answer), []
    rar = answer.get("rarity")
    if isinstance(rar, list):
        out["rarity"] = {}
        for path in rar:
            key = path.rsplit(".", 1)[-1] if isinstance(path, str) else None
            key = "share_pure" if key == "share_engaged" else key
            if key not in RARITY_FIELDS:
                errs.append(("rarity", f"rarity {path!r} names no figure the matcher fills ({list(RARITY_FIELDS)}): name a notes path ending in one"))
            elif key in out["rarity"]:
                errs.append(("rarity", f"rarity names {key} twice"))
            else:
                try:
                    out["rarity"][key] = {"from": path, "value": _resolve(notes, path)}
                except KeyError:
                    errs.append(("rarity", f"rarity: path {path!r} is not in the notes"))
    for key in DEPTH_FIELDS:
        f = answer.get(key)
        if isinstance(f, str):
            if f != key:
                errs.append((key, f"{key} names the notes' own {key!r}, not {f!r}"))
                out.pop(key)
                continue
            got = _sourced_depth(notes, key)
            if got is None:
                errs.append((key, f"the notes carry no {key} with a named source and a confidence; leave it out"))
                out.pop(key)
            else:
                out[key] = got
        elif f is None and fill_depth:
            got = _sourced_depth(notes, key)
            if got is not None:
                out[key] = got
    return out, errs


def adopt_notes_confidence(source, answer, fill_depth=False):
    """(answer', rejected): every rarity, frequency and duration field takes its value AND confidence from the notes (LI.124): the figures and their confidences belong to the notes, the runner only
    decides which fields apply (it names them: `expand_named`), so a confidence it states is ignored. Rarity figures take the notes' prevalence confidence, frequency and duration their own. A field whose value
    differs from the notes' is a copy error: it is dropped and listed in `rejected` ({field, reason}), never silently kept. Domain and relation confidences stay the runner's. Idempotent; the input is not modified."""
    answer, errs = expand_named(source["notes"], answer, fill_depth)
    notes, out, rej = source["notes"], dict(answer), [{"field": f, "reason": f"copy error: {r}"} for f, r in errs]
    rar = {}
    cv = converted_share(notes["prevalence"]) if isinstance(notes.get("prevalence"), dict) else None
    sub = next((c["subpopulation_rate"]["share"] for c in ((notes.get("prevalence") or {}).get("context_rates") or {}).values() if isinstance(c, dict) and isinstance(c.get("subpopulation_rate"), dict)), None)
    for key, f in answer.get("rarity", {}).items():
        try:
            src, conf = _resolve(notes, f["from"]), notes["prevalence"]["confidence"]
        except (KeyError, TypeError):
            rej.append({"field": f"rarity.{key}", "reason": f"path {f.get('from')!r} or the notes' prevalence confidence is not in the notes"})
            continue
        if key == "share_pure" and cv is not None and sub is not None and f.get("value") == sub and f.get("value") != cv:  # an answer that copied the subgroup rate when it was the figure (LI.141c): the all-age share replaces it, loudly
            rej.append({"field": "rarity.share_pure", "mechanism": "converted share", "substitute": "the notes' all-age share_pure",
                        "reason": f"the runner named {f.get('from')!r} ({f['value']}), the subgroup rate; the notes state the all-age share_pure {cv} (LI.141c)"})
            rar[key] = {"from": "prevalence.share_pure", "value": cv, "confidence": conf}
            continue
        if json.dumps(src, sort_keys=True) != json.dumps(f["value"], sort_keys=True):
            rej.append({"field": f"rarity.{key}", "reason": f"copy error: the value differs from the notes' figure at {f['from']!r}"})
            continue
        rar[key] = {"from": f["from"], "value": f["value"], "confidence": conf}
    if cv is not None and "share_pure" in rar and rar["share_pure"]["value"] != cv:  # the `share_engaged` alias carried the subpopulation rate into the radius input
        rej.append({"field": "rarity.share_pure", "mechanism": "converted share", "substitute": "the notes' converted share_pure",
                    "reason": f"the runner named {rar['share_pure']['from']!r} ({rar['share_pure']['value']}), the subpopulation rate; the notes state the whole-population share_pure {cv}"})
        rar["share_pure"] = dict(rar["share_pure"], **{"from": "prevalence.share_pure", "value": cv})
    out["rarity"] = rar
    for key, parts in DEPTH_FIELDS.items():
        f = answer.get(key)
        if f is None:
            continue
        src = notes.get(key)
        if not isinstance(src, dict) or not _conf(src.get("confidence")) or json.dumps(f["value"], sort_keys=True) != json.dumps({k: src.get(k) for k in parts}, sort_keys=True):
            out.pop(key)
            rej.append({"field": key, "reason": f"copy error or no confidence in the notes' {key}: the value must equal the notes' {list(parts)}"})
            continue
        out[key] = {"from": key, "value": f["value"], "confidence": src["confidence"], **({"tier": src["tier"]} if src.get("tier") == "approximated" else {})}  # the tier gates a figure (P.LI140.7)
    return out, rej


def parent_overlap(answer, parents_of):
    """Informational, deterministic: how a v1-shaped answer's coarse domains sit against the known parents of its fine domains (parentage is soft membership, so nothing is required or rejected):
    `parents` (known parents of the chosen fines), `chosen_parents` (those the answer also chose), `unchosen_parents`, `coarse_not_parents` (chosen coarse domains that are no known parent). `parents_of(fine id)` lists
    (coarse id, weight) pairs (`Builder.fine_parents`). Kept per entry so parentage can be reassessed from how the bank evolves."""
    fine = [d["id"] for d in answer["domains"] if d["id"].startswith("f.")]
    coarse = {d["id"] for d in answer["domains"] if not d["id"].startswith("f.")}
    par = sorted({p for f in fine for p, _ in parents_of(f)})
    return {"parents": par, "chosen_parents": sorted(coarse & set(par)), "unchosen_parents": sorted(set(par) - coarse), "coarse_not_parents": sorted(coarse - set(par))}


def validate_final_match_answer(answer, task):
    """Schema, shortlist-only ids, weights per level, channels, confidences in [0, 1], roles of the task with a valid `agency_mix` and `weight_basis`, rarity only as figures copied from a path in the
    notes (each with a confidence), and at most `finalmatch.max_new_domains` new domains that are not on the shortlist. Raises `ValidationError`."""
    inp = task["input"]
    version = task.get("prompt_version", 1)
    allowed = ANSWER_KEYS | ANSWER_KEYS_V2 if version >= 2 else ANSWER_KEYS
    if not set(answer) <= allowed or not {"domains", "roles", "rarity", "confidence"} <= set(answer):
        raise ValidationError(f"final_match answer keys are the runner keys plus domains, roles, rarity, confidence[, new_domains]; got {sorted(answer)}")
    ans, errs = expand_named(inp["notes"], answer)
    if errs:
        raise ValidationError(errs[0][1])
    ids = {c["id"]: c for c in inp["shortlist"]}
    ds = answer["domains"]
    if not isinstance(ds, list) or not ds:
        raise ValidationError("domains is a non-empty list")
    by_level = {}
    for d in ds:
        if not isinstance(d, dict) or set(d) != {"id", "channel", "weight", "reason", "confidence"}:
            raise ValidationError("each domain is exactly {id, channel, weight, reason, confidence}")
        if d["id"] not in ids:
            raise ValidationError(f"domain {d['id']!r} is not on the shortlist")
        if d["channel"] not in cr.CHANNELS:
            raise ValidationError(f"domain channel is one of {list(cr.CHANNELS)}")
        if not b._num(d["weight"], 0, 1) or not d["weight"] > 0:
            raise ValidationError("domain weight is a number in (0, 1]")
        if not _conf(d["confidence"]):
            raise ValidationError("domain confidence is a number in [0, 1]")
        if not _line(d["reason"]):
            raise ValidationError("domain reason is one non-empty line")
        if version >= 2 and d["id"].startswith("s."):
            raise ValidationError(f"domain {d['id']!r} is a sector: sectors are not coarse domains (version 2)")
        by_level.setdefault(ids[d["id"]]["level"], []).append(d)
    cap = governed("finalmatch.max_domains")
    for lv, xs in by_level.items():
        if len({x["id"] for x in xs}) != len(xs):
            raise ValidationError(f"{lv} domains repeat an id")
        if len(xs) > cap:
            raise ValidationError(f"at most {cap} {lv} domains (finalmatch.max_domains), got {len(xs)}")
        if abs(sum(x["weight"] for x in xs) - 1) > 1e-6:
            raise ValidationError(f"{lv} domain weights must sum to 1, not {sum(x['weight'] for x in xs)}")
    if "coarse" not in by_level:
        raise ValidationError("at least one coarse domain is needed")
    if version >= 2:
        stated = answer.get("no_fine_fits")
        if stated is not None and stated is not True:
            raise ValidationError("no_fine_fits is true or absent")
        if stated and "fine" in by_level:
            raise ValidationError("no_fine_fits is true but fine domains are given: give them or drop the claim")
        if stated and not _line(answer.get("no_fine_reason")):
            raise ValidationError("no_fine_fits needs a one-line no_fine_reason")
        if "fine" not in by_level and not stated and any(c["level"] == "fine" for c in inp["shortlist"]):
            raise ValidationError("the shortlist has fine domains: give at least one that fits a clear part of the event (fine first), or state no_fine_fits: true with a no_fine_reason")
    if not _conf(answer["confidence"]):
        raise ValidationError("overall confidence is a number in [0, 1]")
    roles, seen = answer["roles"], set()
    if not isinstance(roles, list) or not roles:
        raise ValidationError("roles is a non-empty list")
    for r in roles:
        want = {"role", "agency_mix", "weight_basis"} | ({"confidence"} if version >= 2 else set())
        if not isinstance(r, dict) or set(r) != want:
            raise ValidationError(f"each role is exactly {{{', '.join(sorted(want))}}}")
        if version >= 2 and not _conf(r["confidence"]):
            raise ValidationError(f"{r.get('role')}: confidence (P each weight is within +/-0.15) is a number in [0, 1]")
        if r["role"] not in inp["roles"] or r["role"] in seen:
            raise ValidationError(f"role {r['role']!r} is not one of the task's roles {inp['roles']} (or is repeated)")
        seen.add(r["role"])
        if not isinstance(r["agency_mix"], list) or not r["agency_mix"]:
            raise ValidationError(f"{r['role']}: agency_mix is a non-empty list")
        validate_agency_mix(r["agency_mix"], heaviest(r["agency_mix"]) if all(isinstance(m, dict) and "agency" in m and isinstance(m.get("weight"), (int, float)) for m in r["agency_mix"]) else None, r["role"])
        validate_weight_basis(r["weight_basis"], r["role"])
    rar = ans["rarity"]
    if not isinstance(rar, dict):
        raise ValidationError("rarity is an object (empty when the notes source nothing)")
    for key, f in rar.items():
        if key not in RARITY_FIELDS:
            raise ValidationError(f"rarity field {key!r} is not one the matcher fills ({list(RARITY_FIELDS)})")
        if not isinstance(f, dict) or not {"from", "value"} <= set(f) <= {"from", "value", "confidence"}:
            raise ValidationError(f"rarity {key}: {{from, value}} (a stated confidence is ignored: the notes' own is taken)")
        if "confidence" in f and not _conf(f["confidence"]):
            raise ValidationError(f"rarity {key}: confidence is a number in [0, 1]")
        try:
            src = _resolve(inp["notes"], f["from"])
        except (KeyError, AttributeError):
            raise ValidationError(f"rarity {key}: path {f['from']!r} is not in the notes") from None
        last = f["from"].rsplit(".", 1)[-1]
        if last != key and not (key == "share_pure" and last == "share_engaged"):
            raise ValidationError(f"rarity {key}: the path {f['from']!r} names another figure")
        if json.dumps(src, sort_keys=True) != json.dumps(f["value"], sort_keys=True):
            raise ValidationError(f"rarity {key}: the value is not the notes' figure at {f['from']!r}; copy it, never estimate it")
    for key, parts in DEPTH_FIELDS.items():
        if key not in ans:
            continue
        f = ans[key]
        if not isinstance(f, dict) or not {"from", "value"} <= set(f) <= {"from", "value", "confidence"}:
            raise ValidationError(f"{key}: {{from, value}} (a stated confidence is ignored: the notes' own is taken)")
        if f["from"] != key:
            raise ValidationError(f"{key}: the path is {key!r} (the notes' own {key})")
        if "confidence" in f and not _conf(f["confidence"]):
            raise ValidationError(f"{key}: confidence is a number in [0, 1]")
        src = inp["notes"].get(key)
        if not isinstance(src, dict) or not all(k in src for k in parts):
            raise ValidationError(f"{key}: the notes carry no {key} with {list(parts)}")
        named = src.get("basis") if key == "frequency" else inp["notes"].get("duration_basis")
        if not _line(named):
            raise ValidationError(f"{key}: the notes name no source (basis) for it; leave it out")
        if json.dumps(f["value"], sort_keys=True) != json.dumps({k: src[k] for k in parts}, sort_keys=True):
            raise ValidationError(f"{key}: the value is not the notes' {list(parts)}; copy it, never estimate it")
    nds = answer.get("new_domains", [])
    if not isinstance(nds, list) or len(nds) > governed("finalmatch.max_new_domains"):
        raise ValidationError(f"new_domains is a list of at most {governed('finalmatch.max_new_domains')} (finalmatch.max_new_domains)")
    listed = {norm_label(c["label"]) for c in inp["shortlist"]}
    known, labels = cr.known_domain_ids(), set()
    for n in nds:
        if not isinstance(n, dict) or set(n) != {"label", "parent_id", "gloss", "evidence"} or not all(_line(n[k]) for k in n):
            raise ValidationError("new_domains entries are exactly {label, parent_id, gloss, evidence}, each one line")
        if len(n["label"].split()) > 6:
            raise ValidationError("new_domains label is at most six words")
        if n["parent_id"] not in known:
            raise ValidationError(f"new_domains parent_id {n['parent_id']!r} is not a domain")
        if norm_label(n["label"]) in listed or norm_label(n["label"]) in labels:
            raise ValidationError(f"new_domains label {n['label']!r} is already on the shortlist (or repeated): not new")
        labels.add(norm_label(n["label"]))
    return answer


# ---- LI.114 / LI.135 solo-activity flag (a count for review, never a rejection) ----
SOLO_ROUTINE_RX = re.compile(r"\b(iron\w*|garden\w*|weed\w*|prun\w*|hobby|knit\w*|tend(s|ed|ing)?|model[- ]building|built a model|kept (hens|bees|chickens|goats|rabbits))\b", re.I)
NO_OUTPUT_RX = re.compile(r"\b(hik\w*|self-stud\w*|meditat\w*|sightsee\w*|stroll\w*)\b", re.I)
NOT_SOLO_RX = re.compile(r"\b(with|together|club|class|course|team|group|bought|buy|purchas\w*|paid|pay|ordered|read|listen\w*|watch\w*)\b", re.I)


def solo_routine_flags(statement, answer):
    """LI.114 and LI.135: a solo routine with an output (ironing, gardening, keeping animals, building a model) is producer 0.7 / participant 0.3, so a lone role
    with a pure agency on such a statement is flagged; a solo activity without an output (hiking, self-study, meditation, sightseeing) is participant 1.0, so a lone
    role carrying any producer share there is flagged. Returns `[{role, agency}]` (the heaviest agency). A purchase, consumption or a stated group is neither.
    Flags are counted by the stage report so a review can see how often the conventions are missed; they never reject an answer."""
    roles = answer.get("roles") or []
    text = statement or ""
    if len(roles) != 1 or NOT_SOLO_RX.search(text):
        return []
    mix = roles[0].get("agency_mix") or []
    if not mix:
        return []
    top = max(mix, key=lambda m: m.get("weight", 0))["agency"]
    if NO_OUTPUT_RX.search(text):
        return [{"role": roles[0]["role"], "agency": top}] if any(m.get("agency") == "producer" and m.get("weight", 0) > 0 for m in mix) else []
    if SOLO_ROUTINE_RX.search(text) and len(mix) == 1 and mix[0].get("agency") in ("producer", "participant"):
        return [{"role": roles[0]["role"], "agency": mix[0]["agency"]}]
    return []


# ---- the record ----
def _top(answer, level, by=None):
    ds = [d for d in answer["domains"] if (d["id"].startswith("f.") if level == "fine" else not d["id"].startswith("f."))]
    return min(ds, key=lambda d: (-d["weight"], d["id"]))["id"] if ds else None


def _coarse_set(answer):
    return {d["id"] for d in answer["domains"] if not d["id"].startswith("f.")}


def agreement(main, check):
    """How far two variants of one source agree: the heaviest coarse (and fine) domain, and the Jaccard of the coarse sets."""
    a, c = _coarse_set(main), _coarse_set(check)
    tf, cf = _top(main, "fine"), _top(check, "fine")
    return {"top_coarse_equal": _top(main, "coarse") == _top(check, "coarse"), "coarse_jaccard": len(a & c) / len(a | c) if a | c else 1.0,
            "top_fine_equal": (tf == cf) if tf and cf else None}


def bank_id(statement):
    """The stable bank id of an entry: `bk.` and the first 12 hex digits of the sha-256 of its whitespace-normalised statement. It does not depend on the event id, the stage or the run, so a re-ingest or a re-numbered
    event keeps the entry's identity; two events with the same statement are one bank entry."""
    return "bk." + hashlib.sha256(" ".join(statement.split()).encode("utf-8")).hexdigest()[:12]


def validate_record(rec):
    """A full entry validates as a v4 entry; an event-born record (no v3 body) is checked on the fields the matcher creates."""
    if "placeholders" in rec:
        return b.validate_event_type_v4(rec)
    name = rec.get("task_id", "record")
    keys = {"id", "bank_id", "task_id", "statement", "roles", "prevalence", "domains", "rarity", "provenance"}
    if not keys <= set(rec) <= keys | set(DEPTH_FIELDS) | {"unassigned_weight", "rarity_tier"}:
        raise ValidationError(f"{name}: an event-born record is {sorted(keys)} plus optional frequency, duration, unassigned_weight")
    if rec["bank_id"] != bank_id(rec["statement"]) or rec["id"] != rec["task_id"]:
        raise ValidationError(f"{name}: id is the event's id and bank_id is derived from the statement")
    for r in rec["roles"]:
        validate_agency_mix(r["agency_mix"], r["agency"], f"{name}/{r['role']}")
        validate_weight_basis(r["weight_basis"], f"{name}/{r['role']}")
    b.validate_domains(rec["domains"], name, rec.get("unassigned_weight"))
    b.validate_rarity(rec["rarity"], rec, name)
    b.validate_rarity_tier(rec, name)
    b.validate_provenance(rec["provenance"], name)
    return rec


@dataclass
class Result:
    admitted: list = field(default_factory=list)
    candidates: list = field(default_factory=list)
    proposals: list = field(default_factory=list)
    degraded: list = field(default_factory=list)
    review_holds: int = 0
    review_corrections: int = 0
    review_lapsed: list = field(default_factory=list)  # actions a later stage's re-match superseded: {id, action, field, review, review_stage, superseded_by}
    parent_overlap: dict = field(default_factory=dict)  # {source id: parent_overlap of its main answer}: informational, only when `parents_of` is given


def converted_share(pv):
    """The notes' whole-population `share_pure` when the prevalence is stated as converted (cohort `all` with the subpopulation rate kept in `context_rates` or `share_global_by_stage`) and carries a
    numeric `share_pure`, else None. There `share_engaged` is the subpopulation rate; without this the matcher's `share_engaged` alias for `share_pure` puts that rate in the radius input."""
    v = pv.get("share_pure")
    if pv.get("cohort") == "all" and (pv.get("context_rates") or pv.get("share_global_by_stage")) and isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= 1:
        return v
    return None


def _notes_prevalence(source):
    return (source["entry"]["prevalence"] if source["kind"] == "entry" else source["notes"]["prevalence"])


def denominator_check(source):
    """`(status, reason)` of the denominator gate (LI.111(1)): "ok", "unstated" (the notes carry no denominator) or "fail" with the reason. The share of the population the denominator is must reach
    `finalmatch.denominator_min_share`, unless the figure is stated as converted to the whole population: cohort `all` with the subpopulation rate kept in `context_rates` or `share_global_by_stage`."""
    pv = _notes_prevalence(source)
    den = pv.get("denominator")
    if den is None:
        return "unstated", "denominator unstated"
    share = den.get("share_of_population") if isinstance(den, dict) else None
    if isinstance(share, bool) or not isinstance(share, (int, float)) or not 0 < share <= 1:
        return "fail", f"denominator: share_of_population {share!r} is not a number in (0, 1]"
    low = governed("finalmatch.denominator_min_share")
    if share >= low:
        return "ok", ""
    if pv.get("cohort") == "all" and (pv.get("context_rates") or pv.get("share_global_by_stage")):
        return "ok", ""
    return "fail", f"denominator: {den.get('population', 'the denominator')} is {share} of the population, below finalmatch.denominator_min_share {low} (more than x2 off pure rarity)"


def _cand(source, field_, value, conf, reason):
    return {"id": source["id"], "field": field_, "value": value, "confidence": conf, "reason": reason, "sources": [_notes_prevalence(source)["source"]]}


def build_record(source, main, check, floor=None):
    """(record, extra candidate rows, degraded notes) of a source from its validated answer (and check variant). Domain confidences are the minima over the variants; a domain the check variant
    does not give at the same level is unconfirmed and becomes a candidate; a rarity figure below the floor becomes a candidate; the entry's confidence is the least of the answers' and of the
    confidence of the notes' prevalence it rests on."""
    from . import rarity_gates as rg
    source, gate_deg = rg.apply_source_gates(source)  # LI.141: confidence by the source's fit, all-age normalisation. Applied here, never to the task notes: a stored batch's input hash is what its answers are joined by
    cands, deg = [], list(gate_deg)
    gt = b.gates(floor)
    pv = _notes_prevalence(source)
    main, rj = adopt_notes_confidence(source, main, fill_depth=main.get("prompt_version", 1) >= 2)
    check, rj2 = (None, []) if check is None else adopt_notes_confidence(source, check, fill_depth=check.get("prompt_version", 1) >= 2)
    for r in rj + [x for x in rj2 if x.get("mechanism") != "converted share"]:  # a converted share is logged once, from the main answer
        deg.append({"mechanism": r.get("mechanism", "notes figure copy"), "substitute": r.get("substitute", "field left out"), "entries": 1, "reason": f"{source['id']}: {r['field']}: {r['reason']}"})
    conf = main["confidence"] if check is None else min(main["confidence"], check["confidence"])
    if pv["confidence"] < conf:
        deg.append({"mechanism": "confidence cap (notes source)", "substitute": f"the notes' prevalence confidence {pv['confidence']}", "entries": 1,
                    "reason": f"{source['id']}: the matcher stated {conf}, but the entry's radius rests on a source of {pv['confidence']}"})
        conf = pv["confidence"]
    cdom = {d["id"]: d for d in (check["domains"] if check else [])}
    domains, unassigned = [], {}
    for lv in ("coarse", "fine"):
        level = [d for d in main["domains"] if (d["id"].startswith("f.") == (lv == "fine"))]
        if not level:
            continue
        dropped = 0
        for d in level:
            d = dict(d)
            if check is not None:
                c = cdom.get(d["id"])
                if c is None:
                    cands.append(_cand(source, f"domains.{lv}", d, d["confidence"], "not confirmed by the check variant"))
                    dropped += d["weight"]
                    continue
                d["confidence"] = min(d["confidence"], c["confidence"])
            domains.append(d)
        if dropped:
            unassigned[lv] = round(dropped, 9)  # the survivors keep their weights; what the leavers held is recorded, never renormalised onto them
    rarity = {}
    for key, f in main["rarity"].items():
        c = f["confidence"] if check is None or key not in check["rarity"] else min(f["confidence"], check["rarity"][key]["confidence"])
        c = min(c, pv["confidence"])  # a figure never exceeds the confidence of the notes it rests on
        approx = pv["source"]["kind"] == "approximation"  # LI.141(b): the approximated tier is gated on P(within x4), its own governed threshold
        gate_name, gate = ("bank.gate.rarity_approx", governed("bank.gate.rarity_approx")) if approx and floor is None else ("bank.gate.rarity", gt["rarity"])
        if check is not None and key not in check["rarity"]:
            cands.append(_cand(source, f"rarity.{key}", f["value"], f["confidence"], "not confirmed by the check variant"))
        elif c < gate:
            cands.append(_cand(source, f"rarity.{key}", f["value"], c, f"rarity.{key} confidence {c} is below the gate {gate_name} {gate}"))
        else:
            rarity[key] = f["value"]
    depth, depth_notes = {}, []
    for key in DEPTH_FIELDS:
        f = main.get(key)
        if f is None:
            continue
        c = f["confidence"] if check is None or key not in check else min(f["confidence"], check[key]["confidence"])
        dname, dgate = ("bank.gate.depth_approx", governed("bank.gate.depth_approx")) if f.get("tier") == "approximated" and floor is None else ("bank.gate.depth", gt["depth"])  # P.LI140.7: a runner-estimated figure is gated on its calibrated P(within x4)
        if check is not None and key not in check:
            cands.append(_cand(source, key, f["value"], f["confidence"], "not confirmed by the check variant"))
        elif c < dgate:
            cands.append(_cand(source, key, f["value"], c, f"{key} confidence {c} is below the gate {dname} {dgate}"))
        else:
            depth[key] = f["value"]
            nf = source["notes"].get(key)
            if isinstance(nf, dict) and nf.get("tier") == "sourced":  # P.LI140.8: a table-read figure names its derivation in the entry's notes
                depth_notes.append(f"{key} sourced: {nf['basis'] if key == 'frequency' else source['notes'].get('duration_basis')}")
            if f.get("tier") == "approximated" and isinstance(nf, dict) and nf.get("derived"):  # P.LI140.9: composed from sourced figures by code; the assumptions are in the basis
                depth_notes.append(f"{key} derived from sourced figures with stated assumptions, back-test P(within x4) {c}: {nf['basis'] if key == 'frequency' else source['notes'].get('duration_basis')}")
            elif f.get("tier") == "approximated":
                depth_notes.append(f"{key} approximated from a runner estimate, calibrated P(within x4) {c} (P.LI140.7)")
    if "share_by_relative_age" in rarity and "typical_age" not in rarity:
        cands.append(_cand(source, "rarity.share_by_relative_age", rarity.pop("share_by_relative_age"), None, "share_by_relative_age needs typical_age, which was not admitted"))
    roles_by = {}
    for r in main["roles"]:
        c = r.get("confidence")
        if c is not None and check is not None:
            other = next((x for x in check["roles"] if x["role"] == r["role"]), None)
            c = min(c, other["confidence"]) if other and other.get("confidence") is not None else c
        if c is not None and c < gt["relations"]:
            cands.append(_cand(source, f"roles.{r['role']}", r["agency_mix"], c, f"relation confidence {c} is below the gate bank.gate.relations {gt['relations']}"))
        else:
            roles_by[r["role"]] = {k: v for k, v in r.items() if k != "confidence"}
    if source["kind"] == "entry":
        roles = []
        for r in source["entry"]["roles"]:
            r = dict(r)
            if r["role"] in roles_by:
                m = roles_by[r["role"]]
                r.update(agency=heaviest(m["agency_mix"]), agency_mix=m["agency_mix"], weight_basis=m["weight_basis"])
                r.pop("migrated", None)
            roles.append(r)
    else:
        roles = [{"role": r["role"], "agency": heaviest(r["agency_mix"]), "agency_mix": r["agency_mix"], "weight_basis": r["weight_basis"]} for r in roles_by.values()]
    note = " | ".join(notes_texts(source) + [f"final match: {main['reason']}"] + depth_notes)
    if source["kind"] == "entry":
        rec = json.loads(json.dumps(source["entry"]))
        rec["roles"] = roles
        rec["domains"] = domains
        if unassigned:
            rec["unassigned_weight"] = unassigned
        rec["rarity"] = rarity
        rec.update(depth)
        rec["provenance"] = dict(rec["provenance"], confidence=conf, notes=note)
    else:
        needs_age = "share_global_by_stage" in rarity  # age_source belongs with the global-by-stage figure only (credentials check)
        rec = {"id": source["id"], "bank_id": bank_id(source["statement"]), "task_id": source["id"], "statement": source["statement"], "roles": roles, "prevalence": {k: pv[k] for k in EVENT_PREV_KEYS if k in pv and (k != "age_source" or needs_age)}, "domains": domains,
               "rarity": rarity, "provenance": {"sources": [pv["source"]], "confidence": conf, "notes": note}, **depth}
        rec["rarity_tier"] = "approximated" if pv["source"]["kind"] == "approximation" else "sourced"  # LI.139: the tier; the derivation is the notes line (`note`), carried into provenance.notes
        if unassigned:
            rec["unassigned_weight"] = unassigned
    return rec, cands, deg


REVIEW_KEYS = {"hold": {"id", "action", "reason", "reviewer", "review"}, "correct": {"id", "action", "field", "value", "reason", "reviewer", "review"}}
OPTIONAL_REVIEW_KEYS = {"withdrawn"}  # a withdrawn action stays in the file with its reason and no longer applies


def load_review_actions(path=None):
    """The lead-review actions (`reviews/review_actions.jsonl`), validated: each row is a hold or a correction (with its dotted `field` and new `value`) with its reason, reviewer and review file."""
    path = Path(path or REVIEW_ACTIONS)
    rows = _rd(path) if path.exists() else []
    for r in rows:
        if r.get("action") not in REVIEW_KEYS or set(r) - OPTIONAL_REVIEW_KEYS != REVIEW_KEYS[r["action"]] or not all(isinstance(r[k], str) and r[k].strip() for k in (REVIEW_KEYS[r["action"]] - {"value"}) | (set(r) & OPTIONAL_REVIEW_KEYS)):
            raise ValidationError(f"review action {r.get('id')!r}: a hold is {sorted(REVIEW_KEYS['hold'])}, a correction {sorted(REVIEW_KEYS['correct'])}, each text non-empty, plus an optional non-empty `withdrawn` reason")
    return rows


def review_stage(action):
    """The stage number whose match the action reviewed, read from its review file name (`bank_review_stage<N>.md`); None when the file names no stage (the action then never lapses)."""
    m = re.search(r"bank_review_stage(\d+)", action.get("review", ""))
    return int(m.group(1)) if m else None


def _set_path(rec, path, value):
    """Sets the value at the dotted `path` of `rec` and returns the old one; a list step is an index or the `role` name of an item. A path that does not exist is an error."""
    node, parts = rec, path.split(".")
    for i, p in enumerate(parts):
        last = i == len(parts) - 1
        if isinstance(node, list):
            ix = int(p) if p.isdigit() else next((j for j, x in enumerate(node) if isinstance(x, dict) and x.get("role") == p), None)
            if ix is None or ix >= len(node):
                raise ValidationError(f"review correction: no item {p!r} on the path {path!r}")
            key = ix
        elif isinstance(node, dict) and p in node:
            key = p
        else:
            raise ValidationError(f"review correction: no field {p!r} on the path {path!r}")
        if last:
            old, node[key] = node[key], value
            return old
        node = node[key]


def apply_review(res, actions, sources, gt=None, matched_stage=None):
    """Applies the reviewer's `actions` to the admitted records of `res`, after the gates. A hold moves the entry to the candidates under `review hold: <reason>`; a correction replaces the value and
    appends {field, old, new, reason, reviewer} to `provenance.review`. A correction that breaks the record's schema or a gate raises `ValidationError`; an action on an id the stage lacks (or that
    was not admitted) is a loud `degraded` entry. An action belongs to the stage whose match it reviewed (`review_stage`): when `matched_stage` ({id: stage number of the event's latest match}) puts the
    event in a later stage, the action lapses (holds too: a re-match is what a hold waits for), is listed in `res.review_lapsed` and as one `degraded` entry, and never touches the new match. Fresh records are built on every ingest, so the same actions give the same bytes."""
    gt = b.gates() if gt is None else gt
    by_id = {e["task_id"]: i for i, e in enumerate(res.admitted)}
    src = {s["id"]: s for s in sources}
    for a in actions:
        if "withdrawn" in a:
            continue
        rs, ms = review_stage(a), (matched_stage or {}).get(a["id"])
        if rs is not None and ms is not None and ms > rs:
            res.review_lapsed.append({"id": a["id"], "action": a["action"], "field": a.get("field"), "review": a["review"], "review_stage": rs, "superseded_by": f"stage{ms}"})
            continue
        if rs is not None and ms is not None and rs > ms:  # the action reviewed a later stage's match: an earlier stage's own report never applies it
            continue
        i = by_id.get(a["id"])
        if i is None:
            why = "not in the stage" if a["id"] not in src else "not admitted by the gates, so there is nothing to review"
            res.degraded.append({"mechanism": "review action", "substitute": "none: action skipped", "entries": 1, "reason": f"{a['id']}: {a['action']} {why}"})
            continue
        e = res.admitted[i]
        if a["action"] == "hold":
            res.admitted[i] = None
            res.candidates.append(_cand(src[a["id"]], "entry", e, e["provenance"]["confidence"], "review hold: " + a["reason"]))
            res.review_holds += 1
            continue
        new = json.loads(json.dumps(e))
        old = _set_path(new, a["field"], json.loads(json.dumps(a["value"])))
        if old == a["value"]:
            continue  # the record already holds the corrected value: nothing to change or record
        new["provenance"].setdefault("review", []).append({"field": a["field"], "old": old, "new": a["value"], "reason": a["reason"], "reviewer": a["reviewer"]})
        try:
            validate_record(new)
            kept, rows = b.admit_gated(new, gt)
        except ValidationError as err:
            raise ValidationError(f"review correction of {a['id']} {a['field']}: breaks the schema: {err}") from err
        if kept is None or rows or kept["domains"] != new["domains"]:
            raise ValidationError(f"review correction of {a['id']} {a['field']}: breaks a gate: {[r['reason'] for r in rows] or 'the entry would not be admitted'}")
        res.admitted[i] = new
        res.review_corrections += 1
    res.admitted = [e for e in res.admitted if e is not None]
    if res.review_lapsed:
        res.degraded.append({"mechanism": "review action lapsed", "substitute": "none: the later stage's match stands unreviewed", "entries": len(res.review_lapsed),
                             "reason": f"{len(res.review_lapsed)} review action(s) reviewed a match a later stage replaced: " + ", ".join(f"{x['id']} {x['action']} ({x['review_stage']}->{x['superseded_by']})" for x in res.review_lapsed[:5])})


REQUIRE_DRAWABLE = True  # LI.120: the bank holds only entries with all four map inputs; tests of other rules switch it off


def ingest(sources, mains, checks=None, floor=None, parents_of=None, actions=None, matched_stage=None):
    """Result over `sources`: admitted records (those at or above the floor), candidate rows with reasons, proposal rows of every answer (variant 0 main, 1 check), and the loud `degraded`
    substitutions. A source without a main answer is skipped and said; a record that fails validation is a candidate with the error as its reason."""
    gt = b.gates(floor)  # `floor` is the deprecated single floor (LI.121): when given it stands for all four gates
    checks = checks or {}
    res = Result()
    missing = [s["id"] for s in sources if s["id"] not in mains]
    if missing:
        res.degraded.append({"mechanism": "main answer", "substitute": "none: source skipped", "entries": len(missing), "reason": f"no answer for {missing[:5]}"})
    nocheck = [s["id"] for s in sources if s["id"] in mains and s["id"] not in checks]
    if nocheck:
        res.degraded.append({"mechanism": "check variant", "substitute": "main answer alone: no agreement test", "entries": len(nocheck), "reason": "the check run covers a share of the tasks (finalmatch.check_share)"})
    unstated = []
    for s in sources:
        if s["id"] not in mains:
            continue
        main, chk = mains[s["id"]], checks.get(s["id"])
        res.proposals += proposal_rows(s["id"], 0, main) + (proposal_rows(s["id"], 1, chk) if chk else [])
        if parents_of is not None:
            res.parent_overlap[s["id"]] = parent_overlap(main, parents_of)
        rec, cands, deg = build_record(s, main, chk, floor)
        res.candidates += cands
        res.degraded += deg
        if "share_pure" not in rec["rarity"]:
            res.candidates.append(_cand(s, "entry", rec, rec["provenance"]["confidence"], "rarity.share_pure was not admitted: no radius input, so the record cannot be drawn; a candidate for the refinement mechanism"))
            continue
        if not any(r.get("agency_mix") for r in rec["roles"]):  # an entry without relations is not a bank entry (LI.120)
            res.candidates.append(_cand(s, "entry", rec, rec["provenance"]["confidence"], "relations: no role with an agency mix"))
            continue
        try:
            validate_record(rec)
        except ValidationError as e:
            res.candidates.append(_cand(s, "entry", rec, rec["provenance"]["confidence"], f"fails validation: {e}"))
            continue
        status, why = denominator_check(s)
        if status == "fail":
            res.candidates.append(_cand(s, "entry", rec, rec["provenance"]["confidence"], why))
            continue
        if status == "unstated":
            unstated.append(s["id"])
        e, rows = b.admit_gated(rec, gt)
        res.candidates += rows
        if e is not None:
            res.admitted.append(e)
    if unstated:
        res.degraded.append({"mechanism": "denominator", "substitute": "none: admitted without the denominator gate", "entries": len(unstated), "reason": f"denominator unstated in the notes of {unstated[:5]}"})
    if actions:
        apply_review(res, actions, sources, gt, matched_stage)
    for e in [e for e in res.admitted if REQUIRE_DRAWABLE and not all(b.map_ready(e).values())]:  # the bank holds only drawable entries (LI.120): a missing map input waits as a candidate
        missing = [k for k, ok in b.map_ready(e).items() if not ok]
        res.admitted.remove(e)
        res.candidates.append(_cand(next(s for s in sources if s["id"] == e["task_id"]), "entry", e, e["provenance"]["confidence"], f"depth: not drawable (map_ready incomplete: {', '.join(missing)})"))
    born = [e for e in res.admitted if "placeholders" not in e and not ("frequency" in e and "duration" in e)]
    if born:
        res.degraded.append({"mechanism": "depth (frequency, duration)", "substitute": "none: these event-born records carry no frequency or duration", "entries": len(born),
                             "reason": "the notes source no frequency or duration (or below the floor); depth needs a later source"})
    return res


# ---- proposals ----
def proposal_rows(event_id, variant, answer):
    return [{"event": event_id, "variant": variant, "label": n["label"], "parent_id": n["parent_id"], "gloss": n["gloss"], "evidence": n["evidence"]} for n in (answer or {}).get("new_domains", [])]


def _same_label(a, b_, thr):
    from .label_map import _tokens
    ta, tb = set(_tokens(a)), set(_tokens(b_))
    return norm_label(a) == norm_label(b_) or bool(ta and tb and len(ta & tb) / len(ta | tb) >= thr)


def promote(rows, cards):
    """Promotions (a proposal confirmed): clusters of proposals of ONE event under the same parent whose labels match (token Jaccard at least `finalmatch.promote_label_jaccard`) and that come from at
    least `finalmatch.promote_min_variants` different variants, and for which `domain_refine.match_label` finds no existing domain. Clusters of several events with the same label merge, listing their
    events. Promotion marks the proposal in the log only; adopting a domain is a separate, author-gated step."""
    from .domain_refine import domain_index, match_label
    thr, need = governed("finalmatch.promote_label_jaccard"), governed("finalmatch.promote_min_variants")
    index, ids = domain_index(cards), {c["id"] for c in cards}
    found = []
    for ev in sorted({r["event"] for r in rows}):
        rs = sorted((r for r in rows if r["event"] == ev), key=lambda r: (r["variant"], r["label"]))
        used = set()
        for i, r in enumerate(rs):
            if i in used:
                continue
            cl = [j for j, x in enumerate(rs) if x["parent_id"] == r["parent_id"] and _same_label(r["label"], x["label"], thr)]
            used.update(cl)
            vs = sorted({rs[j]["variant"] for j in cl})
            if len(vs) < need or r["parent_id"] not in ids:
                continue
            if any(match_label(norm_label(rs[j]["label"]), {rs[j]["label"]}, index) for j in cl):
                continue
            found.append({"kind": "promotion", "label": rs[cl[0]]["label"], "parent_id": r["parent_id"], "gloss": rs[cl[0]]["gloss"], "events": [ev], "variants": vs,
                          "evidence": [rs[j]["evidence"] for j in cl]})
    merged = []
    for p in found:
        for m in merged:
            if m["parent_id"] == p["parent_id"] and _same_label(m["label"], p["label"], thr):
                m["events"] = sorted(set(m["events"]) | set(p["events"]))
                m["variants"] = sorted(set(m["variants"]) | set(p["variants"]))
                m["evidence"] += p["evidence"]
                break
        else:
            merged.append(p)
    return merged


def append_proposals(path, rows, cards):
    """Appends new proposal rows to the log, then the promotions the whole log now supports that are not logged yet. Idempotent. Never touches the canonical domain files."""
    path = Path(path)
    old = _rd(path) if path.exists() else []
    key = lambda r: (r["event"], r["variant"], norm_label(r["label"]), r["parent_id"])  # noqa: E731
    have = {key(r) for r in old if r["kind"] == "proposal"}
    new = []
    for r in rows:
        if key(r) not in have:
            have.add(key(r))
            new.append(dict(r, kind="proposal"))
    allrows = [r for r in old if r["kind"] == "proposal"] + new
    logged = [r for r in old if r["kind"] == "promotion"]
    promos = [p for p in promote(allrows, cards) if not any(l["parent_id"] == p["parent_id"] and _same_label(l["label"], p["label"], governed("finalmatch.promote_label_jaccard")) and set(p["events"]) <= set(l["events"]) for l in logged)]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in old + new + promos), encoding="utf-8")
    return new, promos


# ---- measures ----
def gate_failure_rates(sources, mains, checks=None, floor=None):
    """Per gate (`bank.gate.*`, LI.124): how many fields were tested and how many failed it (a field the check variant did not confirm fails), with the share, so each layer's failure rate can be set
    against its stated expectation. Confidences are the minima over the variants, a rarity figure also capped by the notes' own confidence."""
    gt, checks = b.gates(floor), checks or {}
    out = {k: {"fields": 0, "failing": 0, "share": None, "gate": gt[k]} for k in b.GATES}

    def tally(kind, eff):
        out[kind]["fields"] += 1
        out[kind]["failing"] += eff is None or eff < gt[kind]

    from . import rarity_gates as rg
    for s in sources:
        m = mains.get(s["id"])
        if m is None:
            continue
        s = rg.apply_source_gates(s)[0]  # the confidence the gates rule on (LI.141)
        m = adopt_notes_confidence(s, m)[0]
        c = checks.get(s["id"])
        c = None if c is None else adopt_notes_confidence(s, c)[0]
        pvc = _notes_prevalence(s)["confidence"]
        cd = {d["id"]: d for d in c["domains"]} if c else None
        for d in m["domains"]:
            tally("domain", d["confidence"] if cd is None else (min(d["confidence"], cd[d["id"]]["confidence"]) if d["id"] in cd else None))
        for key, f in m["rarity"].items():
            tally("rarity", min(f["confidence"], pvc) if c is None else (min(f["confidence"], pvc, c["rarity"][key]["confidence"]) if key in c["rarity"] else None))
        for r in m["roles"]:
            if "confidence" in r:
                o = next((x for x in c["roles"] if x["role"] == r["role"]), None) if c else None
                tally("relations", r["confidence"] if c is None else (min(r["confidence"], o["confidence"]) if o and "confidence" in o else None))
        for key in DEPTH_FIELDS:
            if key in m:
                tally("depth", m[key]["confidence"] if c is None else (min(m[key]["confidence"], c[key]["confidence"]) if key in c else None))
    for k, v in out.items():
        v["share"] = v["failing"] / v["fields"] if v["fields"] else None
    return out


def report(sources, mains, checks, res, bank=None, base_counts=None, sector_of=None, cards=None):
    """The measures of a stage. Agreement with `intended_domains` is agreement with the generator's intent, NOT with gold. `bank` (the current bank entries) or `base_counts` gives map_ready before."""
    checks = checks or {}
    done = [s for s in sources if s["id"] in mains]
    top, anyc, rec, n_int = 0, 0, [], 0
    for s in done:
        want = {d["id"] for d in s.get("intended_domains") or []}
        if not want:
            continue
        n_int += 1
        got = _coarse_set(mains[s["id"]])
        top += _top(mains[s["id"]], "coarse") in want
        anyc += bool(got & want)
        rec.append(len(got & want) / len(want))
    chk = [agreement(mains[s["id"]], checks[s["id"]]) for s in done if s["id"] in checks]
    ids = {e["task_id"] for e in res.admitted}
    if bank is not None:
        before = b.map_ready_counts(bank)
        after = b.map_ready_counts([e for e in bank if e["task_id"] not in ids] + res.admitted)
    else:
        before = base_counts or b.map_ready_counts([])
        add = b.map_ready_counts(res.admitted)
        after = {k: before[k] + add[k] for k in before}
    cand_entries = {c["id"] for c in res.candidates if c["field"] == "entry"}
    props = list(res.proposals)
    promos = len(promote(props, cards)) if cards is not None else None
    chan, sectors, agencies = {}, {}, {}
    for s in done:
        a = mains[s["id"]]
        for d in a["domains"]:
            chan[d["channel"]] = chan.get(d["channel"], 0) + 1
        if sector_of and _top(a, "coarse"):
            sec = sector_of(_top(a, "coarse"))
            sectors[sec] = sectors.get(sec, 0) + 1
        for r in a["roles"]:
            ag = heaviest(r["agency_mix"])
            agencies[ag] = agencies.get(ag, 0) + 1
    n = max(1, len(done))
    solo = [{"id": s["id"], **f} for s in done for f in solo_routine_flags(s["statement"], mains[s["id"]])]
    return {"intent_is_not_gold": True, "solo_routine_pure_agency": solo, "events": len(done), "events_with_intent": n_int,
            "agreement_with_intent": {"top_coarse": top / n_int if n_int else None, "any_coarse": anyc / n_int if n_int else None, "intended_recall": sum(rec) / len(rec) if rec else None},
            "check_agreement": {"n": len(chk), "top_coarse_equal": sum(c["top_coarse_equal"] for c in chk) / len(chk) if chk else None,
                                "coarse_jaccard": sum(c["coarse_jaccard"] for c in chk) / len(chk) if chk else None},
            "admitted": len(res.admitted), "candidates": len(cand_entries), "candidate_rows": len(res.candidates),
            "admitted_entries": [{"id": e.get("id", e["task_id"]), "bank_id": e.get("bank_id"), "map_ready": b.map_ready(e), "placed_by": b.map_placed_by(e), "unassigned_weight": e.get("unassigned_weight", {})} for e in res.admitted],
            "map_ready_before": before, "map_ready_after": after,
            "proposals": len(props), "promotions": promos, "review_holds": res.review_holds, "review_corrections": res.review_corrections,
            "field_balance": {"channels": dict(sorted(chan.items())), "top_coarse_by_sector": dict(sorted(sectors.items())),
                              "max_sector_share": max(sectors.values()) / sum(sectors.values()) if sectors else None, "heaviest_agency_of_roles": dict(sorted(agencies.items()))},
            "gate_failure_rates": gate_failure_rates(sources, mains, checks), "parent_overlap": res.parent_overlap, "degraded": res.degraded}


# ---- stages ----
def select_stage(sources, builder, n):
    """`n` sources spanning sectors: the sector of the first intended domain (a selection aid only; it never enters a task), round-robin in sector order, each sector's events by id."""
    by = {}
    for s in sorted(sources, key=lambda s: s["id"]):
        want = [d["id"] for d in s.get("intended_domains") or []]
        by.setdefault(builder.sector_of(want[0]) if want else "unplaced", []).append(s)
    out, secs, i = [], sorted(by), 0
    while len(out) < n and any(by.values()):
        sec = secs[i % len(secs)]
        if by[sec]:
            out.append(by[sec].pop(0))
        i += 1
    return out


def stage_order(name):
    """The global stage number of a stage name: `stage<N>` is N (`stage6r` is 6, its rerun), a source-first round `sf<K>` is 7 + K (it follows stage 7). The replay order of the whole bank is
    (this number, the prompt version, the name): a later stage re-matches an earlier one's events whatever the prompt version, and within one number a later version and then the rerun come later."""
    m = re.fullmatch(r"stage(\d+)r?", name) or re.fullmatch(r"sf(\d+)", name)
    if not m:
        raise ValidationError(f"stage {name!r}: no global stage number (stage<N> or sf<K>); give the manifest an `order`")
    return int(m.group(1)) + (7 if name.startswith("sf") else 0)


def write_manifest(name, source, version, chosen, paths, builder, out_dir=None, order=None):
    """`final_match.v<version>.<name>.manifest.json`: what the rebuild (`tools/final_match_ingest.py --all`) needs to replay the stage: its name, the source kind of its events (`EVENT_SOURCES`),
    its global `order`, the prompt version, the events and the batch files. Every stage builder writes one, so no built stage is silently left out of the bank."""
    out = Path(out_dir or STAGE_DIR)

    def rel(p):
        try:
            return str(Path(p).resolve().relative_to(ROOT))
        except ValueError:
            return str(Path(p).resolve())
    man = {"stage": name, "source": source, "order": order if order is not None else stage_order(name), "model": MODEL, "prompt": f"prompts/final_match.v{version}.md", "version": version,
           "events": [{"id": s["id"], "sector": (builder.sector_of(s["intended_domains"][0]["id"]) if s["intended_domains"] else None) or "unplaced"} for s in chosen],
           "batches": {"main": [rel(p) for p in paths["main"]], "check": [rel(p) for p in paths["check"]]}}
    path = out / f"{TASK}.v{version}.{name}.manifest.json"
    path.write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def stage_files(name, out_dir=None, version=VERSION):
    """(main batch files, check batch files) of a stage, in part order."""
    out = Path(out_dir or STAGE_DIR)
    pat = f"{TASK}.v{version}.{name}"
    allf = sorted(p for p in out.glob(f"{pat}.*jsonl") if not p.name.endswith(".answers.jsonl"))
    return [p for p in allf if ".check" not in p.name], [p for p in allf if ".check" in p.name]


def load_stage(name, out_dir=None, events=None, entries=None, version=VERSION):
    """(sources, {id: main answer}, {id: check answer}) of a stage from its batch files and `<batch>.answers.jsonl`; answers are validated by `validate_answers` first (raises on any error).
    Sources are found by the task input's id among the events (and `entries`, the second input set)."""
    from .validate import validate_answers
    src = {e["id"]: source_from_event(e) for e in (events if events is not None else load_events())}
    src.update({e["task_id"]: source_from_entry(e) for e in (entries or [])})

    def read(files):
        out, ids = {}, []
        for f in files:
            lines = f.read_text(encoding="utf-8").splitlines()
            ans = f.with_name(f.name[:-len(".jsonl")] + ".answers.jsonl")
            if not ans.exists():
                continue
            al = ans.read_text(encoding="utf-8").splitlines()
            errs = validate_answers(lines, al)
            if errs:
                raise ValidationError(f"{ans.name}: {errs[:3]}")
            by_task = {json.loads(l)["task_id"]: json.loads(l)["input"]["id"] for l in lines[1:]}
            ids += list(by_task.values())
            out.update({by_task[a["task_id"]]: a for a in map(json.loads, al)})
        return out, ids

    main_files, check_files = stage_files(name, out_dir, version)
    mains, ids = read(main_files)
    checks, _ = read(check_files)
    return [src[i] for i in dict.fromkeys(ids)], mains, checks


def write_stage(sources, blind_by_id, builder, name, out_dir=None, max_tasks=25, version=None):
    """Writes `final_match.v<version>.<name>[.partN].jsonl` (variant 0) and the `.check` files (variant 1, the shortlists in another order), at most `max_tasks` tasks per file; returns the paths."""
    version = version or builder.version
    out = Path(out_dir or STAGE_DIR)
    out.mkdir(parents=True, exist_ok=True)
    paths = {"main": [], "check": []}
    chk_ids = {s["id"] for s in check_sample(sources)}
    for kind, variant, pool in (("main", 0, sources), ("check", 1, [s for s in sources if s["id"] in chk_ids])):
        tasks = [builder.task(s, blind_by_id.get(s["id"]), variant) for s in pool]
        parts = [tasks[i:i + max_tasks] for i in range(0, len(tasks), max_tasks)] or [[]]
        for i, part in enumerate(parts):
            suffix = ("" if len(parts) == 1 else f".part{i}") + (".check" if kind == "check" else "")
            path = out / f"{TASK}.v{version}.{name}{suffix}.jsonl"
            path.write_text("\n".join(batch_lines(part, version=version)) + "\n", encoding="utf-8")
            paths[kind].append(path)
    return paths
