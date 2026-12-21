"""Reproducible seeded Wikipedia biography-paragraph getter for LI.144 testing & training."""
from __future__ import annotations

import argparse
import json
import random
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LIST_PATH = ROOT / "data/library/li144/wikipedia_biographies.jsonl"
DEFAULT_CACHE_DIR = ROOT / "data/library/li144/wiki_cache"


def _slugify(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") or "bio"


def load_biography_list(list_path: Path = DEFAULT_LIST_PATH) -> list[dict[str, Any]]:
    path = Path(list_path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def get_random_paragraph(
    seed: int | str,
    *,
    split: str = "held_out",
    root: Path = ROOT,
    list_path: Path | None = None,
    cache_dir: Path | None = None,
    min_chars: int = 80,
    require_citation: bool = False,
) -> dict[str, Any]:
    """Deterministically draw one cached biography paragraph for `seed` from the pinned-revision corpus."""
    if split not in ("train", "held_out", "all"):
        raise ValueError(f"split must be 'train', 'held_out', or 'all', got {split!r}")
    lp = Path(list_path) if list_path is not None else (Path(root) / "data/library/li144/wikipedia_biographies.jsonl")
    cd = Path(cache_dir) if cache_dir is not None else (Path(root) / "data/library/li144/wiki_cache")

    entries = load_biography_list(lp)
    candidates: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for entry in entries:
        if split != "all" and entry.get("split") != split:
            continue
        cache_p = cd / f"{_slugify(str(entry['title']))}.json"
        if not cache_p.exists():
            continue
        doc = json.loads(cache_p.read_text(encoding="utf-8"))
        paras = [
            p for p in (doc.get("paragraphs") or [])
            if len(str(p.get("text") or "")) >= int(min_chars)
            and (not require_citation or bool(p.get("has_citation")))
        ]
        if paras:
            candidates.append((entry, doc))

    if not candidates:
        raise FileNotFoundError(
            f"No cached pinned Wikipedia biographies found for split={split!r} in {cd}. "
            f"Run tools/fetch_li144_biographies.py on host first."
        )

    rng = random.Random(str(seed))
    entry, doc = rng.choice(candidates)
    paras = [
        p for p in (doc.get("paragraphs") or [])
        if len(str(p.get("text") or "")) >= int(min_chars)
        and (not require_citation or bool(p.get("has_citation")))
    ]
    para = rng.choice(paras)
    has_cite = bool(para.get("has_citation"))
    return {
        "seed": seed,
        "split": entry.get("split"),
        "title": doc.get("title") or entry.get("title"),
        "pageid": doc.get("pageid") or entry.get("pageid"),
        "revid": doc.get("revid") or entry.get("revid"),
        "url": doc.get("url") or entry.get("url"),
        "revision_url": doc.get("revision_url") or doc.get("url") or entry.get("url"),
        "sector": entry.get("sector"),
        "coarse_domain": entry.get("coarse_domain"),
        "angle_group": entry.get("angle_group"),
        "section": para.get("section"),
        "paragraph_index": para.get("index"),
        "text": para.get("text"),
        "has_citation": has_cite,
        "tier": "attested" if has_cite else "claimed",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", required=True)
    ap.add_argument("--split", choices=("train", "held_out", "all"), default="held_out")
    ap.add_argument("--min-chars", type=int, default=80)
    ap.add_argument("--require-citation", action="store_true")
    args = ap.parse_args(argv)
    print(json.dumps(
        get_random_paragraph(
            args.seed,
            split=args.split,
            min_chars=args.min_chars,
            require_citation=args.require_citation,
        ),
        indent=2,
        ensure_ascii=False,
        sort_keys=True,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
