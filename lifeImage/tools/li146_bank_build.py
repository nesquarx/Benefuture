#!/usr/bin/env python3
"""LI.146 real-text bank builder & linter (`bank_li146.jsonl`).

Reads openly licensed, unlabelled real-text paragraphs (`untargeted_paragraphs.jsonl`, strictly
disjoint from the sealed `paragraphs_test.jsonl`), infers the focus person (or `"I"` for first-person
narratives, skipping non-person newsletter boilerplate), runs the end-to-end LI.146 extractor
(`li146_extractor.py`), and lints every invariant:
- 0 invalid domain IDs
- 0 non-verbatim spans
- 0 `actor != "focus"` acts carrying relations
- 0 contact leaks (emails / phone numbers)
- Recurring `new_domains` suggestions (`>= 2` distinct paragraphs, per LI.146(b))
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from lifeimage import credentials as creds
from lifeimage import li146_credential_attach as attach
from lifeimage import li146_extractor as ext
from lifeimage import li146_fault_checks as fault_checks
from lifeimage import li146_sense
from lifeimage import li146_prestep as prestep
from lifeimage import li146_step1_parse as step1

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data/library/li146/untargeted_paragraphs.jsonl"
DEFAULT_OUT = ROOT / "data/library/li146/bank_li146.jsonl"
DEFAULT_SUMMARY = ROOT / "data/library/li146/bank_li146_summary.json"
DEFAULT_GRAPH = ext.DEFAULT_GRAPH_PATH
DEFAULT_ID_MAP = ext.DEFAULT_ID_MAP_PATH

guard_not_sealed_test = step1.guard_not_sealed_test

_EMAIL_RX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RX = re.compile(r"(?:\+?\d[\d\s\-()]{8,}\d)")
_NON_PHONE_PREFIX_RX = re.compile(
    r"(?:\bISBN(?:-1[03])?[:\s#]*|\bNPI\b(?:\s+Number)?(?:\s+is)?[:\s#]*|\bdoi:\S*)$",
    re.I,
)
_BANK_BOILERPLATE_RX = re.compile(
    r"Archie Green.*fellowship program was established|Library of Congress.*Archie Green"
    r"|^(?:Photo|Screenshot|Image|Caption)\s+(?:of|by|from)\b"
    r"|^(?:Recorded at|Recorded in|Interview recorded|Interviewer's note:)"
    r"|\{\{Cite|PMID\s+\d+|Wikidata\s+Q\d+"
    r"|NPI\s+Number\s+is\s+#\d+|^My\s+sincere\s+condolences\b",
    re.I,
)
_BAD_FOCUS_RX = re.compile(
    r"interview conducted by|,\s*\d{4}-\d{2}-\d{2}\s*$|\s+\([A-Z]{2}\)\s*$|bias_in_bios",
    re.I,
)
_DEGREE_DOM_RX = re.compile(r"degree|doctorate|bachelor|master|phd", re.I)
_WIKI_CIT_NEEDED_RX = re.compile(r"\[citation needed\s*\]", re.I)
_DUP_FOCUS_SURNAME_RX = re.compile(r"\b([A-Z][a-z]+\s+[A-Z][a-z]+)\s+\1\b")


# A reference-list entry: an inverted author name (with any co-authors) then a parenthesised year, from the first character;
# or a line carrying an ISBN. "Washington, D.C. (1963)" and prose that only mentions a year do not match.
_AUTHOR = r"[A-Z][\w'’\-]+,\s+(?!D\.C\.)(?:[A-Z][\w'’\-]*\.?[\s\-]*){1,4}"
_REFERENCE_RX = re.compile(
    rf"^\W{{0,3}}{_AUTHOR}(?:;[^();]{{2,120}}){{0,6}}\((?:1[5-9]|20)\d\d[a-z]?\)\.|\bISBN(?:-1[03])?:?\s*97[89][\d\- ]{{9,}}"
)


def is_reference_entry(text: str) -> bool:
    """True when the words are a bibliography line, which records no act in a life."""
    return bool(_REFERENCE_RX.search(str(text or "").strip()))


def _name_tokens(name: str) -> list[str]:
    return [t.strip(".,;:()\"").casefold() for t in str(name or "").split() if t.strip(".,;:()\"")]


def same_being(a: str, b: str) -> bool:
    """One focus name is the other or a run of its words ("Sandberg", "Sheryl Sandberg").

    A possessive keeps them apart ("Shackleton's father" is not Shackleton), and "I" matches only itself."""
    x, y = _name_tokens(a), _name_tokens(b)
    if len(x) > len(y):
        x, y = y, x
    if x == y:
        return True
    if not x or x == ["i"]:
        return False
    return any(y[i:i + len(x)] == x for i in range(len(y) - len(x) + 1))


def same_focus_row(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Two rows label one paragraph for one being.

    The rows of one multi-subject labelling (`<stem>.subj_N`) were set apart by the labeller ("Dewey", "Evelyn Dewey"),
    so only an identical name repeats among them."""
    if str(a.get("text") or "").strip() != str(b.get("text") or "").strip():
        return False
    fa, fb = str(a.get("focus") or ""), str(b.get("focus") or "")
    ia, ib = str(a.get("id") or ""), str(b.get("id") or "")
    stem = ia.rpartition(".subj_")[0]
    if stem and stem == ib.rpartition(".subj_")[0] and ia != ib:
        return _name_tokens(fa) == _name_tokens(fb)
    return same_being(fa, fb)


