#!/usr/bin/env python3
"""Generate Gemini embedding reference vectors ({id, vector, model} JSONL) for LI.119 events and domain cards.

Uses stdlib urllib against the Gemini Developer API REST endpoint (`:batchEmbedContents`) so it needs
no third-party SDK, only `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) in the environment.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_MODEL = "gemini-embedding-001"
API_BASE = "https://generativelanguage.googleapis.com/v1beta"


def _normalize_model(model: str) -> str:
    model = model.strip()
    return model if model.startswith("models/") else f"models/{model}"


def _event_text(rec: dict) -> str:
    focus = rec.get("focus") or ""
    stmt = rec.get("statement") or rec.get("text") or ""
    return f"Focus: {focus}\nStatement: {stmt}".strip() if focus else str(stmt).strip()


def _card_text(rec: dict) -> str:
    if rec.get("text"):
        return str(rec["text"]).strip()
    label = rec.get("label") or ""
    desc = rec.get("description") or ""
    return f"{label}: {desc}".strip(": ").strip()


def _load_records(path: Path, kind: str) -> list[tuple[str, str]]:
    rows = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        rec = json.loads(raw)
        rid = str(rec["id"])
        txt = _event_text(rec) if kind == "events" else _card_text(rec)
        if not txt:
            raise ValueError(f"{path}: empty embedding text for id={rid}")
        rows.append((rid, txt))
    return rows


def batch_embed(
    items: list[tuple[str, str]],
    *,
    api_key: str,
    model: str = DEFAULT_MODEL,
    task_type: str = "SEMANTIC_SIMILARITY",
    batch_size: int = 100,
) -> list[dict]:
    """Call Gemini REST `:batchEmbedContents` and return `[{id, vector, model}, ...]`."""
    full_model = _normalize_model(model)
    short_model = full_model.split("/", 1)[1]
    url = f"{API_BASE}/{full_model}:batchEmbedContents?key={api_key}"
    out: list[dict] = []

    for start in range(0, len(items), batch_size):
        chunk = items[start : start + batch_size]
        payload = {
            "requests": [
                {
                    "model": full_model,
                    "content": {"parts": [{"text": text}]},
                    "taskType": task_type,
                }
                for _, text in chunk
            ]
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Gemini API HTTP {exc.code}: {body[:500]}") from exc
        embeddings = data.get("embeddings") or []
        if len(embeddings) != len(chunk):
            raise RuntimeError(
                f"Expected {len(chunk)} embeddings from Gemini API, got {len(embeddings)}"
            )
        for (rid, _), emb in zip(chunk, embeddings):
            out.append({"id": rid, "vector": emb["values"], "model": short_model})
    return out


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", type=Path, help="Input events JSONL ({id, statement, focus, ...})")
    parser.add_argument("--cards", type=Path, help="Input domain cards JSONL ({id, label/text, ...})")
    parser.add_argument("--out-dir", type=Path, required=True, help="Directory for output JSONL embeddings")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Gemini embedding model (default: {DEFAULT_MODEL})")
    parser.add_argument(
        "--task-type",
        default="SEMANTIC_SIMILARITY",
        help="Gemini EmbedContent taskType (default: SEMANTIC_SIMILARITY)",
    )
    parser.add_argument("--batch-size", type=int, default=100, help="Requests per :batchEmbedContents call (max 100)")
    args = parser.parse_args(argv)

    if not args.events and not args.cards:
        parser.error("Provide at least one of --events or --cards")

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        print(
            "ERROR: Missing GEMINI_API_KEY (or GOOGLE_API_KEY) environment variable.\n"
            "Set GEMINI_API_KEY in your shell or configure the Gemini API plugin "
            "(antigravity-plugins-official/plugin/gemini-api) and re-run.",
            file=sys.stderr,
        )
        return 2

    if args.events:
        ev_items = _load_records(args.events, "events")
        ev_vecs = batch_embed(
            ev_items,
            api_key=api_key,
            model=args.model,
            task_type=args.task_type,
            batch_size=args.batch_size,
        )
        out_ev = args.out_dir / "events_embeddings.jsonl"
        _write_jsonl(out_ev, ev_vecs)
        print(f"Wrote {len(ev_vecs)} event embeddings -> {out_ev}")

    if args.cards:
        card_items = _load_records(args.cards, "cards")
        card_vecs = batch_embed(
            card_items,
            api_key=api_key,
            model=args.model,
            task_type=args.task_type,
            batch_size=args.batch_size,
        )
        out_cards = args.out_dir / "domain_cards_embeddings.jsonl"
        _write_jsonl(out_cards, card_vecs)
        print(f"Wrote {len(card_vecs)} domain card embeddings -> {out_cards}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
