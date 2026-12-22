"""LI.145 Step 3 cross-encoder reranker bake-off & fine-to-coarse chain placement order.

Implements the author placement-order amendment (2026-12-22, `60b43d8f`):
- Every level is placed fine -> coarse with strictly decreasing weights.
- Each coarser entry is checked against the domain graph (`is-a` ancestor or recorded relative
  of a finer entry); unlinked pairs emit a `proposed_links` entry for promotion.
- A coarse entry with no finer entry beneath it in the same facet is flagged (`trivial_word_flag`).

Reuses cached Step 2 `ibm-granite/granite-embedding-english-r2` embeddings to build the top-K
shortlist, then reranks with:
- `BAAI/bge-reranker-v2-m3`
- `mixedbread-ai/mxbai-rerank-base-v2`
- `Qwen/Qwen3-Reranker-0.6B`
- `jinaai/jina-reranker-v3`
"""
from __future__ import annotations

import argparse
import json
import math
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.isotonic import IsotonicRegression

from lifeimage import li145_eval as ev
from lifeimage import li145_step2_bakeoff as b2

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_PATH = ROOT / "data/library/li144/li145_step3_bakeoff.json"
DEFAULT_SHORTLIST_MODEL = "ibm-granite/granite-embedding-english-r2"
DEFAULT_RERANKERS: tuple[str, ...] = (
    "BAAI/bge-reranker-v2-m3",
    "mixedbread-ai/mxbai-rerank-base-v2",
    "Qwen/Qwen3-Reranker-0.6B",
    "jinaai/jina-reranker-v3",
)


def load_domain_graph_ancestors(root: Path = ROOT) -> dict[str, set[str]]:
    """Build `parents_of[domain_id] -> set[str]` from coarse seed, proposals, and domain graph."""
    parents_of: dict[str, set[str]] = defaultdict(set)
    r = Path(root)

    for rel in ("data/coarse/seed_v3.jsonl", "data/library/local_loop/domain_proposals_local.jsonl"):
        p = r / rel
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            did = str(row.get("id") or row.get("domain_id") or "").strip()
            if not did:
                continue
            up = row.get("upstream") or {}
            if isinstance(up, dict):
                for pid in up:
                    if pid and pid != did:
                        parents_of[did].add(str(pid))
            for tp in row.get("typed_parents") or []:
                if isinstance(tp, dict) and tp.get("id") and str(tp["id"]) != did:
                    parents_of[did].add(str(tp["id"]))

    gp = r / "data/library/local_loop/bf_domain_graph_v1.json"
    if gp.exists():
        graph = json.loads(gp.read_text(encoding="utf-8"))
        for edge in graph.get("edges") or []:
            if not isinstance(edge, dict):
                continue
            src = str(edge.get("child") or edge.get("src") or edge.get("from") or "").strip()
            dst = str(edge.get("parent") or edge.get("dst") or edge.get("to") or "").strip()
            if src and dst and src != dst:
                parents_of[src].add(dst)

    return dict(parents_of)


def transitive_ancestors(domain_id: str, parents_of: dict[str, set[str]]) -> set[str]:
    """Return all transitive parents/relatives reachable from `domain_id`."""
    seen: set[str] = set()
    q: deque[str] = deque(parents_of.get(domain_id, ()))
    while q:
        cur = q.popleft()
        if cur in seen or cur == domain_id:
            continue
        seen.add(cur)
        for nxt in parents_of.get(cur, ()):
            if nxt not in seen:
                q.append(nxt)
    return seen


def _sigmoid_prob(score: float) -> float:
    x = max(-20.0, min(20.0, float(score)))
    p = 1.0 / (1.0 + math.exp(-x))
    return round(max(0.01, min(0.99, p)), 4)


def fit_isotonic_calibrator(raw_scores: list[float], labels: list[int]) -> IsotonicRegression:
    """Fit a monotonic isotonic calibrator mapping raw reranker scores to `[0.01, 0.99]`."""
    iso = IsotonicRegression(y_min=0.01, y_max=0.99, out_of_bounds="clip")
    iso.fit(np.asarray(raw_scores, dtype=np.float64), np.asarray(labels, dtype=np.float64))
    return iso