is_graduate_as_producer = attach.is_graduate_as_producer


def has_contact_leak(text: str) -> bool:
    """Return True if text contains an email or non-ISBN/non-NPI phone number."""
    if _EMAIL_RX.search(text):
        return True
    for m in _PHONE_RX.finditer(text):
        prefix = text[max(0, m.start() - 28):m.start()]
        if _NON_PHONE_PREFIX_RX.search(prefix):
            continue
        return True
    return False
_FIRST_PERSON_RX = re.compile(r"\b(?:I|I'm|I've|I'd|I'll|my|me|myself)\b")
_BOILERPLATE_RX = re.compile(r"\b(?:subscribe to|support this coverage|donating here|this story is part of|newsletter)\b", re.I)

_BAD_PERSON_NAMES = frozenset({
    "global voices", "civic media", "ranking digital rights", "digital communities",
    "library congress", "united states", "new york", "human rights", "world war",
    "subscribe", "undertones", "spotlight", "december", "january", "february",
    "march", "april", "may", "june", "july", "august", "september", "october", "november",
})


def infer_focus_for_paragraph(text: str) -> str | None:
    """Infer primary focus person name, `'I'` for first-person narrative, or None for boilerplate."""
    t = str(text or "").strip()
    if not t or len(t.split()) < 10:
        return None
    if _BOILERPLATE_RX.search(t):
        return None

    spans = prestep.extract_person_org_spans(t, "")
    counts: Counter[str] = Counter()
    for sp in spans:
        if sp.get("type", sp.get("label")) != "PERSON":
            continue
        name = str(sp.get("text") or "").strip()
        if not name or len(name.split()) > 4:
            continue
        # Reject possessives, prepositional openings ("In Nepal"), and short ALL-CAPS acronyms ("CJP")
        if name.endswith(("'s", "’s")) or name.lower().startswith(("in ", "at ", "on ", "by ", "for ", "from ", "the ", "under ", "after ")):
            continue
        if name.isupper() and len(name) <= 5:
            continue
        if name.lower() in _BAD_PERSON_NAMES:
            continue
        counts[name] += 1

    fp_count = len(_FIRST_PERSON_RX.findall(t))
    if counts:
        top_name, top_n = counts.most_common(1)[0]
        # Prefer first-person narrator when clearly dominant ("I ... I ... I ...")
        if fp_count >= 3 and top_n < 2:
            return "I"
        return top_name
    if fp_count >= 2:
        return "I"
    return None


_CRED_WORD_RX = attach.CRED_WORD_RX
SCORE_SOURCES = attach.SCORE_SOURCES


def _credential_context():
    return attach.credential_context()


# categorical faults of the LI.122 reviews: counted, not part of the exit status while their queue awaits judgment
FAULT_KEYS = ("fragment_act", "role_as_credential", "result_without_outcome", "act_of_another", "wrong_agency_result",
              "outcome_text_not_in_text", "top_level_node", "question_span", "opinion_act", "invitation_not_done",
              "passive_learner", "allegation_occurred", "empty_focus_act", "outcome_slot_missing", "honour_misplaced")


