"""LI.145 Step 2 embedding + rapidfuzz lexicon shortlist bake-off on cleaned bank held-out split.

Compares bi-encoder candidates on exact deterministic numpy cosine search (tie-broken by sorted
domain_id) with content-hash-keyed `.npz` embedding caching under `data/library/li144/emb_cache/`:
- Qwen/Qwen3-Embedding-0.6B
- google/embeddinggemma-300m
- BAAI/bge-m3
- ibm-granite/granite-embedding-english-r2 (small CPU baseline)

Domain descriptions combine name + aliases + description + train-only example snippets (strictly
excluding held-out event statements to guarantee zero leakage).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

import numpy as np

from lifeimage import li145_eval as ev

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CACHE_DIR = ROOT / "data/library/li144/emb_cache"
DEFAULT_OUT_PATH = ROOT / "data/library/li144/li145_step2_bakeoff.json"
DEFAULT_MODELS: tuple[str, ...] = (
    "ibm-granite/granite-embedding-english-r2",
    "Qwen/Qwen3-Embedding-0.6B",
    "BAAI/bge-m3",
    "google/embeddinggemma-300m",
)


def _slug(text: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in text.lower()).strip("_")


def build_domain_catalog(
    train_events: list[dict[str, Any]],
    *,
    root: Path = ROOT,
    max_examples_per_domain: int = 3,
) -> list[dict[str, Any]]:
    """Build deterministic domain catalog using train-only statements (zero held-out leakage)."""
    by_dom: dict[str, dict[str, Any]] = {}
    examples_by_dom: dict[str, list[str]] = defaultdict(list)

    for ev_row in train_events:
        did = str(ev_row.get("domain_id") or "").strip()
        if not did:
            continue
        examples_by_dom[did].append(str(ev_row.get("statement") or "").strip())
        if did not in by_dom:
            by_dom[did] = {
                "domain_id": did,
                "domain_name": str(ev_row.get("domain_name") or did).strip(),
                "coarse_parent": str(ev_row.get("primary_coarse") or did).strip(),
                "aliases": [],
            }

    # Enrich with names/descriptions/aliases from coarse seed & local domain proposals.
    meta_paths = [
        Path(root) / "data/coarse/seed_v3.jsonl",
        Path(root) / "data/library/local_loop/domain_proposals_local.jsonl",
    ]
    for mp in meta_paths:
        if not mp.exists():
            continue
        for line in mp.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            did = str(row.get("id") or row.get("domain_id") or "").strip()
            if not did or did not in by_dom:
                continue
            rec = by_dom[did]
            name = str(row.get("name") or row.get("domain_name") or "").strip()
            if name and (not rec["domain_name"] or rec["domain_name"] == did):
                rec["domain_name"] = name
            desc = str(row.get("description") or row.get("reason") or "").strip()
            if desc and not rec.get("description"):
                rec["description"] = desc
            raw_aliases = row.get("aliases") or []
            for al in raw_aliases:
                al_s = str(al.get("text") if isinstance(al, dict) else al).strip()
                if al_s and al_s not in rec["aliases"]:
                    rec["aliases"].append(al_s)

    catalog: list[dict[str, Any]] = []
    for did in sorted(by_dom):
        rec = dict(by_dom[did])
        parts = [rec["domain_name"]]
        if rec["aliases"]:
            parts.append("Aliases: " + ", ".join(rec["aliases"][:6]))
        if rec.get("description"):
            parts.append(str(rec["description"])[:240])
        ex_list = [x for x in examples_by_dom.get(did, []) if x][:max_examples_per_domain]
        if ex_list:
            parts.append("Examples: " + " | ".join(ex_list))
        rec["description_text"] = ". ".join(parts)
        catalog.append(rec)
    return catalog


def _content_hash(texts: list[str], model_name: str, revision: str) -> str:
    h = hashlib.sha256()
    h.update(f"{model_name}|{revision}|".encode("utf-8"))
    for t in texts:
        h.update(t.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:16]


def encode_with_cache(
    texts: list[str],
    *,
    model_name: str,
    encode_fn: Callable[[list[str]], np.ndarray],
    cache_dir: Path = DEFAULT_CACHE_DIR,
    revision: str = "main",
    tag: str = "texts",
) -> tuple[np.ndarray, bool]:
    """Encode texts to L2-normalized float32 matrix with content-hash `.npz` cache."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest = _content_hash(texts, model_name, revision)
    cache_p = cache_dir / f"{_slug(model_name)}_{tag}_{digest}.npz"
    if cache_p.exists():
        data = np.load(cache_p, allow_pickle=False)
        return np.asarray(data["embeddings"], dtype=np.float32), True
    mat = np.asarray(encode_fn(texts), dtype=np.float32)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms = np.where(norms == 0.0, 1.0, norms)
    mat = mat / norms
    tmp_p = cache_p.with_name(f"{cache_p.name}.tmp.{os.getpid()}.npz")
    np.savez_compressed(tmp_p, embeddings=mat, model_name=model_name, revision=revision)
    os.replace(tmp_p, cache_p)
    return mat, False


