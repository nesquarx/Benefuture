#!/usr/bin/env python3
"""LI.146 end-to-end neurosymbolic extractor: Pre-step + Step 1 Parse + Step 2 Shortlist + Step 3 Selector.

Combines:
- Pre-step (`li146_prestep`): verbatim sentences, PERSON/ORG spans, focus coreference.
- Step 1 (`li146_step1_parse`): local MLX small model (`mlx-community/Qwen3-4B-4bit`) with Outlines
  grammar-constrained JSON producing verbatim acts with actor/status/agency/life_stage/confidence.
- Step 2 (`GraniteShortlister`): `ibm-granite/granite-embedding-english-r2` cosine similarity +
  `rapidfuzz` lexical bonus over the cleaned domain graph.
- Step 3 (`step3_backend`): same loaded local MLX model (`enable_thinking=False`) selecting
  `(relations, domain_weights, domain_confidences, outcome_strength, no_leaf_fits, new_domains)`
  from ONLY the act and its top-K domain shortlist (never tuning paragraphs or gold labels).

Heavy ML libraries (`mlx_lm`, `outlines`, `sentence_transformers`, `rapidfuzz`) are lazy-imported
so CI remains green with zero model downloads.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

from lifeimage import li146_score
from lifeimage import li146_fault_checks as fault_checks
from lifeimage import li146_sense
from lifeimage import li146_step1_parse as step1

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GRAPH_PATH = ROOT / "data/library/li146/bf_domain_graph_v1_clean.json"
DEFAULT_FALLBACK_GRAPH = ROOT / "data/library/local_loop/bf_domain_graph_v1.json"
DEFAULT_ID_MAP_PATH = ROOT / "data/library/li146/domain_id_map.json"
DEFAULT_MODEL = step1.DEFAULT_MODEL
DEFAULT_EMBEDDER = "ibm-granite/granite-embedding-english-r2"
DEFAULT_CACHE_DIR = ROOT / "data/library/li144/emb_cache"
RELATIONS = ("form", "content", "outcome", "setting")

guard_not_sealed_test = step1.guard_not_sealed_test

_THINK_RX = re.compile(r"<think>.*?</think>", re.S | re.I)

_REL_CAPS: dict[str, int] = {"form": 1, "content": 2, "outcome": 1, "setting": 1}

_STEP3_SYSTEM_PROMPT = (
    "You assign domain candidate indices (`idx`) and relation roles to a single extracted life/work act using ONLY the numbered `candidates` list.\n"
    "Return strictly valid JSON with keys:\n"
    '{"form":[],"content":[],"outcome":[],"setting":[],"weight":0.8,"confidence":0.8,"outcome_strength":null,"no_leaf_fits":false}\n'
    "Rules:\n"
    "- Every entry MUST be an integer `idx` from `candidates`. Limits: form<=1, content<=2, outcome<=1, setting<=1.\n"
    "- `form`: the single kind of act (e.g. studying, teaching, working, writing, performing). Never put a topic or venue in `form`.\n"
    "- `content`: the subject, topic, or field involved (1-2 tightest matches).\n"
    "- `outcome`: ONLY when `outcome_text` is non-empty and states an actual change (degree/cert -> outcome_strength='strong'; "
    "classification/conversion/honour/naming -> outcome_strength='weak'). If `outcome_text` is empty, leave `outcome` empty and `outcome_strength` null.\n"
    "- `setting`: an explicitly stated venue/setting only.\n"
    "- Honours/namings (e.g. a street or prize named after someone) confer no skill: leave `form`/`content` empty.\n"
    "- Examples (illustrative format only):\n"
    '  * "taught organic chemistry at a community college" (outcome_text="") -> 1 form (Teaching), 1 content (Organic chemistry), 0 outcome, 0-1 setting.\n'
    '  * "earned a nursing license" (outcome_text="earned a nursing license") -> 1 form (Nursing studies), 0-1 content, 0 outcome, outcome_strength="strong": '
    'degrees, licences, certificates and test scores are credentials, attached by code from the credential bank, never chosen as domains.\n'
    '  * "had a fellowship named in her honour" (outcome_text="fellowship named in her honour") -> 0 form, 0 content, 1 outcome (if honours fits), outcome_strength="weak".\n'
    "- Prefer the most specific `f.` fine domain that fits. If only a broad `c.` domain fits, set `no_leaf_fits`: true. Empty is better than a loose guess."
)


def build_step3_index_schema(top_k: int = 15) -> dict[str, Any]:
    """Static Outlines JSON schema forcing Step 3 to pick integer candidate indices (`0..top_k-1`)."""
    def _arr(max_items: int) -> dict[str, Any]:
        return {
            "type": "array",
            "items": {"type": "integer", "minimum": 0, "maximum": max(0, top_k - 1)},
            "maxItems": max_items,
        }

    return {
        "type": "object",
        "properties": {
            "form": _arr(_REL_CAPS["form"]),
            "content": _arr(_REL_CAPS["content"]),
            "outcome": _arr(_REL_CAPS["outcome"]),
            "setting": _arr(_REL_CAPS["setting"]),
            "weight": {"type": "number", "minimum": 0.1, "maximum": 1.0},
            "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
            "outcome_strength": {"enum": ["strong", "weak", None]},
            "no_leaf_fits": {"type": "boolean"},
        },
        "required": ["form", "content", "outcome", "setting", "weight", "confidence", "outcome_strength", "no_leaf_fits"],
        "additionalProperties": False,
    }


def resolve_index_selection(raw: dict[str, Any], candidates: list[dict[str, Any]], *, max_per_rel: int | None = None) -> dict[str, Any]:
    """Convert index-based Step 3 output into ID-based format expected by `verify_step3_selection`.

    Backward-compatible: if `raw` already has a `relations` dict, returns it unchanged.
    """
    if isinstance(raw.get("relations"), dict):
        return raw
    w = _clamp(raw.get("weight"), 0.1, 1.0, 0.8)
    c = _clamp(raw.get("confidence"), 0.0, 1.0, 0.75)
    rels: dict[str, list[str]] = {r: [] for r in RELATIONS}
    weights: dict[str, float] = {}
    confs: dict[str, float] = {}
    n = len(candidates)
    for r in RELATIONS:
        vals = raw.get(r)
        if not isinstance(vals, list):
            continue
        cap = max_per_rel if max_per_rel is not None else _REL_CAPS[r]
        seen: set[str] = set()
        for item in vals:
            if not isinstance(item, int) or isinstance(item, bool):
                continue
            if 0 <= item < n:
                did = str(candidates[item]["id"])
                if did not in seen:
                    rels[r].append(did)
                    seen.add(did)
                    weights.setdefault(did, w)
                    confs.setdefault(did, c)
            if len(rels[r]) >= cap:
                break
    return {
        "relations": rels,
        "domain_weights": weights,
        "domain_confidences": confs,
        "outcome_strength": raw.get("outcome_strength"),
        "no_leaf_fits": bool(raw.get("no_leaf_fits", False)),
        "new_domains": raw.get("new_domains") if isinstance(raw.get("new_domains"), list) else [],
    }


class CrossEncoderReranker:
    """Optional CPU cross-encoder reranker narrowing Granite's shortlist to the top-K candidates."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-reranker-v2-m3",
        *,
        scorer: Callable[[list[tuple[str, str]]], list[float]] | None = None,
    ) -> None:
        self.model_name = model_name
        if scorer is None:
            from sentence_transformers import CrossEncoder

            t0 = time.time()
            print(f"[LOAD] Loading reranker {model_name}...", flush=True)
            ce = CrossEncoder(model_name, device="cpu")
            scorer = lambda pairs: [float(x) for x in ce.predict(pairs, show_progress_bar=False)]
            print(f"[LOAD] Reranker ready in {time.time() - t0:.1f}s", flush=True)
        self._scorer = scorer

    def rerank(self, query: str, candidates: list[dict[str, Any]], top_k: int = 15) -> list[dict[str, Any]]:
        if not candidates:
            return []
        pairs = [
            (query, f"{c.get('label') or ''}. {c.get('description') or ''}".strip())
            for c in candidates
        ]
        scores = self._scorer(pairs)
        ranked = sorted(
            zip(scores, candidates),
            key=lambda x: (-float(x[0]), str(x[1].get("id") or "")),
        )
        return [
            {**c, "rerank_score": round(float(sc), 4)}
            for sc, c in ranked[:top_k]
        ]