def lint_bank_records(records: list[dict[str, Any]], valid_ids: set[str], *, sense: Any | None = None) -> dict[str, Any]:
    """Check bank invariants and aggregate recurring `new_domains` suggestions."""
    empty_text = 0
    zero_act_para = 0
    boilerplate_text = 0
    bad_focus = 0
    invalid_doms = 0
    non_verbatim = 0
    other_with_rels = 0
    contact_leaks = 0
    dup_act_in_para = 0
    focus_empty_rels = 0
    missing_act_conf = 0
    non_verb_token = 0
    ongoing_conferred_deg = 0
    dup_domain_across_slots = 0
    outcome_text_without_outcome = 0
    life_stage_mismatch = 0
    wiki_citation_needed = 0
    duplicated_focus_surname = 0
    bad_status_enum = 0
    bad_agency_enum = 0
    bad_life_stage_enum = 0
    cred_as_content = 0
    cred_missing = 0
    cred_unknown = 0
    cred_bad_score_source = 0
    bibliography_act = 0
    graduate_as_producer = 0
    faults: Counter[str] = Counter()
    sense_suspect = 0
    if sense is not None:
        sense.prime(records)
    not_domains, cred_bank, cred_caps_rx = _credential_context()
    total_acts = 0
    focus_acts = 0
    auto_hc = 0
    needs_rev = 0
    new_dom_paras: dict[str, set[str]] = defaultdict(set)

    for rec in records:
        pid = str(rec.get("id") or "")
        text = str(rec.get("text") or "")
        focus = str(rec.get("focus") or "").strip()
        if not text.strip():
            empty_text += 1
        elif _BANK_BOILERPLATE_RX.search(text.strip()):
            boilerplate_text += 1
        if not focus or _BAD_FOCUS_RX.search(focus) or ":" in focus or len(focus.split()) >= 7:
            bad_focus += 1
        if focus and _DUP_FOCUS_SURNAME_RX.search(focus):
            duplicated_focus_surname += 1
        if _WIKI_CIT_NEEDED_RX.search(text):
            wiki_citation_needed += 1
        if has_contact_leak(text):
            contact_leaks += 1
        if rec.get("review_status") == "auto_high_conf":
            auto_hc += 1
        else:
            needs_rev += 1
        acts = rec.get("acts") or []
        if not acts:
            zero_act_para += 1
        top_stage = str(rec.get("life_stage") or "").strip().lower()
        if top_stage and top_stage not in step1.VALID_LIFE_STAGES:
            bad_life_stage_enum += 1
        act_stages = {
            str(a.get("life_stage") or "").strip().lower()
            for a in acts
            if str(a.get("life_stage") or "").strip().lower() not in {"", "unspecified"}
        }
        if top_stage and top_stage != "unspecified" and act_stages and top_stage not in act_stages:
            life_stage_mismatch += 1
        has_new_domains = bool(rec.get("new_domains"))
        seen_act_keys: set[tuple[str, str, str]] = set()
        for act in acts:
            total_acts += 1
            faults.update(fault_checks.flags(act, focus, text))
            if sense is not None:
                sense_suspect += bool(sense.flags(act))
            span = str(act.get("span") or "")
            if is_reference_entry(span) or is_reference_entry(text):
                bibliography_act += 1
            if is_graduate_as_producer(act):
                graduate_as_producer += 1
            verb = str(act.get("verb") or "")
            actor = str(act.get("actor") or "")
            ak = (span.strip().lower(), verb.strip().lower(), actor)
            if ak in seen_act_keys:
                dup_act_in_para += 1
            seen_act_keys.add(ak)
            if not re.search(r"[a-zA-Z]{2,}", verb) or re.search(r"[:\d]", verb):
                non_verb_token += 1
            if act.get("confidence") is None:
                missing_act_conf += 1
            st_enum = str(act.get("status") or "").strip().lower()
            if st_enum not in step1.VALID_STATUSES:
                bad_status_enum += 1
            ag_enum = str(act.get("agency") or "").strip().lower()
            if ag_enum not in step1.VALID_AGENCIES:
                bad_agency_enum += 1
            ls_enum = str(act.get("life_stage") or "").strip().lower()
            if ls_enum and ls_enum not in step1.VALID_LIFE_STAGES:
                bad_life_stage_enum += 1
            if text and span and span not in text:
                non_verbatim += 1
            rels = act.get("relations") or {}
            placed = [d for r in ext.RELATIONS for d in (rels.get(r) or [])]
            if set(rels.get("form") or []) & set(rels.get("setting") or []):
                dup_domain_across_slots += 1
            if (
                act.get("outcome_text")
                and act.get("outcome_strength") == "strong"
                and not (rels.get("outcome") or [])
                and not isinstance(act.get("credential"), dict)
                and not has_new_domains
            ):
                outcome_text_without_outcome += 1
            if (
                act.get("status") == "ongoing"
                and act.get("outcome_strength") == "strong"
                and any(_DEGREE_DOM_RX.search(str(d)) for d in (rels.get("outcome") or []))
            ):
                ongoing_conferred_deg += 1
            if actor == "focus":
                focus_acts += 1
                if not placed and not act.get("no_leaf_fits"):
                    focus_empty_rels += 1
            elif placed:
                other_with_rels += 1
            for d in placed:
                if d not in valid_ids:
                    invalid_doms += 1
            cred_as_content += sum(1 for d in placed if d in not_domains)
            cred = act.get("credential")
            if isinstance(cred, dict):
                rec_c = cred_bank.get(str(cred.get("record") or ""))
                if rec_c is None:
                    cred_unknown += 1
                elif rec_c.get("kind") in creds.SCORECARD_KINDS:
                    src, scores = cred.get("score_source"), cred.get("scores")
                    if src not in SCORE_SOURCES or (src == "reported") != bool(scores):
                        cred_bad_score_source += 1
            elif actor == "focus" and act.get("status") in ("occurred", "claimed") and act.get("agency") != "producer":
                said = f"{span} {act.get('outcome_text') or ''}"
                if (_CRED_WORD_RX.search(said) or (cred_caps_rx and cred_caps_rx.search(said))) \
                        and not fault_checks.role_without_completion(span):
                    cred_missing += 1
        for nd in rec.get("new_domains") or []:
            name = str(nd.get("name") or "").strip().lower()
            if name:
                new_dom_paras[name].add(pid)

    recurring = sorted(
        (
            {"name": name, "count": len(pids), "paragraphs": sorted(pids)}
            for name, pids in new_dom_paras.items()
            if len(pids) >= 2
        ),
        key=lambda x: (-x["count"], x["name"]),
    )
    return {
        "paragraphs": len(records),
        "total_acts": total_acts,
        "focus_acts": focus_acts,
        "auto_high_conf": auto_hc,
        "needs_review": needs_rev,
        "empty_text": empty_text,
        "zero_act_para": zero_act_para,
        "boilerplate_text": boilerplate_text,
        "bad_focus": bad_focus,
        "invalid_domain_ids": invalid_doms,
        "non_verbatim_spans": non_verbatim,
        "other_acts_with_relations": other_with_rels,
        "contact_leaks": contact_leaks,
        "dup_act_in_para": dup_act_in_para,
        "focus_empty_rels_without_no_leaf_fits": focus_empty_rels,
        "missing_act_confidence": missing_act_conf,
        "non_verb_token": non_verb_token,
        "ongoing_conferred_degree": ongoing_conferred_deg,
        "dup_domain_across_slots": dup_domain_across_slots,
        "outcome_text_without_outcome": outcome_text_without_outcome,
        "life_stage_mismatch": life_stage_mismatch,
        "wiki_citation_needed": wiki_citation_needed,
        "duplicated_focus_surname": duplicated_focus_surname,
        "bad_status_enum": bad_status_enum,
        "bad_agency_enum": bad_agency_enum,
        "bad_life_stage_enum": bad_life_stage_enum,
        "credential_as_content": cred_as_content,
        "credential_missing": cred_missing,
        "credential_unknown_record": cred_unknown,
        "credential_bad_score_source": cred_bad_score_source,
        "bibliography_act": bibliography_act,
        "graduate_as_producer": graduate_as_producer,
        **{k: faults[k] for k in FAULT_KEYS},
        "sense_suspect": sense_suspect if sense is not None else None,
        "recurring_new_domains": recurring,
    }


