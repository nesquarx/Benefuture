"""Agreement of two refinement variants and promotion proposals (LI.126, lead review of wave 1).

Nothing is promoted on one variant. A task's variant 0 and variant 1 agree when they give the same verdict; for an alias the same target;
for a new fine domain or a reparent an upstream overlap (sum of the minimum weights over shared parents) of at least
`refine.promote_upstream_overlap`; and both verdict confidences are above `refine.promote_min_conf`. Agreed answers become promotion
proposals (a fine domain card proposal or an alias, plus a credential type proposal for credential-like names, LI.102/LI.130);
disagreements queue for a variant 2 batch. Typed parents are promoted only where both variants name the same parent id.
The domain's track is recomputed from its field (`li130`), never taken from the runner. Nothing canonical is written here.

An alias takes its target's parents, never the runner's upstream (wave 2 review, finding 2). Across waves a proposal whose concept an earlier wave's
promotion already holds becomes an alias of that proposal, with the reason; near matches go to `promotion_dedupe_review.jsonl` for the lead
(finding 1; `dedupe_across_waves`); the lead's decisions on those rows are data (`promotion_dedupe_decisions.jsonl`, `apply_dedupe_decisions`). Runs over every wave's batches and variants (`default_inputs`).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from . import li130
from .domain_refine_events import NEG_AGENCIES, alias_target_parents
from .validate import norm_label
from .governed import governed

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "library" / "li130"
DENOMINATOR_RULE = ("whole known population (LI.111(1)): the share is of everyone the statement could apply to, stock or flow as the bank rules say; "
                    "no figure is filled until it is sourced")
# Credentials are issued documents and recorded statuses with an issuing body (degrees, licences, transcripts, report cards,
# clearances, patent inventorship, thesis defences). Matched on the promoted name only, never on the source label or the runner's reason.
CREDENTIAL_RX = re.compile(
    r"\b(degree\w*|bachelor\w*|master\w*|doctorate|doctoral|phd|diploma\w*|licen[cs]\w*|certificat\w*|transcript\w*|award\w*|prize\w*|"
    r"appointment\w*|honou?rs|scholarship\w*|clearance\w*|admission|qualification\w*|inventor\w*|tenure\w*|accreditation|"
    r"report cards?|(thesis|dissertation|viva) (defen[cs]e|examination))\b", re.I)


def upstream_overlap(a: dict, b: dict) -> float:
    return sum(min(w, b[k]) for k, w in a.items() if k in b)


def agree(a0: dict, a1: dict) -> tuple[bool, list[str]]:
    """(agreed, reasons for disagreement): the promotion rule over two variants' answers."""
    why: list[str] = []
    if a0["verdict"] != a1["verdict"] or a0["verdict"] == "reject":
        why.append("verdict")
    elif a0["verdict"] == "accept_alias":
        if a0.get("alias_target") != a1.get("alias_target"):
            why.append("alias_target")
    elif upstream_overlap(a0.get("upstream") or {}, a1.get("upstream") or {}) < governed("refine.promote_upstream_overlap") - 1e-9:
        why.append("upstream_overlap")
    floor = governed("refine.promote_min_conf")
    if not (a0.get("verdict_confidence", 0) > floor and a1.get("verdict_confidence", 0) > floor):
        why.append("confidence")
    return not why, why


def agreed_typed_parents(a0: dict, a1: dict) -> list[dict]:
    """Typed parents both variants name by id: mean weight, lower confidence, the first variant's relation (flagged when they differ)."""
    b = {t["id"]: t for t in a1.get("typed_parents") or []}
    out = []
    for t in a0.get("typed_parents") or []:
        o = b.get(t["id"])
        if o is None:
            continue
        rec = {"id": t["id"], "rel": t["rel"], "weight": (t["weight"] + o["weight"]) / 2,
               "confidence": min(t.get("confidence", 1.0), o.get("confidence", 1.0))}
        if o["rel"] != t["rel"]:
            rec["rel_agreed"] = False
        out.append(rec)
    return out


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40]


def _merged_upstream(a0: dict, a1: dict) -> dict:
    u0, u1 = a0.get("upstream") or {}, a1.get("upstream") or {}
    keys = sorted(set(u0) | set(u1))
    raw = {k: (u0.get(k, 0.0) + u1.get(k, 0.0)) / 2 for k in keys}
    tot = sum(raw.values())
    return {k: v / tot for k, v in sorted(raw.items(), key=lambda kv: (-kv[1], kv[0]))}


