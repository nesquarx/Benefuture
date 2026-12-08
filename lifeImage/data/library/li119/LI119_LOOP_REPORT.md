# LI.119 Local Recursive Loop & Embedding Reference Report

**Branch:** `wip/li119-local-loop` (from `origin/claude/inspiring-cannon-uxvdxq` `bee0463f`)  
**Date:** 2026-12-08  
**Scope:** Local side of `LI.119` (`origin/main` `4075a1be`, `d0099489`, `7babb1ff`): recursive event-domain expansion with `"hydrogen"` subagents (`flash_lite`), strict blind `blind.v12` extraction (`notes` and `intended_domains` hidden from the extractor), field-balance tracking, and Gemini embedding reference tooling + manifests.

---

## 1. Per-Round Metrics (Round 1 -> Round 2 Recursion)

| Metric | Round 1 | Round 2 (Targeted Lacking Domains) | Combined (R1 + R2) |
|---|---:|---:|---:|
| Events kept | 12 (`li119.r1.01`–`li119.r1.12`) | 10 (`li119.r2.01`–`li119.r2.10`) | **22** |
| `blind.v12` validator (`validate_answers`) | 12/12 valid (`0` errors) | 10/10 valid (`0` errors) | **22/22 valid (`0` errors)** |
| Blind non-`unknown` phrases | 216 | 200 | **416** |
| Phrases matching existing card (`Jaccard >= 0.45`) | 41 | 37 | **78** |
| Novel domain candidate phrases (`Jaccard < 0.45`) | 175 | 163 | **338** |
| Coarse domains touched (`seed_v3`, out of 247) | 24 | +10 | **34** |
| Lacking coarse domains remaining | 223 | — | **213** |
| Max first-domain coarse sector share (`<= 25%` gate) | 16.67% (`0.1667`) | 20.00% (`0.2000`) | **13.64% (`0.1364`)** |
| Coarse sectors `> 25%` | 0 | 0 | **0** |

### Information-Hiding & Isolation Guarantees
- `lifeImage/data/library/li119/blind_v12_r1_r2_batch.jsonl` was built via `two_pass.build_blind_batches(..., variants=1, max_tasks=30, prompt_version=12, model="hydrogen-flash-lite")` using only `{id, statement, focus}`.
- Verified `0` occurrences of `"notes"` or `"intended_domains"` anywhere in the blind prompt batch.
- Neither the synthetic event generator subagents nor the blind extractor subagents accessed `lifeImage/data/gold/` or `lifeimage/label_match.py`.

---

## 2. Field Balance & Remaining Gaps After Round 2

First-domain coarse sector counts across all 22 events (`r1_r2_gap_analysis.json`):

- `s.family`: 3 (13.64%)
- `s.public`: 2, `s.mobility`: 2, `s.self_care`: 2, `s.home`: 2, `s.leisure`: 2, `s.nature`: 2 (9.09% each)
- `s.consumption`: 1, `s.meaning`: 1, `s.harm`: 1, `s.technology`: 1, `s.social`: 1, `s.work`: 1, `s.learning`: 1 (4.55% each)
- **Uncovered first-domain sectors (2 / 16):** `s.science`, `s.transitions` (citizen ecology survey `c.ecology_science` in `li119.r2.04` sits upstream under `s.nature`, leaving `s.science` and `s.transitions` for Round 3).
- **Lacking coarse domains:** `213` of `247` coarse domains remain uncovered across these 22 events.

Sample novel candidate phrases surfaced by `blind.v12` (`Jaccard < 0.45` against existing `seed_v3` + `fine_v1` labels/aliases):
- `li119.r1.01`: `price comparison` (`form`, closest `f.comparison_shopping` at `0.33`), `smartphone charger` (`content`), `checkout completed` (`outcome`)
- `li119.r2.01`: `hosting` (`form`, closest `c.hospitality_hosting` at `0.33`), `homemade pastries` (`content`), `coffee` (`content`)

---

## 3. Deliverables on `wip/li119-local-loop`

1. `lifeImage/tools/embed_gemini_reference.py` — Zero-dependency Python CLI (`urllib.request` -> Gemini REST `v1beta/models/{model}:batchEmbedContents`, default `gemini-embedding-001`, `--task-type SEMANTIC_SIMILARITY`, `--batch-size 100`) reading `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) and writing `{id, vector, model}` JSONL files.
2. `lifeImage/data/library/li119/events_r1_r2_2026-12-08.jsonl` — 22 synthetic events carrying `{id, statement, focus, notes, intended_domains}` across survey/statistic/estimate prevalence notes.
3. `lifeImage/data/library/li119/blind_v12_r1_r2_batch.jsonl` — Header + 22 `blind.v12` tasks with `notes` and `intended_domains` stripped.
4. `lifeImage/data/library/li119/blind_v12_r1_r2_answers.jsonl` — 22 validated `blind.v12` answers (`validate.validate_answers == []`).
5. `lifeImage/data/library/li119/domain_cards_embed_input_v1.jsonl` — All **1,897** domain cards (`16` sectors + `247` coarse from `seed_v3.jsonl`, `1,634` fine from `fine_v1.jsonl`) formatted as `{"id", "level", "label", "text"}` for embedding generation.
6. `lifeImage/data/library/li119/r1_r2_gap_analysis.json` — Combined Round 1 + Round 2 coverage, sector share, and candidate phrase summary.

---

## 4. Neural Embedding Reference Status (Blocker)

Live Gemini vector generation did **not** run in this environment because neither `GEMINI_API_KEY` / `GOOGLE_API_KEY` nor `google.genai` is configured locally (`embed_gemini_reference.py` exits with code `2` and diagnostic guidance when run without an API key). Once `GEMINI_API_KEY` is exported (or the Gemini API plugin is configured), generate both JSONL vector files directly with:

```bash
python3 tools/embed_gemini_reference.py \
  --events data/library/li119/events_r1_r2_2026-12-08.jsonl \
  --cards data/library/li119/domain_cards_embed_input_v1.jsonl \
  --out-dir data/library/li119/embeddings
```