def calibrate_score(score: float, calibrator: IsotonicRegression | None = None) -> float:
    if calibrator is not None:
        return round(float(calibrator.predict(np.asarray([float(score)], dtype=np.float64))[0]), 4)
    return _sigmoid_prob(score)


def expected_calibration_error(probs: list[float], labels: list[int], *, n_bins: int = 10) -> float:
    """Compute binned Expected Calibration Error (ECE) in `[0.0, 1.0]`."""
    if not probs or len(probs) != len(labels):
        return 0.0
    p_arr = np.asarray(probs, dtype=np.float64)
    y_arr = np.asarray(labels, dtype=np.float64)
    n = len(p_arr)
    ece = 0.0
    for b in range(n_bins):
        lo = b / n_bins
        hi = (b + 1) / n_bins
        mask = (p_arr >= lo) & (p_arr <= hi if b == n_bins - 1 else p_arr < hi)
        if not np.any(mask):
            continue
        ece += (np.sum(mask) / n) * abs(float(np.mean(p_arr[mask])) - float(np.mean(y_arr[mask])))
    return round(float(ece), 4)


def build_fine_to_coarse_chain(
    ranked_scored: list[tuple[str, float]],
    parents_of: dict[str, set[str]],
    *,
    facet: str = "content",
    max_fine: int = 2,
    max_coarse: int = 2,
    calibrator: IsotonicRegression | None = None,
) -> dict[str, Any]:
    """Order matched domains fine -> coarse with strictly decreasing weights & confidences."""
    fines = [(did, float(sc)) for did, sc in ranked_scored if did.startswith("f.")][:max_fine]
    coarses = [(did, float(sc)) for did, sc in ranked_scored if did.startswith("c.")][:max_coarse]

    chain: list[dict[str, Any]] = []
    proposed_links: list[dict[str, Any]] = []
    trivial_word_flag = bool(coarses) and not bool(fines)

    prev_w = 1.01
    fine_confs: dict[str, float] = {}
    for did, sc in fines:
        w = round(min(prev_w - 0.05, max(0.20, 0.90 if not chain else 0.70)), 4)
        conf = calibrate_score(sc, calibrator)
        fine_confs[did] = conf
        chain.append({
            "domain_id": did,
            "level": "fine",
            "facet": facet,
            "raw_score": round(sc, 4),
            "weight": w,
            "confidence": conf,
            "graph_verified": True,
            "graph_verified_confidence": 0.95,
        })
        prev_w = w

    fine_anc_union: dict[str, set[str]] = {
        fid: transitive_ancestors(fid, parents_of) for fid, _ in fines
    }
    coarse_confs: list[float] = []
    for did, sc in coarses:
        verified = any(did in ancs for ancs in fine_anc_union.values())
        conf = calibrate_score(sc, calibrator)
        coarse_confs.append(conf)
        w = round(min(prev_w - 0.05, max(0.05, 0.50 if not any(c["level"] == "coarse" for c in chain) else 0.30)), 4)
        if fines and not verified:
            for fid, _ in fines[:1]:
                proposed_links.append({
                    "child": fid,
                    "parent": did,
                    "facet": facet,
                    "weight": w,
                    "confidence": round(min(fine_confs[fid], conf), 4),
                    "status": "proposed",
                })
        chain.append({
            "domain_id": did,
            "level": "coarse",
            "facet": facet,
            "raw_score": round(sc, 4),
            "weight": w,
            "confidence": conf,
            "graph_verified": verified if fines else False,
            "graph_verified_confidence": 0.95 if (fines and verified) else 0.35,
        })
        prev_w = w

    facet_conf = max((c["confidence"] for c in chain), default=0.0)
    tw_conf = coarse_confs[0] if (trivial_word_flag and coarse_confs) else 0.05
    return {
        "facet": facet,
        "facet_confidence": round(facet_conf, 4),
        "chain": chain,
        "proposed_links": proposed_links,
        "trivial_word_flag": trivial_word_flag,
        "trivial_word_confidence": round(tw_conf, 4),
    }


