"""Fine expansion (LI.86, LI.54): candidate subdomains for the thin coarse fields. No model is run; the candidates go to runners (`prompts/fine_expand.v1.md`).

A coarse field is thin when it has fewer fine children in the v2 draft than `fineexpand.thin_k`, or when wave 1 left it unreached or thin in events and it has fewer than
`fineexpand.gap_k`. Four sources propose candidates for thin fields only (a populated field is never padded):

- `onet`: a detailed work activity (`data/fine/sources/onet_dwa.jsonl`) names a domain of activity when, after its leading verb, a domain-bearing word is left; a pure task step
  ("Record information about work performed", "Prepare reports") is rejected by rule (`step.no_content`, `step.communication_verb`). Mapped to fields by word overlap.
- `refinement`: leaf candidates of the refinement log (`data/refinement/candidates_v1.jsonl`) whose strongest-tie parent resolves to a thin field.
- `gaps`: ATUS, ESCO and HETUS rows that wave 1 left unmatched (`data/events/gaps_wave1.json`), mapped to fields by word overlap.
- `description`: the sub-kinds a thin field's own description enumerates ("Shoplifting, burglary, robbery, vandalism") that no fine child covers.

A leaf sits under its strongest-tie parent (LI.72); its other parents with a tie of at least `fineexpand.min_tie` are `overlap` links (LI.71). A candidate whose strongest-tie parent is
not thin is dropped (`placed_elsewhere`). Duplicates of the v2 draft (stemmed label Jaccard at least `fineexpand.dup_jaccard`) are dropped, candidates of several sources merge, and a
field takes at most `fineexpand.target_children` minus its children (at least one). Every thin field with no candidate carries an explicit reason.

Gaming: a lower tie floor or a higher cap raises the candidate count without adding coverage; both are governed and the acceptance tests count thin fields reached. A DWA phrased as a
domain ("Prepare breads or doughs") passes, one phrased as paperwork about a domain does not unless two domain words remain; the probe in the batches measures the rule's false rejections.
"""
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from ..governed import governed
from .audit import ABBREV, label_v2, tokens, upstream_ids
from .normalise import dedupe_key

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data"
DRAFT = DATA / "fine" / "fine_v2_draft.jsonl"
COARSE = DATA / "coarse" / "seed_v3.jsonl"
GAPS = DATA / "events" / "gaps_wave1.json"
REFINEMENT = DATA / "refinement" / "candidates_v1.jsonl"
DWA = DATA / "fine" / "sources" / "onet_dwa.jsonl"
# the inputs the committed expansion (and its runner answers) was built from, pinned: the live files move (the audit re-run changes the draft, the label-map ingest changes the refinement log),
# the answers stay tied to the candidate set of this snapshot (`tools/fine_expand.py run` rewrites it)
SNAPSHOT = DATA / "answers" / "fine_expand_v1" / "inputs" / "source"


def load_snapshot():
    """The pinned build inputs: {cards, coarse, gaps, dwa, records, migration_rows}."""
    rj = lambda n: [json.loads(l) for l in (SNAPSHOT / n).read_text(encoding="utf-8").splitlines() if l.strip()]
    return {"cards": rj("fine_v2_draft.jsonl"), "coarse": {c["id"]: c for c in rj("seed_v3.jsonl")}, "gaps": json.loads((SNAPSHOT / "gaps_wave1.json").read_text(encoding="utf-8")),
            "dwa": rj("onet_dwa.jsonl"), "records": rj("candidates_v1.jsonl"),
            "migration_rows": json.loads((SNAPSHOT / "fine_v1_to_v2_migration.json").read_text(encoding="utf-8"))["rows"]}


SOURCES = ("refinement", "description", "onet", "gaps")   # ranking priority when a field has more candidates than the cap

# words that make an O*NET activity a task step rather than a domain: generic objects of work and task modifiers (stemmed forms, as `audit.tokens` returns them)
STEP_NOUNS = frozenset(
    "information data material equipment report record document plan requirement need result activity work task other personnel staff supply procedure process system method operation "
    "specification standard project program product service individual people customer client employee worker worker's detail issue problem condition characteristic quality quantity "
    "status performance practice policy regulation rule guideline instruction protocol schedule budget cost resource objective strategy decision recommendation feedback concern "
    "organization business company department team group member supervisor manager subordinate peer colleague public community machine device tool part component item object "
    "content file form paperwork correspondence communication message request inquiry question complaint order claim application proposal assignment responsibility duty".split())
TASK_MODS = frozenset("appropriate relevant new advanced necessary specific various required proper additional current existing potential possible technical operational "
                      "administrative organizational general safe effective efficient own different correct accurate applicable available established "
                      "about against from into between through during over under within per at as performed completed done needed involved associated".split())
STEP_VERBS = frozenset("notify inform report record document confer discuss communicate update schedule log submit send distribute post present explain read write review "
                       "obtain gather collect verify compile maintain prepare provide ensure follow comply".split())
