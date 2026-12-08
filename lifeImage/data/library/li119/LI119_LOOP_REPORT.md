# LI.119 Local Recursive Loop & `det_extract` vs Blind LLM Reference Report

**Branch:** `wip/li119-local-loop` (merged with `origin/claude/inspiring-cannon-uxvdxq` `32610877`)  
**Date:** 2026-12-08  
**Scope:** Local side of `LI.119` (`origin/main` `4075a1be`, `d0099489`, `7babb1ff`, plus author ruling `151a755c`): staged recursive event-domain expansion (`Round 1 -> Round 2 -> Round 3`, `54` synthetic events across all `16/16` coarse sectors), strict blind `blind.v12` extraction (`notes` and `intended_domains` hidden), direct blind `flash_lite` coarse semantic reference (`54/54`), and head-to-head evaluation against Cloud's deterministic extractor (`lifeimage/det_extract.py`).

> **Vector embeddings status:** Deferred per author ruling (`151a755c`: *"Don't use vector embedding right now, the vectors are for later"*). `tools/embed_gemini_reference.py` and `domain_cards_embed_input_v1.jsonl` (`1,897` cards) remain committed and untouched for future use. Instead of API vector embeddings, Round 3 + blind coarse semantic reference were orchestrated locally via `run_workflow` (`flash_lite` subagents).

---

## 1. Per-Round Recursive Expansion Metrics (`R1 -> R2 -> R3`, 54 Events)

| Metric | Round 1 | Round 2 (Lacking) | Round 3 (All 16 Sectors) | Combined (`R1–R3`) |
|---|---:|---:|---:|---:|
| Events kept | 12 (`r1.01`–`r1.12`) | 10 (`r2.01`–`r2.10`) | 32 (`r3.01`–`r3.32`) | **54** |
| `blind.v12` (`validate_answers`) | 12/12 (`0` errs) | 10/10 (`0` errs) | 32/32 (`0` errs) | **54/54 (`0` errs)** |
| Blind non-`unknown` phrases | 216 | 200 | 638 | **1,054** |
| Phrases matching card (`Jaccard >= 0.45`) | 41 | 37 | 93 | **171** |
| Novel candidate phrases (`Jaccard < 0.45`) | 175 | 163 | 545 | **883** |
| Coarse domains touched (`seed_v3`, / 247) | 24 | +10 | +32 | **66** (`181` lacking) |
| Coarse sectors covered (of 16) | 10 | 9 (cumul. 14) | 16 (2 each) | **16 / 16 (`0` uncovered)** |
| Max first-domain sector share (`<= 25%`) | 16.67% (`0.1667`) | 20.00% (`0.2000`) | 6.25% (`0.0625`) | **9.26% (`0.0926`)** |
| Sectors `> 25%` | 0 | 0 | 0 | **0** |

### Orchestration & Blind Isolation Notes
- `events_r1_r3_2026-12-08.jsonl` holds all `54` synthetic events; Round 3 adds `32` events (`source.kind = "estimate"`, `confidence = 0.5` matching `library.estimate_confidence_cap` and `bank.admit_confidence` per `LI.121`, validated by `library.validate_prevalence_v3`).
- `blind_v12_r1_r3_batch.jsonl` was built via `two_pass.build_blind_batches(..., variants=1, max_tasks=60, prompt_version=12, model="hydrogen-flash-lite")` using only `{id, text, focus}`. Verified `0` occurrences of `"notes"` or `"intended_domains"`.
- In Round 3 `blind.v12` orchestration (`run_workflow` across 16 two-item chunks), `10/16` chunks passed on `flash_lite` prior to resume and `5` chunks (`C10`, `C11`, `C13`, `C15`, `C16`) used the automatic `flash` schema-repair fallback; all `54/54` combined answers pass `validate.validate_answers` with `0` errors.
- Direct blind coarse semantic references (`events_llm_coarse_ref_r1_r3.jsonl`, `54/54`) were produced by `flash_lite` subagents seeing only `{id, statement, focus}` and the closed list of `247` coarse domain labels (no `notes`, `intended_domains`, `gold/`, or `label_match.py`).

---

## 2. Combined Sector Coverage (`54` Events, `16/16` Sectors Covered)