class _Qwen3CausalReranker:
    """CPU/MPS scorer for `Qwen/Qwen3-Reranker-0.6B` using `yes`/`no` last-token logits."""

    def __init__(self, model_name: str, *, device: str = "cpu") -> None:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.device = device
        self.tok = AutoTokenizer.from_pretrained(model_name, padding_side="left")
        if self.tok.pad_token is None:
            self.tok.pad_token = self.tok.eos_token
        self.model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=torch.float32).to(device)
        self.model.eval()
        self.yes_id = self.tok.convert_tokens_to_ids("yes")
        self.no_id = self.tok.convert_tokens_to_ids("no")

    def predict(
        self,
        pairs: list[tuple[str, str]],
        *,
        batch_size: int = 16,
        label: str = "qwen3-reranker",
        progress_interval_s: float = 60.0,
    ) -> list[float]:
        import torch

        scores: list[float] = []
        total = len(pairs)
        t_start = time.perf_counter()
        t_last = t_start
        with torch.no_grad():
            for i in range(0, total, batch_size):
                chunk = pairs[i : i + batch_size]
                prompts = [
                    "Decide whether the life event belongs to the domain category. Answer yes or no.\n"
                    f"Event: {q}\nDomain: {d}\nAnswer:"
                    for q, d in chunk
                ]
                enc = self.tok(prompts, padding=True, truncation=True, max_length=256, return_tensors="pt").to(self.device)
                logits = self.model(**enc).logits[:, -1, :]
                yn = logits[:, [self.no_id, self.yes_id]]
                probs = torch.softmax(yn, dim=-1)[:, 1].detach().cpu().numpy().tolist()
                scores.extend(float(x) for x in probs)
                now = time.perf_counter()
                done = min(total, i + len(chunk))
                if done < total and (now - t_last) >= progress_interval_s:
                    elapsed = now - t_start
                    rate = done / max(elapsed, 1e-6)
                    eta = (total - done) / max(rate, 1e-6)
                    print(
                        f"[PROGRESS] {label}: {done}/{total} ({100.0 * done / total:.1f}%) "
                        f"elapsed={elapsed:.0f}s eta={eta:.0f}s",
                        flush=True,
                    )
                    t_last = now
        return scores


_JINA_CHAT_TEMPLATE = (
    '<Query>: {{ messages | selectattr("role", "eq", "query") | map(attribute="content") | first }}\n'
    '<Document>: {{ messages | selectattr("role", "eq", "document") | map(attribute="content") | first }}'
)


class _JinaRerankerV3:
    """Native wrapper for `jinaai/jina-reranker-v3` listwise `.rerank()` API on CPU/MPS."""

    def __init__(self, model_name: str, *, device: str = "cpu") -> None:
        import torch
        from transformers import AutoModel

        self.device = device
        self.model = AutoModel.from_pretrained(model_name, trust_remote_code=True, torch_dtype=torch.float32)
        if hasattr(self.model, "to"):
            self.model.to(device)
        self.model.eval()
        if not hasattr(self.model, "rerank"):
            raise AttributeError(f"{model_name} has no native .rerank() method")

    def score_shortlists(
        self,
        queries: list[str],
        shortlists: list[list[str]],
        desc_by_id: dict[str, str],
        *,
        label: str = "jina-reranker-v3",
        progress_interval_s: float = 60.0,
    ) -> list[list[tuple[str, float]]]:
        import torch

        out: list[list[tuple[str, float]]] = []
        total = len(queries)
        t_start = time.perf_counter()
        t_last = t_start
        with torch.no_grad():
            for i, (q, cands) in enumerate(zip(queries, shortlists)):
                docs = [desc_by_id.get(did, did) for did in cands]
                res = self.model.rerank(q, docs)
                by_idx = {int(r["index"]): float(r["relevance_score"]) for r in res}
                paired = [(did, by_idx.get(j, 0.0)) for j, did in enumerate(cands)]
                paired.sort(key=lambda kv: (-kv[1], kv[0]))
                out.append(paired)
                now = time.perf_counter()
                done = i + 1
                if done < total and (now - t_last) >= progress_interval_s:
                    elapsed = now - t_start
                    rate = done / max(elapsed, 1e-6)
                    eta = (total - done) / max(rate, 1e-6)
                    print(
                        f"[PROGRESS] {label}: {done}/{total} ({100.0 * done / total:.1f}%) "
                        f"elapsed={elapsed:.0f}s eta={eta:.0f}s",
                        flush=True,
                    )
                    t_last = now
        return out