def lint_bank_corpus(
    bank_paths: list[Path],
    valid_ids: set[str],
    *,
    dev_path: Path | None = None,
    sense: Any | None = None,
) -> dict[str, Any]:
    """Lint multiple bank files together, enforcing zero cross-file duplicates and zero dev overlap."""
    all_records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_texts: set[str] = set()
    dup_ids = 0
    dup_texts = 0
    same_focus_repeat = 0
    by_text: dict[str, list[dict[str, Any]]] = defaultdict(list)
    dev_ids: set[str] = set()
    dev_texts: set[str] = set()
    dev_overlap = 0

    if dev_path is not None and dev_path.exists():
        guard_not_sealed_test(dev_path)
        for line in dev_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("id"):
                dev_ids.add(str(r["id"]))
            t80 = str(r.get("text") or "").strip()[:80]
            if t80:
                dev_texts.add(t80)

    for bp in bank_paths:
        guard_not_sealed_test(bp)
        for line in bp.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            pid = str(rec.get("id") or "")
            t80 = str(rec.get("text") or "").strip()[:80]
            if pid in seen_ids:
                dup_ids += 1
            seen_ids.add(pid)
            if t80 and t80 in seen_texts:
                dup_texts += 1
            if t80:
                seen_texts.add(t80)
                same_text = by_text[str(rec.get("text") or "").strip()]
                same_focus_repeat += any(same_focus_row(rec, other) for other in same_text)
                same_text.append(rec)
            if pid in dev_ids or (t80 and t80 in dev_texts):
                dev_overlap += 1
            all_records.append(rec)

    rep = lint_bank_records(all_records, valid_ids, sense=sense)
    rep["files"] = [bp.name for bp in bank_paths]
    rep["dup_ids"] = dup_ids
    rep["dup_texts"] = dup_texts
    rep["same_focus_repeat"] = same_focus_repeat
    rep["dev_overlap"] = dev_overlap
    return rep