def exact_cosine_scores(query_emb: np.ndarray, doc_emb: np.ndarray) -> np.ndarray:
    """Exact dense cosine similarity matrix `(n_queries, n_docs)` on L2-normalized vectors."""
    q = np.asarray(query_emb, dtype=np.float32)
    d = np.asarray(doc_emb, dtype=np.float32)
    qn = np.where(np.linalg.norm(q, axis=1, keepdims=True) == 0.0, 1.0, np.linalg.norm(q, axis=1, keepdims=True))
    dn = np.where(np.linalg.norm(d, axis=1, keepdims=True) == 0.0, 1.0, np.linalg.norm(d, axis=1, keepdims=True))
    return (q / qn) @ (d / dn).T


def compute_lexicon_scores(queries: list[str], catalog: list[dict[str, Any]]) -> np.ndarray:
    """Compute normalized rapidfuzz partial-ratio lexicon similarity `(n_queries, n_docs)`."""
    from rapidfuzz import fuzz

    cand_terms: list[list[str]] = []
    for rec in catalog:
        terms = [str(rec.get("domain_name") or "").lower()] + [str(a).lower() for a in (rec.get("aliases") or [])]
        cand_terms.append([t for t in terms if len(t) >= 3])

    out = np.zeros((len(queries), len(catalog)), dtype=np.float32)
    for qi, q_raw in enumerate(queries):
        ql = (q_raw or "").lower()
        for di, terms in enumerate(cand_terms):
            if not terms:
                continue
            best = 0.0
            for t in terms:
                sc = float(fuzz.partial_ratio(t, ql))
                if sc > best:
                    best = sc
            out[qi, di] = best / 100.0
    return out


def rank_deterministic(scores: np.ndarray, domain_ids: list[str], *, top_k: int = 30) -> list[list[str]]:
    """Rank domain IDs by descending score with deterministic lexicographic `domain_id` tie-break."""
    out: list[list[str]] = []
    n_docs = len(domain_ids)
    k = min(top_k, n_docs)
    for row in scores:
        idx = sorted(range(n_docs), key=lambda i: (-float(row[i]), domain_ids[i]))[:k]
        out.append([domain_ids[i] for i in idx])
    return out