def _kind_of_credential(name: str) -> str:
    n = name.lower()
    for rx, k in (("licen", "licence"), ("certif", "certification"), ("scholarship", "scholarship"), ("award|prize", "award")):
        if re.search(rx, n):
            return k
    return "qualification"


def _domain_view(cand: dict, name: str, upstream: dict, cards: dict) -> tuple[str | None, str]:
    field = li130.field_from_parents(name, upstream, cards)
    return field, li130.track_of(field)


def promotion_record(cand: dict, a0: dict, a1: dict, cards: dict) -> dict:
    """The promotion proposal of an agreed pair (call after `agree`)."""
    stem = a0["task_id"][:-3]
    rec = {"id": f"promo.{stem}", "status": "proposed", "source_candidate_id": cand.get("id"),
           "source_candidate_label": cand.get("label"), "source_task_ids": [a0["task_id"], a1["task_id"]],
           "verdict": a0["verdict"], "verdict_confidence": min(a0["verdict_confidence"], a1["verdict_confidence"])}
    if a0["verdict"] == "accept_alias":
        t0 = {x["text"]: x for x in a0.get("aliases") or []}
        both = {x["text"].lower() for x in a1.get("aliases") or []}
        up = alias_target_parents(a0["alias_target"], cards)  # an alias sits where its target sits, whatever the runner's upstream said
        field, track = _domain_view(cand, a0["name"], up, cards)
        rec.update(kind="alias", alias_target=a0["alias_target"], name=a0["name"], aliases=[t for t in t0 if t.lower() in both],
                   upstream=up, upstream_source="alias_target", field=field, track=track)
        return rec
    name = a0["name"]
    upstream = _merged_upstream(a0, a1)
    field, track = _domain_view(cand, name, upstream, cards)
    cid = cand.get("id") or ""
    rec.update(kind="fine_domain" if a0["verdict"] == "accept_new_fine" else "reparent", name=name,
               domain_id=cid if cid.startswith("f.") else f"f.{_slug(name)}", upstream=upstream, field=field, track=track,
               typed_parents=agreed_typed_parents(a0, a1))
    if a1["name"] != name:
        rec["name_variants"] = [name, a1["name"]]
    _add_credential(rec, name, upstream)
    return rec


def _add_credential(rec: dict, name: str, upstream: dict) -> None:
    if CREDENTIAL_RX.search(name):
        rec["credential_type"] = {"id": f"cred.proposed.{_slug(name)}", "status": "proposed", "names": [name],
                                  "kind": _kind_of_credential(name), "domains": [rec["domain_id"], *upstream],
                                  "note": "type only; issuer, prevalence and source come from the credential bank work (LI.102, LI.130)"}


def decided_record(lead: dict, dec: dict, cards: dict) -> dict:
    """The proposal of a lead-queue item the lead decided (`promotion_lead_decisions.jsonl`): status `lead_decided`, the decision's reason.

    `decision`: reject | accept_new_fine | accept_alias. A rejection is recorded (kind `rejection`) so every item stays accounted for."""
    stem = lead["id"][len("lead."):]
    rec = {"id": f"promo.{stem}", "status": "lead_decided", "source_candidate_id": lead.get("source_candidate_id"),
           "source_candidate_label": lead.get("source_candidate_label"), "source_task_ids": lead["source_task_ids"],
           "verdict": dec["decision"], "reason": dec["reason"]}
    if dec["decision"] == "reject":
        rec.update(kind="rejection", name=lead.get("source_candidate_label"))
    elif dec["decision"] == "accept_alias":
        rec.update(kind="alias", alias_target=dec["alias_target"], name=dec["name"], aliases=[lead["source_candidate_label"]])
    else:
        name, upstream = dec["name"], dec["upstream"]
        field, track = _domain_view({}, name, upstream, cards)
        cid = lead.get("source_candidate_id") or ""
        rec.update(kind="fine_domain", name=name, domain_id=cid if cid.startswith("f.") else f"f.{_slug(name)}", upstream=upstream,
                   field=field, track=track, typed_parents=[])
        _add_credential(rec, name, upstream)
    return rec