First-domain coarse sector distribution (`r1_r3_gap_analysis.json`):
- `s.family`: 5 (`9.26%`)
- `s.home`, `s.leisure`, `s.mobility`, `s.nature`, `s.public`, `s.self_care`: 4 each (`7.41%`)
- `s.consumption`, `s.harm`, `s.learning`, `s.meaning`, `s.social`, `s.technology`, `s.work`: 3 each (`5.56%`)
- `s.science`, `s.transitions`: 2 each (`3.70%`)

---

## 3. Cloud `det_extract.py` vs Blind `flash_lite` Coarse Reference (`detextract_vs_local_r1_r3.json`)

Evaluated `det_extract.build_default()` (`escalate_below = 0.8571`) on `{"text": e["statement"]}` alone across all `54` synthetic events, alongside the blind `flash_lite` top-5 coarse classifier:

| Slice / Metric | Count | Top-1 vs `intended` | Top-3 vs `intended` | Top-1 Exact Agreement (`det` = `flash_lite`) | Top-3 Overlap (`det` & `flash_lite`) |
|---|---:|---:|---:|---:|---:|
| **`det_extract` overall** | 54 | **38.89%** (21/54) | **61.11%** (33/54) | 44.44% (24/54) | 74.07% (40/54) |
| **`det_extract` unescalated (`conf >= 0.8571`)** | **10 (`18.52%`)** | **70.00%** (7/10) | **90.00%** (9/10) | **80.00%** (8/10) | **100.00%** (10/10) |
| **`det_extract` escalated (`conf < 0.8571`)** | 44 (`81.48%`) | 31.82% (14/44) | 54.55% (24/44) | 36.36% (16/44) | 68.18% (30/44) |
| **Blind `flash_lite` coarse ref (overall)** | 54 | **72.22%** (39/54) | **94.44%** (51/54) | — | — |

Per-stage `det_extract` top-1 hit rates vs `intended_domains` across all `54` events:
- `match`: `1.85%`, `lexical`: `22.22%`, `lsa`: `31.48%`, `knn`: `33.33%`

Per-round breakdown (`det_extract` vs blind `flash_lite` vs `intended_domains`):
- **Round 1 (`n=12`):** `det_extract` top-1 `50.00%` / top-3 `66.67%`; `flash_lite` top-1 `83.33%` / top-3 `83.33%`; top-1 agreement `50.00%`.
- **Round 2 (`n=10`):** `det_extract` top-1 `60.00%` / top-3 `80.00%`; `flash_lite` top-1 `80.00%` / top-3 `100.00%`; top-1 agreement `60.00%`.
- **Round 3 (`n=32`, 32 newly targeted lacking domains):** `det_extract` top-1 `28.12%` / top-3 `53.12%`; `flash_lite` top-1 `65.62%` / top-3 `96.88%`; top-1 agreement `37.50%`.

**Key takeaway for Cloud:** `det_extract` calibration transfers well on deterministic coverage (`18.52%` unescalated vs `21%` in `detextract_probe.md`), with `80%` top-1 agreement and `100%` top-3 overlap against blind `flash_lite` when it does not escalate. On newly sampled lacking coarse domains (Round 3), `det_extract` drops to `28.12%` top-1 while blind `flash_lite` maintains `96.88%` top-3 recall, underscoring the need for escalation until bank exemplars cover thin domains.

---

## 4. Files on `wip/li119-local-loop`

- `lifeImage/data/library/li119/events_r1_r3_2026-12-08.jsonl` (`54` events, `{id, statement, focus, notes, intended_domains}`)
- `lifeImage/data/library/li119/blind_v12_r1_r3_batch.jsonl` (header + `54` stripped `blind.v12` tasks)
- `lifeImage/data/library/li119/blind_v12_r1_r3_answers.jsonl` (`54` validated `blind.v12` answers, `0` errors)
- `lifeImage/data/library/li119/events_llm_coarse_ref_r1_r3.jsonl` (`54` blind `flash_lite` top-5 coarse classifications)
- `lifeImage/data/library/li119/r1_r3_gap_analysis.json` (Round 3 and combined R1–R3 coverage/gap stats)
- `lifeImage/data/library/li119/detextract_vs_local_r1_r3.json` (per-event and aggregate `det_extract` vs blind `flash_lite` benchmark)
- `lifeImage/data/library/li119/LI119_LOOP_REPORT.md` (this report)
- Retained R1+R2 & deferred embedding inputs: `events_r1_r2_2026-12-08.jsonl`, `blind_v12_r1_r2_batch.jsonl`, `blind_v12_r1_r2_answers.jsonl`, `r1_r2_gap_analysis.json`, `domain_cards_embed_input_v1.jsonl`, `tools/embed_gemini_reference.py`.