def enclosing_sentence_for_span(paragraph: str, span: str) -> str:
    """Return the verbatim enclosing sentence containing `span` (fallback: `span`)."""
    p = str(paragraph or "").strip()
    sp = str(span or "").strip()
    if not p or not sp:
        return sp
    from lifeimage import li146_prestep

    sp_low = sp.lower()
    for sent in li146_prestep.split_sentences(p):
        st = str(sent.get("text") or "").strip()
        if sp_low in st.lower():
            return st
    return sp


def _clamp(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        x = float(val)
    except Exception:
        return default
    if math.isnan(x) or math.isinf(x):
        return default
    return round(max(lo, min(hi, x)), 3)


def _alias_text(a: Any) -> str:
    return str(a.get("text") if isinstance(a, dict) else a).strip()


def _extract_json_obj(text: str) -> dict[str, Any]:
    cleaned = _THINK_RX.sub("", str(text or "")).strip()
    return step1._extract_json_obj(cleaned)


class GraniteShortlister:
    """Bi-encoder + lexical token_set_ratio domain shortlister over a domain graph."""

    def __init__(
        self,
        graph: dict[str, Any],
        *,
        model_name: str = DEFAULT_EMBEDDER,
        lex_weight: float = 0.12,
        embedder: Any | None = None,
        cache_dir: Path | None = None,
    ) -> None:
        import hashlib

        self.model_name = model_name
        self.lex_weight = lex_weight
        nodes = [n for n in (graph.get("nodes") or []) if isinstance(n, dict) and n.get("id")]
        self.nodes_by_id = {str(n["id"]): n for n in nodes}
        self.ids = sorted(self.nodes_by_id)
        self.parents_by_id: dict[str, list[str]] = defaultdict(list)
        for e in graph.get("edges") or []:
            if e.get("rel") == "upstream" and e.get("source") and e.get("target"):
                src, dst = str(e["source"]), str(e["target"])
                if dst in self.nodes_by_id:
                    plbl = str(self.nodes_by_id[dst].get("label") or dst).strip()
                    if plbl and plbl not in self.parents_by_id[src]:
                        self.parents_by_id[src].append(plbl)

        self.lex_texts: list[str] = []
        docs: list[str] = []
        for nid in self.ids:
            n = self.nodes_by_id[nid]
            lbl = str(n.get("label") or nid).strip()
            als = ", ".join(_alias_text(a) for a in (n.get("aliases") or [])[:6] if _alias_text(a))
            desc = str(n.get("description") or "")[:240].strip()
            self.lex_texts.append(f"{lbl} {als}".lower().strip())
            docs.append(". ".join(filter(None, [lbl, als, desc])))

        if embedder is None and cache_dir is None:
            cache_dir = DEFAULT_CACHE_DIR

        cache_file: Path | None = None
        if cache_dir is not None:
            sig = hashlib.sha256(
                (model_name + "\n" + "\n".join(f"{i}\t{d}" for i, d in zip(self.ids, docs))).encode("utf-8")
            ).hexdigest()[:16]
            slug = re.sub(r"[^a-z0-9]+", "_", model_name.lower()).strip("_")
            cache_file = Path(cache_dir) / f"li146_docs_{slug}_{sig}.npz"

        vecs = None
        if cache_file is not None and cache_file.exists():
            import numpy as np

            vecs = np.load(cache_file)["vecs"]
            print(f"[CACHE] Loaded {len(vecs)} domain embeddings from {cache_file.name}", flush=True)

        if embedder is None:
            from sentence_transformers import SentenceTransformer

            t0 = time.time()
            print(f"[LOAD] Loading shortlister embedder {model_name}...", flush=True)
            embedder = SentenceTransformer(model_name, device="cpu")
            if vecs is None:
                print(f"[LOAD] Encoding {len(docs)} domains (first run; will cache)...", flush=True)
                vecs = embedder.encode(docs, normalize_embeddings=True, batch_size=64, show_progress_bar=False)
                if cache_file is not None:
                    import numpy as np

                    cache_file.parent.mkdir(parents=True, exist_ok=True)
                    np.savez_compressed(cache_file, vecs=np.asarray(vecs, dtype=np.float32))
            print(f"[LOAD] Shortlister ready in {time.time() - t0:.1f}s", flush=True)
        elif vecs is None:
            vecs = embedder.encode(docs, normalize_embeddings=True)
            if cache_file is not None:
                import numpy as np

                cache_file.parent.mkdir(parents=True, exist_ok=True)
                np.savez_compressed(cache_file, vecs=np.asarray(vecs, dtype=np.float32))

        self.embedder = embedder
        self.doc_vecs = vecs

    def _dot_scores(self, q_vec: Any) -> list[float]:
        # Works with both numpy arrays and plain Python lists (CI-safe)
        try:
            import numpy as np

            return (np.asarray(self.doc_vecs, dtype=float) @ np.asarray(q_vec, dtype=float)).tolist()
        except Exception:
            return [sum(float(a) * float(b) for a, b in zip(row, q_vec)) for row in self.doc_vecs]

    def _lex_score(self, q_low: str, doc_low: str) -> float:
        if not q_low or not doc_low:
            return 0.0
        try:
            from rapidfuzz import fuzz

            return float(fuzz.token_set_ratio(q_low, doc_low)) / 100.0
        except Exception:
            qs = set(re.findall(r"[a-z0-9]+", q_low))
            ds = set(re.findall(r"[a-z0-9]+", doc_low))
            return len(qs & ds) / max(1, len(qs))

    def shortlist(self, span: str, verb: str = "", top_k: int = 25) -> list[dict[str, Any]]:
        query = span.strip() or verb.strip()
        kw = {"prompt_name": "query"} if "query" in (getattr(self.embedder, "prompts", None) or {}) else {}
        q_vecs = self.embedder.encode([query], normalize_embeddings=True, **kw)
        q_vec = q_vecs[0]
        cos_scores = self._dot_scores(q_vec)
        q_low = query.lower()
        scored: list[tuple[float, str]] = []
        for idx, nid in enumerate(self.ids):
            lex = self._lex_score(q_low, self.lex_texts[idx]) if self.lex_weight > 0 else 0.0
            score = float(cos_scores[idx]) + self.lex_weight * lex
            scored.append((score, nid))
        scored.sort(key=lambda x: (-x[0], x[1]))
        out: list[dict[str, Any]] = []
        for score, nid in scored[:top_k]:
            n = self.nodes_by_id[nid]
            out.append({
                "id": nid,
                "label": str(n.get("label") or nid).strip(),
                "level": str(n.get("level") or ("coarse" if nid.startswith("c.") else "fine")),
                "description": str(n.get("description") or "")[:180].strip(),
                "parents": self.parents_by_id.get(nid, [])[:3],
                "score": round(score, 4),
            })
        return out


class SharedMLXEngine:
    """Loads one local MLX model once and serves both Step 1 (Outlines JSON) and Step 3 (MLX generate).

    Optionally accepts a separate `step3_adapter_path` so Step 1 and Step 3 can use different
    specialized LoRA adapters without retraining a joint compromise adapter.
    """

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        *,
        step1_max_tokens: int = 2400,
        adapter_path: str | Path | None = None,
        step3_adapter_path: str | Path | None = None,
    ) -> None:
        import mlx.core as mx
        import mlx_lm
        import outlines

        self.model_name = model_name
        self.step1_max_tokens = step1_max_tokens
        self.adapter_path = str(adapter_path) if adapter_path else None
        self.step3_adapter_path = str(step3_adapter_path) if step3_adapter_path else None
        self._mx = mx
        self._mlx_lm = mlx_lm
        self._outlines = outlines

        t0 = time.time()
        msg = f"[LOAD] Loading shared MLX model {model_name}" + (f" + adapter {self.adapter_path}" if self.adapter_path else "") + "..."
        print(msg, flush=True)
        if self.adapter_path:
            self.model, self.tokenizer = mlx_lm.load(model_name, adapter_path=self.adapter_path)
        else:
            self.model, self.tokenizer = mlx_lm.load(model_name)
        self.outlines_model = None
        try:
            self.outlines_model = outlines.from_mlxlm(self.model, self.tokenizer)
        except Exception as exc:
            print(f"[WARN] outlines.from_mlxlm unavailable ({exc}); using mlx_lm.generate fallback", flush=True)

        if self.step3_adapter_path and self.step3_adapter_path != self.adapter_path:
            print(f"[LOAD] Loading separate Step 3 MLX model {model_name} + adapter {self.step3_adapter_path}...", flush=True)
            self._step3_model, self._step3_tokenizer = mlx_lm.load(model_name, adapter_path=self.step3_adapter_path)
            self._step3_outlines_model = None
            try:
                self._step3_outlines_model = outlines.from_mlxlm(self._step3_model, self._step3_tokenizer)
            except Exception as exc:
                print(f"[WARN] outlines.from_mlxlm unavailable for Step 3 ({exc}); using mlx_lm.generate fallback", flush=True)
        else:
            self._step3_model = self.model
            self._step3_tokenizer = self.tokenizer
            self._step3_outlines_model = self.outlines_model
        print(f"[LOAD] Shared MLX model ready in {time.time() - t0:.1f}s", flush=True)

    def _format_prompt(self, system: str, user: str, *, tokenizer: Any | None = None) -> str:
        tok = tokenizer if tokenizer is not None else self.tokenizer
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        if hasattr(tok, "apply_chat_template"):
            try:
                return tok.apply_chat_template(
                    messages,
                    tokenize=False,
                    add_generation_prompt=True,
                    enable_thinking=False,
                )
            except TypeError:
                return tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        return f"{system}\n\n{user}\n"

    def step1_backend(self, user_prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        prompt = self._format_prompt(step1.STEP1_SYSTEM_PROMPT, user_prompt)
        if hasattr(self._mx, "reset_peak_memory"):
            self._mx.reset_peak_memory()
        if self.outlines_model is not None:
            try:
                text = self.outlines_model(
                    prompt,
                    output_type=self._outlines.json_schema(schema),
                    max_tokens=self.step1_max_tokens,
                )
                return _extract_json_obj(str(text))
            except Exception as exc:
                print(f"[WARN] outlines constrained decode failed ({exc}); falling back to mlx_lm.generate", flush=True)
        text = self._mlx_lm.generate(self.model, self.tokenizer, prompt=prompt, max_tokens=self.step1_max_tokens, verbose=False)
        return _extract_json_obj(str(text))

    def step3_backend(self, system: str, user: str, max_tokens: int = 220, *, schema: dict[str, Any] | None = None) -> str:
        prompt = self._format_prompt(system, user, tokenizer=self._step3_tokenizer)
        if schema is not None and self._step3_outlines_model is not None:
            try:
                return str(
                    self._step3_outlines_model(
                        prompt,
                        output_type=self._outlines.json_schema(schema),
                        max_tokens=max_tokens,
                    )
                )
            except Exception as exc:
                print(f"[WARN] outlines step3 failed ({exc}); falling back to mlx_lm.generate", flush=True)
        return str(self._mlx_lm.generate(self._step3_model, self._step3_tokenizer, prompt=prompt, max_tokens=max_tokens, verbose=False))


def verify_step3_selection(
    raw: dict[str, Any],
    act: dict[str, Any],
    *,
    valid_ids: set[str],
    id_map: dict[str, str] | None = None,
    review_conf_threshold: float = 0.70,
) -> tuple[dict[str, Any], dict[str, int]]:
    """Validate and normalize a Step 3 domain/relation selection against the domain graph."""
    empty_rels: dict[str, list[str]] = {r: [] for r in RELATIONS}
    stats = {"dropped_invalid_domains": 0, "domains_kept": 0}

    if str(act.get("actor") or "") != "focus":
        return {
            **act,
            "relations": empty_rels,
            "domain_weights": {},
            "domain_confidences": {},
            "outcome_strength": None,
            "no_leaf_fits": False,
            "min_confidence": round(_clamp(act.get("confidence"), 0.0, 1.0, 0.7), 3),
            "needs_review": False,
            "new_domains": [],
        }, stats

    raw_rels = raw.get("relations") if isinstance(raw.get("relations"), dict) else {}
    raw_w = raw.get("domain_weights") if isinstance(raw.get("domain_weights"), dict) else {}
    raw_c = raw.get("domain_confidences") if isinstance(raw.get("domain_confidences"), dict) else {}

    # Index raw weights/confidences through id_map as well
    mapped_w: dict[str, float] = {}
    for k, v in raw_w.items():
        ck = id_map.get(str(k), str(k)) if id_map else str(k)
        mapped_w[ck] = _clamp(v, 0.1, 1.0, 0.75)
    mapped_c: dict[str, float] = {}
    for k, v in raw_c.items():
        ck = id_map.get(str(k), str(k)) if id_map else str(k)
        mapped_c[ck] = _clamp(v, 0.0, 1.0, 0.7)

    clean_rels: dict[str, list[str]] = {r: [] for r in RELATIONS}
    used_ids: list[str] = []
    for r in RELATIONS:
        vals = raw_rels.get(r)
        if not isinstance(vals, list):
            continue
        seen: set[str] = set()
        for d in vals:
            ds = str(d or "").strip()
            if not ds:
                continue
            canon = id_map.get(ds, ds) if id_map else ds
            if canon not in valid_ids:
                stats["dropped_invalid_domains"] += 1
                continue
            if canon not in seen:
                clean_rels[r].append(canon)
                seen.add(canon)
                if canon not in used_ids:
                    used_ids.append(canon)

    # Deterministic guard: if outcome_text is empty, outcome cannot be populated.
    outcome_text = str(act.get("outcome_text") or "").strip()
    outcome_strength = raw.get("outcome_strength")
    if not outcome_text and clean_rels["outcome"]:
        if not clean_rels["form"]:
            clean_rels["form"].append(clean_rels["outcome"][0])
        clean_rels["outcome"] = []
        outcome_strength = None

    # Route geographic f.region_* domains into `setting` (never form/content).
    moved_regions: list[str] = []
    for slot in ("form", "content"):
        kept_slot: list[str] = []
        for d in clean_rels[slot]:
            if d.startswith("f.region_"):
                moved_regions.append(d)
            else:
                kept_slot.append(d)
        clean_rels[slot] = kept_slot
    for rd in moved_regions:
        if rd not in clean_rels["setting"] and not clean_rels["setting"]:
            clean_rels["setting"].append(rd)

    # Strip cross-slot duplicates across form > content > setting (and outcome ∩ setting),
    # preserving legitimate form ∩ outcome and content ∩ outcome when outcome_text is non-empty.
    seen_fcs: set[str] = set()
    for slot in ("form", "content", "setting"):
        deduped = []
        for d in clean_rels[slot]:
            if d not in seen_fcs:
                deduped.append(d)
                seen_fcs.add(d)
        clean_rels[slot] = deduped
    if clean_rels["outcome"] and clean_rels["setting"]:
        out_set = set(clean_rels["outcome"])
        clean_rels["setting"] = [d for d in clean_rels["setting"] if d not in out_set]

    used_ids = []
    for r in RELATIONS:
        for d in clean_rels[r]:
            if d not in used_ids:
                used_ids.append(d)

    weights = {d: mapped_w.get(d, 0.75) for d in used_ids}
    confs = {d: mapped_c.get(d, 0.7) for d in used_ids}
    stats["domains_kept"] = len(used_ids)

    if outcome_strength not in ("strong", "weak"):
        outcome_strength = None
    no_leaf_fits = bool(raw.get("no_leaf_fits", False))

    act_conf = _clamp(act.get("confidence"), 0.0, 1.0, 0.7)
    all_confs = [act_conf] + list(confs.values())
    min_conf = round(min(all_confs), 3)
    needs_review = bool(
        min_conf < review_conf_threshold
        or no_leaf_fits
        or stats["dropped_invalid_domains"] > 0
        or (not used_ids)
    )

    new_doms = []
    for nd in raw.get("new_domains") if isinstance(raw.get("new_domains"), list) else []:
        if isinstance(nd, dict) and str(nd.get("name") or "").strip():
            parents = [
                (id_map.get(str(p), str(p)) if id_map else str(p))
                for p in (nd.get("parents") or [])
                if (id_map.get(str(p), str(p)) if id_map else str(p)) in valid_ids
            ]
            dup = nd.get("duplicate_of")
            if dup is not None:
                dups = id_map.get(str(dup), str(dup)) if id_map else str(dup)
                dup = dups if dups in valid_ids else None
            new_doms.append({
                "name": str(nd["name"]).strip(),
                "description": str(nd.get("description") or "").strip(),
                "parents": parents,
                "duplicate_of": dup,
                "span": str(nd.get("span") or act.get("span") or "").strip(),
            })

    return {
        **act,
        "relations": clean_rels,
        "domain_weights": weights,
        "domain_confidences": confs,
        "outcome_strength": outcome_strength,
        "no_leaf_fits": no_leaf_fits,
        "min_confidence": min_conf,
        "needs_review": needs_review,
        "new_domains": new_doms,
    }, stats


def _format_step3_user(act: dict[str, Any], candidates: list[dict[str, Any]], *, sentence: str = "") -> str:
    payload: dict[str, Any] = {
        "act": {
            "verb": act.get("verb") or "",
            "span": act.get("span") or "",
            "sentence": sentence or act.get("span") or "",
            "status": act.get("status") or "",
            "agency": act.get("agency") or "",
            "outcome_text": act.get("outcome_text") or "",
        },
        "candidates": [
            {
                "idx": idx,
                "label": c["label"],
                "level": c["level"],
                "description": c["description"],
                "parents": c["parents"],
            }
            for idx, c in enumerate(candidates)
        ],
    }
    return "Select candidate `idx` values and relation roles for this focus act:\n" + json.dumps(payload, ensure_ascii=False)


def extract_paragraph(
    para_row: dict[str, Any],
    *,
    graph: dict[str, Any],
    shortlister: Any,
    step1_backend: Callable[[str, dict[str, Any]], dict[str, Any]],
    step3_backend: Callable[..., str],
    id_map: dict[str, str] | None = None,
    use_prestep: bool = True,
    top_k: int = 15,
    reranker: Any | None = None,
    sense: Any | None = None,
    shortlist_k: int = 35,
    attach_credentials: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run full Pre-step + Step 1 + Step 2 + Step 3 extraction on one paragraph.

    Credentials are not domains (LI.146(e)): credential-like nodes never reach the selector's shortlist, and a degree, licence or
    test the act names is attached as `credential` from the LI.102 bank (`li146_credential_attach`)."""
    from lifeimage import li146_credential_attach as attach

    not_domains = attach.credential_context()[0] if attach_credentials else frozenset()
    valid_ids = {str(n["id"]) for n in (graph.get("nodes") or []) if isinstance(n, dict) and n.get("id")}
    para_text = str(para_row.get("text") or "")
    t0 = time.perf_counter()

    parsed, s1_meta = step1.parse_paragraph(
        para_row,
        valid_domain_ids=valid_ids,
        backend_fn=step1_backend,
        use_prestep=use_prestep,
    )

    out_acts: list[dict[str, Any]] = []
    all_new_domains: list[dict[str, Any]] = []
    dropped_inv = 0
    kept_doms = 0
    focus_acts = 0
    t_s3 = 0.0
    step3_schema = build_step3_index_schema(top_k)

    for act in parsed.get("acts") or []:
        if act.get("actor") != "focus":
            norm, st = verify_step3_selection({}, act, valid_ids=valid_ids, id_map=id_map)
            out_acts.append({k: v for k, v in norm.items() if k != "new_domains"})
            continue

        focus_acts += 1
        span = str(act.get("span") or "")
        verb = str(act.get("verb") or "")
        sent = enclosing_sentence_for_span(para_text, span)
        fetch_k = max(top_k, shortlist_k) if reranker is not None else top_k
        cands = shortlister.shortlist(span, verb=verb, top_k=fetch_k + 8 if not_domains else fetch_k)
        if not_domains:
            cands = [c for c in cands if c.get("id") not in not_domains][:fetch_k]
        if reranker is not None and cands:
            cands = reranker.rerank(f"{verb}: {span}" if verb else span, cands, top_k=top_k)
        user_msg = _format_step3_user(act, cands, sentence=sent)
        ts = time.perf_counter()
        try:
            raw_text = step3_backend(_STEP3_SYSTEM_PROMPT, user_msg, 220, schema=step3_schema)
        except TypeError:
            raw_text = step3_backend(_STEP3_SYSTEM_PROMPT, user_msg, 220)
        t_s3 += time.perf_counter() - ts
        raw_obj = resolve_index_selection(_extract_json_obj(raw_text), cands)
        norm, st = verify_step3_selection(raw_obj, act, valid_ids=valid_ids, id_map=id_map)
        if attach_credentials:
            if attach.is_graduate_as_producer(norm):
                norm["agency"] = "beneficiary"
            attach.attach_credential(norm, para_row.get("entity_kind"))
        if sense is not None and sense.flags(norm):
            norm["needs_review"] = True
        dropped_inv += st["dropped_invalid_domains"]
        kept_doms += st["domains_kept"]
        all_new_domains.extend(norm.pop("new_domains", []))
        out_acts.append(norm)

    out_acts = fault_checks.normalise_acts(out_acts, str(para_row.get("focus") or ""), para_text,
                                            fault_checks.graph_parents(graph))
    min_confs = [a["min_confidence"] for a in out_acts if a.get("actor") == "focus"]
    para_min_conf = round(min(min_confs), 3) if min_confs else 1.0
    para_needs_review = any(a.get("needs_review") for a in out_acts) or not focus_acts
    rec = {
        "id": parsed["id"],
        "life_stage": parsed.get("life_stage") or "unspecified",
        "acts": out_acts,
        "new_domains": all_new_domains,
        "min_confidence": para_min_conf,
        "review_status": "needs_review" if para_needs_review else "auto_high_conf",
    }
    rss_mb, mlx_peak_mb = step1._memory_snapshot()
    meta = {
        "id": parsed["id"],
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "step1_s": s1_meta.get("elapsed_s", 0.0),
        "step3_s": round(t_s3, 3),
        "focus_acts": focus_acts,
        "domains_kept": kept_doms,
        "dropped_invalid_domains": dropped_inv,
        "dropped_non_verbatim": s1_meta.get("dropped_non_verbatim", 0),
        "rss_mb": rss_mb,
        "mlx_peak_mb": mlx_peak_mb,
    }
    return rec, meta


def run_extraction_batch(
    input_path: Path,
    out_path: Path,
    *,
    graph_path: Path = DEFAULT_GRAPH_PATH,
    id_map_path: Path | None = DEFAULT_ID_MAP_PATH,
    model_name: str = DEFAULT_MODEL,
    embedder_name: str = DEFAULT_EMBEDDER,
    eval_gold_path: Path | None = None,
    offset: int = 0,
    limit: int | None = None,
    top_k: int = 25,
    reranker_name: str | None = None,
    adapter_path: str | Path | None = None,
    step3_adapter_path: str | Path | None = None,
    resume: bool = True,
    backend: str = "auto",
    gguf_repo: str | None = None,
    gguf_file: str | None = None,
    gguf_path: str | Path | None = None,
    engine_factory: Callable[[], Any] | None = None,
    shortlister_factory: Callable[[dict[str, Any]], Any] | None = None,
) -> dict[str, Any]:
    """Run resumable end-to-end extraction over a JSONL of paragraphs with 60s heartbeats.

    `backend`: 'mlx' (Apple silicon), 'llamacpp' (any Linux CPU: GitHub runners, cloud sessions; `li146_cloud_engine`), or 'auto'."""
    from lifeimage import li146_cloud_engine as cloud

    backend = cloud.resolve_backend(backend)
    if backend == "llamacpp" and (adapter_path or step3_adapter_path):
        raise ValueError("MLX LoRA adapters run only on the mlx backend")
    guard_not_sealed_test(input_path)
    if eval_gold_path is not None:
        guard_not_sealed_test(eval_gold_path)

    if not graph_path.exists():
        graph_path = DEFAULT_FALLBACK_GRAPH
    graph = step1.load_domain_graph(graph_path)
    id_map = json.loads(id_map_path.read_text(encoding="utf-8")) if (id_map_path and id_map_path.exists()) else None

    rows = [json.loads(x) for x in input_path.read_text(encoding="utf-8").splitlines() if x.strip()]
    if offset:
        rows = rows[offset:]
    if limit is not None:
        rows = rows[:limit]

    done_by_id: dict[str, dict[str, Any]] = {}
    if resume and out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("id"):
                done_by_id[str(r["id"])] = r

    pending = [r for r in rows if str(r.get("id") or "") not in done_by_id]
    metas: list[dict[str, Any]] = []
    if pending:
        shortlister = shortlister_factory(graph) if shortlister_factory else GraniteShortlister(graph, model_name=embedder_name)
        reranker = CrossEncoderReranker(reranker_name) if reranker_name else None
        sense = (li146_sense.SenseScorer(graph, embedder=shortlister.embedder)
                 if isinstance(shortlister, GraniteShortlister) else None)
        if engine_factory is not None:
            engine = engine_factory()
        elif backend == "llamacpp":
            engine = cloud.LlamaCppEngine(
                gguf_repo or cloud.DEFAULT_GGUF_REPO, gguf_file or cloud.DEFAULT_GGUF_FILE, model_path=gguf_path
            )
        else:
            engine = SharedMLXEngine(model_name=model_name, adapter_path=adapter_path, step3_adapter_path=step3_adapter_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        t_start = time.time()
        t_hb = t_start
        mode = "a" if (resume and out_path.exists() and done_by_id) else "w"
        with out_path.open(mode, encoding="utf-8") as fh:
            for idx, para in enumerate(pending, 1):
                try:
                    rec, meta = extract_paragraph(
                        para,
                        graph=graph,
                        sense=sense,
                        shortlister=shortlister,
                        step1_backend=engine.step1_backend,
                        step3_backend=engine.step3_backend,
                        id_map=id_map,
                        use_prestep=True,
                        top_k=top_k,
                        reranker=reranker,
                    )
                except (ValueError, KeyError) as exc:  # unparseable model output: record it loudly and go on
                    pid = str(para.get("id") or "")
                    print(f"[DEGRADED] extract: {pid}: {type(exc).__name__}: {exc}; recorded with no acts", flush=True)
                    rec = {"id": pid, "life_stage": "unspecified", "acts": [], "new_domains": [], "min_confidence": 0.0,
                           "review_status": "needs_review", "degraded": {"mechanism": "extract_paragraph", "substitute": "no acts",
                                                                         "reason": f"{type(exc).__name__}: {exc}"[:300]}}
                    meta = {"id": pid, "elapsed_s": 0.0, "rss_mb": 0.0, "mlx_peak_mb": None, "dropped_invalid_domains": 0,
                            "dropped_non_verbatim": 0, "degraded": True}
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
                done_by_id[rec["id"]] = rec
                metas.append(meta)
                now = time.time()
                if (now - t_hb) >= 60.0 or idx == len(pending):
                    elapsed = now - t_start
                    rate = idx / max(elapsed, 1e-6)
                    eta = (len(pending) - idx) / max(rate, 1e-6)
                    print(
                        f"[PROGRESS] extract: {idx}/{len(pending)} ({100.0 * idx / len(pending):.1f}%) "
                        f"elapsed={elapsed:.0f}s eta={eta:.0f}s s/para={elapsed/idx:.1f} "
                        f"peak_rss_mb={max(m['rss_mb'] for m in metas):.0f}",
                        flush=True,
                    )
                    t_hb = now

    ordered = [done_by_id[str(r.get("id") or "")] for r in rows if str(r.get("id") or "") in done_by_id]
    summary: dict[str, Any] = {
        "out": str(out_path),
        "backend": backend,
        "model": (str(gguf_path) if gguf_path else f"{gguf_repo or cloud.DEFAULT_GGUF_REPO}/{gguf_file or cloud.DEFAULT_GGUF_FILE}")
        if backend == "llamacpp" else model_name,
        "graph": str(graph_path.name),
        "paragraphs": len(ordered),
        "newly_processed": len(metas),
        "avg_s_per_para": round(sum(m["elapsed_s"] for m in metas) / max(1, len(metas)), 2) if metas else None,
        "peak_rss_mb": max((m["rss_mb"] for m in metas), default=None),
        "peak_mlx_mb": max((m["mlx_peak_mb"] for m in metas if m.get("mlx_peak_mb") is not None), default=None),
        "dropped_invalid_domains": sum(m["dropped_invalid_domains"] for m in metas),
        "dropped_non_verbatim": sum(m["dropped_non_verbatim"] for m in metas),
        "degraded": sum(1 for r in ordered if r.get("degraded")),
        "auto_high_conf": sum(1 for r in ordered if r.get("review_status") == "auto_high_conf"),
        "needs_review": sum(1 for r in ordered if r.get("review_status") == "needs_review"),
    }
    if eval_gold_path is not None:
        from lifeimage import li146_credential_attach as attach

        gold_rows = [json.loads(x) for x in eval_gold_path.read_text(encoding="utf-8").splitlines() if x.strip()]
        summary["score"] = li146_score.compare(ordered, attach.migrate_rows(gold_rows), graph, id_map=id_map)
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--graph", type=Path, default=DEFAULT_GRAPH_PATH)
    ap.add_argument("--id-map", type=Path, default=DEFAULT_ID_MAP_PATH)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--embedder", default=DEFAULT_EMBEDDER)
    ap.add_argument("--eval-gold", type=Path, default=None)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--top-k", type=int, default=25)
    ap.add_argument("--reranker", default=None, help="Optional CrossEncoder reranker model (e.g. BAAI/bge-reranker-v2-m3)")
    ap.add_argument("--adapter-path", type=Path, default=None, help="Optional MLX LoRA adapter directory (Step 1, and Step 3 unless --step3-adapter-path is set)")
    ap.add_argument("--step3-adapter-path", type=Path, default=None, help="Optional separate MLX LoRA adapter directory for Step 3 selection")
    ap.add_argument("--no-resume", action="store_true")
    ap.add_argument("--backend", default="auto", choices=["auto", "mlx", "llamacpp"],
                    help="mlx on Apple silicon; llamacpp on any Linux CPU (GitHub runners, cloud sessions); auto picks")
    ap.add_argument("--gguf-repo", default=None, help="Hugging Face repo of the GGUF model (llamacpp backend)")
    ap.add_argument("--gguf-file", default=None, help="GGUF file in that repo (llamacpp backend)")
    ap.add_argument("--gguf-path", type=Path, default=None, help="Local GGUF file instead of a download (llamacpp backend)")
    args = ap.parse_args(argv)

    reranker_arg = None if (not args.reranker or str(args.reranker).lower() == "none") else args.reranker
    summary = run_extraction_batch(
        args.input,
        args.out,
        graph_path=args.graph,
        id_map_path=args.id_map,
        model_name=args.model,
        embedder_name=args.embedder,
        eval_gold_path=args.eval_gold,
        offset=args.offset,
        limit=args.limit,
        top_k=args.top_k,
        reranker_name=reranker_arg,
        adapter_path=args.adapter_path,
        step3_adapter_path=args.step3_adapter_path,
        resume=not args.no_resume,
        backend=args.backend,
        gguf_repo=args.gguf_repo,
        gguf_file=args.gguf_file,
        gguf_path=args.gguf_path,
    )
    print(json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