_DOUBLE = frozenset("cut set plan stop admit commit confer control drag grab ship slip spot step strip trim wrap refer transfer permit submit prefer occur begin regret".split())
_CLAUSE = re.compile(r"\s(?:to|in order to|so that|while|when|using|based on)\s", re.I)
MAX_NAME_WORDS = 8


def read_jsonl(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", t.lower())).strip()


def slug(t):
    return re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_")


# ---- thin fields ----
def children(cards, placed=True):
    """{coarse id: [fine ids]}: by placement (`placed`, default), a fine domain sits under its strongest-tie upstream parent only (LI.72, the heaviest upstream link, ties by id), which is
    the count that decides whether a field has a fine domain of its own on the image; otherwise under every upstream link to a `c.` field (the audit's granularity count)."""
    from .cards import upstream
    kids = defaultdict(list)
    for c in cards:
        ups = [i for i, _ in upstream(c) if i.startswith("c.")]
        for p in (ups[:1] if placed else ups):
            kids[p].append(c["id"])
    return {k: sorted(v) for k, v in kids.items()}


def harm_fields():
    from ..gaps import HARM_TYPES
    return sorted({"c." + f for fields, _ in HARM_TYPES.values() for f in fields})


def thin_fields(cards, coarse, gaps, thin_k=None, gap_k=None):
    """{field id: {children, gap_thin, harm, reason}}: `reason` is `under_k` (fewer than `fineexpand.thin_k` children) or `gap` (event-thin in wave 1 with fewer than `fineexpand.gap_k`)."""
    thin_k = governed("fineexpand.thin_k") if thin_k is None else thin_k
    gap_k = governed("fineexpand.gap_k") if gap_k is None else gap_k
    kids = children(cards)
    kids_any = children(cards, placed=False)
    gap = set(gaps["fields"]["unreached_with_fine"]) | set(gaps["fields"]["thin_with_fine"])
    harm = set(harm_fields())
    out = {}
    for f in sorted(i for i in coarse if i.startswith("c.")):
        n = len(kids.get(f, []))
        if n < thin_k:
            reason = "under_k"
        elif f in gap and n < gap_k:
            reason = "gap"
        else:
            continue
        out[f] = {"children": n, "children_any_link": len(kids_any.get(f, [])), "gap_thin": f in gap, "harm": f in harm, "reason": reason}
    return out


# ---- word evidence ----
class FieldScorer:
    """Tie of a candidate's words with each coarse field: the IDF-weighted share of its words in the field's label and aliases (full) and description (half), or 0.9 of the best
    Jaccard with a fine child already under the field (the evidence of `audit.ParentEvidence`, for a candidate that is not a card yet)."""

    def __init__(self, cards, coarse):
        self.fields = sorted(i for i in coarse if i.startswith("c."))
        self.label_tok, self.desc_tok = {}, {}
        for i in self.fields:
            c = coarse[i]
            self.label_tok[i] = set(tokens(c["label"])) | {t for a in c.get("aliases", []) for t in tokens(a["text"] if isinstance(a, dict) else a)}
            self.desc_tok[i] = set(tokens(c.get("description", "")))
        df = Counter(t for i in self.fields for t in self.label_tok[i] | self.desc_tok[i])
        n = len(self.fields)
        self.idf = lambda t: math.log((n + 1) / (df.get(t, 0) + 0.5))
        by = {c["id"]: c for c in cards}
        self.child_tok = defaultdict(list)
        for f, ids in children(cards, placed=False).items():
            for i in ids:
                self.child_tok[f].append(set(tokens(by[i]["label"])))

    def score(self, toks):
        """[(field, tie)] strongest first (ties by id), for the fields with a nonzero tie."""
        toks = set(toks)
        if not toks:
            return []
        den = sum(self.idf(t) for t in toks)
        rows = []
        for f in self.fields:
            num = sum(self.idf(t) if t in self.label_tok[f] else 0.5 * self.idf(t) if t in self.desc_tok[f] else 0.0 for t in toks)
            direct = min(1.0, num / den) if den else 0.0
            sib = max((len(toks & g) / len(toks | g) for g in self.child_tok.get(f, ()) if g), default=0.0)
            s = max(direct, 0.9 * sib)
            if s > 0:
                rows.append((f, round(s, 4)))
        return sorted(rows, key=lambda r: (-r[1], r[0]))


# ---- names ----
def gerund(verb):
    v = verb.lower()
    if v in ("be",):
        return "being"
    if v.endswith("ie"):
        return v[:-2] + "ying"
    if v.endswith("e") and not v.endswith(("ee", "oe", "ye")):
        return v[:-1] + "ing"
    if v in _DOUBLE:
        return v + v[-1] + "ing"
    return v + "ing"


def sentence(text):
    text = re.sub(r"\s+", " ", text).strip()
    return text[:1].upper() + text[1:] if text else text


def split_dwa(label):
    """(verb, rest, content words) of a DWA label: the first word is the verb; the rest is cut at a purpose clause ('to determine ...'); content words are the stemmed words
    that are neither generic nouns nor task modifiers."""
    verb, _, rest = label.strip().partition(" ")
    rest = _CLAUSE.split(" " + rest, maxsplit=1)[0].strip()
    content = [t for t in tokens(rest) if t not in STEP_NOUNS and t not in TASK_MODS]
    return verb.lower(), rest, content


def dwa_name(verb, rest):
    """A phrasal name for a DWA: the verb as a gerund and its object ('Review art or design materials' -> 'Reviewing art or design materials'), cut at a second alternative past
    `MAX_NAME_WORDS` words."""
    words = rest.split()
    if len(words) + 1 > MAX_NAME_WORDS:
        head = re.split(r"\s(?:or|and)\s", rest, maxsplit=1)[0].split()
        words = head if len(head) + 1 <= MAX_NAME_WORDS else words[:MAX_NAME_WORDS - 1]
    return sentence(gerund(verb) + " " + " ".join(words))


def step_rule(verb, content):
    """None when the activity names a domain, else the rule id that rejects it as a task step."""
    need = governed("fineexpand.min_content_words")
    if len(content) < need:
        return "step.no_content"
    if verb in STEP_VERBS and len(content) < need + 1:
        return "step.communication_verb"
    return None


def clean_row_label(label):
    """A gap row label (ATUS, ESCO, HETUS) as a candidate name: house style, abbreviations spelled out, the 'activities related to' frame dropped."""
    s = re.sub(r"(?i)^(activities|activity)\s+(related to|relating to)\s+", "", label.strip())
    s = re.sub(r"(?i)\bnonhh\b", "non-household", s)
    s = re.sub(r"(?i)\bhh\b", "household", s)
    s = re.sub(r"(?i)\s*\((?:[^)]*)\)", "", s)
    s = re.sub(r"\s+", " ", s).strip(" ,;")
    return label_v2(s) if s else s


def description_items(desc):
    """The sub-kinds a field description enumerates: the comma-separated items, 'etc' dropped."""
    out = []
    for p in re.split(r",|;", desc):
        p = re.sub(r"(?i)\betc\.?$", "", p).strip(" .")
        parts = re.split(r"\s+and\s+", p) if len(p.split()) > 4 else [p]   # a long item holds two kinds ("Taking or skipping medicine and following treatment plans")
        out += [q.strip() for q in parts if q.strip() and len(q.split()) <= MAX_NAME_WORDS]
    return out


# ---- candidate rows by source ----
def _row(name, source, ref, evidence, parents, extra=None):
    return {"name": name, "key": dedupe_key(name), "source": source, "ref": ref, "evidence": evidence, "parents": parents, **(extra or {})}


def _parents(scorer, toks, min_tie, given=None):
    """[{id, tie, basis}] strongest first, at most three: the source's own parent (basis `source`) and the fields whose word tie is at least `min_tie` (basis `words`)."""
    rows = {}
    if given:
        rows[given[0]] = {"id": given[0], "tie": round(given[1], 4), "basis": "source"}
    for f, s in scorer.score(toks):
        if s >= min_tie and f not in rows:
            rows[f] = {"id": f, "tie": s, "basis": "words"}
    return sorted(rows.values(), key=lambda r: (-r["tie"], r["id"]))[:3]


def onet_rows(dwa, scorer, min_tie):
    """(rows, rejected): candidate rows of the DWAs that name a domain and tie to a field, and the DWAs rejected by rule ({code, label, rule, verb, content})."""
    rows, rejected = [], []
    for d in sorted(dwa, key=lambda d: d["code"]):
        verb, rest, content = split_dwa(d["label"])
        rule = step_rule(verb, content)
        if rule:
            rejected.append({"code": d["code"], "label": d["label"], "rule": rule})
            continue
        parents = _parents(scorer, content, min_tie)
        rows.append(_row(dwa_name(verb, rest), "onet", d["code"], {"dwa": d["label"], "iwa": d["iwa_name"], "gwa": d["gwa_name"]}, parents))
    return rows, rejected


def refinement_rows(records, cards, scorer, min_tie, min_items, min_score):
    """Rows of the refinement leaf candidates (distinct normalised labels): seen on at least `min_items` statements, strongest-tie parent score at least `min_score`, the parent a
    coarse field or a fine domain whose heaviest coarse parent is taken (the fine parent is kept as evidence)."""
    from .cards import upstream
    by = {c["id"]: c for c in cards}
    agg = {}
    for r in records:
        if r.get("source") != "leaf_candidate" or r.get("parent_score") is None or not r.get("parent"):
            continue
        n = norm(r["label"])
        a = agg.setdefault(n, {"label": r["label"], "items": {}, "parent": r["parent"], "score": -1.0})
        a["items"][r["item"]] = max(a["items"].get(r["item"], 0), r["items"])
        if r["parent_score"] > a["score"]:
            a["score"], a["parent"] = r["parent_score"], r["parent"]
    rows = []
    for n, a in sorted(agg.items()):
        items = sum(a["items"].values())
        if items < min_items or a["score"] < min_score:
            continue
        p = a["parent"]
        fine_parent = None
        if p.startswith("f."):
            if p not in by:
                continue
            ups = [i for i, _ in upstream(by[p]) if i.startswith("c.")]
            if not ups:
                continue
            fine_parent, p = p, ups[0]
        elif not p.startswith("c."):
            continue
        parents = _parents(scorer, tokens(a["label"]), min_tie, given=(p, a["score"]))
        rows.append(_row(sentence(a["label"]), "refinement", "leaf:" + slug(a["label"]), {"items": items, "parent_score": round(a["score"], 4), "fine_parent": fine_parent}, parents))
    return rows


def gap_rows(gaps, scorer, min_tie):
    """Rows of the rows wave 1 left unmatched in the activity sources (ATUS, ESCO skills and occupation groups, HETUS)."""
    rows = []
    for src in ("atus", "esco_skills", "esco_isco", "hetus"):
        for r in sorted(gaps["activities"][src]["unmatched"], key=lambda r: (r["code"], r["label"])):
            name = clean_row_label(r["label"])
            toks = tokens(name)
            if not toks:
                continue
            rows.append(_row(name, "gaps", f"{src}:{r['code']}", {"source": src, "label": r["label"], "broader": r.get("broader")}, _parents(scorer, toks, min_tie)))
    return rows


def description_rows(thin, coarse):
    """Rows of the sub-kinds enumerated by each thin field's description; the field is the parent by construction (tie 1)."""
    rows = []
    for f in sorted(thin):
        for item in description_items(coarse[f].get("description", "")):
            if tokens(item):
                rows.append(_row(sentence(item), "description", f"{f}:{slug(item)}", {"field": f, "description": coarse[f]["description"]}, [{"id": f, "tie": 1.0, "basis": "description"}]))
    return rows


# ---- dedupe, merge, cap ----
class Existing:
    """The v2 draft's domains (label and aliases) and the coarse fields, as stemmed word sets for the duplicate test."""

    def __init__(self, cards, coarse):
        self.items = []
        for c in cards:
            texts = [c["label"]] + [a["text"] if isinstance(a, dict) else a for a in c.get("aliases", [])]
            for t in texts:
                s = frozenset(tokens(t))
                if s:
                    self.items.append((c["id"], t, s, dedupe_key(t)))
        for i, c in coarse.items():
            if i.startswith("c."):
                s = frozenset(tokens(c["label"]))
                if s:
                    self.items.append((i, c["label"], s, dedupe_key(c["label"])))

    def match(self, name, near):
        """(duplicate of {id, label, jaccard} or None, [neighbours {id, label, jaccard}] at least `near`, strongest first, at most three)."""
        s = frozenset(tokens(name))
        key = dedupe_key(name)
        best, neigh = None, {}
        for i, t, ts, k in self.items:
            j = 1.0 if k == key else len(s & ts) / len(s | ts) if s else 0.0
            if j >= near:
                if i not in neigh or j > neigh[i]["jaccard"]:
                    neigh[i] = {"id": i, "label": t, "jaccard": round(j, 4)}
        ranked = sorted(neigh.values(), key=lambda r: (-r["jaccard"], r["id"]))
        if ranked and ranked[0]["jaccard"] >= governed("fineexpand.dup_jaccard"):
            best = ranked[0]
        return best, ranked[:3]


def merge_rows(rows):
    """Candidates keyed by stemmed label words: sources and evidence kept as a list, parents merged by their best tie, the name that of the highest-priority source (`SOURCES`)."""
    out = {}
    for r in rows:
        c = out.setdefault(r["key"], {"name": r["name"], "key": r["key"], "sources": [], "parents": {}, "_rank": SOURCES.index(r["source"])})
        c["sources"].append({"source": r["source"], "ref": r["ref"], "evidence": r["evidence"]})
        if SOURCES.index(r["source"]) < c["_rank"]:
            c["name"], c["_rank"] = r["name"], SOURCES.index(r["source"])
        for p in r["parents"]:
            if p["id"] not in c["parents"] or p["tie"] > c["parents"][p["id"]]["tie"]:
                c["parents"][p["id"]] = p
    for c in out.values():
        c.pop("_rank")
        c["parents"] = sorted(c["parents"].values(), key=lambda p: (-p["tie"], p["id"]))[:3]
        c["sources"] = sorted(c["sources"], key=lambda s: (SOURCES.index(s["source"]), s["ref"]))
    return out


def candidate_id(name, taken):
    base = "f." + slug(name)
    cid, n = base, 2
    while cid in taken:
        cid, n = f"{base}_{n}", n + 1
    return cid


def source_names(c):
    return sorted({s["source"] for s in c["sources"]})


def build(cards=None, coarse=None, gaps=None, dwa=None, records=None):
    """The expansion: {thin, candidates, rejected (by rule, with samples), dropped, reasons, counts}. Deterministic; reads the committed inputs unless given."""
    cards = read_jsonl(DRAFT) if cards is None else cards
    coarse = {c["id"]: c for c in read_jsonl(COARSE)} if coarse is None else coarse
    gaps = json.loads(GAPS.read_text(encoding="utf-8")) if gaps is None else gaps
    dwa = read_jsonl(DWA) if dwa is None else dwa
    records = read_jsonl(REFINEMENT) if records is None else records
    min_tie = governed("fineexpand.min_tie")
    thin = thin_fields(cards, coarse, gaps)
    scorer = FieldScorer(cards, coarse)
    o_rows, o_rej = onet_rows(dwa, scorer, min_tie)
    raw_sources = {"onet": o_rows,
                   "refinement": refinement_rows(records, cards, scorer, min_tie, governed("fineexpand.leaf_min_items"), governed("fineexpand.leaf_min_parent_score")),
                   "gaps": gap_rows(gaps, scorer, min_tie), "description": description_rows(thin, coarse)}
    funnel = {s: {"rows": len(r)} for s, r in raw_sources.items()}
    # placement: the strongest-tie parent must be thin (a populated field is never padded); the other parents stay as overlap links
    raw, dropped = [], []
    for s, rows in raw_sources.items():
        for r in rows:
            if not r["parents"]:
                funnel[s]["no_field"] = funnel[s].get("no_field", 0) + 1
            elif r["parents"][0]["id"] not in thin:
                funnel[s]["placed_elsewhere"] = funnel[s].get("placed_elsewhere", 0) + 1
            else:
                raw.append(r)
    for s in funnel:
        funnel[s]["raw"] = sum(1 for r in raw if r["source"] == s)
    existing = Existing(cards, coarse)
    near = governed("fineexpand.near_jaccard")
    kept_rows = []
    for r in raw:
        dup, neigh = existing.match(r["name"], near)
        if dup:
            dropped.append({"name": r["name"], "source": r["source"], "ref": r["ref"], "rule": "duplicate_v2" if not dup["id"].startswith("c.") else "restates_coarse", "of": dup,
                            "field": r["parents"][0]["id"]})
            funnel[r["source"]]["duplicate"] = funnel[r["source"]].get("duplicate", 0) + 1
        else:
            r["neighbours"] = neigh
            kept_rows.append(r)
    merged = merge_rows(kept_rows)
    neigh_of = {r["key"]: r["neighbours"] for r in kept_rows}
    # per-field cap: strongest evidence first (more sources, higher tie, source priority, key)
    target = governed("fineexpand.target_children")
    by_field = defaultdict(list)
    for k, c in merged.items():
        by_field[c["parents"][0]["id"]].append(c)
    taken = {c["id"] for c in cards}
    candidates, capped = [], []
    for f in sorted(by_field):
        ranked = sorted(by_field[f], key=lambda c: (-len(source_names(c)), -c["parents"][0]["tie"], min(SOURCES.index(s) for s in source_names(c)), c["key"]))
        cap = max(1, target - thin[f]["children"])
        capped += ranked[cap:]
        for c in ranked[:cap]:
            cid = candidate_id(c["name"], taken)
            taken.add(cid)
            flags = []
            if len(c["name"].split()) == 1:
                flags.append("single_word")
            if len(c["name"].split()) > governed("fineaudit.max_label_words"):
                flags.append("long_name")
            candidates.append({"id": cid, "name": c["name"], "sources": c["sources"], "source_kinds": source_names(c), "parents": c["parents"], "neighbours": neigh_of.get(c["key"], []),
                               "flags": flags})
    for s in funnel:
        funnel[s]["proposed"] = sum(1 for c in candidates if s in c["source_kinds"])
    reached = Counter(c["parents"][0]["id"] for c in candidates)
    reasons = {}
    dup_fields = Counter(d["field"] for d in dropped)
    for f in thin:
        if reached[f]:
            continue
        reasons[f] = "all_candidates_duplicate_existing_domains" if dup_fields[f] else "no_source_reaches_this_field"
    thin_out = {f: {**v, "candidates": reached[f], **({"reason_no_candidate": reasons[f]} if f in reasons else {})} for f, v in thin.items()}
    return {"thin": thin_out, "candidates": candidates, "rejected_steps": o_rej, "dropped": dropped, "capped": [{"name": c["name"], "field": c["parents"][0]["id"]} for c in capped],
            "funnel": funnel, "dwa_total": len(dwa), "raw_total": len(raw)}


def counts(exp, coarse=None):
    """The measured quantities the predictions name."""
    thin = exp["thin"]
    cands = exp["candidates"]
    kinds = Counter(k for c in cands for k in c["source_kinds"])
    n = len(cands) or 1
    dup = len(exp["dropped"])
    return {"thin_fields": len(thin), "under_k": sum(v["reason"] == "under_k" for v in thin.values()), "gap_thin_added": sum(v["reason"] == "gap" for v in thin.values()),
            "zero_children": sum(v["children"] == 0 for v in thin.values()), "harm_thin": sum(v["harm"] for v in thin.values()),
            "harm_thin_reached": sum(v["harm"] and v["candidates"] > 0 for v in thin.values()),
            "harm_thin_reason": sum(v["harm"] and v["candidates"] == 0 and "reason_no_candidate" in v for v in thin.values()),
            "zero_children_reached": sum(v["children"] == 0 and v["candidates"] > 0 for v in thin.values()),
            "fields_reached": sum(v["candidates"] > 0 for v in thin.values()),
            "dwa_total": exp["dwa_total"], "dwa_rejected_steps": len(exp["rejected_steps"]),
            "dwa_rejected_share": round(len(exp["rejected_steps"]) / exp["dwa_total"], 4) if exp["dwa_total"] else 0.0,
            "raw": exp["raw_total"], "duplicates": dup, "duplicate_rate": round(dup / exp["raw_total"], 4) if exp["raw_total"] else 0.0,
            "proposed": len(cands), "capped": len(exp["capped"]),
            "share": {k: round(kinds[k] / n, 4) for k in SOURCES}, "by_source": {k: kinds[k] for k in SOURCES},
            "multi_source": sum(len(c["source_kinds"]) > 1 for c in cands)}


# ---- batches ----
TASK = "fine_expand"
VERSION = 1


def _hash_rank(tag, key):
    return hashlib.sha256(f"{tag}|{key}".encode()).hexdigest()


def _read_prefix(prompts_dir=None):
    return ((Path(prompts_dir) if prompts_dir else ROOT / "prompts") / f"{TASK}.v{VERSION}.md").read_text(encoding="utf-8")


def _field_view(fid, coarse, kids_labels, tie=None):
    c = coarse[fid]
    v = {"id": fid, "label": c["label"], "description": c.get("description", "")[:160], "example_children": kids_labels.get(fid, [])[:4]}
    if tie is not None:
        v["tie"] = tie
    return v


def build_tasks(exp, cards, coarse, probe_size=None):
    """[task dict with `_meta`]: one per candidate (role `main`), then the probes: DWAs the rule rejected as task steps (`probe_step`) and candidates dropped as duplicates (`probe_dup`)."""
    from ..canonical import content_hash
    probe_size = governed("fineexpand.probe_size") if probe_size is None else probe_size
    by = {c["id"]: c for c in cards}
    kids = children(cards)
    kids_labels = {f: [by[i]["label"] for i in ids] for f, ids in kids.items()}
    scorer = FieldScorer(cards, coarse)
    tasks = []

    def task(role, key, name, desc, sources, parents, neighbours, flags, proposal):
        thin_ids = [p["id"] for p in parents]
        extra = [f for f, s in scorer.score(tokens(name)) if f not in thin_ids and s >= 0.3][:max(0, 5 - len(thin_ids))]
        fids = thin_ids + extra
        fviews = [_field_view(p["id"], coarse, kids_labels, p["tie"]) for p in parents] + [_field_view(f, coarse, kids_labels) for f in extra]
        inp = {"question": "expand", "candidate": {"name": name, "description": desc[:240], "sources": sources, "flags": flags, "neighbours": neighbours}, "fields": fviews}
        verdicts = ["accept", "rename", "reject"] + [f"reparent:{f}" for f in sorted(fids)]
        h = content_hash(inp)
        return {"kind": "task", "task_id": f"{h[:16]}-v0", "task_type": TASK, "prompt_version": VERSION, "input_hash": h, "variant": 0, "k": 1, "input": inp, "allowed_verdicts": verdicts,
                "_meta": {"role": role, "key": key, "proposal": proposal}}

    for c in exp["candidates"]:
        srcs = [{"source": s["source"], "ref": s["ref"], **{k: v for k, v in s["evidence"].items() if k in ("dwa", "iwa", "label", "broader", "items", "parent_score", "fine_parent", "description")}}
                for s in c["sources"][:3]]
        tasks.append(task("main", c["id"], c["name"], "", srcs, c["parents"], c["neighbours"], c["flags"], "accept"))
    steps = sorted(exp["rejected_steps"], key=lambda r: _hash_rank("probe_step", r["code"]))[:probe_size]
    dwa = {d["code"]: d for d in read_jsonl(DWA)}
    for r in steps:
        d = dwa[r["code"]]
        verb, rest, content = split_dwa(d["label"])
        toks = tokens(rest)
        top = scorer.score(toks)[:3]
        parents = [{"id": f, "tie": s, "basis": "words"} for f, s in top]
        if parents:
            tasks.append(task("probe_step", r["code"], dwa_name(verb, rest), "", [{"source": "onet", "ref": r["code"], "dwa": d["label"], "iwa": d["iwa_name"]}], parents, [], [], "reject"))
    dups = sorted(exp["dropped"], key=lambda r: _hash_rank("probe_dup", r["name"] + r["ref"]))[:probe_size]
    for r in dups:
        tasks.append(task("probe_dup", f"{r['source']}:{r['ref']}", r["name"], "", [{"source": r["source"], "ref": r["ref"]}], [{"id": r["field"], "tie": 1.0, "basis": "source"}],
                          [r["of"]], ["duplicate_candidate"], "reject"))
    seen, out = set(), []
    for t in tasks:
        if t["task_id"] not in seen:
            seen.add(t["task_id"])
            out.append(t)
    return out


def build_batches(tasks, model=None, prompts_dir=None, max_tasks=None):
    """({part: [header, task lines...]}, manifest {task_id: meta}); roles live in the manifest only, and the tasks are shuffled across parts by hash."""
    from ..canonical import canonical_json
    if model is None:
        from ..membership import MODEL as model
    max_tasks = governed("fineexpand.batch_tasks") if max_tasks is None else max_tasks
    header = json.dumps({"kind": "header", "task_type": TASK, "model": model, "prompt_version": VERSION, "prefix": _read_prefix(prompts_dir)}, sort_keys=True, ensure_ascii=False)
    order = sorted(tasks, key=lambda t: _hash_rank("order", t["task_id"]))
    manifest = {t["task_id"]: t["_meta"] for t in order}
    lines = [canonical_json({k: v for k, v in t.items() if k != "_meta"}) for t in order]
    return {p // max_tasks: [header] + lines[p:p + max_tasks] for p in range(0, len(lines), max_tasks)}, manifest


def write_batches(parts, manifest, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for p, lines in sorted(parts.items()):
        path = out / f"{TASK}.v{VERSION}.part{p}.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        paths.append(path)
    mp = out / f"{TASK}.v{VERSION}.manifest.json"
    mp.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return paths, mp


def validate_fine_expand_answer(answer, task):
    """A `fine_expand` answer: a verdict of the task's list; `rename` also carries `name` (a phrasal name of 1 to `MAX_NAME_WORDS` words, no line break)."""
    from ..validate import ValidationError
    v = answer.get("verdict")
    if v == "rename":
        n = answer.get("name")
        if not isinstance(n, str) or not n.strip() or "\n" in n:
            raise ValidationError("a rename answer needs a non-empty one-line `name`")
        if len(n.split()) > MAX_NAME_WORDS:
            raise ValidationError(f"name has {len(n.split())} words, at most {MAX_NAME_WORDS}")
    elif "name" in answer:
        raise ValidationError("`name` only goes with the verdict rename")
    return answer


# ---- ingest ----
def read_answers(batch_dir, answers_dir=None):
    """({task_id: {verdict, name?}}, errors, batches without answers) over the batches of `batch_dir` that have an `.answers.jsonl` beside them (or in `answers_dir`)."""
    from ..validate import validate_answers
    out, errors, missing = {}, [], []
    for b in sorted(Path(batch_dir).glob(f"{TASK}.v{VERSION}.part*.jsonl")):
        if b.name.endswith(".answers.jsonl"):
            continue
        a = Path(answers_dir or batch_dir) / b.name.replace(".jsonl", ".answers.jsonl")
        if not a.exists():
            missing.append(b.name)
            continue
        bl, al = b.read_text(encoding="utf-8").splitlines(), a.read_text(encoding="utf-8").splitlines()
        errs = validate_answers(bl, al)
        if errs:
            errors.append(f"{a.name}: " + "; ".join(errs[:3]))
            continue
        for line in al:
            r = json.loads(line)
            out[r["task_id"]] = {"verdict": r["verdict"], **({"name": r["name"].strip()} if r["verdict"] == "rename" else {})}
    return out, errors, missing


def new_card(c, decision, coarse):
    """The draft card of an accepted candidate: level fine, status `score_only`, upstream to its strongest-tie parent (weight 1), the other parents with a tie at least `fineexpand.min_tie`
    as overlap links (LI.71, LI.72); a renamed candidate keeps the proposed name as an alias."""
    label = decision.get("name") or c["name"]
    parent = c["parents"][0]["id"]
    v = decision["verdict"]
    if v.startswith("reparent:"):
        parent = v.split(":", 1)[1]
    others = [p["id"] for p in c["parents"] if p["id"] != parent and p["tie"] >= governed("fineexpand.min_tie")]
    if c["parents"][0]["id"] != parent:
        others = [c["parents"][0]["id"]] + [o for o in others if o != c["parents"][0]["id"]]
    anchors = [{"source": "onet_dwa", "code": s["ref"], "label": s["evidence"]["dwa"]} for s in c["sources"] if s["source"] == "onet"][:2]
    desc = ""
    if parent in coarse:
        desc = f"A kind of {coarse[parent]['label'][:1].lower() + coarse[parent]['label'][1:]}, proposed from " + ", ".join(c["source_kinds"]) + "."
    aliases = [{"lang": "en", "text": c["name"]}] if decision.get("name") and decision["name"].lower() != c["name"].lower() else []
    src = "fine_expand.v1 (" + ", ".join(c["source_kinds"]) + ")"
    return {"aliases": aliases, "anchors": anchors, "arc": None, "axes": None, "basemap_version": "0.0.0-draft", "description": desc, "id": c["id"], "label": sentence(label), "level": "fine",
            "links": [{"id": parent, "rel": "upstream", "weight": 1.0}] + [{"id": o, "rel": "overlap", "weight": 0.5} for o in sorted(set(others)) if o != parent][:2],
            "provenance": {"description": {"source": "fine_expand.v1", "confidence": 0.4}, "label": {"source": src, "confidence": 0.5},
                           "links": {"source": "fine_expand.v1 runner, strongest-tie parent", "confidence": 0.5}},
            "radius": None, "status": "score_only", "successors": []}


def apply_expansion(draft, migration_rows, exp, decisions, coarse):
    """(draft + the accepted cards, migration rows + one `new` row per accepted card, report). `decisions` is {candidate id: {verdict, name?}}; a candidate with no decision stays out."""
    by = {c["id"]: c for c in exp["candidates"]}
    taken = {c["id"] for c in draft}
    new, rows = [], []
    for cid in sorted(decisions):
        d = decisions[cid]
        if cid not in by or d["verdict"] == "reject":
            continue
        if cid in taken:
            raise ValueError(f"{cid} already in the draft")
        card = new_card(by[cid], d, coarse)
        new.append(card)
        rows.append({"action": "new", "changes": [], "merged_into": None, "new": cid, "old": None, "pending": [], "reason": ["fine_expand.v1 " + d["verdict"].split(":")[0]], "status": "applied",
                     "source": by[cid]["source_kinds"]})
    return list(draft) + new, list(migration_rows) + rows, {"accepted": len(new)}


# ---- targets for the generation loop ----
def loop_targets(exp, cards, coarse, gaps):
    """The targets file of `tools/generation_loop.py batches --targets` (`generation_loop.load_targets`): `universe` {level: {id: {id, label, description, parent}}} and `ids` {level: [ids]},
    the order the loop reads. Targets: the thin coarse fields (the ones wave 1 left unreached or thin in events, plus the thin-by-children ones), the existing v2 fine domains under a thin
    field that no wave-1 event reached, and the pending candidates (not yet judged; `pending` lists them)."""
    thin = exp["thin"]
    unreached = {r["id"] for r in gaps["fine"]["unreached_list"]}
    ev = gaps["fields"]["events_per_field_with_fine"]
    min_stmt = governed("loop.min_statements")
    coarse_t = {f: {"id": f, "label": coarse[f]["label"], "description": coarse[f].get("description", ""), "parent": None} for f in sorted(thin)
                if f in thin and (ev.get(f, 0) < min_stmt or thin[f]["reason"] == "under_k")}
    fine_t = {}
    for c in cards:
        ups = [p for p in upstream_ids(c) if p.startswith("c.")]
        if c["id"] in unreached and ups and ups[0] in thin:
            fine_t[c["id"]] = {"id": c["id"], "label": c["label"], "description": c.get("description", ""), "parent": ups[0]}
    pending = []
    for c in exp["candidates"]:
        fine_t[c["id"]] = {"id": c["id"], "label": c["name"], "description": "", "parent": c["parents"][0]["id"]}
        pending.append(c["id"])
    uni_coarse = dict(coarse_t)   # the parents stay in the universe so an order can name its parent field; only `ids` are ordered
    for v in fine_t.values():
        p = v["parent"]
        if p in coarse and p not in uni_coarse:
            uni_coarse[p] = {"id": p, "label": coarse[p]["label"], "description": coarse[p].get("description", ""), "parent": None}
    return {"version": 1, "basis": "fine_v2_draft.jsonl, expansion_v1.json (pending candidates are unjudged), gaps_wave1.json", "pending": sorted(pending),
            "universe": {"coarse": dict(sorted(uni_coarse.items())), "fine": dict(sorted(fine_t.items())), "leaf": {}},
            "ids": {"coarse": sorted(coarse_t), "fine": sorted(fine_t), "leaf": []}}