---

## 5. `LI.122` Notes Enrichment Pass (Post-Stage-1 Review)

In response to `origin/main` `a0633f5` (`LI.122` Stage 1 review), all 54 events in `events_r1_r3_2026-12-08.jsonl` (and the first 22 in `events_r1_r2_2026-12-08.jsonl`) were enriched while keeping `id`, `statement`, `focus`, and `intended_domains` byte-identical (preserving all `blind.v12`, `events_llm_coarse_ref_r1_r3.jsonl`, and `detextract_vs_local_r1_r3.json` evaluations):

| Metric | Before (`1acfd1c1`) | After (`LI.122` Enrichment) |
|---|---:|---:|
| Sourced `survey` / `statistic` records | 16 / 54 | **49 / 54** (`5` honest estimates) |
| Records clearing `bank.admit_confidence >= 0.5` | 48 / 54 (`32` at `0.5` estimate cap) | **50 / 54** (`48` strictly `> 0.5`) |
| Records with sourced `frequency` (`{per, typical, basis}`) | 0 / 54 | **54 / 54** (`29` with `daily_participation`) |
| Records with sourced `duration` (`{value, unit}` + `duration_basis`) | 0 / 54 | **54 / 54** |
| Unique cited official URLs verified HTTP 200 | — | **43 / 43** |

### Key Substantive Corrections
1. **No diary-day or indirect proxies in `prevalence`:**
   - Moved all Eurostat HETUS `tus_00age` (`PTP_RT`) diary-day participation rates cleanly out of `prevalence.share_engaged` into `frequency.daily_participation`, and derived episode durations using HETUS `TIME_SP` / BLS ATUS participant minutes.
   - Replaced proxies and weak estimates with direct primary statistics for exact populations and stated denominators (every `basis` `<= 200` chars states the exact numerator/denominator population): `r2.06` Eurostat `hlth_ehis_md1e` (`47.9%` EU-27 15+ prescribed medicines in past 2 weeks); `r2.07` FEDIAF (`25%` European dog-owning households); `r1.12` Census SIPP (`>= 80%` parents eating dinner with children 5+ nights/wk); `r1.06` Census AHS/JCHS (`36%` DIY project share); `r1.07` NGA (`55%` U.S. households gardening); `r1.08` Eurostat `isoc_cisci_ax` (`0.55%` internet financial loss); `r1.05` NSCH (`78.4%` U.S. children 0–17 preventive checkup); `r1.04` Pew Research (`33%` monthly / `25%` weekly attendance); `r2.09` PSU/Knight (`~20%` U.S. big-city municipal voter turnout); plus direct World Bank WDI / Eurostat (`lfsa_egai2d`, `hlth_ehis_ac1e`, `ilc_scp19`, `migr_resfirst`), BLS OEWS May 2024, CDC NHIS 2024, AARP/NAC, AAA 2024, ECB SPACE 2024, Triple-I/ISO, ICAI/McCabe, Reuters Institute 2024, Census Pulse/Fam, and A4A/Ipsos figures across Round 3.
2. **Honest below-floor `confidence = 0.45` retained on 4 unmeasured niches:** `li119.r2.04` (bird-count citizen science subset), `li119.r3.14` (botanical-garden journaling), `li119.r3.25` (milestone family wedding anniversary host), and `li119.r3.28` (community workshop soldering/3D-printing) lack a direct demographic prevalence survey and stay honestly at `confidence = 0.45` for `LI.121` candidate routing.
3. **Final matcher Stage 1 readiness:** Verified against `origin/wip/li122-final-match` (`27dc5e88`): `final_match.source_from_event`, `select_stage`, and `write_stage` ingest all `notes` (`prevalence`, `frequency`, `duration`) cleanly with `0` blind-extractor leakage (`blind_v12_r1_r3_answers.jsonl` `54/54` valid, `0` errors).