def apply_decisions(promos: list[dict], lead: list[dict], decisions: list[dict], cards: dict) -> tuple[list[dict], list[dict]]:
    """(promotions plus the decided items, the lead queue without them). Decisions are data keyed by the lead item's id."""
    by_id = {d["id"]: d for d in decisions}
    decided = [decided_record(l, by_id[l["id"]], cards) for l in lead if l["id"] in by_id]
    return promos + decided, [l for l in lead if l["id"] not in by_id]


def promote_all(v0: list[dict], v1: list[dict], cands_by_stem: dict, cards: dict) -> tuple[list[dict], list[dict]]:
    """(promotion records, disagreements) over variant 0 answers paired with variant 1 by task stem; rejects and unanswered are skipped."""
    second = {a["task_id"][:-3]: a for a in v1}
    promos, dis = [], []
    for a0 in v0:
        stem = a0["task_id"][:-3]
        if a0["verdict"] == "reject" or stem not in second:
            continue
        a1 = second[stem]
        ok, why = agree(a0, a1)
        cand = cands_by_stem.get(stem) or {}
        if ok:
            promos.append(promotion_record(cand, a0, a1, cards))
        else:
            dis.append({"id": f"dis.{stem}", "source_candidate_id": cand.get("id"), "source_candidate_label": cand.get("label"),
                        "source_task_ids": [a0["task_id"], a1["task_id"]], "reasons": why, "next_variant": 2,
                        "variants": [_summary(a0), _summary(a1)]})
    return promos, dis


def adjudicate(v0: list[dict], v1: list[dict], v2: list[dict], cands_by_stem: dict, cards: dict) -> tuple[list[dict], list[dict], list[dict]]:
    """(promotions, still-disagreed, lead queue) over the stems v0 and v1 disagreed on and v2 answered.

    A variant 2 answer that agrees (the same rule) with variant 0 promotes that pair, else with variant 1 that pair; with neither the
    three answers go to the lead queue. Stems where v0 and v1 already agree, rejects, and unanswered stems are untouched."""
    s0, s1, s2 = ({a["task_id"][:-3]: a for a in v} for v in (v0, v1, v2))
    promos, dis, lead = [], [], []
    for stem in sorted(s2):
        if stem not in s0 or stem not in s1 or agree(s0[stem], s1[stem])[0]:
            continue
        cand = cands_by_stem.get(stem) or {}
        for first in (s0[stem], s1[stem]):
            if agree(first, s2[stem])[0]:
                promos.append(promotion_record(cand, first, s2[stem], cards))
                break
        else:
            lead.append({"id": f"lead.{stem}", "source_candidate_id": cand.get("id"), "source_candidate_label": cand.get("label"),
                         "source_task_ids": [s0[stem]["task_id"], s1[stem]["task_id"], s2[stem]["task_id"]],
                         "reasons": ["no two variants agree"], "variants": [_summary(s0[stem]), _summary(s1[stem]), _summary(s2[stem])]})
    return promos, dis, lead


def _summary(a: dict) -> dict:
    return {"variant": a.get("variant"), "verdict": a["verdict"], "verdict_confidence": a.get("verdict_confidence"),
            "name": a.get("name"), "alias_target": a.get("alias_target"), "upstream": a.get("upstream")}