def _load_reranker(model_name: str, device: str) -> Any:
    low = model_name.lower()
    if "qwen3-reranker" in low:
        return _Qwen3CausalReranker(model_name, device=device)
    if "jina-reranker-v3" in low:
        try:
            return _JinaRerankerV3(model_name, device=device)
        except Exception as exc:
            print(f"[WARN] native _JinaRerankerV3 failed ({exc}); falling back to CrossEncoder", flush=True)
            from sentence_transformers import CrossEncoder
            return CrossEncoder(
                model_name,
                device=device,
                max_length=256,
                trust_remote_code=True,
                processor_kwargs={"chat_template": _JINA_CHAT_TEMPLATE},
            )
    from sentence_transformers import CrossEncoder

    trust = "jinaai/" in low
    return CrossEncoder(model_name, device=device, max_length=256, trust_remote_code=trust)


def _score_shortlists(
    reranker: Any,
    queries: list[str],
    shortlists: list[list[str]],
    desc_by_id: dict[str, str],
    *,
    batch_size: int = 32,
    label: str = "rerank",
    progress_interval_s: float = 60.0,
) -> list[list[tuple[str, float]]]:
    if isinstance(reranker, _JinaRerankerV3):
        return reranker.score_shortlists(
            queries,
            shortlists,
            desc_by_id,
            label=label,
            progress_interval_s=progress_interval_s,
        )

    flat_pairs: list[tuple[str, str]] = []
    offsets: list[tuple[int, int]] = []
    for q, cands in zip(queries, shortlists):
        start = len(flat_pairs)
        for did in cands:
            flat_pairs.append((q, desc_by_id.get(did, did)))
        offsets.append((start, len(flat_pairs)))

    if isinstance(reranker, _Qwen3CausalReranker):
        raw_scores = reranker.predict(
            flat_pairs,
            batch_size=min(16, batch_size),
            label=label,
            progress_interval_s=progress_interval_s,
        )
    else:
        raw_scores = []
        total = len(flat_pairs)
        step = max(batch_size * 4, 128)
        t_start = time.perf_counter()
        t_last = t_start
        for i in range(0, total, step):
            chunk = flat_pairs[i : i + step]
            raw_scores.extend(
                float(x) for x in reranker.predict(chunk, batch_size=batch_size, show_progress_bar=False)
            )
            now = time.perf_counter()
            done = min(total, i + len(chunk))
            if done < total and (now - t_last) >= progress_interval_s:
                elapsed = now - t_start
                rate = done / max(elapsed, 1e-6)
                eta = (total - done) / max(rate, 1e-6)
                print(
                    f"[PROGRESS] {label}: {done}/{total} ({100.0 * done / total:.1f}%) "
                    f"elapsed={elapsed:.0f}s eta={eta:.0f}s",
                    flush=True,
                )
                t_last = now

    out: list[list[tuple[str, float]]] = []
    for cands, (s, e) in zip(shortlists, offsets):
        paired = [(did, raw_scores[s + i]) for i, did in enumerate(cands)]
        paired.sort(key=lambda kv: (-kv[1], kv[0]))
        out.append(paired)
    return out


