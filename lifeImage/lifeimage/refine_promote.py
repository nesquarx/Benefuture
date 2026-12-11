"""Agreement of two refinement variants and promotion proposals (LI.126, lead review of wave 1).

Nothing is promoted on one variant. A task's variant 0 and variant 1 agree when they give the same verdict; for an alias the same target;
for a new fine domain or a reparent an upstream overlap (sum of the minimum weights over shared parents) of at least
`refine.promote_upstream_overlap`; and both verdict confidences are above `refine.promote_min_conf`. Agreed answers become promotion
proposals (a fine domain card proposal or an alias, plus a credential type proposal for credential-like names, LI.102/LI.130);
disagreements queue for a variant 2 batch. Typed parents are promoted only where both variants name the same parent id.
The domain's track is recomputed from its field (`li130`), never taken from the runner. Nothing canonical is written here.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from . import li130
from .domain_refine_events import NEG_AGENCIES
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
        rec.update(kind="alias", alias_target=a0["alias_target"], name=a0["name"],
                   aliases=[t for t in t0 if t.lower() in both])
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
            up = a.get("upstream") or {}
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
    ap.add_argument("--batches", nargs="+", type=Path, help="variant 0 batch files; answers sit beside them as NAME.answers.jsonl")
    ap.add_argument("--v1-answers", nargs="*", type=Path, default=[], help="variant 1 answers (when they exist)")
    ap.add_argument("--v2-answers", nargs="*", type=Path, default=[], help="variant 2 answers for the variant 0/1 disagreements")
    ap.add_argument("--decisions", type=Path, default=OUT_DIR / "promotion_lead_decisions.jsonl",
                    help="the lead's decisions on the lead queue (applied after adjudication when the file exists)")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    ap.add_argument("--queue-only", action="store_true", help="write only the candidate event queue from variant 0 answers")
    args = ap.parse_args(argv)
    cards = {c["id"]: c for c in load_all_cards(ROOT)}
    v0, cands = [], {}
    for b in args.batches:
        cands.update({t["task_id"][:-3]: t["input"]["candidate"] for t in _jsonl(b)[1:]})
        v0 += _jsonl(b.with_name(b.name.replace(".jsonl", ".answers.jsonl")))
    if not args.queue_only:
        v1 = [a for p in args.v1_answers for a in _jsonl(p)]
        promos, dis = promote_all(v0, v1, cands, cards)
        v2 = [a for p in args.v2_answers for a in _jsonl(p)]
        if v2:
            more, _, lead = adjudicate(v0, v1, v2, cands, cards)
            promos += more
            if args.decisions.exists():
                promos, lead = apply_decisions(promos, lead, _jsonl(args.decisions), cards)
            done_stems = {p["source_task_ids"][0][:-3] for p in promos} | {l["id"][len("lead."):] for l in lead}
            dis = [d for d in dis if d["source_task_ids"][0][:-3] not in done_stems]
            _write(args.out_dir / "promotion_lead_queue.jsonl", lead)
            print(f"{len(more)} promoted on variant 2, {len(lead)} to the lead queue")
        write_outputs(promos, dis, args.out_dir)
        print(f"{len(promos)} promotions, {len(dis)} disagreements")
        queue = candidate_event_queue(v0, {p["id"][len("promo."):]: p for p in promos if p["kind"] != "rejection"}, cards=cards) if promos else []
        if queue:
            _write(args.out_dir / "promoted_event_queue.jsonl", queue)
    else:
        _write(args.out_dir / "candidate_event_queue.jsonl", candidate_event_queue(v0, None, cands_by_stem=cands, cards=cards))
        print("queue written")


if __name__ == "__main__":
    main()
