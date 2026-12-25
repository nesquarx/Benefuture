"""LI.146 cloud engine: the extractor's Step 1 (acts) and Step 3 (domain selection) on any Linux CPU, through llama.cpp.

`SharedMLXEngine` needs Apple silicon. This engine serves the same two calls (`step1_backend`, `step3_backend`) with the same
model family (Qwen3-4B, as a Q4_K_M GGUF instead of MLX 4-bit), the same prompts, grammar-constrained JSON built from the same
schemas, thinking off, and greedy decoding, so GitHub runners and cloud sessions can run and score the pipeline.

Results are comparable to the Mac run, not identical to it: the quantisation and the kernels differ. Scores from the two are
reported with the backend named (`backend` in the run summary), never mixed in one comparison.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Callable

DEFAULT_GGUF_REPO = "Qwen/Qwen3-4B-GGUF"
DEFAULT_GGUF_FILE = "Qwen3-4B-Q4_K_M.gguf"
DEFAULT_N_CTX = 8192


def qwen3_prompt(system: str, user: str) -> str:
    """Qwen3's chat template with thinking off, as `apply_chat_template(..., enable_thinking=False)` renders it."""
    return (
        f"<|im_start|>system\n{system}<|im_end|>\n"
        f"<|im_start|>user\n{user}<|im_end|>\n"
        "<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )


def _default_llama_factory(repo: str, filename: str, model_path: str | None, n_ctx: int, n_threads: int, seed: int) -> Any:
    from llama_cpp import Llama

    common = {"n_ctx": n_ctx, "n_threads": n_threads, "seed": seed, "verbose": False}
    if model_path:
        return Llama(model_path=model_path, **common)
    return Llama.from_pretrained(repo_id=repo, filename=filename, **common)


def _default_grammar_factory(schema_json: str) -> Any:
    from llama_cpp import LlamaGrammar

    return LlamaGrammar.from_json_schema(schema_json, verbose=False)


class LlamaCppEngine:
    """One GGUF model loaded once, serving Step 1 and Step 3 with grammar-constrained JSON (same interface as `SharedMLXEngine`)."""

    backend = "llamacpp"

    def __init__(
        self,
        repo: str = DEFAULT_GGUF_REPO,
        filename: str = DEFAULT_GGUF_FILE,
        *,
        model_path: str | Path | None = None,
        n_ctx: int = DEFAULT_N_CTX,
        n_threads: int | None = None,
        seed: int = 0,
        step1_max_tokens: int = 1200,
        llama_factory: Callable[..., Any] | None = None,
        grammar_factory: Callable[[str], Any] | None = None,
    ) -> None:
        self.model_name = str(model_path) if model_path else f"{repo}/{filename}"
        self.step1_max_tokens = step1_max_tokens
        self._grammar_factory = grammar_factory or _default_grammar_factory
        self._grammars: dict[str, Any] = {}
        t0 = time.time()
        print(f"[LOAD] Loading llama.cpp model {self.model_name}...", flush=True)
        self.llm = (llama_factory or _default_llama_factory)(
            repo, filename, str(model_path) if model_path else None, n_ctx, n_threads or (os.cpu_count() or 4), seed
        )
        print(f"[LOAD] llama.cpp model ready in {time.time() - t0:.1f}s", flush=True)

    def _grammar(self, schema: dict[str, Any]) -> Any:
        # The grammar keeps the schema's property order: the model writes keys in that order (span before agency), so the
        # schema is passed as written; only the cache key is canonical.
        key = json.dumps(schema, sort_keys=True)
        if key not in self._grammars:
            self._grammars[key] = self._grammar_factory(json.dumps(schema))
        return self._grammars[key]

    def complete_full(self, system: str, user: str, max_tokens: int, schema: dict[str, Any] | None = None) -> tuple[str, str]:
        out = self.llm.create_completion(
            prompt=qwen3_prompt(system, user),
            max_tokens=max_tokens,
            temperature=0.0,
            top_k=1,
            grammar=self._grammar(schema) if schema is not None else None,
            stop=["<|im_end|>"],
        )
        choice = out["choices"][0]
        return str(choice["text"]), str(choice.get("finish_reason") or "")

    def complete(self, system: str, user: str, max_tokens: int, schema: dict[str, Any] | None = None) -> str:
        return self.complete_full(system, user, max_tokens, schema)[0]

    def step1_backend(self, user_prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        """Acts as JSON. Output cut off by the token budget is retried once with twice the budget, loudly."""
        from lifeimage import li146_step1_parse as step1

        text, finish = self.complete_full(step1.STEP1_SYSTEM_PROMPT, user_prompt, self.step1_max_tokens, schema)
        if finish == "length":
            print(f"[DEGRADED] step1: output reached {self.step1_max_tokens} tokens; retrying with {2 * self.step1_max_tokens}", flush=True)
            text, finish = self.complete_full(step1.STEP1_SYSTEM_PROMPT, user_prompt, 2 * self.step1_max_tokens, schema)
        return step1._extract_json_obj(text)

    def step3_backend(self, system: str, user: str, max_tokens: int = 220, *, schema: dict[str, Any] | None = None) -> str:
        return self.complete(system, user, max_tokens, schema)


def mlx_available() -> bool:
    try:
        import mlx.core  # noqa: F401
        import mlx_lm  # noqa: F401
    except Exception:
        return False
    return True


def resolve_backend(requested: str = "auto") -> str:
    """'auto' picks MLX where it imports (a Mac) and llama.cpp elsewhere."""
    if requested not in ("auto", "mlx", "llamacpp"):
        raise ValueError(f"unknown backend {requested!r}: use auto, mlx or llamacpp")
    if requested == "auto":
        return "mlx" if mlx_available() else "llamacpp"
    return requested