def evaluate_similarity_matrix(
    *,
    held_scores: np.ndarray,
    tws_scores: np.ndarray,
    held_out_events: list[dict[str, Any]],
    tws_negs: list[dict[str, Any]],
    ws_negs: list[dict[str, Any]],
    catalog: list[dict[str, Any]],
) -> dict[str, Any]:
    """Score exact similarity rankings with `li145_eval.score_predictions`."""
    dom_ids = [str(r["domain_id"]) for r in catalog]
    d2c = {str(r["domain_id"]): str(r["coarse_parent"]) for r in catalog}

    held_ranked = rank_deterministic(held_scores, dom_ids, top_k=30)
    preds_by_id: dict[str, dict[str, Any]] = {}
    for ev_row, ranked in zip(held_out_events, held_ranked):
        preds_by_id[str(ev_row["id"])] = {
            "ranked_domains": ranked,
            "predicted_coarse": d2c.get(ranked[0], "") if ranked else "",
            "agency": "participant",
            "deterministic": True,
        }

    tws_ranked = rank_deterministic(tws_scores, dom_ids, top_k=5)
    tws_preds = [{"ranked_domains": r} for r in tws_ranked]
    ws_preds = [{"discarded_for_target": False} for _ in ws_negs]
    return ev.score_predictions(
        held_out_events,
        preds_by_id,
        domain_to_coarse=d2c,
        tws_negs=tws_negs,
        tws_preds=tws_preds,
        ws_negs=ws_negs,
        ws_preds=ws_preds,
    )