def build_bank(
    input_path: Path = DEFAULT_INPUT,
    out_path: Path = DEFAULT_OUT,
    summary_path: Path = DEFAULT_SUMMARY,
    *,
    graph_path: Path = DEFAULT_GRAPH,
    id_map_path: Path | None = DEFAULT_ID_MAP,
    model_name: str = ext.DEFAULT_MODEL,
    embedder_name: str = ext.DEFAULT_EMBEDDER,
    limit: int | None = None,
    resume: bool = True,
) -> dict[str, Any]:
    """Run the LI.146 extractor over person-focused real paragraphs and write `bank_li146.jsonl`."""
    guard_not_sealed_test(input_path)
    if not graph_path.exists():
        graph_path = ext.DEFAULT_FALLBACK_GRAPH
    graph = step1.load_domain_graph(graph_path)
    valid_ids = {str(n["id"]) for n in (graph.get("nodes") or []) if isinstance(n, dict) and n.get("id")}
    id_map = json.loads(id_map_path.read_text(encoding="utf-8")) if (id_map_path and id_map_path.exists()) else None

    raw_rows = [json.loads(x) for x in input_path.read_text(encoding="utf-8").splitlines() if x.strip()]
    candidates: list[dict[str, Any]] = []
    skipped_no_focus = 0
    for r in raw_rows:
        text = str(r.get("text") or "").strip()
        focus = str(r.get("focus") or "").strip() or infer_focus_for_paragraph(text)
        if not focus or is_reference_entry(text):
            skipped_no_focus += 1
            continue
        candidates.append({**r, "focus": focus})
    if limit is not None:
        candidates = candidates[:limit]

    done_by_id: dict[str, dict[str, Any]] = {}
    if resume and out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("id"):
                done_by_id[str(r["id"])] = r

    pending = [r for r in candidates if str(r.get("id") or "") not in done_by_id]
    metas: list[dict[str, Any]] = []
    if pending:
        shortlister = ext.GraniteShortlister(graph, model_name=embedder_name)
        engine = ext.SharedMLXEngine(model_name=model_name)
        sense = li146_sense.SenseScorer(graph, embedder=shortlister.embedder)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        t_start = time.time()
        t_hb = t_start
        mode = "a" if (resume and out_path.exists() and done_by_id) else "w"
        with out_path.open(mode, encoding="utf-8") as fh:
            for idx, para in enumerate(pending, 1):
                rec, meta = ext.extract_paragraph(
                    para,
                    graph=graph,
                    sense=sense,
                    shortlister=shortlister,
                    step1_backend=engine.step1_backend,
                    step3_backend=engine.step3_backend,
                    id_map=id_map,
                    use_prestep=True,
                )
                row = {
                    **rec,
                    "focus": para["focus"],
                    "source": para.get("source"),
                    "licence": para.get("licence"),
                    "url": para.get("url"),
                    "tags": para.get("tags") or [],
                    "text": para.get("text") or "",
                }
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
                done_by_id[row["id"]] = row
                metas.append(meta)
                now = time.time()
                if (now - t_hb) >= 60.0 or idx == len(pending):
                    elapsed = now - t_start
                    rate = idx / max(elapsed, 1e-6)
                    eta = (len(pending) - idx) / max(rate, 1e-6)
                    print(
                        f"[PROGRESS] bank_li146: {idx}/{len(pending)} ({100.0 * idx / len(pending):.1f}%) "
                        f"elapsed={elapsed:.0f}s eta={eta:.0f}s s/para={elapsed/idx:.1f} "
                        f"peak_rss_mb={max(m['rss_mb'] for m in metas):.0f}",
                        flush=True,
                    )
                    t_hb = now

    ordered = [done_by_id[str(r["id"])] for r in candidates if str(r["id"]) in done_by_id]
    lint = lint_bank_records(ordered, valid_ids)
    summary = {
        "input": str(input_path.name),
        "out": str(out_path.name),
        "graph": str(graph_path.name),
        "input_rows": len(raw_rows),
        "skipped_no_focus": skipped_no_focus,
        "newly_processed": len(metas),
        "avg_s_per_para": round(sum(m["elapsed_s"] for m in metas) / max(1, len(metas)), 2) if metas else None,
        "peak_rss_mb": max((m["rss_mb"] for m in metas), default=None),
        "lint": lint,
    }
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    ap.add_argument("--graph", type=Path, default=DEFAULT_GRAPH)
    ap.add_argument("--id-map", type=Path, default=DEFAULT_ID_MAP)
    ap.add_argument("--model", default=ext.DEFAULT_MODEL)
    ap.add_argument("--embedder", default=ext.DEFAULT_EMBEDDER)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--no-resume", action="store_true")
    ap.add_argument("--lint", type=Path, default=None, help="Lint an existing bank JSONL file and exit")
    ap.add_argument("--lint-corpus", nargs="+", type=Path, default=None, help="Lint multiple bank JSONL files together")
    ap.add_argument("--check-dev", type=Path, default=None, help="Dev JSONL path to verify 0 overlap with --lint-corpus")
    ap.add_argument("--sense", action="store_true", help="Also run the embedder sense check (needs sentence_transformers)")
    args = ap.parse_args(argv)

    def _fault_total(rep: dict[str, Any]) -> int:
        keys = (
            "empty_text",
            "zero_act_para",
            "boilerplate_text",
            "bad_focus",
            "invalid_domain_ids",
            "non_verbatim_spans",
            "other_acts_with_relations",
            "contact_leaks",
            "dup_act_in_para",
            "focus_empty_rels_without_no_leaf_fits",
            "missing_act_confidence",
            "non_verb_token",
            "ongoing_conferred_degree",
            "dup_domain_across_slots",
            "life_stage_mismatch",
            "wiki_citation_needed",
            "duplicated_focus_surname",
            "dup_ids",
            "same_focus_repeat",
            "bibliography_act",
            "graduate_as_producer",
            "dev_overlap",
        )
        return sum(int(rep.get(k, 0)) for k in keys)

    if args.lint_corpus is not None:
        gpath = args.graph if args.graph.exists() else ext.DEFAULT_FALLBACK_GRAPH
        graph = step1.load_domain_graph(gpath)
        valid_ids = {str(n["id"]) for n in (graph.get("nodes") or []) if isinstance(n, dict) and n.get("id")}
        rep = lint_bank_corpus(args.lint_corpus, valid_ids, dev_path=args.check_dev,
                               sense=li146_sense.try_scorer(graph) if args.sense else None)
        print(json.dumps(rep, indent=2), flush=True)
        return 1 if _fault_total(rep) else 0

    if args.lint is not None:
        guard_not_sealed_test(args.lint)
        gpath = args.graph if args.graph.exists() else ext.DEFAULT_FALLBACK_GRAPH
        graph = step1.load_domain_graph(gpath)
        valid_ids = {str(n["id"]) for n in (graph.get("nodes") or []) if isinstance(n, dict) and n.get("id")}
        records = [json.loads(x) for x in args.lint.read_text(encoding="utf-8").splitlines() if x.strip()]
        rep = lint_bank_records(records, valid_ids, sense=li146_sense.try_scorer(graph) if args.sense else None)
        print(json.dumps(rep, indent=2), flush=True)
        return 1 if _fault_total(rep) else 0

    summary = build_bank(
        input_path=args.input,
        out_path=args.out,
        summary_path=args.summary,
        graph_path=args.graph,
        id_map_path=args.id_map,
        model_name=args.model,
        embedder_name=args.embedder,
        limit=args.limit,
        resume=not args.no_resume,
    )
    print(json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