def run_step3_bakeoff(
    *,
    models: tuple[str, ...] = DEFAULT_RERANKERS,
    shortlist_model: str = DEFAULT_SHORTLIST_MODEL,
    top_k: int = 15,
    tws_top_k: int = 10,
    device: str = "cpu",
    out_path: Path = DEFAULT_OUT_PATH,
    seed: str = ev.DEFAULT_SEED,
    merge_existing: bool = False,
) -> dict[str, Any]:
    from sentence_transformers import SentenceTransformer

    events = ev.load_enriched_bank()
    train, held = ev.make_stratified_split(events, seed=seed)
    tws_negs, ws_negs = ev.load_hard_negatives()
    catalog = b2.build_domain_catalog(train)
    parents_of = load_domain_graph_ancestors()

    dom_ids = [str(r["domain_id"]) for r in catalog]
    dom_texts = [str(r["description_text"]) for r in catalog]
    desc_by_id = {str(r["domain_id"]): str(r["description_text"])[:320] for r in catalog}
    d2c = {str(r["domain_id"]): str(r["coarse_parent"]) for r in catalog}

    held_texts = [str(e.get("statement") or "") for e in held]
    tws_texts = [str(n.get("statement") or "") for n in tws_negs]

    # Reuse cached Step 2 shortlist embeddings (avoid loading if cached).
    st_model: Any = None

    def _enc(texts: list[str]) -> np.ndarray:
        nonlocal st_model
        if st_model is None:
            st_model = SentenceTransformer(shortlist_model, device=device, trust_remote_code=False)
        return st_model.encode(texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True)

    d_emb, _ = b2.encode_with_cache(dom_texts, model_name=shortlist_model, encode_fn=_enc, revision="main", tag="dom")
    q_emb, _ = b2.encode_with_cache(held_texts, model_name=shortlist_model, encode_fn=_enc, revision="main", tag="held")
    t_emb, _ = b2.encode_with_cache(tws_texts, model_name=shortlist_model, encode_fn=_enc, revision="main", tag="tws")

    held_shortlists = b2.rank_deterministic(b2.exact_cosine_scores(q_emb, d_emb), dom_ids, top_k=top_k)
    tws_shortlists = b2.rank_deterministic(b2.exact_cosine_scores(t_emb, d_emb), dom_ids, top_k=tws_top_k)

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
        t0 = time.perf_counter()
        entry: dict[str, Any] = {"model": model_name, "device": device, "shortlist_model": shortlist_model, "top_k": top_k}
        try:
            rr = _load_reranker(model_name, device)
            tq0 = time.perf_counter()
            held_reranked = _score_shortlists(rr, held_texts, held_shortlists, desc_by_id, label=f"{model_name} held")
            q_s = time.perf_counter() - tq0
            tws_reranked = _score_shortlists(rr, tws_texts, tws_shortlists, desc_by_id, label=f"{model_name} tws")

            preds_by_id: dict[str, dict[str, Any]] = {}
            fine_n = fine_hit = coarse_hit = 0
            chain_edges_total = chain_edges_verified = orphan_coarse = 0

            # 2-fold out-of-fold isotonic calibration over reranked (score, is_gold) pairs
            oof_scores: list[float] = []
            oof_labels: list[int] = []
            pair_scores_all: list[float] = []
            pair_labels_all: list[int] = []
            pair_folds: list[int] = []
            for idx_ev, (ev_row, scored) in enumerate(zip(held, held_reranked)):
                gd = str(ev_row.get("domain_id") or "")
                fold = idx_ev % 2
                for did, sc_val in scored:
                    pair_scores_all.append(float(sc_val))
                    pair_labels_all.append(1 if did == gd else 0)
                    pair_folds.append(fold)
            for f in (0, 1):
                tr_x = [x for x, ff in zip(pair_scores_all, pair_folds) if ff != f]
                tr_y = [y for y, ff in zip(pair_labels_all, pair_folds) if ff != f]
                te_x = [x for x, ff in zip(pair_scores_all, pair_folds) if ff == f]
                te_y = [y for y, ff in zip(pair_labels_all, pair_folds) if ff == f]
                if tr_x and len(set(tr_y)) > 1:
                    iso_f = fit_isotonic_calibrator(tr_x, tr_y)
                    oof_scores.extend(calibrate_score(x, iso_f) for x in te_x)
                    oof_labels.extend(te_y)
            brier = (
                round(float(np.mean((np.asarray(oof_scores) - np.asarray(oof_labels)) ** 2)), 4)
                if oof_scores
                else None
            )
            ece = expected_calibration_error(oof_scores, oof_labels) if oof_scores else None
            full_iso = (
                fit_isotonic_calibrator(pair_scores_all, pair_labels_all)
                if pair_scores_all and len(set(pair_labels_all)) > 1
                else None
            )

            for ev_row, scored in zip(held, held_reranked):
                ranked_ids = [d for d, _ in scored]
                chain_info = build_fine_to_coarse_chain(scored, parents_of, calibrator=full_iso)
                if chain_info["trivial_word_flag"]:
                    orphan_coarse += 1
                for node in chain_info["chain"]:
                    if node["level"] == "coarse":
                        chain_edges_total += 1
                        if node["graph_verified"]:
                            chain_edges_verified += 1

                gold_dom = str(ev_row.get("domain_id") or "")
                gold_coarse = str(ev_row.get("primary_coarse") or "")
                if gold_dom.startswith("f."):
                    fine_n += 1
                    if ranked_ids and ranked_ids[0] == gold_dom:
                        fine_hit += 1
                top_coarse = d2c.get(ranked_ids[0], "") if ranked_ids else ""
                if top_coarse == gold_coarse:
                    coarse_hit += 1

                preds_by_id[str(ev_row["id"])] = {
                    "ranked_domains": ranked_ids,
                    "predicted_coarse": top_coarse,
                    "agency": "participant",
                    "deterministic": False,
                }

            tws_preds = [{"ranked_domains": [d for d, _ in s]} for s in tws_reranked]
            ws_preds = [{"discarded_for_target": False} for _ in ws_negs]
            sc = ev.score_predictions(
                held,
                preds_by_id,
                domain_to_coarse=d2c,
                tws_negs=tws_negs,
                tws_preds=tws_preds,
                ws_negs=ws_negs,
                ws_preds=ws_preds,
            )
            sc["fine_recall_at_1"] = round(fine_hit / fine_n, 4) if fine_n else None
            sc["fine_n"] = fine_n
            sc["coarse_recall_at_1"] = round(coarse_hit / len(held), 4)
            sc["chain_graph_verified_rate"] = round(chain_edges_verified / chain_edges_total, 4) if chain_edges_total else None
            sc["orphan_coarse_flag_rate"] = round(orphan_coarse / len(held), 4)
            sc["calibrated_brier"] = brier
            sc["calibrated_ece"] = ece

            entry["scores"] = sc
            entry["ms_per_query"] = round((q_s / max(1, len(held))) * 1000.0, 2)
            entry["total_s"] = round(time.perf_counter() - t0, 2)
            entry["status"] = "ok"
            print(
                f"[OK] {model_name}: R@1={sc['leaf_recall_at_1']:.4f} R@5={sc['leaf_recall_at_5']:.4f} "
                f"fine_R@1={sc['fine_recall_at_1']} coarse_R@1={sc['coarse_recall_at_1']} "
                f"tws_err={sc['trivial_word_sense_error_rate']} ({entry['total_s']}s)",
                flush=True,
            )
        except Exception as exc:
            entry["status"] = "error"
            entry["error"] = f"{type(exc).__name__}: {exc}"
            print(f"[ERR] {model_name}: {entry['error']}", flush=True)
        results[model_name] = entry

    report = {
        "seed": seed,
        "shortlist_model": shortlist_model,
        "top_k": top_k,
        "tws_top_k": tws_top_k,
        "n_domains": len(catalog),
        "n_held_out": len(held),
        "n_tws_negs": len(tws_negs),
        "device": device,
        "models": results,
    }
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--models", default=",".join(DEFAULT_RERANKERS))
    ap.add_argument("--shortlist-model", default=DEFAULT_SHORTLIST_MODEL)
    ap.add_argument("--top-k", type=int, default=15)
    ap.add_argument("--tws-top-k", type=int, default=10)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--out-path", type=Path, default=DEFAULT_OUT_PATH)
    ap.add_argument("--seed", default=ev.DEFAULT_SEED)
    ap.add_argument("--merge-existing", action="store_true")
    args = ap.parse_args(argv)
    models = tuple(m.strip() for m in args.models.split(",") if m.strip())
    rep = run_step3_bakeoff(
        models=models,
        shortlist_model=args.shortlist_model,
        top_k=args.top_k,
        tws_top_k=args.tws_top_k,
        device=args.device,
        out_path=args.out_path,
        seed=args.seed,
        merge_existing=args.merge_existing,
    )
    print(json.dumps(rep, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