def _select_device() -> str:
    import torch

    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def run_bakeoff(
    *,
    models: tuple[str, ...] = DEFAULT_MODELS,
    lexicon_weight: float = 0.15,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    out_path: Path = DEFAULT_OUT_PATH,
    seed: str = ev.DEFAULT_SEED,
    device: str | None = None,
    merge_existing: bool = False,
) -> dict[str, Any]:
    from sentence_transformers import SentenceTransformer

    events = ev.load_enriched_bank()
    train, held = ev.make_stratified_split(events, seed=seed)
    tws_negs, ws_negs = ev.load_hard_negatives()
    catalog = build_domain_catalog(train)

    dom_texts = [str(r["description_text"]) for r in catalog]
    held_texts = [str(e.get("statement") or "") for e in held]
    tws_texts = [str(n.get("statement") or "") for n in tws_negs]

    t_lex0 = time.perf_counter()
    held_lex = compute_lexicon_scores(held_texts, catalog)
    tws_lex = compute_lexicon_scores(tws_texts, catalog)
    lex_s = time.perf_counter() - t_lex0

    chosen_device = device or _select_device()
    results: dict[str, Any] = {}
    out_p = Path(out_path)
    if merge_existing and out_p.exists():
        try:
            prev = json.loads(out_p.read_text(encoding="utf-8"))
            if isinstance(prev.get("models"), dict):
                results.update(prev["models"])
        except Exception:
            pass
    for model_name in models:
        entry: dict[str, Any] = {"model": model_name, "device": chosen_device}
        t0 = time.perf_counter()
        try:
            trust = "jinaai/" in model_name.lower()
            if model_name.lower().startswith("jinaai/jina-embeddings-v5"):
                try:
                    st = SentenceTransformer(
                        model_name,
                        device=chosen_device,
                        trust_remote_code=True,
                        model_kwargs={"default_task": "retrieval"},
                    )
                except Exception:
                    st = SentenceTransformer(model_name, device=chosen_device, trust_remote_code=True)
            else:
                st = SentenceTransformer(model_name, device=chosen_device, trust_remote_code=trust)
            rev = str(getattr(st, "_model_revision", None) or "main")
            entry["revision"] = rev

            def _enc(texts: list[str], *, _label: str = model_name) -> np.ndarray:
                total = len(texts)
                if total == 0:
                    return np.zeros((0, 0), dtype=np.float32)
                chunks: list[np.ndarray] = []
                t_start = time.perf_counter()
                t_last = t_start
                step = 64
                for i in range(0, total, step):
                    sub = texts[i : i + step]
                    chunks.append(
                        st.encode(
                            sub,
                            batch_size=32,
                            normalize_embeddings=True,
                            show_progress_bar=False,
                            convert_to_numpy=True,
                        )
                    )
                    now = time.perf_counter()
                    done = min(total, i + len(sub))
                    if done < total and (now - t_last) >= 60.0:
                        elapsed = now - t_start
                        rate = done / max(elapsed, 1e-6)
                        eta = (total - done) / max(rate, 1e-6)
                        print(
                            f"[PROGRESS] {_label}: {done}/{total} ({100.0 * done / total:.1f}%) "
                            f"elapsed={elapsed:.0f}s eta={eta:.0f}s",
                            flush=True,
                        )
                        t_last = now
                return np.vstack(chunks)

            d_emb, d_cached = encode_with_cache(
                dom_texts, model_name=model_name, encode_fn=lambda xs: _enc(xs, _label=f"{model_name} dom"),
                cache_dir=cache_dir, revision=rev, tag="dom",
            )
            tq0 = time.perf_counter()
            q_emb, q_cached = encode_with_cache(
                held_texts, model_name=model_name, encode_fn=lambda xs: _enc(xs, _label=f"{model_name} held"),
                cache_dir=cache_dir, revision=rev, tag="held",
            )
            q_s = time.perf_counter() - tq0
            t_emb, _ = encode_with_cache(
                tws_texts, model_name=model_name, encode_fn=lambda xs: _enc(xs, _label=f"{model_name} tws"),
                cache_dir=cache_dir, revision=rev, tag="tws",
            )

            held_cos = exact_cosine_scores(q_emb, d_emb)
            tws_cos = exact_cosine_scores(t_emb, d_emb)

            entry["pure"] = evaluate_similarity_matrix(
                held_scores=held_cos,
                tws_scores=tws_cos,
                held_out_events=held,
                tws_negs=tws_negs,
                ws_negs=ws_negs,
                catalog=catalog,
            )
            entry["with_lexicon"] = evaluate_similarity_matrix(
                held_scores=(1.0 - lexicon_weight) * held_cos + lexicon_weight * held_lex,
                tws_scores=(1.0 - lexicon_weight) * tws_cos + lexicon_weight * tws_lex,
                held_out_events=held,
                tws_negs=tws_negs,
                ws_negs=ws_negs,
                catalog=catalog,
            )
            entry["cache_hit_dom"] = d_cached
            entry["cache_hit_held"] = q_cached
            entry["ms_per_query"] = round((q_s / max(1, len(held_texts))) * 1000.0, 2)
            entry["total_s"] = round(time.perf_counter() - t0, 2)
            entry["status"] = "ok"
            print(
                f"[OK] {model_name} ({chosen_device}): "
                f"pure R@1={entry['pure']['leaf_recall_at_1']:.4f} R@5={entry['pure']['leaf_recall_at_5']:.4f} "
                f"R@30={entry['pure']['leaf_recall_at_30']:.4f} tws_err={entry['pure']['trivial_word_sense_error_rate']} | "
                f"+lex R@1={entry['with_lexicon']['leaf_recall_at_1']:.4f} R@30={entry['with_lexicon']['leaf_recall_at_30']:.4f} "
                f"({entry['total_s']}s)",
                flush=True,
            )
        except Exception as exc:
            entry["status"] = "error"
            entry["error"] = f"{type(exc).__name__}: {exc}"
            print(f"[ERR] {model_name}: {entry['error']}", flush=True)
        results[model_name] = entry

    report = {
        "seed": seed,
        "lexicon_weight": lexicon_weight,
        "lexicon_compute_s": round(lex_s, 2),
        "n_domains": len(catalog),
        "n_train": len(train),
        "n_held_out": len(held),
        "n_tws_negs": len(tws_negs),
        "device": chosen_device,
        "models": results,
    }
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--models", default=",".join(DEFAULT_MODELS))
    ap.add_argument("--lexicon-weight", type=float, default=0.15)
    ap.add_argument("--device", default=None)
    ap.add_argument("--out-path", type=Path, default=DEFAULT_OUT_PATH)
    ap.add_argument("--seed", default=ev.DEFAULT_SEED)
    ap.add_argument("--merge-existing", action="store_true")
    args = ap.parse_args(argv)
    models = tuple(m.strip() for m in args.models.split(",") if m.strip())
    rep = run_bakeoff(
        models=models,
        lexicon_weight=args.lexicon_weight,
        device=args.device,
        out_path=args.out_path,
        seed=args.seed,
        merge_existing=args.merge_existing,
    )
    print(json.dumps(rep, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
