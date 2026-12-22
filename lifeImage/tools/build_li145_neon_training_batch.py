#!/usr/bin/env python3
"""Prepare, validate, and merge a 56-sample multi-step LI.145 training batch from `train`-split biographies.

Outputs (all strictly `split == "train"`, zero overlap with `held_out`):
- Scratch prep dir: `<artifact_dir>/scratch/neon_train_batch/`
  - `coarse_catalog.json` (all canonical `c.*` domain IDs)
  - `chunk_0.json` .. `chunk_4.json` (5 balanced chunks of 11-12 samples each)
- Final merged JSONL: `data/library/li145/neon_train_extractions_v1.jsonl`
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parents[1]
SCRATCH_DIR = Path(
    "/Users/arko.sen/.gemini/antigravity/brain/fc3f55c8-969f-4c6f-ab17-bf08c7668f19/scratch/neon_train_batch"
)
DEFAULT_OUT_PATH = ROOT / "data/library/li145/neon_train_extractions_v1.jsonl"
DEFAULT_SEED = "li145-neon-train-v1"

VALID_AGENCIES = frozenset({
    "producer", "participant", "investigator", "consumer",
    "beneficiary", "victim", "perpetrator", "none",
})
VALID_FACETS = frozenset({"form", "content", "outcome", "setting"})
VALID_EPISTEMIC = frozenset({
    "experimental_sciences", "non_experimental_progress",
    "everyday_life", "cultural_religious_belief", "fictional_entertainment",
})
VALID_TIERS = frozenset({"attested", "claimed"})

TARGET_QUOTAS: dict[str, int] = {
    "wikipedia": 24,
    "bias_in_bios": 12,
    "global_voices": 8,
    "loc_ofp": 6,
    "orcid_global": 6,
}


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def load_held_out_keys(root: Path = ROOT) -> set[str]:
    """Return every `held_out` title/pin_id/slug across Wikipedia and mundane manifests."""
    keys: set[str] = set()
    for rel in (
        "data/library/li144/wikipedia_biographies.jsonl",
        "data/library/li144/mundane_biographies.jsonl",
    ):
        for row in _read_jsonl(Path(root) / rel):
            if row.get("split") == "held_out":
                for k in ("title", "slug", "pin_id", "id"):
                    v = str(row.get(k) or "").strip()
                    if v:
                        keys.add(v.lower())
    return keys


def load_domain_catalogs(root: Path = ROOT) -> tuple[list[dict[str, str]], list[dict[str, str]], dict[str, str]]:
    """Return `(coarse_list, fine_list, known_ids_to_name)`."""
    coarse: dict[str, dict[str, str]] = {}
    fine: dict[str, dict[str, str]] = {}
    known: dict[str, str] = {}

    seed_p = Path(root) / "data/coarse/seed_v3.jsonl"
    for row in _read_jsonl(seed_p):
        did = str(row.get("id") or "").strip()
        name = str(row.get("name") or did).strip()
        if did.startswith("c."):
            coarse[did] = {"id": did, "name": name, "sector": str(row.get("sector") or "")}
            known[did] = name

    prop_p = Path(root) / "data/library/local_loop/domain_proposals_local.jsonl"
    for row in _read_jsonl(prop_p):
        did = str(row.get("id") or row.get("domain_id") or "").strip()
        name = str(row.get("name") or row.get("domain_name") or did).strip()
        if did.startswith("f."):
            fine[did] = {
                "id": did,
                "name": name,
                "desc": str(row.get("description") or row.get("reason") or "")[:180],
            }
            known[did] = name
        elif did.startswith("c.") and did not in coarse:
            coarse[did] = {"id": did, "name": name, "sector": str(row.get("sector") or "")}
            known[did] = name

    # Also include any fine IDs present in cleaned bank_events_enriched.jsonl
    for row in _read_jsonl(Path(root) / "data/library/li144/bank_events_enriched.jsonl"):
        did = str(row.get("domain_id") or "").strip()
        name = str(row.get("domain_name") or did).strip()
        if did.startswith("f.") and did not in fine:
            fine[did] = {"id": did, "name": name, "desc": ""}
            known[did] = name

    return (
        [coarse[k] for k in sorted(coarse)],
        [fine[k] for k in sorted(fine)],
        known,
    )


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "bio"


def _clean_subject(entry: dict[str, Any], source: str) -> str:
    title = str(entry.get("title") or "").strip()
    if source == "bias_in_bios":
        occ = str(entry.get("occupation") or "worker").replace("_", " ")
        return f"the {occ}"
    if source == "orcid_global":
        return re.sub(r"\s*\([A-Z]{2}\)\s*$", "", title).strip() or title
    return title


def _pick_wiki_paragraphs(root: Path, rng: random.Random, quota: int) -> list[dict[str, Any]]:
    manifest = _read_jsonl(root / "data/library/li144/wikipedia_biographies.jsonl")
    train_entries = [r for r in manifest if r.get("split") == "train"]
    rng.shuffle(train_entries)

    # Prefer diverse sectors and angles.
    selected: list[dict[str, Any]] = []
    sector_counts: Counter[str] = Counter()
    angle_counts: Counter[str] = Counter()

    def _try_add(entry: dict[str, Any]) -> bool:
        slug = _slugify(str(entry["title"]))
        cp = root / "data/library/li144/wiki_cache" / f"{slug}.json"
        if not cp.exists():
            return False
        doc = json.loads(cp.read_text(encoding="utf-8"))
        paras = [
            p for p in (doc.get("paragraphs") or [])
            if 220 <= len(str(p.get("text") or "")) <= 950
            and str(p.get("text") or "").count(".") >= 2
        ]
        if not paras:
            paras = [p for p in (doc.get("paragraphs") or []) if 180 <= len(str(p.get("text") or "")) <= 1000]
        if not paras:
            return False
        # Mix attested & claimed when available.
        want_cited = (len(selected) % 4) != 3
        pref = [p for p in paras if bool(p.get("has_citation")) == want_cited] or paras
        para = rng.choice(pref)
        has_cite = bool(para.get("has_citation"))
        selected.append({
            "source": "wikipedia",
            "split": "train",
            "title": doc.get("title") or entry["title"],
            "slug": slug,
            "pin_id": str(doc.get("revid") or entry.get("revid") or ""),
            "url": doc.get("revision_url") or doc.get("url") or entry.get("url"),
            "target_subject": doc.get("title") or entry["title"],
            "sector": entry.get("sector"),
            "angle_group": entry.get("angle_group"),
            "region": None,
            "section": para.get("section"),
            "paragraph_index": para.get("index"),
            "text": str(para.get("text") or "").strip(),
            "has_citation": has_cite,
            "tier": "attested" if has_cite else "claimed",
        })
        sector_counts[str(entry.get("sector") or "")] += 1
        angle_counts[str(entry.get("angle_group") or "")] += 1
        return True

    # Pass 1: cap 2 per sector for broad spread.
    for entry in train_entries:
        if len(selected) >= quota:
            break
        if sector_counts[str(entry.get("sector") or "")] >= 2:
            continue
        _try_add(entry)
    # Pass 2: fill if short.
    used_titles = {s["title"] for s in selected}
    for entry in train_entries:
        if len(selected) >= quota:
            break
        if entry["title"] in used_titles:
            continue
        _try_add(entry)
    return selected


def _pick_mundane_paragraphs(root: Path, rng: random.Random, source: str, quota: int) -> list[dict[str, Any]]:
    manifest = _read_jsonl(root / "data/library/li144/mundane_biographies.jsonl")
    train_entries = [r for r in manifest if r.get("split") == "train" and r.get("source") == source]
    rng.shuffle(train_entries)

    selected: list[dict[str, Any]] = []
    bucket_used: set[str] = set()

    def _bucket_key(e: dict[str, Any]) -> str:
        if source == "bias_in_bios":
            return str(e.get("occupation") or "")
        return str(e.get("region") or e.get("occupation") or "")

    def _try_add(entry: dict[str, Any]) -> bool:
        slug = str(entry.get("slug") or _slugify(str(entry["title"])))
        cp = root / "data/library/li144/mundane_cache" / f"{slug}.json"
        if not cp.exists():
            return False
        doc = json.loads(cp.read_text(encoding="utf-8"))
        paras = [
            p for p in (doc.get("paragraphs") or [])
            if 160 <= len(str(p.get("text") or "")) <= 950
        ]
        if not paras:
            paras = [p for p in (doc.get("paragraphs") or []) if len(str(p.get("text") or "")) >= 110]
        if not paras:
            return False
        para = rng.choice(paras)
        txt = str(para.get("text") or "").strip()[:1000]
        selected.append({
            "source": source,
            "split": "train",
            "title": doc.get("title") or entry["title"],
            "slug": slug,
            "pin_id": str(doc.get("pin_id") or entry.get("pin_id") or ""),
            "url": doc.get("url") or entry.get("url"),
            "target_subject": _clean_subject(entry, source),
            "sector": entry.get("sector"),
            "angle_group": entry.get("angle_group"),
            "region": entry.get("region"),
            "occupation": entry.get("occupation"),
            "section": para.get("section"),
            "paragraph_index": para.get("index"),
            "text": txt,
            "has_citation": False,
            "tier": "claimed",
        })
        return True

    # Pass 1: distinct occupation/region buckets first.
    for entry in train_entries:
        if len(selected) >= quota:
            break
        bk = _bucket_key(entry)
        if bk and bk in bucket_used:
            continue
        if _try_add(entry) and bk:
            bucket_used.add(bk)
    # Pass 2: fill if needed.
    used_slugs = {s["slug"] for s in selected}
    for entry in train_entries:
        if len(selected) >= quota:
            break
        if str(entry.get("slug") or "") in used_slugs:
            continue
        _try_add(entry)
    return selected


def prepare_chunks(
    *,
    root: Path = ROOT,
    out_dir: Path = SCRATCH_DIR,
    n_chunks: int = 5,
    seed: str = DEFAULT_SEED,
) -> dict[str, Any]:
    rng = random.Random(seed)
    held_keys = load_held_out_keys(root)
    coarse_list, fine_list, _known = load_domain_catalogs(root)

    samples: list[dict[str, Any]] = []
    samples.extend(_pick_wiki_paragraphs(root, rng, TARGET_QUOTAS["wikipedia"]))
    for src in ("bias_in_bios", "global_voices", "loc_ofp", "orcid_global"):
        samples.extend(_pick_mundane_paragraphs(root, rng, src, TARGET_QUOTAS[src]))

    # Hard assertion: zero held-out leakage.
    for i, s in enumerate(samples):
        assert s["split"] == "train", f"Non-train sample detected: {s}"
        for k in ("title", "slug", "pin_id"):
            v = str(s.get(k) or "").strip().lower()
            if v and v in held_keys:
                raise AssertionError(f"Held-out leakage detected on {k}={v!r}")
        s["sample_id"] = f"neon_tr_{i + 1:03d}"

    # Attach top-20 fine domain candidates per sample via TF-IDF similarity.
    fine_texts = [f"{f['name']} {f.get('desc', '')}" for f in fine_list]
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True, max_features=20000)
    X_fine = vec.fit_transform(fine_texts)
    X_q = vec.transform([s["text"] for s in samples])
    sims = cosine_similarity(X_q, X_fine)
    for i, s in enumerate(samples):
        top_idx = sims[i].argsort()[::-1][:20]
        s["candidate_fine_domains"] = [
            {"id": fine_list[j]["id"], "name": fine_list[j]["name"]}
            for j in top_idx
        ]

    # Interleave across sources so every chunk is balanced.
    rng.shuffle(samples)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "coarse_catalog.json").write_text(
        json.dumps(coarse_list, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    chunks: list[list[dict[str, Any]]] = [[] for _ in range(n_chunks)]
    for i, s in enumerate(samples):
        chunks[i % n_chunks].append(s)
    for k, ch in enumerate(chunks):
        (out_dir / f"chunk_{k}.json").write_text(
            json.dumps(ch, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    summary = {
        "total_samples": len(samples),
        "by_source": dict(Counter(s["source"] for s in samples)),
        "by_tier": dict(Counter(s["tier"] for s in samples)),
        "n_coarse_domains": len(coarse_list),
        "n_fine_domains": len(fine_list),
        "chunk_sizes": [len(c) for c in chunks],
        "out_dir": str(out_dir),
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return summary


def _in_01(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and 0.0 <= float(x) <= 1.0


def validate_neon_training_sample(
    rec: dict[str, Any],
    *,
    known_ids: dict[str, str],
    held_out_keys: set[str],
) -> list[str]:
    errs: list[str] = []
    sid = str(rec.get("sample_id") or "<missing>")
    if rec.get("split") != "train":
        errs.append(f"{sid}: split must be 'train', got {rec.get('split')!r}")
    for k in ("title", "slug", "pin_id"):
        v = str(rec.get(k) or "").strip().lower()
        if v and v in held_out_keys:
            errs.append(f"{sid}: held-out leakage on {k}={v!r}")
    for req in ("sample_id", "source", "split", "title", "target_subject", "text", "tier", "entities", "coref_resolutions", "propositions", "overall_confidence"):
        if req not in rec:
            errs.append(f"{sid}: missing top-level field {req!r}")
    if rec.get("tier") not in VALID_TIERS:
        errs.append(f"{sid}: invalid tier {rec.get('tier')!r}")
    if not _in_01(rec.get("overall_confidence")):
        errs.append(f"{sid}: invalid overall_confidence {rec.get('overall_confidence')!r}")

    for i, ent in enumerate(rec.get("entities") or []):
        if not isinstance(ent, dict) or not ent.get("text") or not isinstance(ent.get("is_target_subject"), bool) or not _in_01(ent.get("confidence")):
            errs.append(f"{sid}: invalid entity[{i}]")
    for i, cr in enumerate(rec.get("coref_resolutions") or []):
        if not isinstance(cr, dict) or not cr.get("mention") or not cr.get("resolved_to") or not _in_01(cr.get("confidence")):
            errs.append(f"{sid}: invalid coref_resolutions[{i}]")

    props = rec.get("propositions") or []
    if not isinstance(props, list) or not props:
        errs.append(f"{sid}: propositions must be a non-empty list")
        return errs

    for pi, p in enumerate(props):
        pfx = f"{sid}.prop[{pi}]"
        if not isinstance(p, dict):
            errs.append(f"{pfx}: not an object")
            continue
        for k in ("subject", "verb", "content", "span"):
            if not str(p.get(k) or "").strip():
                errs.append(f"{pfx}: missing {k!r}")
        if not isinstance(p.get("is_relevant_to_target"), bool):
            errs.append(f"{pfx}: is_relevant_to_target must be bool")
        if not _in_01(p.get("relevance_confidence")):
            errs.append(f"{pfx}: invalid relevance_confidence")
        if p.get("agency") not in VALID_AGENCIES:
            errs.append(f"{pfx}: invalid agency {p.get('agency')!r}")
        if not _in_01(p.get("agency_confidence")):
            errs.append(f"{pfx}: invalid agency_confidence")

        if p.get("is_relevant_to_target"):
            facets = p.get("facets") or []
            if not isinstance(facets, list) or not facets:
                errs.append(f"{pfx}: relevant prop must have non-empty facets")
            for fi, fc in enumerate(facets):
                if not isinstance(fc, dict) or fc.get("facet") not in VALID_FACETS or not _in_01(fc.get("facet_confidence")):
                    errs.append(f"{pfx}.facet[{fi}]: invalid facet/facet_confidence")
                    continue
                chain = fc.get("chain") or []
                if not isinstance(chain, list) or not chain:
                    errs.append(f"{pfx}.facet[{fi}]: empty chain")
                    continue
                prev_w = 1.01
                for ci, node in enumerate(chain):
                    if not isinstance(node, dict):
                        errs.append(f"{pfx}.facet[{fi}].chain[{ci}]: not an object")
                        continue
                    w = node.get("weight")
                    conf = node.get("confidence")
                    did = str(node.get("domain_id") or "")
                    if not _in_01(w) or float(w) <= 0.0 or float(w) >= prev_w:
                        errs.append(f"{pfx}.facet[{fi}].chain[{ci}]: weights must strictly decrease in (0, 1], got {w!r} after {prev_w!r}")
                    else:
                        prev_w = float(w)
                    if not _in_01(conf) or float(conf) < 0.01 or float(conf) > 0.99:
                        errs.append(f"{pfx}.facet[{fi}].chain[{ci}]: confidence must be in [0.01, 0.99], got {conf!r}")
                    is_existing = node.get("is_existing_id", True)
                    if is_existing and did not in known_ids:
                        errs.append(f"{pfx}.facet[{fi}].chain[{ci}]: unknown domain_id {did!r} (set is_existing_id=false for proposed)")
            epi = p.get("epistemic") or {}
            if not isinstance(epi, dict) or epi.get("tier") not in VALID_TIERS or not _in_01(epi.get("tier_confidence")) or epi.get("epistemic_class") not in VALID_EPISTEMIC or not _in_01(epi.get("epistemic_confidence")):
                errs.append(f"{pfx}: invalid epistemic block")
            for ri, rel in enumerate(p.get("relations") or []):
                if not isinstance(rel, dict) or not rel.get("relation_type") or not _in_01(rel.get("weight")) or not _in_01(rel.get("confidence")):
                    errs.append(f"{pfx}.relations[{ri}]: invalid relation")
            for hi, hn in enumerate(p.get("hard_negatives") or []):
                if not isinstance(hn, dict) or not hn.get("domain_id") or not hn.get("reason") or not _in_01(hn.get("confidence")):
                    errs.append(f"{pfx}.hard_negatives[{hi}]: invalid hard_negative")
    return errs


def validate_file(path: Path, *, root: Path = ROOT) -> int:
    _, _, known = load_domain_catalogs(root)
    held_keys = load_held_out_keys(root)
    rows = _read_jsonl(path)
    all_errs: list[str] = []
    seen_ids: set[str] = set()
    kept_props = disc_props = chains_total = hn_total = 0
    for rec in rows:
        sid = str(rec.get("sample_id") or "")
        if sid in seen_ids:
            all_errs.append(f"{sid}: duplicate sample_id")
        seen_ids.add(sid)
        all_errs.extend(validate_neon_training_sample(rec, known_ids=known, held_out_keys=held_keys))
        for p in rec.get("propositions") or []:
            if p.get("is_relevant_to_target"):
                kept_props += 1
                chains_total += len(p.get("facets") or [])
                hn_total += len(p.get("hard_negatives") or [])
            else:
                disc_props += 1
    if all_errs:
        for e in all_errs[:50]:
            print(f"[ERR] {e}", file=sys.stderr)
        print(f"FAILED: {len(all_errs)} errors across {len(rows)} rows", file=sys.stderr)
        return 1
    print(json.dumps({
        "status": "ok",
        "rows": len(rows),
        "kept_propositions": kept_props,
        "discarded_propositions": disc_props,
        "facet_chains": chains_total,
        "hard_negatives": hn_total,
    }, indent=2, sort_keys=True))
    return 0


def merge_chunks(
    *,
    in_dir: Path = SCRATCH_DIR,
    out_path: Path = DEFAULT_OUT_PATH,
    n_chunks: int = 5,
    root: Path = ROOT,
) -> int:
    rows: list[dict[str, Any]] = []
    for k in range(n_chunks):
        cp = Path(in_dir) / f"out_chunk_{k}.jsonl"
        if not cp.exists():
            print(f"[ERR] Missing {cp}", file=sys.stderr)
            return 1
        rows.extend(_read_jsonl(cp))
    rows.sort(key=lambda r: str(r.get("sample_id") or ""))
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_p.with_name(f"{out_p.name}.tmp.{os.getpid()}")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    os.replace(tmp, out_p)
    rc = validate_file(out_p, root=root)
    return rc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--prepare", action="store_true")
    g.add_argument("--validate", type=Path)
    g.add_argument("--merge", action="store_true")
    ap.add_argument("--out-dir", type=Path, default=SCRATCH_DIR)
    ap.add_argument("--out-path", type=Path, default=DEFAULT_OUT_PATH)
    ap.add_argument("--n-chunks", type=int, default=5)
    ap.add_argument("--seed", default=DEFAULT_SEED)
    args = ap.parse_args(argv)
    if args.prepare:
        prepare_chunks(out_dir=args.out_dir, n_chunks=args.n_chunks, seed=args.seed)
        return 0
    if args.validate is not None:
        return validate_file(args.validate)
    return merge_chunks(in_dir=args.out_dir, out_path=args.out_path, n_chunks=args.n_chunks)


if __name__ == "__main__":
    raise SystemExit(main())
