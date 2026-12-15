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

---

## 6. `LI.124` Claim-Specific Confidences & Stated Loop Failure Rates

In response to Author Ruling `LI.124` (`origin/main` `d48b3e89`), all `54` events in `events_r1_r3_2026-12-08.jsonl` (and first `22` in `events_r1_r2_2026-12-08.jsonl`) carry explicit `confidence_claims` and recalibrated `P(within x2)` probabilities (`li124_calibration_summary.json`):

- **Claim definitions added per record (`notes.confidence_claims`, `frequency.confidence_claim`, `duration.confidence_claim`):**
  - Prevalence: `"P(true share within x2 of the stated figure)"` (bank admission gate: **`>= 0.80`**)
  - Frequency: `"P(true typical frequency within x2)"` (bank admission gate: **`>= 0.70`**)
  - Duration: `"P(true typical episode duration within x2)"` (bank admission gate: **`>= 0.70`**)

### 6.1 `LI.124` Gate Clearance Summary (`54` Events)

| Gate | Threshold | Passing (`54` events) | Share | Below Gate |
|---|---|---:|---:|---:|
| Prevalence (`P(true share within x2)`) | `>= 0.80` | **21 / 54** | 38.89% | 33 / 54 |
| Frequency (`P(true typical frequency within x2)`) | `>= 0.70` | **40 / 54** | 74.07% | 14 / 54 |
| Duration (`P(true typical duration within x2)`) | `>= 0.70` | **48 / 54** | 88.89% | 6 / 54 |
| **All three gates jointly** | `P>=0.8, F>=0.7, D>=0.7` | **20 / 54** | **37.04%** | 34 / 54 |

- The drop from `50/54` (`>= 0.50`) to `21/54` (`>= 0.80`) on prevalence is intentional and honest: direct global WDI/UN/ILO/UNESCO statistics (`r3.10`, `r3.16`, `r3.17`, `r3.20`) and tight EU-27/U.S. official surveys clear `0.80–0.90`, whereas single-region surveys with wide international variance (`r1.04`, `r2.05`, `r2.09`, `r3.13`, `r3.15`, `r3.24`, `r3.32`), scope/definition mismatches (`r1.06`, `r1.08`, `r2.01`, `r2.02`, `r2.03`, `r3.04`, `r3.09`, `r3.21`, `r3.22`), or estimates (`<= 0.50` cap) route below `0.80` until multi-region evidence is added.

### 6.2 Stated Expected Failure Rates per Local Loop Layer

For `LI.124` loud-degradation monitoring (a miss beyond these stated bounds indicates an unexpected regression):

| Layer | Model Tier | Stated Expected Failure / Miss Bound | Observed Baseline (`54`-event loop) |
|---|---|---|---|
| **1. Event generation (`focus` & schema)** | `flash_lite` | Raw first-pass defect `<= 15%`; post-validator `<= 2%` | R3 raw `focus` drift fixed deterministically (`focus in statement`); post-validator `0%` (`54/54`) |
| **2. Blind `blind.v12` extraction** | `flash_lite` -> `flash` repair | First-pass `flash_lite` chunk error `<= 35%`; `flash` repair escalation `<= 35%`; post-validator `0%` | R3 resumed chunks: `10/16` passed `flash_lite`, `5/6` resumed escalated to `flash`; `54/54` `validate_answers` `0` errors |
| **3. Direct blind coarse reference** | `flash_lite` | Top-1 miss vs `intended_domains` `<= 30%`; Top-3 miss `<= 10%` | Observed over `54` events: `27.78%` top-1 miss (`15/54`), `5.56%` top-3 miss (`3/54`) |
| **4. Notes prevalence (`0.80` gate)** | Sourced API / survey | Below-`0.80` candidate routing share `<= 65%` on mixed general acts | Observed: `61.11%` (`33/54`) below `0.80` |

---

## 7. Stage 2 Review Backfill (`95b03885`) & Round 4 `LI.125` Dual-Track Expansion (`84` Events)

In response to Stage 2 review (`origin/main` `95b03885`, `bank_review_stage2.md`) and Author Ruling `LI.125` (`origin/main` `57301b4e`), we backfilled structured denominators on R1–R3 (`54/54`), generated **`30` new Round 4 events** (`li119.r4.01`–`li119.r4.30`) across `30` previously untouched coarse domains and all `16` sectors (`events_r1_r4_2026-12-08.jsonl`, `84` cumulative events), and ran `blind.v12` + blind `flash_lite` + `det_extract` benchmarks.

### 7.1 Stage 2 `denominator` Backfill (`R1–R3`, `54/54`)

- Added structured `prevalence.denominator = {"population", "share_of_population", "source"}` on all `54/54` R1–R3 events (and mirrored the first `22` in `events_r1_r2_2026-12-08.jsonl`).
- Converted all `16` subpopulations with `share_of_population < 0.50` (`li119.r1.05`, `r1.06`, `r1.12`, `r2.02`, `r3.01`, `r3.02`, `r3.05`, `r3.10`, `r3.11`, `r3.17`, `r3.20`, `r3.21`, `r3.22`, `r3.27`, `r3.29`, `r3.31`) to whole-population `share_pure` (`cohort = "all"`), retaining subpopulation rates inside `share_global_by_stage` + `age_source` and/or `context_rates["demographics"]`.
- Replaced transaction-count proxy on `li119.r3.01` with per-person 30-day U.S. adult debit card usage (`0.74`, Federal Reserve 2024 Diary of Consumer Payment Choice, `conf=0.80`) and fixed `li119.r3.03` frequency `2 -> 1/week` (`"every Tuesday"`).

### 7.2 Round 4 `LI.125` Dual-Track Coverage (`84` Events)

