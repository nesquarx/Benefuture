"""The fine-domain audit (LI.84): flag irrelevant, historical, fictional, honorific, meta or oddly placed fine domains, resolve unparented ones where one
parent is strongly indicated, and propose a v2 draft. Deterministic: no model and no randomness; every flag carries a rule id and its evidence. Nothing is deleted
from `fine_v0.jsonl`: a removal is a proposed row of the migration table with its reason.

Flag classes, by rule id:

- `cls.*` (historical, fictional, honorific, title, meta): keyword rules on the label and description of a domain from a noisy source (Wikidata classes, LCSH,
  EuroVoc, Getty AAT, disease ontologies, the generic "class seen in public records" template). The structured activity and occupation classifications (ATUS,
  ESCO, O*NET, BLS, OpenAlex) are never keyword-flagged: their words ("interior decoration") name ordinary life. A strong hit on a domain with no life-event
  support is `prune`; with support, or a soft hit, `review`.
- `parent.*`: `unparented` (overlap links only: the 99 overlap-fallback domains of LI.84) and `sector_only` (upstream to a sector, no field). Resolved mechanically
  when one candidate field is strongly indicated by the parent evidence (co-occurrence, or the name and its siblings), otherwise borderline.
- `dup.*`: near-duplicate names under one parent, and a fine domain that restates a coarse field's name.
- `gran.*`: a coarse parent with far more (or one) fine children than the others (outliers by Q3 + k IQR).
- `name.*`: labels deviating from the house style (sentence case, no inversion, parentheses, ampersand, abbreviations, length).
- `support.none`, `desc.template_only`, `prov.weak_source`: notes (`info`), never a verdict by themselves.

Severity order: `prune` (acted on in the draft), `review` (a runner decides, `prompts/fine_audit.v1.md`), `info`.

Parent evidence (`parent_evidence`): per candidate coarse field, an IDF-weighted share of the fine label's words found in the field's label and aliases (full), in its
description (half), and the best word overlap with a sibling already placed under the field; plus the life-event co-occurrence count of the pair. The thresholds are
governed (`fineaudit.*`) and were set on a hold-out: the same evidence run on the 1,535 parented domains with their upstream links hidden (`calibrate_parent`).

Gaming: a keyword rule can be dodged by a different spelling (it is a net, not a proof) and can wrongly catch a real domain; a supported domain is therefore never pruned
by a keyword, and the check sample of the mechanical prunes goes to the runners with the borderline items.
"""
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from ..governed import governed
from .normalise import STOP, _singular, dedupe_key

ROOT = Path(__file__).resolve().parent.parent.parent
FINE_V0 = ROOT / "data" / "fine" / "fine_v0.jsonl"
COARSE = ROOT / "data" / "coarse" / "seed_v3.jsonl"
REFINEMENT = ROOT / "data" / "refinement"

NOISY_SOURCES = frozenset({"wikidata", "lcsh", "eurovoc", "getty_aat", "doid", "mondo", "answers"})
TEMPLATE_RE = re.compile(r"^(?P<kind>[A-Za-z]+)(?: class)? seen in public records", re.I)

