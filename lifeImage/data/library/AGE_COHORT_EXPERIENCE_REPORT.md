# LI.115 / LI.117 / LI.119 Fractal Batch 1: Age, Birth Cohort, and Prior Experience Research

- **Deliverable JSON:** [age_cohort_experience_sample1_2026-12-07.json](age_cohort_experience_sample1_2026-12-07.json)
- **Target Schema Commit:** `origin/claude/inspiring-cannon-uxvdxq` (`fa83aa27`)
- **Coverage:** 10 non-STEM library event types (`event_types_v3.jsonl`, disjoint from the 2 types in `hetus_map.json` plus from-birth `et.s02.0065`) + 5 credential records (`credentials_v1.jsonl`).

## 1. Empirical Direction Diversity Across the 10 Non-STEM Event Types

All age and cohort curves validate cleanly with 0 errors against `lifeimage.credentials._validate_prevalence_checked`. Age shapes come from cross-sectional official age bands, while `share_by_birth_cohort` comes from repeated survey waves at a fixed age band to avoid confusing period trends with age:

| `task_id` | Event Type | Base `p` | Age Direction | Verified Age Source | Verified Birth-Cohort Source | Pure Radius | Sample `rarity_scores` Radii (young / mid / older) |
|---|---|---:|---|---|---|---|---|
| `et.s02.0024` | playing video games with friends | `0.35` | `falling` | HETUS 2010 `AC733` (`16.35%` at `17.5y` -> `0.85%` at `65+`) | Eurostat `isoc_ci_ac_i` `I_IUGM` `Y25_34` (`2007-2014`) | `0.3640` | `0.3032` (`18y, b1985`) / `0.3885` (`45y, b1978`) / `0.4277` (`70y, b1978`) |
| `et.s02.0026` | doing household chores | `0.70` | `rising` | HETUS 2010 `AC321` (`20.85%` -> `46.05%`) | HETUS `AC321` `Y20-24` (`2000` vs `2010`) | `0.1503` | `0.1928` (`18y, b1988`) / `0.1499` (`45y, b1978`) / `0.1414` (`70y, b1978`) |
| `et.s02.0058` | giving physical care to a household child | `0.95` | `inverted_u` | HETUS 2010 `AC38A` (peaks `34.85%` at `25-44` vs `2.65%` / `0.95%`) | HETUS `AC38A` `Y20-24` (`2000` vs `2010`) | `0.1072` | `0.2121` (`18y, b1988`) / `0.1328` (`45y, b1978`) / `0.2403` (`70y, b1978`) |
| `et.s02.0051` | helping a non-household adult with housework | `0.10` | `inverted_u` | HETUS 2010 `AC42` (peaks `8.90%` at `45-64`) | Eurostat EU-SILC `ilc_scp19` `AC42A` `Y45-54` (`2015` vs `2022`) | `0.6074` | `0.6843` (`18y, b1973`) / `0.6111` (`45y, b1966`) / `0.6047` (`70y, b1966`) |
| `et.s02.0043` | volunteering in the community | `0.20` | `flat_adult_drop_elderly` | Eurostat EU-SILC `ilc_scp19` `AC41A` `2022` (`12.0%-13.8%` -> `8.0%`) | Eurostat `ilc_scp19` `AC41A` `Y25-34` (`2015` vs `2022`) | `0.5149` | `0.5149` (`18y, b1993`) / `0.4923` (`45y, b1986`) / `0.4947` (`70y, b1986`) |
| `et.s02.0037` | posting on social media | `0.40` | `falling` | Eurostat `isoc_ci_ac_i` `I_IUSNET` `2025` (`90.45%` -> `34.10%`) | Eurostat `I_IUSNET` `Y25_34` (`2011-2025`) | `0.4223` | `0.4223` (`18y, b1996`) / `0.4576` (`45y, b1982`) / `0.4929` (`70y, b1982`) |
| `et.s02.0038` | playing in a competitive school sports match | `0.25` | `falling` | HETUS 2010 `AC6A` (`21.30%` -> `9.30%`, corroborated by EHIS `hlth_ehis_pe3e`) | Eurostat EHIS `hlth_ehis_pe3e` `MV_AERO_SPRT` `Y25-34` (`2014` vs `2019`) | `0.4005` | `0.4013` (`18y, b1990`) / `0.4282` (`45y, b1985`) / `0.4360` (`70y, b1985`) |
| `et.s02.0068` | attending job-related training or a vocational course | `0.30` | `inverted_u` | Eurostat AES `trng_aes_100` `NFE` `2022` (peaks `50.2%` at `25-29` -> `34.8%` at `55-64`) | Eurostat `trng_aes_100` `NFE` `Y30-54` (`2007-2022`) | `0.4608` | `0.4632` (`18y, b1980`) / `0.4901` (`45y, b1965`) / `0.5015` (`70y, b1965`) |
| `et.s02.0092` | managing a chronic illness | `0.45` | `rising` | Eurostat EU-SILC `hlth_silc_04` `2024` `POP` (`14.6%` -> `65.2%`) | Eurostat `hlth_silc_04` `Y55-64` (`2015, 2022, 2024`) | `0.4066` | `0.4408` (`35y, b1965`) / `0.4252` (`45y, b1956`) / `0.3936` (`70y, b1956`) |
| `et.s02.0094` | signing a petition | `0.20` | `inverted_u` | Eurostat EU-SILC `ilc_scp19` `AC43A` `2022` (`7.1%` -> `8.4%` -> `3.4%`) | Eurostat `ilc_scp19` `AC43A` `Y30-54` (`2015` vs `2022`) | `0.5149` | `0.5539` (`18y, b1980`) / `0.5150` (`45y, b1973`) / `0.5266` (`70y, b1973`) |