def candidate_event_queue(answers: list[dict], promos: dict | None = None, *, tasks_by_id: dict | None = None,
                          cands_by_stem: dict | None = None, cards: dict | None = None) -> list[dict]:
    """Rarity-sourcing rows for candidate events. Statistic fields stay null: nothing is invented.

    `promos` maps a task stem to its promotion record (only those answers enter); None queues every non-reject answer on its own
    variant (domain proposal flagged `agreed` false). `relevant` is left null for a later check of event against domain."""
    rows = []
    for a in answers:
        if a["verdict"] == "reject":
            continue
        stem = (tasks_by_id or {}).get(a["task_id"], a["task_id"][:-3])
        if promos is not None and stem not in promos:
            continue
        if promos is not None:
            p = promos[stem]
            prop = {"id": p.get("domain_id") or p.get("alias_target"), "name": p["name"], "upstream": p.get("upstream"),
                    "field": p.get("field"), "agreed": True}
            track = p.get("track") or "universal_floor"
        else:
            cand = (cands_by_stem or {}).get(stem) or {}
            up = alias_target_parents(a["alias_target"], cards or {}) if a["verdict"] == "accept_alias" else a.get("upstream") or {}
            field, track = _domain_view(cand, a["name"], up, cards or {})
            cid = cand.get("id") or ""
            prop = {"id": a.get("alias_target") or (cid if cid.startswith("f.") else f"f.{_slug(a['name'])}"),
                    "name": a["name"], "upstream": up, "field": field, "agreed": False}
        for n, ev in enumerate(a.get("candidate_events") or []):
            rows.append({
                "id": f"cev.{stem}.{n:02d}", "status": "awaiting_rarity_sourcing", "source_task_id": a["task_id"],
                "statement": ev["statement"], "focus": ev.get("focus"), "domain_proposal": prop,
                "relation_type": ev["relation_type"], "agency": ev["agency"], "cadence_hint": ev.get("cadence_hint"),
                "runner_track": ev.get("track"),
                "track_proposal": "negative_utility" if ev["agency"] in NEG_AGENCIES else track,
                "source_class_hint": ev.get("suggested_source_hint"),
                "share_pure": None, "denominator": None, "denominator_rule": DENOMINATOR_RULE, "stock_or_flow": None,
                "source": None, "confidence": None, "relevant": None,
            })
    return rows


def carry_relevance(rows: list[dict], earlier: list[dict]) -> list[dict]:
    """`rows` with the relevance answers (`relevance`, `relevant`) of earlier rows of the same id and statement: a regenerated queue never loses a check already paid for;
    a row whose statement changed is judged again."""
    old = {r["id"]: r for r in earlier if r.get("relevance")}
    out = []
    for r in rows:
        o = old.get(r["id"])
        out.append({**r, "relevance": o["relevance"], "relevant": o.get("relevant")} if o and o.get("statement") == r.get("statement") else r)
    return out


# --- cross-wave dedupe (wave 2 review, finding 1) ----------------------------------------------------------------------------------
SYNONYMS = OUT_DIR / "dedupe_synonyms.json"
REVIEW = "promotion_dedupe_review.jsonl"
_STOP = {"and", "of", "the", "a", "an", "in", "to", "for", "or", "with", "on", "as", "at", "by"}
_DEDUPABLE = ("fine_domain", "reparent")


def _stem(w: str) -> str:
    if w.endswith("ies") and len(w) > 4:
        w = w[:-3] + "y"
    elif w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        w = w[:-1]
    if w.endswith("ing") and len(w) > 5:
        w = w[:-3]
    if w.endswith("e") and len(w) > 3:
        w = w[:-1]
    return w


def _name_tokens(name: str, groups: list[list[str]]) -> frozenset[str]:
    canon = {}
    for g in groups:
        stems = [_stem(w.lower()) for w in g]
        for w in stems:
            canon[w] = stems[0]
    toks = [_stem(w) for w in re.findall(r"[a-z0-9]+", name.lower()) if w not in _STOP]
    return frozenset(canon.get(t, t) for t in toks)


def load_synonyms(path: Path = SYNONYMS) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else {"groups": []}


def _match(new: dict, old: dict, groups: list[list[str]]) -> dict | None:
    """How a new proposal matches an earlier one: {"certain": bool, "why", "name_similarity", "upstream_overlap"}, or None.

    Certain: the same normalised name (whatever the parents), or the same name tokens (synonym groups applied) under overlapping parents.
    Uncertain: a name Jaccard at `dedupe.name_jaccard` or the shorter name's tokens all inside the longer's, under overlapping parents."""
    ta, tb = _name_tokens(new["name"], groups), _name_tokens(old["name"], groups)
    jac = len(ta & tb) / len(ta | tb) if ta | tb else 0.0
    ov = upstream_overlap(new.get("upstream") or {}, old.get("upstream") or {})
    base = {"name_similarity": round(jac, 4), "upstream_overlap": round(ov, 4)}
    floor = governed("refine.promote_upstream_overlap") - 1e-9
    if norm_label(new["name"]) == norm_label(old["name"]):
        return {**base, "certain": True, "why": "the same name"}
    if ov < floor or not (ta and tb):
        return None
    if ta == tb:
        return {**base, "certain": True, "why": "the same name words (synonyms applied) under shared parents"}
    if jac >= governed("dedupe.name_jaccard") - 1e-9 or ta <= tb or tb <= ta:
        return {**base, "certain": False, "why": "similar name words under shared parents"}
    return None