STRONG = "strong"
SOFT = "soft"
# (class, rule id suffix, strength, regex) on the lower-cased text named in `where` ("label", "desc" or "both")
CLASS_RULES = [
    ("historical", "ancient_place", STRONG, "both", r"\bancient (rome|roman|greece|greek|egypt|egyptian|china|chinese)\b|\bin antiquity\b|\bclassical antiquity\b|\bmedieval\b|\bdynast(y|ies)\b"),
    ("historical", "ancient", SOFT, "both", r"\b(ancient|antiquity|byzantine|feudal|bce?)\b"),
    ("historical", "century", STRONG, "desc", r"\b\d{1,2}(st|nd|rd|th)[- ]century\b|\bmiddle ages\b"),
    ("historical", "defunct", STRONG, "desc", r"\b(defunct|obsolete|extinct|no longer (used|exists?|practi[sc]ed))\b|\bhistorical (type|form|term|name|term for)\b|\bin the past\b"),
    ("historical", "imperial", SOFT, "both", r"\b(empire|imperial|colonial|renaissance)\b"),
    ("fictional", "fiction", STRONG, "both", r"\b(fictional|fictitious|mythical|mythological|mythology|imaginary|fairy tale|superhero)\b"),
    ("fictional", "deity", STRONG, "both", r"\b(deity|deities|goddess|god of|legendary)\b"),
    ("fictional", "lore", SOFT, "both", r"\b(folklore|lore|fairy|supernatural)\b"),
    ("honorific", "award", STRONG, "both", r"\b(award|prize|medal|laureate|hall of fame|fame hall|decorations?|knighthood)\b"),
    ("honorific", "fellowship", SOFT, "label", r"\b(fellowship|fellow|order|lecture series|honou?rs?)\b"),
    ("title", "noble", STRONG, "both", r"\b(honou?rific|noble title|nobility|peerage|aristocra\w+|title of)\b"),
    ("title", "rank", SOFT, "label", r"\b(king|queen|emperor|empress|prince|princess|duke|duchess|baron|earl|lord|lady|sultan|pharaoh|pope|cardinal|saint|sir|dame)\b"),
    ("meta", "wikimedia", STRONG, "both", r"\b(wikimedia|wikipedia|wikidata|disambiguation|metaclass|lexeme|template|list of)\b"),
    ("meta", "qid_examples", STRONG, "desc", r"\bq\d{3,}\b"),
    ("meta", "linguistic", SOFT, "desc", r"^(a |an |the )?(term|word|phrase|expression|concept|abstract|notion|idea) (for|used|that|of|in)\b"),
    ("irrelevant", "science_object", SOFT, "desc", r"\bchemical element\b|\bphylogenetic\b|\btaxon\b|\bmathematical (constant|function|object)\b"),
]
CLASS_RULES = [(c, r, s, w, re.compile(p)) for c, r, s, w, p in CLASS_RULES]

# the kinds the generic public-records template names, and the class they are read as (a work or an award is a record entry, not a field of life)
TEMPLATE_CLASS = {"award": ("honorific", STRONG), "work": ("meta", STRONG), "education": ("meta", SOFT), "membership": ("meta", SOFT), "employer": ("meta", SOFT),
                  "occupation": (None, None)}

ACRONYM_OK = re.compile(r"^[A-Z][A-Z0-9&/.-]*$|\d")
ABBREV = {"maint.": "maintenance", "hh": "household", "nonhh": "non-household", "w/": "with", "svcs": "services", "mgmt": "management", "info": "information"}
PROPER_HINT = frozenset("islam islamic christian christianity judaism jewish hindu hinduism buddhism buddhist sikhism european america american africa african asia asian "
                        "european english french german spanish chinese japanese indian arab arabic latin greek roman catholic protestant orthodox muslim".split())
_TOKEN = re.compile(r"[a-z0-9]+")
EXTRA_STOP = frozenset("be being been is are was were who which that this these those their its one using used use make makes making made do does doing have has having "
                       "type kind form such than then also more most very related general including activities activity".split())


