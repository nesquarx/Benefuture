"""LI.146 sense check (category A): a placed form or content domain that sits far from the act's words, by the extractor's own
embedder. A domain is suspect when cosine(span, label + description) is under `MIN_COS` and more than `MAX_RANK` - 1 domains of
the graph sit closer. Introduced mechanism, candidate for removal once the grow guard's model review covers sense."""
from __future__ import annotations

from typing import Any

from lifeimage.governed import governed

MIN_COS = float(governed("li146.sense.min_cos"))
MAX_RANK = int(governed("li146.sense.max_rank"))
SLOTS = ("form", "content")


class SenseScorer:
    def __init__(self, graph: dict[str, Any], *, embedder: Any | None = None, model_name: str | None = None) -> None:
        import numpy as np

        if embedder is None:
            from sentence_transformers import SentenceTransformer

            from lifeimage import li146_extractor as ext

            import torch

            # float32: the checkpoint's bfloat16 is several times slower on CPU and rounds the scores more coarsely
            embedder = SentenceTransformer(model_name or ext.DEFAULT_EMBEDDER, device="cpu",
                                           model_kwargs={"torch_dtype": torch.float32})
        self.embedder = embedder
        nodes = {str(n["id"]): n for n in graph.get("nodes") or [] if isinstance(n, dict) and n.get("id")}
        self.ids = sorted(nodes)
        self.pos = {n: i for i, n in enumerate(self.ids)}
        docs = [f"{nodes[i].get('label') or i}. {nodes[i].get('description') or ''}" for i in self.ids]
        # one text at a time: padding in a batch shifts the last digits, so a score would depend on its neighbours
        self.docs = np.asarray(embedder.encode(docs, normalize_embeddings=True, batch_size=1), dtype=np.float32)
        self._cache: dict[str, Any] = {}

    def _encode(self, spans: list[str]) -> None:
        new = sorted(set(spans) - set(self._cache))
        if new:
            kw = {"prompt_name": "query"} if "query" in (getattr(self.embedder, "prompts", None) or {}) else {}
            for span, vec in zip(new, self.embedder.encode(new, normalize_embeddings=True, batch_size=1, **kw)):
                self._cache[span] = vec

    def prime(self, records: list[dict[str, Any]]) -> None:
        """Encodes every focus span at once."""
        self._encode([str(a.get("span") or "") for r in records for a in r.get("acts") or [] if a.get("actor") == "focus"])

    def flags(self, act: dict[str, Any]) -> list[dict[str, Any]]:
        span = str(act.get("span") or "")
        rels = act.get("relations") or {}
        placed = [(s, d) for s in SLOTS for d in rels.get(s) or [] if d in self.pos and not d.startswith("f.region_")]
        if act.get("actor") != "focus" or not span or not placed:
            return []
        import numpy as np

        self._encode([span])
        scores = self.docs @ np.asarray(self._cache[span], dtype=np.float32)
        out = []
        for slot, dom in dict.fromkeys(placed):
            cos = float(scores[self.pos[dom]])
            rank = int((scores > scores[self.pos[dom]]).sum()) + 1
            if cos < MIN_COS and rank > MAX_RANK:
                out.append({"slot": slot, "domain": dom, "cos": round(cos, 4), "rank": rank})
        return out


def try_scorer(graph: dict[str, Any]) -> SenseScorer | None:
    """The scorer, or None with a loud note when the embedder is not available (the check is then skipped, not passed)."""
    try:
        return SenseScorer(graph)
    except Exception as exc:  # no sentence_transformers or no model on this machine
        print(f"[DEGRADED] li146 sense check skipped: {type(exc).__name__}: {exc}", flush=True)
        return None