def _review_row(new: dict, old: dict, m: dict, basis: str) -> dict:
    return {"id": f"dedupe.{new['id'][len('promo.'):]}.{old['id'][len('promo.'):]}", "new_id": new["id"], "new_name": new["name"],
            "new_wave": new.get("wave"), "earlier_id": old["id"], "earlier_name": old["name"], "earlier_domain_id": old.get("domain_id"),
            "earlier_wave": old.get("wave"), "name_similarity": m["name_similarity"], "upstream_overlap": m["upstream_overlap"],
            "basis": basis, "reason": ("would be an alias of the earlier proposal on agreement: " if basis != "agreed" and m["certain"] else "") + m["why"]
            + f"; new {sorted(new.get('upstream') or {})}, earlier {sorted(old.get('upstream') or {})}"}


def dedupe_across_waves(promos: list[dict], synonyms: dict | None = None) -> tuple[list[dict], list[dict]]:
    """(promotions with duplicates turned into aliases, review rows for uncertain matches).

    Records are taken wave by wave, then by id; a new-fine or reparent proposal that certainly matches an earlier kept one (an earlier wave's, or the same
    wave's earlier id) becomes an alias of it (`alias_target` its domain id, its upstream and field, `dedupe` with the reason), never a second fine domain.
    Uncertain matches (across waves only) stay proposals and are listed for the lead. Lead-decided and non-domain records pass through (the first still join the pool)."""
    groups = (synonyms or {}).get("groups") or []
    order = sorted(range(len(promos)), key=lambda i: (promos[i].get("wave") or 0, promos[i]["id"]))
    pool: list[dict] = []
    out = list(promos)
    review: list[dict] = []
    for i in order:
        p = promos[i]
        if p["kind"] not in _DEDUPABLE:
            continue
        done = False
        if p.get("status") != "lead_decided":
            maybe = []
            for old in pool:
                m = _match(p, old, groups)
                if m and m["certain"]:
                    out[i] = _as_alias(p, old, m)
                    done = True
                    break
                if m and (old.get("wave") or 0) < (p.get("wave") or 0):  # near matches are the lead's call, and only across waves
                    maybe.append(_review_row(p, old, m, "agreed"))
            if not done:
                review += maybe
        if not done:
            pool.append(p)
    return out, review


def _as_alias(p: dict, old: dict, m: dict) -> dict:
    rec = {k: v for k, v in p.items() if k not in ("domain_id", "typed_parents", "credential_type", "name_variants", "upstream", "field", "track")}
    rec.update(kind="alias", alias_target=old["domain_id"], aliases=[p["name"]], upstream=old.get("upstream"), upstream_source="earlier_proposal",
               field=old.get("field"), track=old.get("track"),
               dedupe={"of": old["id"], "of_name": old["name"], "of_wave": old.get("wave"), "name_similarity": m["name_similarity"],
                       "upstream_overlap": m["upstream_overlap"],
                       "reason": f"same concept as the earlier proposal {old['name']!r} ({old['id']}, wave {old.get('wave')}): {m['why']}"})
    return rec