- **Coverage (`r1_r4_gap_analysis.json`):** **`96 / 247` coarse domains touched** (`30` new lacking domains in R4, `0` overlap with R1–R3), **`151` lacking**, **`16 / 16` sectors covered** in both R4 alone (`max_sector_share = 0.2333 < 0.25`) and combined `84` events (`max_sector_share = 0.1310`).
- **Track & Role Split (`30` R4 events):**
  - `universal_floor` (`8`): `c.sleep`, `c.cooking`, `c.early_childhood_education`, `c.retirement`, `c.friendship`, `c.commuting`, `c.food_purchasing`, `c.marriage_wedding`.
  - `high_value` (`16`): arts (`c.music_making`, `c.visual_arts`, `c.creative_writing`, `c.performing_arts`), skilled/construction trades (`c.skilled_trades`, `c.construction_trades`), care/teaching/law/leadership (`c.healthcare_work`, `c.teaching_profession`, `c.legal_profession`, `c.entrepreneurship`, `c.management_executive`), journalism/conservation/ethics (`c.journalism`, `c.wildlife_conservation`, `c.ethical_choice`), and `2` STEM domains (`c.medicine_science`, `c.software_development`).
  - `negative_utility` (`6` across explicit roles): `2` `perpetrator` (`c.corruption`, `c.theft_property_crime`), `2` `victim` (`c.online_harassment`, `c.misinformation_defamation`, `channel="happening"`), `2` `investigator` (`c.policing_enforcement`, `c.occupational_safety`).

### 7.3 `LI.124` Calibration & Structured Denominators (`84` Events)

Across all `84` events (`li124_calibration_summary.json`):
- Structured `denominator` coverage: **`84 / 84`**, with **`25 / 84`** subpopulation events (`share_of_population < 0.50`) converted to whole-population `share_pure`.
- **Gate clearance (`84` total):** Prevalence `>= 0.80`: **`28 / 84` (`33.33%`)**; Frequency `>= 0.70`: **`55 / 84` (`65.48%`)**; Duration `>= 0.70`: **`56 / 84` (`66.67%`)**; All three jointly: **`27 / 84` (`32.14%`)**.
- **R4 per-track gate breakdown:** `universal_floor` (`8`): `7/8` prev, `8/8` freq, `7/8` dur (`7/8` all three); `high_value` (`16`): `0/16` prev (honest `<= 0.55` estimates for rare credentials/works), `7/16` freq, `1/16` dur; `negative_utility` (`6`): `0/6` prev (honest `0.35–0.65` estimates for crime/victimization/roles).
- **`blind.v12` validation:** `blind_v12_r1_r4_batch.jsonl` / `blind_v12_r1_r4_answers.jsonl` **`84 / 84` valid, `0` errors**, `0` metadata leaks; `final_match.source_from_event` + `select_stage` clean on `84/84`.

### 7.4 `det_extract` vs Blind `flash_lite` (`84` Events, `detextract_vs_local_r1_r4.json`)

| Slice | `N` | Unescalated | `det_extract` Top-1 | `det_extract` Top-3 | Blind `flash_lite` Top-1 | Blind `flash_lite` Top-3 | Top-1 Agreement |
|---|---:|---:|---:|---:|---:|---:|---:|
| **All `R1–R4`** | **84** | **12 (14.29%)** | **38.10%** | **60.71%** | **80.95%** | **96.43%** | **41.67%** |
| `Unescalated` (`>= 0.8571`) | 12 | 12 | **75.00%** | **91.67%** | — | — | **83.33%** |
| `Escalated` (`< 0.8571`) | 72 | 0 | 31.94% | 55.56% | — | — | 34.72% |
| `R4 universal_floor` | 8 | 0 | 37.50% | 50.00% | **100.00%** | **100.00%** | 37.50% |
| `R4 high_value` | 16 | 0 | 31.25% | 62.50% | **93.75%** | **100.00%** | 31.25% |
| `R4 negative_utility` | 6 | 2 | 50.00% | 66.67% | **100.00%** | **100.00%** | 50.00% |
| **`R4 total`** | **30** | **2 (6.67%)** | **36.67%** | **60.00%** | **96.67%** | **100.00%** | **36.67%** |

- On unescalated `12` events (`confidence >= 0.8571`), `det_extract` top-1 agrees with blind `flash_lite` top-1 at **`83.33%`** (`det1 in llm3` and `top3 overlap` both **`100.00%`**; across all `84` events: `det1 in llm3 = 59.52%`, `top3 overlap = 73.81%`).
- `final_match.v1.stage1*` and `final_match.v2.stage1*` were rebuilt on the Stage-2-backfilled `events_r1_r3_2026-12-08.jsonl` (`stage2` untouched).

---

## 8. Stage 3 Review Response (`396f4e09`): `r4.05` Activity Conversion, `r3.01` `1/week`, & Direct Sources per Track

In response to Cloud's Stage 3 review (`origin/main` `c67aadc`, `lifeImage/data/library/reviews/bank_review_stage3.md`), we replaced the `r4.05` adult close-friend proxy, synced the `r3.01` `1/week` frequency fix, and ran a systematic official-register lookup (`BLS OEWS May 2025`, `Pew Teens 2022`, `FBI UCR/NIBRS`, `OSHA FY2024`, `WDI USA 2025`) across all `16` `high_value` and `6` `negative_utility` Round 4 events:

1. **`li119.r4.05` (`c.friendship`, teen studying with friend after school):** Replaced adult close-friend proxy (`0.91`) with **Eurostat HETUS `tus_00age` `AC212 Homework` (`Y15-20`, median `38.6%/day` across 18 EU series)** converted to total population via **UN WPP 2024 ages `12–17` (`0.0982`)**: `share_pure = 0.0379` (`cohort = "all"`, `conf = 0.80`), `share_engaged = 0.0628` (`64%` Pew teens hanging out with friends in person at least every few days × `0.0982`), keeping both adolescent rates in `share_global_by_stage` / `context_rates["demographics"]`.
2. **`li119.r3.01` (`bank_review_stage3.md` Finding #4):** Updated `notes.frequency` to `1/week` (`conf = 0.85`, `"weekly household grocery bill"`) in both `events_r1_r3_2026-12-08.jsonl` and `events_r1_r4_2026-12-08.jsonl`.
3. **Direct Per-Person Source Counts per Track (`R4`, `30` events):**

| `LI.125` Track | `N` | Direct Official Source (`kind != "estimate"`) | Official-Register Context Anchored | Prev `>= 0.80` | Freq `>= 0.70` | Dur `>= 0.70` | All 3 Gates |
|---|---:|---:|---:|---:|---:|---:|---:|
| `universal_floor` | 8 | **8 / 8** (`r4.01–r4.08`) | 8 / 8 | 7 / 8 | 8 / 8 | 7 / 8 | **7 / 8** |
| `high_value` | 16 | **6 / 16** (`r4.10–r4.15`, BLS OEWS May 2025) | **14 / 16** (14 BLS-anchored) | 1 / 16 (`r4.15`) | 7 / 16 | 3 / 16 | **1 / 16** (`r4.15`) |
| `negative_utility` | 6 | **3 / 6** (`r4.27` Pew Teens 2022, `r4.29`–`r4.30` BLS OEWS 2025) | 4 / 6 (`+r4.26` FBI NIBRS offense ctx) | **3 / 6** | 1 / 6 | 2 / 6 | **1 / 6** (`r4.30`) |

- Under `LI.124` honesty, only registers that tightly bound the stated feat within `x2` receive `>= 0.80` prevalence (`r4.15` Emergency Medicine Physicians BLS `29-1214` `32,880 / 341.78M` + ABEM `46,293`; `r4.27` Pew teen rumor-targeting `22%` × `0.0982`; `r4.29` BLS Detectives `33-3021` `114,430 / 341.78M`; `r4.30` BLS OHS Specialists `19-5011` `140,610 / 341.78M`). The remaining `10/16` singular achievements (e.g., arguing at a state supreme court, closing Series A, 3-continent corporate restructuring, breakthrough clinical trial PI) and `3/6` perpetrator/defamation events retain official occupational/crime benchmarks in `context_rates["demographics"]` while keeping honest `estimate` confidence (`<= 0.45`) and avoiding transaction/offense-count conflation (`FBI NIBRS` larceny offenses).

---

## 9. Round 5 Source-First Expansion (`150` Events → `234` Cumulative, `223 / 247` Coarse Domains)

In response to Cloud's Round 5 request (`origin/main` `4335a7d`, reach 100 bank entries via source-first construction), we built **`150` new source-first synthetic events** (`li119.r5.001`–`li119.r5.150` in `events_r5_2026-12-09.jsonl`, combined with R1–R4 in `events_r1_r5_2026-12-09.jsonl` = **`234` cumulative events**) grounded primarily in zero-quota official cross-national APIs (`Eurostat` `lfsa_egai2d`, `lfsa_eisn2`, `crim_just_job`, `tus_00age`, `hlth_ehis_*`, `ilc_*`, `isoc_*`, `edat_lfse_03`, `World Bank WDI`) and verified surveys (`Pew Teens 2022`, `BJS NCVS 2023`, `UNODC SDG 16.5.1`, `AAA TSCI`), with `35/35` cited URLs verified HTTP `200` (`curl` GET).

### 9.1 Coverage & `LI.125` Track Breakdown (`r1_r5_gap_analysis.json`)

- **Domain & sector coverage:** Round 5 added **`127` newly touched lacking coarse domains**, bringing cumulative coverage to **`223 / 247` coarse domains (`90.28%`, `24` lacking)** across **`16 / 16` sectors** (`R5 max_sector_share = 0.1467`; `R1–R5 max_sector_share = 0.1368`, zero sectors over 25%).
- **Blind `blind.v12` validation:** `blind_v12_r5_batch.jsonl` / `blind_v12_r5_answers.jsonl` (**`150/150` valid, `0` errors**) and cumulative `blind_v12_r1_r5_batch.jsonl` / `blind_v12_r1_r5_answers.jsonl` (**`234/234` valid, `0` errors**, `0` leaks of `notes`/`intended_domains`/`track`/`negative_role`).

### 9.2 Direct-Source & `LI.124` Gate-Pass Counts by Track (`li124_calibration_summary.json`)

| Slice / `LI.125` Track | `N` | Direct Source (`kind != "estimate"`) | Prev `>= 0.80` | Freq `>= 0.70` | Dur `>= 0.70` | All 3 Gates |
|---|---:|---:|---:|---:|---:|---:|
| **`R5 universal_floor`** | 60 | **60 / 60 (100.0%)** | 49 / 60 | 60 / 60 | 60 / 60 | **49 / 60** |
| **`R5 high_value`** | 70 | **55 / 70 (78.6%)** | **55 / 70** | 61 / 70 | 55 / 70 | **55 / 70** |
| **`R5 negative_utility`** | 20 | **14 / 20 (70.0%)** | **14 / 20** | 13 / 20 | 8 / 20 | **8 / 20** |
| **`R5 total`** | **150** | **129 / 150 (86.0%)** | **118 / 150** | **134 / 150** | **123 / 150** | **112 / 150** |
| **`R1–R5 cumulative`** | **234** | **195 / 234 (83.3%)** | **150 / 234** | **190 / 234** | **183 / 234** | **141 / 234** |

- `R5 high_value` holds **`15 / 70` (`21.4% <= 25%`)** singular-achievement `estimate` events (`<= 0.35`, BLS/Eurostat-anchored in `context_rates["demographics"]`) and is balanced across fields (not STEM-heavy: natural/engineering/CS/tech direct + singular is `<= 21/70`).
- `R5 negative_utility` splits cleanly across explicit roles: `7` `investigator` (`7/7` direct Eurostat `crim_just_job` / `lfsa_*`), `7` `victim` (`channel = "happening"`, `6/7` direct BJS NCVS / Pew Teens / UNODC / Eurostat), `6` `perpetrator` (`1/6` direct AAA TSCI self-report speeding converted to whole pop; `5/6` honest `estimate <= 0.35`).
- All `34 / 234` events with `denominator.share_of_population < 0.50` convert `share_pure` to whole population (`cohort = "all"`) while preserving subpopulation rates in `share_global_by_stage` / `context_rates["demographics"]`.

### 9.3 `det_extract` vs Blind `flash_lite` Across `234` Events (`detextract_vs_local_r1_r5.json`)

| Slice | `N` | Unescalated | `det_extract` Top-1 | `det_extract` Top-3 | Blind `flash_lite` Top-1 | Blind `flash_lite` Top-3 | Top-1 Agreement |
|---|---:|---:|---:|---:|---:|---:|---:|
| **All `R1–R5`** | **234** | **52 (22.22%)** | **35.90%** | **58.12%** | **66.67%** | **87.18%** | **44.87%** |
| `Unescalated` (`>= 0.8571`) | 52 | 52 | **65.38%** | **78.85%** | — | — | **75.00%** |
| `R5 universal_floor` | 60 | 18 | 38.33% | 58.33% | 63.33% | 83.33% | 48.33% |
| `R5 high_value` | 70 | 16 | 25.71% | 54.29% | 48.57% | 80.00% | 44.29% |
| `R5 negative_utility` | 20 | 6 | **55.00%** | 60.00% | **80.00%** | 85.00% | 50.00% |
| **`R5 total`** | **150** | **40 (26.67%)** | **34.67%** | **56.67%** | **58.67%** | **82.00%** | **46.67%** |

- On the `52` unescalated events (`confidence >= 0.8571`), `det_extract` achieves **`92.31%` `det_top1 in llm_top3`** and **`98.08%` `top-3` overlap** with blind `flash_lite` (`82.05%` top-3 overlap across all `234`).

---

## 10. Tasks T1–T4: R5 Self-Check, Stage 4 Batches, Shortlist Recall Probe & Remaining Gap List

### 10.1 T1: Round 5 Self-Check & Fixes (`t1_r5_selfcheck.json`)

Every note in `events_r5_2026-12-09.jsonl` (`150` events, mirrored identically to `events_r1_r5_2026-12-09.jsonl` with `statement`/`focus` unchanged -> **`0` `blind.v12` validation errors**) was checked and repaired against `bank_review_stage{2,3}.md`:

| Check | Description | Result / Counts |
|---|---|---|
| **(a)** Whole-pop `share_pure` & structured `denominator` | Structured `denominator` present: **`150 / 150`** before & after. Subpopulation `share_pure` converted to whole population (`share_pure * denominator.share_of_population`, raw rate saved in `context_rates["demographics"]`, `cohort="all"`): **`49` fixed** (`47` with `cohort != "all"` & `den < 1.0`, plus `r5.141` adult UNODC bribery rate, plus `r5.028` adult bill-payer denominator alignment); **`14`** remaining `den=1.0` entries normalized to `cohort="all"`. | **`150 / 150`** pass `final_match.denominator_check` (`cohort="all"` on all 150). |
| **(b)** Own class vs neighboring proxy (`stage3 r4.05` rule) | **`2`** mismatched `intended_domains` repaired (`r5.004` dishwashing `AC313` -> `c.cleaning_laundry`; `r5.016` live theatre `AC52` -> `c.performing_arts`). **`43`** indirect proxy or diary-day extrapolation notes lowered below `0.80` (e.g., `r5.026` BMI proxy, `r5.027` smoking proxy, `r5.028` electricity access proxy, `r5.072/078/092-095/106-107/109/111-115/137/142` neighboring occupation/accident proxies, plus HETUS diary-day period extrapolations). | **`75 / 150`** clear rarity `>= 0.80`; **`70 / 150`** clear all 3 `LI.124` gates. |
| **(c)** Literal statement frequency | Scanned all `150` statements for explicit cadence markers (`weekly`, `daily`, `every night`, `each morning`, `monthly`, `annual`, `quarterly`, `weekend shifts`). | **`17`** literal frequency mismatches fixed (`r5.005, 015, 021, 023, 024, 026, 045, 052, 062, 064, 069, 070, 071, 085, 087, 088, 096`). |
| **(d)** `share_engaged` vs converted `share_pure` | Audited all **`136`** R5 entries carrying `context_rates` or `share_global_by_stage`: fixed **`52`** unconverted subpopulation `share_engaged` figures (including `r5.023, 033, 034, 036` + newly converted subpop events) so `share_engaged >= share_pure` is whole-population throughout. | **`136 / 136`** pass `converted_share(pv) == share_pure` (`0` anomalies). |

### 10.2 T2: Stage 4 Batches Built (Unanswered)

- Built with `python3 tools/build_final_match_batches.py --stage stage4 --n 160 --version 2 --events ... --exclude final_match.v2.stage{1,2,3}.manifest.json --rematch li119.r4.05 r4.10..15 r4.27 r4.29 r4.30` (`git add -f` under `lifeImage/data/batches/library/final_match.v2.stage4*`).
- **Totals:** **`160` tasks** (`150` post-T1 R5 + `10` rematched R4 on Stage 3 sources) across **`7` main parts** (`part0`–`part6`, `<= 25` tasks each) and **`7` `.check` parts**, spanning **`15` sectors**, with **`0` `"intended_domains"` leaks**. Left completely **unanswered** for the Cloud Haiku dispatcher.

### 10.3 T3: Shortlist Recall Probe (`shortlist_recall_probe.json`)

- **Root cause:** `Builder.support()` gave a flat `+0.5` only to `sl.ranked(label, gloss)[:1]` across all domain levels combined and capped `det_extract` at `det_top_k=5`. On `li119.r2.08`, `f.concert` (`det_extract` fine rank `3`, `live music` fine rank `3`) and `f.art_attending_performing` (`det_extract` rank `5`, `attending` fine rank `6`) were pushed past slot `12` by coarse matches and noisy single-label top-1 hits (`f.burial_space`, `f.insurance_social`). On `li119.r3.10`, `f.class_taking` links directly upstream to `s.learning` (no coarse parent) and ranked top-10 for 5 blind labels while `all_top1` picked coarse/noisy labels.
- **Smallest opt-in fix (`lifeimage/final_match.py`):** `Builder(..., expand_fine_children=False)` preserves byte-identical `v2` determinism for Stage 1–4 batches; when `expand_fine_children=True`, `support()` adds downward `+0.6` support to the top-ranked fine child of each of the top-`5` supported coarse domains plus the top-`3` direct sector-only fine domains under the top supported sector (scored via `Shortlister` on `be["text"]` + blind `form`/`setting` labels, zero notes/intent read).
- **Gold-free probe across `234` R1–R5 events (`events_r1_r5_2026-12-09.jsonl`, `blind_v12_r1_r5_answers.jsonl`):**
  - Stage 2/3 cases (`li119.r2.08` `{f.concert, f.art_attending_performing}`, `li119.r3.10` `{f.class_taking}`): **`0/3` baseline -> `3/3` with `expand_fine_children=True`** (`test_shortlist_v2_baseline_misses_live_music_and_classroom_fines`, `test_shortlist_downward_fine_expansion_offers_live_music_and_classroom_fines`).
  - Best fine child of intended coarse domain (via `Shortlister` on blind text + form/setting): **`141 / 220` (`64.09%`) -> `187 / 220` (`85.00%`, `+20.91 pp`)**.
  - Exact/alias blind fine matches (`match_label`): **`74 / 74` (`100.0%`)** both before & after. Intended fine domains in `R1–R5`: `0`.

### 10.4 T4: Lacking Coarse Domains After R5 (`r5_lacking_gap_list.json`)

Post-T1 coverage is **`221 / 247` coarse domains (`26` lacking = `24` originally lacking after R5 + `2` reopened when T1(b) fixed `r5.004` -> `c.cleaning_laundry` and `r5.016` -> `c.performing_arts`)**. Split by primary track (all `candidate_official_source_url` links verified HTTP `200` via `/usr/bin/curl`):

- **`high_value` (`4`):** `c.business_science` (Eurostat `lfsa_eisn2`), `c.coming_of_age` (Eurostat `edat_lfse_03` / WDI `SE.SEC.CMPT.LO.ZS`), `c.political_participation` (WDI `SG.GEN.PARL.ZS` / Eurostat `ilc_scp19`), `c.weather_climate_adaptation` (Eurostat `env_ac_egss2` / `lfsa_eisn2`).
- **`negative_utility` (`11`, incl. `c.waste_recycling` reopened by T1b):** `c.child_abuse_neglect` (WHO Child Maltreatment, non-graphic prevention), `c.exploitation_trafficking` (UNODC GLOTIP / compliance), `c.sexual_violence` (WHO VAW / BJS NCVS crisis-support), `c.extremism_terrorism` (Eurostat `crim_off_cat` enforcement), `c.self_harm_suicide` (WDI `SH.STA.SUIC.P5` / Eurostat `hlth_cd_acdr2` crisis helpline), `c.gambling` (UK Gambling Commission PGSI), `c.conflict_interpersonal` (Pew Research), `c.reputation_gossip` (Pew Online Harassment), `c.war_experience` (WDI/UNHCR `SM.POP.REFG` displacement/veteran support), `c.road_safety` (WDI `SH.STA.TRAF.P5` / Eurostat `tran_sf_roadus`), `c.waste_recycling` (Eurostat `env_wasmun`).
- **`universal_floor` (`11`, incl. `c.sport_spectating` reopened by T1b):** `c.death_dying`, `c.folk_belief`, `c.funeral_mourning`, `c.identity_change`, `c.nightlife`, `c.reproduction_fertility`, `c.rites_of_passage`, `c.sexuality`, `c.spirituality`, `c.sport_spectating`, `c.youth_culture` (full verified URLs in `r5_lacking_gap_list.json`).

---

## 11. Round 6 Source-First Expansion (`60` Events -> `294` Cumulative, `247 / 247` Coarse Coverage)

### 11.1 Scope, Live Official Sourcing & T1 Compliance
- **Files added (existing `events_r1_r4_2026-12-08.jsonl`, `events_r1_r5_2026-12-09.jsonl`, and `final_match.v2.stage4*` left untouched):**
  - `events_r6_2026-12-09.jsonl` (`60` source-first events `li119.r6.001`–`li119.r6.060`: **`20` `high_value`**, **`15` `negative_utility`** [`6` investigator / `5` victim / `4` perpetrator], **`25` `universal_floor`** across all 6 life stages).
  - `events_r1_r6_2026-12-09.jsonl` (`294` cumulative events), `blind_v12_r6_{batch,answers}.jsonl` (`60`), `blind_v12_r1_r6_{batch,answers}.jsonl` (`294`, `0` validation errors via `validate.validate_answers`, `0` JSON key leaks).
- **100% Coarse Domain Closure (`r1_r6_gap_analysis.json`):** Closed all **`26`** post-T1 lacking coarse domains (`r6.001`–`r6.026`), reaching **`247 / 247` (`100.0%`) coarse coverage** (`0` lacking) across **`16 / 16` sectors** (`R6 max_sector_share = 0.15`; `R1–R6 max_sector_share = 0.1054`).
- **Live Official Statistics & HTTP-200 Verification:** Sourced from live Eurostat Dissemination API (`lfsa_eisn2`, `edat_lfse_03`, `env_ac_egss1`, `env_wasmun`, `ilc_scp03`, `ilc_scp19`, `isoc_ci_ac_i`, `crim_off_cat`, `tus_00age`), World Bank WDI (`SP.DYN.CDRT.IN`, `SP.DYN.CBRT.IN`, `SH.STA.SUIC.P5`, `SH.STA.TRAF.P5`, `MS.MIL.TOTL.TF.ZS`, `SE.PRE.ENRR`, `SE.PRM.NENR`, Global Findex), UK Gambling Commission (2023), Pew Research (`2021/2022/2024`), CDC NCHS (`NSFG`, `DB501`, `Deaths`), WHO, UNODC GLOTIP, and BJS NCVS. All **`31 / 31` unique cited URLs verified live HTTP `200`** via `/usr/bin/curl`.
- **Strict T1 `(a)–(d)` & Safety Compliance:** `60/60` carry structured `denominator` with `cohort = "all"` and converted whole-population `share_pure` (`context_rates["demographics"]` preserving raw subpopulation rates); `0` literal cadence mismatches; `0` neighboring-class proxies rated `>= 0.80`; all `s.harm` / `c.self_harm_suicide` / `c.war_experience` events written with non-graphic protective/crisis-helpline/compliance/humanitarian framing.

### 11.2 `LI.124` Gate Summary, `det_extract`, and Shortlist Probe (`294` Events)

| Slice | `N` | Direct Sources | Rarity `>= 0.80` | Freq `>= 0.70` | Dur `>= 0.70` | All 3 Gates |
|---|---:|---:|---:|---:|---:|---:|
| **`R5` (post-T1)** | 150 | 129 (86.0%) | 75 (50.0%) | 134 (89.3%) | 123 (82.0%) | **70 (46.7%)** |
| **`R6`** | **60** | **53 (88.3%)** | **36 (60.0%)** | **48 (80.0%)** | **49 (81.7%)** | **35 (58.3%)** |
| **`R1–R6` Cumulative** | **294** | **248 (84.4%)** | **143 (48.6%)** | **238 (81.0%)** | **232 (78.9%)** | **134 (45.6%)** |

- **`det_extract` vs pure blind-only `flash_lite` (`detextract_vs_local_r1_r6.json`, `294` events):** **`66 / 294` (`22.45%`)** unescalated (`62.12%` top-1 / `77.27%` top-3 vs intent; `43.94%` pure top-1 agreement and `87.88%` top-3 overlap w/ blind `flash_lite`); overall `34.69%` top-1 / `58.50%` top-3 vs intent (`73.13%` top-3 overlap with blind-only `flash_lite`).
- **Shortlist recall probe (`shortlist_recall_probe_r1_r6.json`, `294` events):** With `expand_fine_children=True`, best fine child of intended coarse domain rises from **`178 / 276` (`64.49%`) -> `231 / 276` (`83.70%`, `+19.21 pp`)**, while `blind_exact_fine` holds **`83 / 83` (`100.0%`)**.

---

## 12. Domain Refinement (`LI.76` on `R1–R6` + `fine_v1` Structural Audit)

All outputs written under `lifeImage/data/library/li119/domain_refinement_r1_r6/` (canonical `seed_v3.jsonl`, `fine_v1.jsonl`, and Cloud's `data/refinement/` untouched):

- **`lifeimage.domain_refine` on `li119.r1_r6.blind.v12` (`297` extracted sub-events across `294` items):**
  - **`5,210` distinct normalized blind labels** (`form=1,496`, `content=1,177`, `outcome=699`, `setting=967`, `competence=971`).
  - **`70` synonym candidates** (`1` net-new alias: `"engineering practice"` -> `f.engineering_general`), **`68` matched labels**.
  - **`276` emerging leaf candidates** (`>= 2` items, **`247` with co-occurring proposed parent**, top leaves: `domestic sphere` [`14`, `s.home`], `time management` [`13`, `f.diner`], `healthcare sector` [`10`, `c.medical_care`], `shift work` [`6`], `student` [`6`, `s.learning`]).
  - **`444` domain co-occurrence pairs** and **`170` label pairs** in `label_cooccurrence_v1.json`.
- **Structural audit & refinement proposals on all `1,634` `fine_v1.jsonl` cards (`fine_v1_refinement_proposals.json`):**
  - **Parentless / sector-only fine domains (`216` / `1,634`):** Ranked top-3 candidate `c.*` parents via `Shortlister` inside upstream sector pools (`47` high-confidence `similarity >= 0.30` proposals ready for author review).
  - **Thin coarse children:** Identified **`46`** coarse domains with `<= 2` fine children.
  - **Zero-alias fine alias proposals (`152` raw matches at `sc >= 0.35`) with Lexical Trap Separation:** Separated **`14` clean multi-token/morphological alias candidates** (e.g., `"property theft"` -> `f.theft` `0.8655`, `"reputation management"` -> `f.management_online_reputation` `0.8549`, `"online banking portal"` -> `f.banking` `0.7301`, `"household setup"`/`"household upkeep"` -> `f.activity_household` `0.8691`) from **`86` single-token `Shortlister` collision traps** (e.g., `"domestic sphere"` -> `f.domestic_violence` `0.7274`, `"screen time"` <-> `"time management"` `0.4869`, `"student"` -> `f.student_union` `0.7753`, `"outdoor public space"` -> `f.burial_space` `0.4277`), directly illuminating why raw `Shortlister` fallback needs fine-hierarchy / multi-token gating.

### 12.1 Research Note: Local Low/No-GPU Neurosymbolic & Restricted-Output Architecture

- Detailed feasibility & architecture analysis written to `lifeImage/data/library/li119/LOCAL_NEUROSYMBOLIC_EXTRACTOR_NOTE.md`: synthesizes `R1–R6` empirical findings (`det_extract` `22.45%` unescalated coverage, `86` collision traps vs `14` clean aliases, `216` sector-only fine domains + `+19.21 pp` downward expansion gain, Stage 1–3 LLM copy/cadence defects) into a 4-layer CPU/low-RAM design (symbolic scaffold → calibrated CPU classifiers → optional grammar-constrained `1B–3B` local small LLM → deterministic `LI.124` verifier) with concrete gains, limits, and a phased evaluation roadmap.

---

## 13. Track A (Bulk Registry Expansion + Semantic Linter) & Track B (Network-Aware Domain Refinement)

### 13.1 Track A: Anti-Nonsense Semantic Linter & Registry Compiler (`R7`: `130` Events -> `424` Cumulative)

- **Semantic & Provenance Linter (`lifeimage/event_statement_lint.py`, `tests/test_event_statement_lint.py`):**
  - Enforces deterministic predicate-object/role ontology rules rejecting nonsensical synthetic statements (e.g., `"produced an exam"`, `"consumed a birthday"`, `"participant in a credential"`, `"attended a degree"`, `"consumed a flu"`), template/taxonomy acronym leaks (`ISCO`, `NACE`, `ATUS`, `HETUS`, `ISCED`, `engaged in the activity of`), T1 `(a)–(d)` whole-population conversion & literal cadence checks, strict `credentials._validate_prevalence_checked` schema rules, and canonical domain membership.
  - Passes cleanly (`0` errors) across all **`294` R1–R6** events (`strict_credentials=False`) and all **`130` R7** events (`strict_credentials=True`).
- **Source-First Registry Compiler (`tools/build_registry_events.py`):**
  - Compiles official multi-dimensional Eurostat JSON-stat tables (`tus_00age`, `ilc_scp03`, `ilc_scp07`, `ilc_scp19`, `hlth_ehis_cd1e`, `hlth_ehis_mh1e`, `hlth_ehis_fv3e`, `isoc_ci_ac_i`, `educ_uoe_grad02`, `lfsa_egais`, `lfsa_eisn2`, `crim_off_cat`, `crim_just_job`, `demo_pjanbroad`, `demo_pjangroup`) + `onet_dwa.jsonl` activity framing into structured semantic specs (never Cartesian mechanical templates).
  - **All `13 / 13` unique cited Eurostat URLs verified live `HTTP/1.1 200 OK`** via `/usr/bin/curl`.
- **Round 7 Output (`events_r7_2026-12-10.jsonl`, `events_r1_r7_2026-12-10.jsonl`, `blind_v12_r7_{batch,answers}.jsonl`, `blind_v12_r1_r7_{batch,answers}.jsonl`):**
  - **Count & Track Split (`130` R7 -> `424` R1–R7 cumulative):** **`50` `universal_floor`**, **`66` `high_value`** (Vocational/Bachelor/Master/PhD credentials + O\*NET-framed occupations across arts, trades, care, law, journalism, veterinary, forestry, public service, science), **`14` `negative_utility`** (**`5` `investigator` / `5` `victim` / `4` `perpetrator`**, non-graphic institutional/court framing).
  - **Domain & Privileged Rarity Depth:** Covers **`91` coarse domains** and **`48` distinct canonical fine domains (`f.*`)** (up from `0` intended fine domains in R1–R6); **`129 / 130` (`99.2%`)** carry multi-stage `share_global_by_stage`, **`88 / 130` (`67.7%`)** carry empirical multi-point `share_by_relative_age` curves, and **`88 / 130` (`67.7%`)** carry `context_rates`.
  - **`LI.124` Gate Clearance:** On R7 (`130`): **`102` (`78.5%`) `rarity >= 0.80`**, **`130` (`100.0%`) `freq >= 0.70`**, **`130` (`100.0%`) `dur >= 0.70`**, **`102` (`78.5%`) all 3 gates** → **`236 / 424` (`55.7%`)** all 3 gates cumulatively across R1–R7.
  - **`blind.v12` Validation:** `130 / 130` R7 (`424 / 424` R1–R7) validated via `membership_wide.read_validated` with **`0` errors** and **`0` leaks**.

### 13.2 Track B: Network-Aware Domain-Map Refinement (`data/library/li119/domain_network_refinement/`)

All proposals staged non-destructively in `tools/domain_network_refine.py` (`tests/test_domain_network_refine.py`); canonical `seed_v3.jsonl`, `fine_v1.jsonl`, and `data/refinement/` left completely untouched:

- **Typed Multi-Parent Network Schema & Proposals (`DOMAIN_NETWORK_SCHEMA_NOTE.md`, `network_parent_proposals.jsonl`):**
  - Proposes normalized 1–3 `upstream` coarse parents (`validate_card`-compliant) PLUS secondary typed cross-cutting parents (`via_content`, `via_purpose`, `via_setting`, `via_competence`) and `overlap` edges for all **`216 / 216` sector-only fine domains (`multi_parent = 216 / 216`)**, preserving the tree-ish non-tree DAG structure per `DESIGN.md` L22.
- **Collision-Guarded Alias Pack (`alias_proposals_coarse_fine.jsonl`, `alias_collision_rejections.json`):**
  - **`1,189` multi-token & morphological aliases accepted across `1,130` domains**, while **`468` traps were rejected** by the `1,897`-card `Shortlister` collision guard (`286` cross-proposal conflicts, `124` `Shortlister` collision traps, `35` generic/short single tokens, `23` already owned by another domain). `0` duplicate normalized aliases across distinct domains.
- **Triage of `fine_v2_expanded_draft` & R1–R7 `LI.76` Leaves (`leaf_and_draft_triage.json`):**
  - Triaged all **`164` net-new `fine_v2_expanded_draft` cards** (`164 promote_as_new_fine` with multi-parent typed candidates) and **`376` R1–R7 `LI.76` recurring leaves** (`34 promote_as_alias`, `44 promote_as_cross_link`, `98 promote_as_new_fine`, `200 reject_or_defer`).
- **In-Memory Dry-Run Evaluation over `424` R1–R7 Events (`dryrun_eval_r1_r7.json`):**
  - **`det_extract`:** `unescalated_rate` **`20.05% -> 21.70%` (`+1.65 pp`)**, **`coarse_top1_acc` `33.73% -> 36.56%` (`+2.83 pp`)**, `shortlist_fine_coverage` **`61.79% -> 64.15%` (`+2.36 pp`)** (with `validate_card` passing on `1,897 / 1,897` in-memory cards).
  - **`LI.76` Matching & Leaf Decay (`427` extracted sub-events, `5,256` normalized blind labels):** baseline **`68` matched labels / `0.8806` leaves/event** → staged aliases **`93` matched / `0.8735` leaves/event** → triaged leaf promotion **`224` matched (`3.29x`) / `0.5667` leaves/event (`-35.6%`)**.

---

## 14. Joint Domain-Refinement + Relation-Typed Candidate Event Generation (`domain_refine_events` v1 Pilot)

- **Prompt & Pipeline (`prompts/domain_refine_events.v1.md`, `lifeimage/domain_refine_events.py`, `tools/build_domain_refine_events_batch.py`, `tests/test_domain_refine_events.py`):**
  - Combines typed multi-parent domain network refinement (`verdict in {"accept_new_fine", "accept_alias", "reparent_multi", "reject"}`, `1..3` coarse `c.*` `upstream` parents summing to `1.0`, secondary `typed_parents` across `via_content`/`via_purpose`/`via_setting`/`via_competence`/`overlap`) with generation of **3–5 natural candidate event statements** showcasing **`>= 3` distinct relation types** (`form`, `content`, `outcome`, `setting`, `competence`, `impacted`) in the same LLM batch task.
  - Enforces strict `event_statement_lint.lint_statement` compliance (`0` nonsense verb-object errors or acronym leaks), forbids fabricated statistics/URLs, and exports validated events to a bank refinement queue (`status: "awaiting_rarity_sourcing"`, carrying `suggested_source_hint` for downstream Track A rarity sourcing).
- **20-Domain Pilot (`data/library/li119/domain_refine_events/pilot_20_{batch,answers,candidate_events_queue.jsonl,summary.json}`):**
  - **`20 / 20`** pilot tasks passed `domain_refine_events.validate_answer` with **`0` errors**: `reparent_multi = 9`, `accept_new_fine = 6`, `accept_alias = 1`, `reject = 4` (`f.assisting_caring`, `new.domestic_sphere`, `new.indoor_space`, `new.personal_sphere`).
  - **Typed parent edges proposed:** `via_setting` (`22`), `via_purpose` (`10`), `via_competence` (`8`), `overlap` (`7`), `via_content` (`6`).
  - **Queued candidate events:** **`66`** across **`16`** refined domains (`0` lint errors): `form = 17`, `outcome = 15`, `setting = 10`, `content = 9`, `impacted = 8`, `competence = 7`; tracks: `universal_floor = 37`, `high_value = 23`, `negative_utility = 6`.
  - **Verification:** `pytest -q tests/test_domain_refine_events.py tests/test_event_statement_lint.py tests/test_domain_network_refine.py tests/test_domain_refine.py tests/test_schemas.py` → **`88 passed, 1 skipped`**.

### 14.1 `domain_refine_events` v2 Strict Confidence Scoring & Wave 1 Staged Batch

- **Confidence-Everywhere Upgrade (`prompts/domain_refine_events.v2.md`, `lifeimage/domain_refine_events.py`, `lifeimage/event_statement_lint.py`, `tests/test_domain_refine_events.py`):**
  - Enforces calibrated confidence scores strictly in `(0.0, 1.0)` on every `v2` domain refinement field (`verdict_confidence`, `name_confidence`, `aliases[].confidence`, `upstream_confidences`, `typed_parents[].confidence`), every generated candidate event attribute (`confidences: {relation_type, agency, cadence, track, naturalness}`), and optional `intended_domains[].confidence` in `event_statement_lint`.
  - Preserves all confidence scores through `extract_bank_event_queue` onto exported bank-refinement queue items alongside `summary["confidence_stats"]`.
- **Staged Unanswered Wave 1 Batch (`data/library/li119/domain_refine_events/wave1_100_batch.jsonl`):**
  - Generated **`100` fresh candidate domains** (`v2`, excluding `pilot_20_batch.jsonl`), ready to execute upon resume.





### 14.2 LI.130 weighting supersedes the staged Wave 1

`wave1_100_batch.jsonl` is left unanswered and unused: only 32% of its candidates fall in the six high-value fields (education, policy and governance, health, academia, science, the arts). The wave is rebuilt by `tools/build_domain_refine_events_batch.py` (default mode) as `domain_refine_events.v2.pilot10.jsonl` and `domain_refine_events.v2.wave1.part0..3.jsonl` under `data/batches/`, each batch holding at least `refine.li130_share` (0.7) in the six fields (`lifeimage/li130.py`, `tests/test_li130_refine_batches.py`), with credential and standards concepts from `data/library/li130/credential_standards_concepts.json`.
