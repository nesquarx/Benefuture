#!/usr/bin/env python3
"""LI.146: draw the tuning (`dev`) and sealed (`test`) paragraphs from the cached biographies: one paragraph per person, training people for dev and held-out people for test."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHES = {"wikipedia": "data/library/li144/wiki_cache", "bios": "data/library/li144/mundane_cache"}
WORDS = (40, 150)


def _h(*key) -> str:
    return hashlib.sha256("|".join(map(str, key)).encode()).hexdigest()


def draw(people: list[dict], n: int) -> tuple[list[dict], list[dict]]:
    out = []
    for split in ("train", "held_out"):
        by_source = []
        for source in sorted(CACHES):
            rows = []
            for p in sorted((p for p in people if p["split"] == split and p["source"] == source), key=lambda p: _h(p["slug"])):
                fit = [x for x in p["paragraphs"] if WORDS[0] <= len(x["text"].split()) <= WORDS[1]]
                if fit:
                    x = min(fit, key=lambda x: _h(p["slug"], x["index"]))
                    rows.append({"id": f"li146.{p['slug']}.{x['index']}", "person": p["slug"], "focus": p["title"], "source": source, "url": p.get("revision_url") or p.get("url"),
                                 "licence": p.get("source_license") or "CC BY-SA 4.0", "text": x["text"]})
            by_source.append(rows[: n // len(CACHES)])
        out.append([r for pair in zip(*by_source) for r in pair])  # interleaved: any prefix is balanced
    return out[0], out[1]


def main() -> None:
    people = [dict(json.loads(f.read_text(encoding="utf-8")), source=source, slug=f.stem) for source, d in CACHES.items() for f in sorted((ROOT / d).glob("*.json"))]
    for name, rows in zip(("dev", "test"), draw(people, 50)):
        (ROOT / f"data/library/li146/paragraphs_{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(name, len(rows))


if __name__ == "__main__":
    main()