def apply_dedupe_decisions(promos: list[dict], review: list[dict], decisions: list[dict]) -> tuple[list[dict], list[dict]]:
    """(promotions with the lead's decisions applied, the review rows still open).

    A decision is keyed by the new proposal's id (`id`): `alias` with `alias_of` (the earlier proposal's id) turns it into an alias of that proposal, taking its
    domain id, upstream and field, the decision (`decided_by`, `reason`) recorded in `dedupe`; `distinct` keeps it a proposal of its own, recorded in
    `dedupe_decision`. Every review row of a decided proposal leaves the review. A decision naming an unknown proposal, or an earlier one that is not a
    fine domain or reparent, is an error (data to fix, never skipped silently)."""
    by_id = {p["id"]: p for p in promos}
    out = list(promos)
    pos = {p["id"]: i for i, p in enumerate(promos)}
    for d in decisions:
        new = by_id.get(d["id"])
        if new is None:
            raise ValueError(f"dedupe decision names an unknown proposal {d['id']}")
        rec = {"decided_by": d.get("decided_by", "lead"), "decision": d["decision"], "reason": d.get("reason")}
        if d["decision"] == "distinct":
            out[pos[d["id"]]] = {**new, "dedupe_decision": rec}
            continue
        if d["decision"] != "alias":
            raise ValueError(f"unknown dedupe decision {d['decision']!r} for {d['id']}")
        old = by_id.get(d.get("alias_of"))
        if old is None or old["kind"] not in _DEDUPABLE:
            raise ValueError(f"dedupe decision for {d['id']} names {d.get('alias_of')!r}, which is not an earlier fine domain or reparent proposal")
        alias = _as_alias(new, old, {"name_similarity": None, "upstream_overlap": round(upstream_overlap(new.get("upstream") or {}, old.get("upstream") or {}), 4),
                                     "why": "the lead's decision"})
        alias["dedupe"] = {"of": old["id"], "of_name": old["name"], "of_wave": old.get("wave"), **rec,
                           "upstream_overlap": alias["dedupe"]["upstream_overlap"],
                           "reason": f"the lead decided it is an alias of {old['name']!r} ({old['id']}): {d.get('reason')}"}
        out[pos[d["id"]]] = alias
    decided = {d["id"] for d in decisions}
    return out, [r for r in review if r["new_id"] not in decided]


def provisional_review(agreed: list[dict], provisional: list[dict], synonyms: dict | None = None) -> list[dict]:
    """Review rows for proposals still on one variant (basis `variant0_only`) against the agreed promotions of earlier waves and each other:
    every match, certain or not, so the lead sees what agreement would turn into an alias."""
    groups = (synonyms or {}).get("groups") or []
    pool = [p for p in agreed if p["kind"] in _DEDUPABLE]
    rows = []
    for p in sorted(provisional, key=lambda p: (p.get("wave") or 0, p["id"])):
        for old in pool:
            if (old.get("wave") or 0) >= (p.get("wave") or 0) or old["id"] == p["id"]:
                continue
            m = _match(p, old, groups)
            if m:
                rows.append(_review_row(p, old, m, "variant0_only"))
        pool.append(p)
    return rows


# --- inputs over all waves ---------------------------------------------------------------------------------------------------------
BATCH_DIR = ROOT / "data" / "batches"


def wave_of(path: Path) -> int:
    m = re.search(r"\.wave(\d+)(?:v\d+)?\.", Path(path).name)
    return int(m.group(1)) if m else 1


def default_inputs(batch_dir: Path = BATCH_DIR) -> dict[str, list[Path]]:
    """Every wave's variant 0 batch files (answers beside them) and the variant 1 / variant 2 answer files that exist, wave 1 first."""
    def files(pattern: str, answers: bool) -> list[Path]:
        got = [p for p in Path(batch_dir).glob(pattern) if p.name.endswith(".answers.jsonl") == answers]
        return sorted(got, key=lambda p: (wave_of(p), p.name))
    batches = [p for p in files("domain_refine_events.v*.wave?.part*.jsonl", False)
               if p.with_name(p.name.replace(".jsonl", ".answers.jsonl")).exists()]
    return {"batches": batches, "v1": files("domain_refine_events.v*.wave?v1.part*.jsonl", True),
            "v2": files("domain_refine_events.v*.wave?v2.part*.jsonl", True)}


