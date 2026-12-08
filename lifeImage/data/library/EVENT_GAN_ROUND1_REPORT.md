# Event-Domain GANesque Expansion — Round 1 (`LI.120`)

- **Branch:** `wip/li120-event-gan-expansion` (branched from `origin/claude/inspiring-cannon-uxvdxq`)
- **Deliverable JSONL:** `lifeImage/data/library/event_types_gan_round1_2026-12-08.jsonl` (`12` surviving event types across `12` distinct thin sectors)
- **Hydrogen Subagent Interpretation:** Mapped `"hydrogen subagents"` to the lightest/fastest subagent tier (`Model="flash_lite"` via `invoke_subagent`) for both `hydrogen_generator` and blind `hydrogen_discriminator` agents (element 1 = lightest runner tier). Asking lead to confirm this interpretation with the author.

## 1. Generator / Discriminator Adversarial Log

Standing isolation respected throughout: no generator or discriminator opened `lifeImage/data/gold/` or `lifeimage/label_match.py`; child scenarios used synthetic personas only; discriminators never saw generator reasoning.

1. **Round 1a (16 proposed -> 0 structural survivors):**
   - Three parallel `hydrogen_generator` (`flash_lite`) subagents proposed 16 candidates across thin sectors reading `/tmp/li_gan_r1/thin_sectors_brief.json` (>3,500 lines).
   - **Adversarial failure caught:** Because the domain brief exceeded single-read bounds (`read_file` 800-line limit), all 16 candidates invented invalid coarse/fine domain IDs (`c.econ`, `c.gov`, `c.health`, `c.housing`, `c.transitions`, `f.tech`, etc.), 5 omitted `setting_hint`/`prevalence`, and `doing a load of colored laundry` / `nursing a newborn infant` overlapped existing `event_types_v3.jsonl` entries. Meanwhile, `flash_lite` Discriminator 1 rubber-stamped its 8 items, proving `flash_lite` discriminators require a compact `<450`-line reference brief + explicit structural gate.
2. **Round 1b (15 proposed -> 13 discriminator-kept, 2 rejected, 1 domain-upgraded):**
   - Rebuilt a compact **414-line** domain packet (`/tmp/li_gan_r1/compact_brief_r1b.json`) naming exact `seed_v3.jsonl` `c.*` and `fine_v1.jsonl` `f.*` IDs plus all `107` existing `event_types_v3.jsonl` names.
   - Re-ran 3 parallel `hydrogen_generator` (`flash_lite`) subagents -> `15` candidates with `0` invalid domain IDs and `0` invalid `agency_mix` entries.
   - Two fresh blind `hydrogen_discriminator` (`flash_lite`) subagents audited all 15 and rejected **2**:
     - `cand.r1b.04` (*making a deliberate ethical choice*, `s.meaning`): rejected as an overly abstract mental category rather than a concrete life event, with wrong `subject` agency.
     - `cand.r1b.06` (*sleeping through a full night*, `s.self_care`): rejected as duplicating `settling a baby to sleep` / infant sleep milestones.
   - Also caught `cand.r1b.12` (*visiting a museum or historical site*) using `c.crafts_hobbies` when `seed_v3.jsonl` contains exact `c.cultural_visits`, and `cand.r1b.01` having `_prerequisites` typo.
3. **Round 1c (3 repaired -> 3 kept):**
   - One `hydrogen_generator` (`flash_lite`) generated replacements for `s.meaning` (`attending a regular religious worship service`), from-birth `s.self_care` (`undergoing a well-baby developmental checkup`, `[0, 2]`), and `s.leisure` (`visiting a museum or heritage site` under `c.cultural_visits`). Blind discriminator (`flash_lite`) approved all 3 as non-duplicative and cleanly domained.
4. **Final Round 1 selection (`12` survivors):**
   - Selected 1 clean survivor per thin sector across 12 distinct sectors (`et.gan1.0001`..`et.gan1.0012`), fixing the `_prerequisites` key typo on `et.gan1.0001`, normalizing `frequency`/`duration` keys to exact `library.validate_event_type_v3` shapes, and grounding prevalence in verified HTTP 200 Eurostat/HETUS/UN WPP statistics (or honest `kind="estimate"`, `confidence <= 0.40` where unsourced).

## 2. Survivors, Agency, Pre-Mappings, and Sources