## 2. Credentials Covered (`5` Records)

- `cred.isced.3_upper_secondary`: EU-27 LFS `edat_lfse_03` `ED3-8` across adult cohorts (`29.5–59.5`: `86.5% -> 75.1%`) plus pure fixed-age cohort series at `Y25-34` (`2005–2025`: `78.4% -> 86.5%`), aligned directly with baseline `p=0.788`; `typical_age = 19.0`.
- `cred.isced.6_bachelors`: Destatis 2025 median graduation age `23.6` + OECD EAG 2025 `DF_LSO_NEAC_DISTR_EA` `ISCED11A_6` (`13.506%` for `1965` cohort -> `26.138%` for `1995` cohort), anchored to `p=0.40` at `Y25T34` (`raw_survey_data` preserves unscaled OECD percentages).
- `cred.isced.7_masters`: Destatis 2025 median graduation age `26.3` + OECD EAG 2025 `ISCED11A_7` (`11.348%` `[1965]` -> `18.180%` `[1985]` -> `16.463%` `[1995]`), anchored to `share_pure=0.042` at `Y25T34`.
- `cred.isced.8_doctorate`: Destatis 2025 median conferral age `30.7` + OECD EAG 2025 `ISCED11A_8` direct shares (`1.293%` `[1965]`, `1.684%` `[1975]`, `1.763%` `[1985]`, `0.670%` `[1995]` vs `Y25-64` `1.3292%`), showing late-20s doctoral completion lag (`0.7541` at age 29.5 vs `0.7419` at age 59.5).
- `cred.lang.cefr_b2_certified`: Eurostat AES `edat_aes_l31` `PROF` (2022 EU-27 `Y18-24: 34.9%`, `Y25-29: 36.3%`, `Y30-54: 28.6%`, `Y55-64: 20.4%`, ref `Y25-64: 27.6%`) + `Y25-29` wave series (`24.8% [2007] -> 36.3% [2022]`), scaled to global `p=0.012137`.

> **APC caveat (degrees):** For `cred.isced.6_bachelors`, `cred.isced.7_masters`, and `cred.isced.8_doctorate`, single-wave 2025 cross-sectional adult attainment mixes historical cohort expansion with completion timing (`apc_note` attached). Do not double-apply `share_by_relative_age` and `share_by_birth_cohort` on post-graduation adults without longitudinal decomposition.

## 3. Code & Data Observations for Cloud Integration

1. **`actor_radius._record` only passes `hetus_map.json` age curves today (`actor_radius.py:55-60`):**
   `actor_radius._record` copies `share_by_birth_cohort` and `share_by_prior_experience` from `entry["prevalence"]`, whereas `typical_age` and `share_by_relative_age` are only injected via `_hetus_rows()` from `hetus_map.json`. Extending `_record()` to copy `typical_age` and `share_by_relative_age` when present on `entry["prevalence"]` (and/or adding the 6 `hetus_map_candidate` entries `AC733`, `AC321`, `AC38A`, `AC42`, `AC6A`, `AC43` to `hetus_map.json`) would immediately light up all 10 types without changing `credentials.rarity_scores()`.
2. **Honest `share_by_prior_experience` data gap & OECD job-tenure benchmark:**
   Public Eurostat (`tus_00age`, `ilc_scp19`, `isoc_ci_ac_i`, `trng_aes_100`, `hlth_silc_04`) and OECD (`DF_LSO_NEAC_DISTR_EA`, `DF_TENURE_FREQ`) APIs do not publish event participation shares conditioned on years of prior practice. Rather than fabricating curves, `share_by_prior_experience` is omitted from these 10 daily-life event types and 5 academic/language credentials. Separately, exact OECD 2024 `DSD_TENURE@DF_TENURE_FREQ` job-tenure distribution (`<1y: 18.38%`, `1-2y: 15.79%`, `3-4y: 13.56%`, `5-9y: 18.57%`, `>=10y: 33.44%`, cumulative `>=y` survival `[1.0, 0.8135, 0.6556, 0.5200, 0.3344]`) is included under `tenure_benchmarks` for future tenure-milestone event types.
3. **Validation checks run on `fa83aa27`:**
   - All 15 items (`10` event types + `5` credentials) passed `credentials._validate_prevalence_checked`.
   - Cloud test slice: `133 passed` (`tests/test_actor_radius.py tests/test_credentials*.py`).
   - Local test slice: `45 passed` (`tests/test_credentials*.py`).