def _write(path: Path, rows: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    return path


def write_outputs(promos: list[dict], dis: list[dict], out_dir: Path = OUT_DIR) -> tuple[Path, Path]:
    return _write(out_dir / "promotion_proposals.jsonl", promos), _write(out_dir / "promotion_disagreements.jsonl", dis)


def _jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def main(argv=None) -> None:
    from .render.basemap import load_all_cards
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--batches", nargs="+", type=Path, default=None,
                    help="variant 0 batch files; answers sit beside them as NAME.answers.jsonl (default: every wave's, `default_inputs`)")
    ap.add_argument("--v1-answers", nargs="*", type=Path, default=None, help="variant 1 answers (default: those that exist, every wave)")
    ap.add_argument("--v2-answers", nargs="*", type=Path, default=None, help="variant 2 answers for the variant 0/1 disagreements (default: those that exist)")
    ap.add_argument("--decisions", type=Path, default=OUT_DIR / "promotion_lead_decisions.jsonl",
                    help="the lead's decisions on the lead queue (applied after adjudication when the file exists)")
    ap.add_argument("--dedupe-decisions", type=Path, default=OUT_DIR / "promotion_dedupe_decisions.jsonl",
                    help="the lead's decisions on the dedupe review (applied after the cross-wave dedupe when the file exists)")
    ap.add_argument("--synonyms", type=Path, default=SYNONYMS)
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    ap.add_argument("--queue-only", action="store_true", help="write only the candidate event queue from variant 0 answers")
    args = ap.parse_args(argv)
    ins = default_inputs()
    batches = args.batches or ins["batches"]
    v1_paths = ins["v1"] if args.v1_answers is None else args.v1_answers
    v2_paths = ins["v2"] if args.v2_answers is None else args.v2_answers
    cards = {c["id"]: c for c in load_all_cards(ROOT)}
    v0, cands, wave_of_stem = [], {}, {}
    for b in batches:
        for t in _jsonl(b)[1:]:
            cands[t["task_id"][:-3]] = t["input"]["candidate"]
            wave_of_stem[t["task_id"][:-3]] = wave_of(b)
        v0 += _jsonl(b.with_name(b.name.replace(".jsonl", ".answers.jsonl")))
    if not args.queue_only:
        v1 = [a for p in v1_paths for a in _jsonl(p)]
        promos, dis = promote_all(v0, v1, cands, cards)
        v2 = [a for p in v2_paths for a in _jsonl(p)]
        lead = []
        if v2:
            more, _, lead = adjudicate(v0, v1, v2, cands, cards)
            promos += more
            if args.decisions.exists():
                promos, lead = apply_decisions(promos, lead, _jsonl(args.decisions), cards)
            done_stems = {p["source_task_ids"][0][:-3] for p in promos} | {l["id"][len("lead."):] for l in lead}
            dis = [d for d in dis if d["source_task_ids"][0][:-3] not in done_stems]
            _write(args.out_dir / "promotion_lead_queue.jsonl", lead)
            print(f"{len(more)} promoted on variant 2, {len(lead)} to the lead queue")
        for p in promos:
            p["wave"] = wave_of_stem.get(p["source_task_ids"][0][:-3], 1)
        syn = load_synonyms(args.synonyms)
        promos, review = dedupe_across_waves(promos, syn)
        if args.dedupe_decisions.exists():
            promos, review = apply_dedupe_decisions(promos, review, _jsonl(args.dedupe_decisions))
        have = {p["source_task_ids"][0][:-3] for p in promos} | {d["source_task_ids"][0][:-3] for d in dis}
        provisional = [{"id": f"promo.{a['task_id'][:-3]}", "kind": "fine_domain", "name": a["name"], "upstream": a.get("upstream") or {},
                        "domain_id": f"f.{_slug(a['name'])}", "wave": wave_of_stem.get(a["task_id"][:-3], 1)}
                       for a in v0 if a["verdict"] in ("accept_new_fine", "reparent_multi") and a["task_id"][:-3] not in have]
        review += provisional_review([p for p in promos if p["kind"] in _DEDUPABLE], provisional, syn)
        _write(args.out_dir / REVIEW, sorted(review, key=lambda r: r["id"]))
        write_outputs(promos, dis, args.out_dir)
        n_alias = sum(1 for p in promos if p.get("dedupe"))
        print(f"{len(promos)} promotions ({n_alias} deduped to an earlier proposal), {len(dis)} disagreements, {len(review)} dedupe review rows")
        queue = candidate_event_queue(v0, {p["id"][len("promo."):]: p for p in promos if p["kind"] != "rejection"}, cards=cards) if promos else []
        if queue:
            earlier = [r for n in ("candidate_event_queue.jsonl", "promoted_event_queue.jsonl") if (args.out_dir / n).exists() for r in _jsonl(args.out_dir / n)]
            _write(args.out_dir / "promoted_event_queue.jsonl", carry_relevance(queue, earlier))
    else:
        path = args.out_dir / "candidate_event_queue.jsonl"
        _write(path, carry_relevance(candidate_event_queue(v0, None, cands_by_stem=cands, cards=cards), _jsonl(path) if path.exists() else []))
        print("queue written")


if __name__ == "__main__":
    main()