| `task_id` | Sector | Event Type (`<= 8` words) | Domains (Channel) | `lvl` | Stages / From-Birth | Key Role Agency Mix | Prevalence `p` & Source (`note` host cited) |
|---|---|---|---|---:|---|---|---|
| `et.gan1.0001` | `s.consumption` | ordering personal goods online | `c.retail_shopping` (`doing`), `c.shopping_errands` (`doing`) | 2 | young adult..older | `shopper`: `participant 0.8, producer 0.1, beneficiary 0.1` | `0.5979` Eurostat `isoc_ec_ibuy` `I_BLT12` 2019 (`ec.europa.eu`) |
| `et.gan1.0002` | `s.public` | submitting an annual tax return | `c.taxation_compliance` (`doing`), `c.government_services` (`doing`) | 2 | young adult..older | `taxpayer`: `participant 0.7, producer 0.3` | `0.2931` Eurostat `isoc_ciegi_ac` `I_IGOVTAX1_SLF` 2023 (`ec.europa.eu`) |
| `et.gan1.0003` | `s.mobility` | riding an intercity train | `c.public_transport` (`doing`), `c.tourism_travel` (`doing`) | 2 | adolescence..older | `passenger`: `participant 0.9, beneficiary 0.1` | `0.6541` Eurostat `tour_dem_toage` `N_GE1` 2024 proxy (`ec.europa.eu`) |
| `et.gan1.0004` | `s.meaning` | attending a regular religious worship service | `c.religion_worship` (`doing`), `c.religious_community` (`knowing`) | 2 | mid childhood..older | `participant`: `1.0`, `officiant`: `producer 1.0` | `0.35` honest `estimate` (`conf 0.40`) + HETUS `AC43` shape (`ec.europa.eu`) |
| `et.gan1.0005` | `s.self_care` | undergoing a well-baby developmental checkup | `c.preventive_health` (`doing`), `c.medical_care` (`knowing`) | 2 | **infancy `[0,2]` (`LI.103`)** | `baby`: `subject 1.0`, `parent`: `participant 0.8, producer 0.2` | `0.85` honest `estimate` (`conf 0.40`, no `typical_age` per `LI.103`; `population.un.org`) |
| `et.gan1.0006` | `s.home` | repairing a faulty home fixture | `c.home_repair_diy` (`doing`), `c.household_planning` (`knowing`) | 2 | adult, older | `handyman`: `producer 1.0`, `resident`: `beneficiary 1.0` | `0.45` Eurostat HETUS `tus_00age` `AC35` 2010 (`ec.europa.eu`) |
| `et.gan1.0007` | `s.nature` | tending a vegetable or flower garden | `c.household_gardening` (`doing`), `c.outdoor_recreation` (`knowing`) | 2 | adult, older | `gardener`: `producer 1.0` | `0.40` Eurostat HETUS `tus_00age` `AC34A` 2010 (`ec.europa.eu`) |
| `et.gan1.0008` | `s.harm` | experiencing a phishing or payment scam | `c.fraud_deception` (`doing`), `c.cybercrime` (`knowing`) | 3 | young adult..older | `victim`: `subject 1.0`, `fraudster`: `producer 1.0` | `0.12` honest `estimate` (`conf 0.30`; `isoc_cisci_ax20` 0 rows -> no invented age curve; `population.un.org`) |
| `et.gan1.0009` | `s.transitions` | becoming a parent for the first time | `c.birth_of_child` (`doing`), `c.family_ties` (`knowing`) | 3 | young adult, adult | `new parent`: `subject 1.0`, `partner`: `participant 1.0` | `0.78` Eurostat `demo_frate` EU-27 2023 age fertility (`ec.europa.eu`) |
| `et.gan1.0010` | `s.leisure` | visiting a museum or heritage site | `c.cultural_visits` (`doing`), `c.cultural_identity` (`knowing`) | 2 | mid childhood..older | `visitor`: `participant 0.8, producer 0.1, beneficiary 0.1` | `0.409` Eurostat EU-SILC `ilc_scp03` `AC523H` 2015 (`ec.europa.eu`) |
| `et.gan1.0011` | `s.technology` | using online banking for bill payments | `c.digital_tool_use` (`doing`), `c.cybersecurity` (`knowing`) | 2 | young adult..older | `account holder`: `producer 0.8, participant 0.1, beneficiary 0.1` | `0.6966` Eurostat `isoc_ci_ac_i` `I_IUBK` 2025 (`ec.europa.eu`) |
| `et.gan1.0012` | `s.family` | eating a shared family meal | `c.family_rituals` (`doing`), `c.parenting_young_children` (`knowing`) | 1 | **infancy, early child `[0,6]` (`LI.103`)** | `family member`: `participant 0.8, beneficiary 0.2`, `caregiver`: `producer 0.8` | `0.99` Eurostat HETUS `tus_00age` `AC02` 2010 (`ec.europa.eu`) |

## 3. Field Balance & Verification Summary

- **Coarse-sector field balance (12 survivors):** `1` event each across all 12 thin sectors (`s.consumption`, `s.public`, `s.mobility`, `s.meaning`, `s.self_care`, `s.home`, `s.nature`, `s.harm`, `s.transitions`, `s.leisure`, `s.technology`, `s.family`) -> **max sector share `8.33%`**, **`0` sectors above `25%`**. *(Note: if mapped purely via first `links[rel=upstream]` in `seed_v3.jsonl`, `c.household_gardening` links first to `s.home` and `c.birth_of_child` links first to `s.family`, which would yield `s.home=2` and `s.family=2`, still `16.7% <= 25%`.)*
- **Life-stage & LI.103 coverage:** All 7 stages covered (`infancy: 2`, `early childhood: 1`, `middle childhood: 2`, `adolescence: 3`, `young adulthood: 8`, `adulthood: 10`, `older age: 9`), including **2 from-birth `LI.103` acts** (`et.gan1.0005`, `et.gan1.0012`) verified unmoved by actor age (`actor_radius["privileged"] == actor_radius["pure"]`).
- **Validators & dry-run ingest:**
  - `library.validate_event_type_v3`: `0` errors across all 12 items (and across all `107 -> 119` merged dry-run `event_types_v3.jsonl` lines; `0` ID/name collisions).
  - `credentials._validate_prevalence_checked`: `0` errors across all 12 `prevalence_extended` objects.
  - `credentials.note_citation_warnings`: `0` warnings across all 12 notes (`<= 600` chars).
  - `agency_mix.validate_agency_mix`: `0` errors across all roles (`et.gan1.0001` shopper strictly `0.8/0.1/0.1`).
  - `pytest` on cloud dev (`tests/test_library_v3.py tests/test_actor_radius.py tests/test_credentials*.py`): **`163 passed`**.