# ---- loading ----
def _read(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def load_cards(path=FINE_V0):
    return _read(path)


def load_coarse(path=COARSE):
    return {c["id"]: c for c in _read(path)}


def load_support(refinement=REFINEMENT):
    """{fine id: {"events": n, "synonym": n, "blind_synonym": n, "mapped": n, "support": max of the four}} and {(fine id, coarse id): events together} over the refinement files.
    `events` is the label co-occurrence count of the domain (statements whose blind labels matched it); the three logs overlap, so the support is their maximum, not the sum."""
    d = Path(refinement)
    lc = json.loads((d / "label_cooccurrence_v1.json").read_text(encoding="utf-8"))
    sup = defaultdict(lambda: {"events": 0, "synonym": 0, "blind_synonym": 0, "mapped": 0})
    for k, n in lc["domains"].items():
        if k.startswith("f."):
            sup[k]["events"] = n
    for name, key in (("synonyms_v1.jsonl", "synonym"), ("blind_synonym_candidates_v1.jsonl", "blind_synonym")):
        for r in _read(d / name):
            if r["domain"].startswith("f."):
                sup[r["domain"]][key] += r.get("count", 0)
    mapped = d / "label_map_events_v1.jsonl"   # label_map.v1 (LI.77): the domains each event's labels map to, a weight per domain; events of a domain above the governed weight
    if mapped.exists():
        floor = governed("fineaudit.mapped_min_weight")
        for r in _read(mapped):
            for dom, w in r["domains"].items():
                if dom.startswith("f.") and w > floor:
                    sup[dom]["mapped"] += 1
    for v in sup.values():
        v["support"] = max(v["events"], v["synonym"], v["blind_synonym"], v["mapped"])
    pairs = defaultdict(int)
    for a, b, n in lc["domain_pairs"]:
        for x, y in ((a, b), (b, a)):
            if x.startswith("f.") and y.startswith("c."):
                pairs[(x, y)] += n
    return dict(sup), dict(pairs)


def support_of(sup, cid):
    return sup.get(cid, {}).get("support", 0)


# ---- words ----
def tokens(text):
    out = []
    for w in _TOKEN.findall((text or "").lower()):
        if w in STOP or w in EXTRA_STOP or len(w) < 2:
            continue
        out.append(_singular(w))
    return out


def card_sources(card):
    return {a["source"] for a in card.get("anchors", [])}


def upstream_ids(card):
    return [l["id"] for l in card["links"] if l["rel"] == "upstream"]


def sector_of(card, coarse):
    """The sectors a card sits in: its own sector upstream links, or its coarse parents' sectors."""
    out = set()
    for p in upstream_ids(card):
        if p.startswith("s."):
            out.add(p)
        elif p in coarse:
            out.update(i for i in upstream_ids(coarse[p]) if i.startswith("s."))
    return sorted(out)


# ---- flags ----
def flag(rule, cls, severity, evidence):
    return {"rule": rule, "class": cls, "severity": severity, "evidence": evidence}


def class_flags(card, support):
    """The class flags of one card (see the module doc). Structured sources are never keyword-flagged; the public-records template is read by its kind."""
    out = []
    desc = card.get("description", "")
    label = card["label"]
    tm = TEMPLATE_RE.match(desc)
    sources = card_sources(card)
    protected = support >= governed("fineaudit.support_protect")

    def sev(strength):
        return "prune" if strength == STRONG and not protected else "review"
    if tm:
        kind = tm.group("kind").lower()
        cls, strength = TEMPLATE_CLASS.get(kind, ("meta", SOFT))
        if cls:
            out.append(flag(f"cls.{cls}.template_{kind}", cls, sev(strength), f"description is the generic '{tm.group('kind')} class seen in public records' template: {desc[:90]}"))
        else:
            out.append(flag("desc.template_only", "note", "info", f"description is only the generic template: {desc[:60]}"))
    if not (sources & NOISY_SOURCES):
        return out
    hl, hd = label.lower(), desc.lower()
    seen = {f["class"] for f in out}  # one flag per class: the first (strongest) rule that fires
    for cls, rid, strength, where, rx in CLASS_RULES:
        if tm and where != "label":
            continue
        for text, name in ((hl, "label"), (hd, "desc")):
            if where not in (name, "both"):
                continue
            m = rx.search(text)
            if m:
                if cls in seen:
                    break
                seen.add(cls)
                out.append(flag(f"cls.{cls}.{rid}", cls, sev(strength), f"{name} matches '{m.group(0)}': {(label if name == 'label' else desc)[:90]}"))
                break
    return out


def label_v2(label):
    """The proposed label in house style: sentence case, abbreviations spelled out, '&' as 'and'. Acronyms (all capitals or with digits) and known proper nouns keep their capitals."""
    s = re.sub(r"\s+", " ", label.replace("&", " and ")).strip()
    words = []
    for i, w in enumerate(s.split(" ")):
        bare = w.strip(",;:()")
        low = bare.lower()
        if low in ABBREV:
            w = w.replace(bare, ABBREV[low])
        elif ACRONYM_OK.match(bare) and len(bare) > 1:
            pass
        elif low in PROPER_HINT:
            w = w.replace(bare, bare[:1].upper() + bare[1:].lower())
        else:
            w = w.replace(bare, low)
        words.append(w)
    out = " ".join(words)
    return out[:1].upper() + out[1:] if out else out


def naming_flags(card):
    label = card["label"]
    out = []
    v2 = label_v2(label)
    if v2 != label:
        out.append(flag("name.case", "naming", "info", f"'{label}' -> '{v2}'"))
    base = label.strip()
    if re.search(r"^[^,]+,\s", base) and not re.search(r"\band\b", base.split(",")[0]):
        out.append(flag("name.inversion", "naming", "info", f"comma inversion: '{label}'"))
    if "(" in base:
        out.append(flag("name.paren", "naming", "info", f"parenthetical: '{label}'"))
    if "&" in base or re.search(r"\b(maint|hh|nonhh|svcs?|mgmt)\b\.?", base, re.I):
        out.append(flag("name.abbrev", "naming", "info", f"abbreviation or ampersand: '{label}'"))
    if len(base.split()) > governed("fineaudit.max_label_words"):
        out.append(flag("name.long", "naming", "info", f"{len(base.split())} words: '{label}'"))
    return out


# ---- parent evidence ----
class ParentEvidence:
    """Per candidate coarse field: how strongly a fine domain's words and siblings point to it, and its life-event co-occurrence."""

    def __init__(self, cards, coarse, pairs):
        self.coarse = {i: c for i, c in coarse.items() if i.startswith("c.")}
        self.pairs = pairs
        self.label_tok, self.desc_tok = {}, {}
        for i, c in self.coarse.items():
            self.label_tok[i] = set(tokens(c["label"])) | {t for a in c.get("aliases", []) for t in tokens(a["text"] if isinstance(a, dict) else a)}
            self.desc_tok[i] = set(tokens(c.get("description", "")))
        df = Counter(t for i in self.coarse for t in self.label_tok[i] | self.desc_tok[i])
        n = len(self.coarse)
        self.idf = lambda t: math.log((n + 1) / (df.get(t, 0) + 0.5))
        self.fine_tok = {c["id"]: set(tokens(c["label"])) | {t for a in c.get("aliases", []) for t in tokens(a["text"])} for c in cards}
        self.siblings = defaultdict(list)
        for c in cards:
            for p in upstream_ids(c):
                if p in self.coarse:
                    self.siblings[p].append(c["id"])

    def name_score(self, card, cid, hide_self=True):
        f = self.fine_tok[card["id"]] or set(tokens(card["label"]))
        if not f:
            return 0.0, 0.0
        den = sum(self.idf(t) for t in f)
        num = 0.0
        for t in f:
            if t in self.label_tok[cid]:
                num += self.idf(t)
            elif t in self.desc_tok[cid]:
                num += 0.5 * self.idf(t)
        direct = num / den if den else 0.0
        sib = 0.0
        for j in self.siblings.get(cid, ()):
            if hide_self and j == card["id"]:
                continue
            g = self.fine_tok[j]
            if g:
                sib = max(sib, len(f & g) / len(f | g))
        return min(1.0, direct), sib

    def candidates(self, card, hide_self=True):
        """[{field, name, sibling, cooc, score}] strongest first. score = max(name, 0.9 * sibling)."""
        rows = []
        for cid in sorted(self.coarse):
            nm, sib = self.name_score(card, cid, hide_self)
            co = self.pairs.get((card["id"], cid), 0)
            if nm or sib or co:
                rows.append({"field": cid, "name": round(nm, 4), "sibling": round(sib, 4), "cooc": co, "score": round(max(nm, 0.9 * sib), 4)})
        return sorted(rows, key=lambda r: (-r["score"], -r["cooc"], r["field"]))

    def resolve(self, card, hide_self=True):
        """({field, basis, evidence} | None, candidates): the single strong parent, or None (borderline).
        Basis `cooc`: the top co-occurring field has at least `fineaudit.reparent_min_cooc` events and `fineaudit.reparent_cooc_share` of the card's co-occurrence mass.
        Basis `name`: the top field's score is at least `fineaudit.reparent_min_name` and beats the runner-up by `fineaudit.reparent_margin`."""
        cands = self.candidates(card, hide_self)
        co = sorted((r for r in cands if r["cooc"]), key=lambda r: (-r["cooc"], r["field"]))
        if co:
            tot = sum(r["cooc"] for r in co)
            top = co[0]
            if top["cooc"] >= governed("fineaudit.reparent_min_cooc") and top["cooc"] / tot >= governed("fineaudit.reparent_cooc_share"):
                return {"field": top["field"], "basis": "cooc", "evidence": top}, cands
        by = sorted(cands, key=lambda r: (-r["score"], r["field"]))
        if by and by[0]["score"] >= governed("fineaudit.reparent_min_name"):
            second = by[1]["score"] if len(by) > 1 else 0.0
            if by[0]["score"] - second >= governed("fineaudit.reparent_margin"):
                return {"field": by[0]["field"], "basis": "name", "evidence": by[0]}, cands
        return None, cands


def calibrate_parent(cards, coarse, pairs, min_name=None, margin=None):
    """Hold-out check of the parent evidence: for each domain with a field upstream, hide its own placement (it is not its own sibling, its upstream links are not read) and resolve
    it from the words and co-occurrence alone. {"n", "resolved", "correct", "precision", "coverage"}: a resolution is correct when the field is one of its upstream fields."""
    pe = ParentEvidence(cards, coarse, pairs)
    n = res = ok = 0
    for c in cards:
        truth = {p for p in upstream_ids(c) if p in pe.coarse}
        if not truth:
            continue
        n += 1
        r, _ = pe.resolve(c)
        if r:
            res += 1
            ok += r["field"] in truth
    return {"n": n, "resolved": res, "correct": ok, "precision": round(ok / res, 4) if res else None, "coverage": round(res / n, 4) if n else None}


# ---- duplicates and granularity ----
def label_words(card):
    return frozenset(tokens(card["label"]))


def duplicate_pairs(cards, coarse, sup):
    """(fine pairs, restatements): fine pairs under one coarse field whose label words have Jaccard at least `fineaudit.dup_jaccard` ({keep, absorb, jaccard, field, identical}: keep is the
    better supported, then the structured source, then the id); and fine domains whose label words match a coarse upstream field's label at that bar ({fine, field, jaccard})."""
    thr = governed("fineaudit.dup_jaccard")
    by_field = defaultdict(list)
    for c in cards:
        for p in upstream_ids(c):
            by_field[p].append(c)
    seen, pairs = set(), []
    for field in sorted(by_field):
        for a, b in combinations(sorted(by_field[field], key=lambda c: c["id"]), 2):
            wa, wb = label_words(a), label_words(b)
            if not wa or not wb or (a["id"], b["id"]) in seen:
                continue
            j = len(wa & wb) / len(wa | wb)
            if j >= thr:
                seen.add((a["id"], b["id"]))
                rank = lambda c: (-support_of(sup, c["id"]), 1 if card_sources(c) <= NOISY_SOURCES else 0, c["id"])
                keep, absorb = sorted((a, b), key=rank)
                pairs.append({"keep": keep["id"], "absorb": absorb["id"], "jaccard": round(j, 4), "field": field, "identical": wa == wb})
    restates = []
    for c in cards:
        wc = label_words(c)
        for p in upstream_ids(c):
            if p in coarse and p.startswith("c."):
                wp = frozenset(tokens(coarse[p]["label"]))
                if wc and wp and len(wc & wp) / len(wc | wp) >= thr:
                    restates.append({"fine": c["id"], "field": p, "jaccard": round(len(wc & wp) / len(wc | wp), 4)})
    return sorted(pairs, key=lambda r: (r["keep"], r["absorb"])), sorted(restates, key=lambda r: (r["fine"], r["field"]))


def quartiles(values):
    v = sorted(values)
    n = len(v)

    def q(p):
        k = (n - 1) * p
        lo = int(k)
        return v[lo] + (v[min(lo + 1, n - 1)] - v[lo]) * (k - lo)
    return q(0.25), q(0.5), q(0.75)


def granularity(cards, coarse):
    """Children per coarse field and per sector, and the outlier fields: `high` (above Q3 + `fineaudit.outlier_iqr` x IQR) and `single` (one child)."""
    kids = defaultdict(list)
    for c in cards:
        for p in upstream_ids(c):
            if p.startswith("c."):
                kids[p].append(c["id"])
    fields = sorted(i for i in coarse if i.startswith("c."))
    counts = {f: len(kids.get(f, [])) for f in fields}
    q1, med, q3 = quartiles(list(counts.values()))
    fence = q3 + governed("fineaudit.outlier_iqr") * (q3 - q1)
    sector_fields = defaultdict(list)
    for f in fields:
        for s in upstream_ids(coarse[f]):
            if s.startswith("s."):
                sector_fields[s].append(f)
    sectors = {}
    for s, fs in sorted(sector_fields.items()):
        cs = [counts[f] for f in fs]
        sectors[s] = {"fields": len(fs), "fine_children": sum(cs), "mean_per_field": round(sum(cs) / len(fs), 2), "median_per_field": quartiles(cs)[1], "max": max(cs)}
    return {"children_per_field": counts, "q1": q1, "median": med, "q3": q3, "fence": round(fence, 2),
            "high": sorted(f for f in fields if counts[f] > fence), "single": sorted(f for f in fields if counts[f] == 1), "empty": sorted(f for f in fields if counts[f] == 0),
            "sectors": sectors, "children": {f: sorted(v) for f, v in sorted(kids.items())}}


def coarse_merge_proposals(kids):
    """The 53 coarse field pairs that look like duplicates (`weak_assoc.duplicate_candidates`) as merge proposals: nothing is merged; each carries its evidence and the fine children of both."""
    from .. import weak_assoc
    return [{**r, "children": {r["a"]: len(kids.get(r["a"], [])), r["b"]: len(kids.get(r["b"], []))}} for r in weak_assoc.duplicate_candidates()]


# ---- the audit ----
def classes_of(flags):
    return sorted({f["class"] for f in flags if f["severity"] in ("prune", "review") and f["class"] not in ("parent", "duplicate", "granularity")})


def run_audit(cards=None, coarse=None, sup=None, pairs=None):
    """The audit record: per-domain flags, parent resolutions, duplicate and granularity findings, the coarse merge proposals, and the verdict of each domain
    (`keep`, `prune`, `merge` (mechanical), `review`). Deterministic."""
    cards = cards if cards is not None else load_cards()
    coarse = coarse if coarse is not None else load_coarse()
    if sup is None:
        sup, pairs = load_support()
    pe = ParentEvidence(cards, coarse, pairs or {})
    gran = granularity(cards, coarse)
    dup_pairs, restates = duplicate_pairs(cards, coarse, sup)
    crowded = set(gran["high"])
    domains = {}
    for c in cards:
        s = support_of(sup, c["id"])
        flags = class_flags(c, s) + naming_flags(c)
        if s == 0:
            flags.append(flag("support.none", "note", "info", "no life-event support in the refinement logs"))
            if card_sources(c) <= {"wikidata"}:
                flags.append(flag("prov.weak_source", "note", "info", "Wikidata-only anchor with no life-event support"))
        domains[c["id"]] = {"id": c["id"], "label": c["label"], "sources": sorted(card_sources(c)), "support": s, "flags": flags, "resolution": None}
    # misplacement: unparented (overlap only) and sector-only
    for c in cards:
        d = domains[c["id"]]
        ups = upstream_ids(c)
        kind = "unparented" if not ups else ("sector_only" if all(p.startswith("s.") for p in ups) else None)
        if kind:
            res, cands = pe.resolve(c)
            d["flags"].append(flag(f"parent.{kind}", "parent", "review", f"upstream: {ups or 'none'}; overlap: {[l['id'] for l in c['links'] if l['rel'] == 'overlap']}"))
            d["parent_candidates"] = cands[:6]
            if res:
                d["resolution"] = {"kind": kind, "field": res["field"], "basis": res["basis"], "evidence": res["evidence"]}
        for p in ups:
            if p in crowded:
                d["flags"].append(flag("gran.crowded_parent", "granularity", "info", f"{p} has {gran['children_per_field'][p]} fine children (fence {gran['fence']})"))
    for r in dup_pairs:
        for me, other, role in ((r["keep"], r["absorb"], "keep"), (r["absorb"], r["keep"], "absorb")):
            sev = "info" if role == "keep" and r["identical"] else "prune" if r["identical"] else "review"
            domains[me]["flags"].append(flag("dup.near_name", "duplicate", sev, f"{role}: near-duplicate of {other} under {r['field']} (word Jaccard {r['jaccard']})"))
    for r in restates:
        domains[r["fine"]]["flags"].append(flag("dup.restates_coarse", "duplicate", "review", f"label words match {r['field']} (Jaccard {r['jaccard']})"))
    for d in domains.values():
        pruned = any(f["severity"] == "prune" and f["rule"] != "dup.near_name" for f in d["flags"])
        merged = any(f["rule"] == "dup.near_name" and f["severity"] == "prune" for f in d["flags"])
        open_parent = any(f["rule"].startswith("parent.") for f in d["flags"]) and d["resolution"] is None
        reviews = [f for f in d["flags"] if f["severity"] == "review" and not f["rule"].startswith("parent.")]
        d["verdict"] = "prune" if pruned else "merge" if merged else "review" if (open_parent or reviews) else "keep"
        d["classes"] = classes_of(d["flags"])
    return {"domains": domains, "duplicates": {"fine_pairs": dup_pairs, "restates_coarse": restates}, "granularity": gran,
            "coarse_merge_proposals": coarse_merge_proposals(gran["children"])}
