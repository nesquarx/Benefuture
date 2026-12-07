# Credential Equivalence & Provisional Rarity Report (`LI.107`)

**Date:** 2026-12-06  
**Companion dataset:** `equivalence_2026-12-06.json` (`104` machine-readable records across all 6 categories)  
**Branch:** `wip/li107-equivalence`  
**Methodology governance:** `LI.100` (`lifeimage.depth.prevalence_radius`) and `library.estimate_confidence_cap = 0.5`

---

## Executive Summary

When a credential lacks a direct population census count, `lifeimage` places it on the concentric life map by mapping it to a statistical equivalent with a known numerator, cohort denominator, and population share `share`. Because cross-register equivalence introduces definitional and take-up uncertainty, every provisional estimate in `equivalence_2026-12-06.json` carries a confidence strictly in `(0, 0.5]`, bounded by `library.estimate_confidence_cap = 0.5`.

Key empirical calibrations from the 6 requested categories:

1. **Certified language proficiency is ~6x–14x rarer than self-reported proficiency.** Eurostat AES 2022 shows **32.35%** of EU-27 adults (25–64) self-report `>= B2` foreign-language skill (`20.62%` at `Proficient` C1/C2), whereas cumulative external certificate holders (Cambridge B2/C1, DELF/DALF, Goethe, DELE, IELTS, TOEFL) sit near **~5.5%** (B2+) and **~1.5%** (C1+) in EU-27 working-age cohorts, and **~1.21%** (B2+) / **~0.34%** (C1+) globally.
2. **Licensed professions cluster in `r = 0.72–0.79`, with massive cross-country spread.** Practising physicians span **0.11%** of `15–64` adults in India (`0.723/1,000` total pop) to **0.73%** in Germany (`4.534/1,000`), world average **0.29%** (`1.8609/1,000`). Bar-admitted lawyers range from **0.62%** of `15–64` adults in the US (`1,374,720`) to **~0.12%** globally (`~6.5M`).
3. **Gaokao selectivity depends steeply on tier and denominator (`sitters` vs `age-18 cohort`).** Using China's 2024 MOE intake (`10.69M` total HEI, `5.01M` four-year `benke`), **63.55%** of the WB age-18 cohort (`~16.82M`) enter any tertiary education and **29.78%** enter four-year bachelor programs; traditional *yiben* (~**10.77%** of age cohort / **13.5%** of `13.42M` sitters), Double First-Class (**4.95%** / **6.2%**), and Project 985 (**1.28%** / **1.6%**) step monotonically outward (`r = 0.30 -> 0.72`).
4. **Major global cloud, networking, and PM certifications fall around 1 in 3,500–33,000 working-age adults (`r = 0.80–0.83`).** Official active unique AWS Certified individuals (`1.05M`) represent **0.0196%** of global `15–64` adults (`r = 0.8040`); PMP sits near **0.0280%** (`~1.50M` estimated active PMP out of `1,759,999` active PMI certs, `r = 0.7991`), while unpublished Azure role-based (`~0.0149%`), Cisco CCNA (`~0.0112%`), and CCNP (`~0.0030%`) remain lower-confidence structural estimates (`0.20`).
5. **Transport credentials expose administrative-register artefacts.** Global STCW maritime officers (`~1.137M`, **0.0183%** of `15+`, `r = 0.8050`) and civil pilots (`ATPL 0.0066%`, `CPL 0.0039%`, `PPL 0.0069%`, `r = 0.818–0.826`) are genuinely rare globally. By contrast, Germany's KBA register holds `3,893,209` category `C/CE` licences (**5.61%** of `18+`) largely from pre-1999 grandfathered conversions, whereas Eurostat (`OC83`) + IRU indicate active commercial EU-27 Code 95 HGV drivers are closer to **~1.54%** of working-age `15–64` adults (`~4.4M`).
6. **Regional ISCED splits correct the bank's OECD/EU bias.** While `cred.isced.3_upper_secondary` (`0.788` EU proxy) closely tracks Germany (`0.819`) and UK (`0.805`), it overstates China (`0.318`), India (`0.413`), and South Africa (`0.480`). Likewise, `cred.isced.8_doctorate` (`0.013` OECD proxy) overstates the population-weighted global adult doctorate share (**~0.0030**, `0.30%`) by ~4x (China `0.12%`, India `0.08%`, Indonesia `0.04%`).

---

## Methodology, Denominators & `LI.100` Mapping

Every record maps `share` onto radial depth `r in [0, 1]` via `lifeimage.depth.prevalence_radius(cohort_stage, share)` using canonical stage keys (`child`, `adolescence`, `adult`).

### Population Denominators Used

| Region | Total Population (WB 2025) | Aged `15–64` (WB 2025) | Aged `15+` / Adult Proxy (WB 2025 / Eurostat 2024) |
|---|---:|---:|---:|
| World (`WLD`) | `8,215,424,893` | `5,355,513,094` (`65.19%`) | `6,210,113,816` (`75.59%` aged `15+`) |
| European Union (`EUU` / `EU27_2020`) | `451,127,411` | `285,788,232` (`63.35%`) | `369,934,119` (`18+`, Eurostat 2024); `239,046,574` (`25–64`) |
| United States (`USA`) | `341,784,857` | `220,498,172` (`64.51%`) | `283,342,847` (`15+`) |
| Germany (`DEU`) | `83,491,249` | `52,107,640` (`62.41%`) | `69,450,873` (`18+`, Eurostat 2024) |
| United Kingdom (`GBR`) | `69,487,000` | `44,007,878` (`63.33%`) | — |
| China (`CHN`) | `1,406,585,000` | `980,126,399` (`69.68%`) | `16,818,494` single-year age-18 cohort (`SP.POP.1519 / 5`) |
| India (`IND`) | `1,463,865,525` | `1,001,696,269` (`68.43%`) | — |
| Brazil (`BRA`) | `212,812,405` | `147,123,684` (`69.13%`) | — |

---

## 1. Language Certificates by CEFR Level

### Equivalent Chosen & Why
External language diplomas (`DELF B2/DALF C1`, `Goethe B2/C1`, `DELE B2/C1`, `Cambridge B2 First / C1 Advanced`) and scorecards (`IELTS 7.0+`, `TOEFL iBT 95/100+`) certify CEFR Independent (`B2`) or Proficient (`C1/C2`) foreign-language mastery:
- **ETS Official Concordance & CEFR Mapping:** ETS maps **CEFR B2 = TOEFL iBT 72–94** (IELTS `5.5–6.5`) and **CEFR C1 = TOEFL iBT 95–113** (IELTS `7.0–8.0`), with `TOEFL 100` sitting at the upper edge of IELTS `7.0` / lower `7.5` and representing the **top 26%** of 2025 TOEFL iBT examinees (`74th` percentile in ETS 2025 Table 2).
- **Eurostat AES 2022 Anchor (`edat_aes_l21`, `edat_aes_l31`):** Across EU-27 adults aged `25–64`, **74.7%** (`100 - 25.3`) know at least one foreign language; of those, **27.6%** self-report *Proficient* (C1/C2 -> **20.62%** of all `25–64` adults), **31.4%** *Good* (B1/B2 -> **23.46%**), and **40.5%** *Basic* (A1/A2). Splitting *Good* 50/50 between B1 and B2 places the EU-27 self-reported `>= B2` ceiling at **32.35%**.
- **From Self-Reported Skill to External Certificate:** Most adults acquire languages through school without taking an external diploma, while exam volume is concentrated in university/migration cohorts (`Cambridge >7M/yr` incl. IELTS/Young Learners; `IELTS >4M/yr`; `DELF/DALF >513k/yr` across A1–C2). Accordingly, formal certificate prevalence in working-age cohorts is anchored by applying a provisional external certification take-up factor (`~17%` of self-reported B2+ in EU, `~7.3%` at C1+) cross-checked against multi-cohort cumulative exam issuances.

### Sourced Inputs
- Eurostat AES 2022 `edat_aes_l21` & `edat_aes_l31`: `EU27_2020` `0 languages = 25.3%`, `Proficient = 27.6%`, `Good = 31.4%`, `Basic = 40.5%`. Selected EU variation: NL (`93.0%` >=1 lang, `38.7%` Prof), SE (`95.9%`, `51.0%` Prof), DE (`87.7%`, `28.0%` Prof), FR (`77.4%`, `24.5%` Prof), ES (`56.3%`, `32.4%` Prof), IT (`67.9%`, `14.6%` Prof).
- ETS CEFR-TOEFL-IELTS concordance PDF (`72–94 = B2`, `95–113 = C1`, `94–101 = IELTS 7.0`) and 2025 TOEFL iBT Summary (`100 = 74th percentile`, top `26%`).
- IELTS global benchmark (`>4M tests/yr`, mean `>6.0`), Cambridge English (`>7M exams/yr` incl. IELTS/CEQs/YL), DELF/DALF (`>513k candidates/yr` across A1–C2).
- **Blocked/unavailable from local:** `coe.int` returned HTTP 403 Cloudflare; `goethe.de` returned HTTP 403; no open verified annual candidate count was retrieved for `DELE`, so Goethe and DELE remain folded into the EU/World CEFR aggregate rather than standalone unverified lines.

### Arithmetic & Implied `LI.100` Radii

| Instrument | Band | Region | Share | Arithmetic | `LI.100` Radius (`adulthood`) | Conf. |
|---|---|---|---:|---|---:|---:|
| Eurostat AES Self-Reported B2+ ceiling | Proficient + 0.5×Good | EU-27 | `0.323451` | `0.747 × (0.276 + 0.5×0.314)` | `0.4507` | `0.35` |
| Eurostat AES Self-Reported C1/C2 ceiling | Proficient | EU-27 | `0.206172` | `0.747 × 0.276` | `0.5108` | `0.40` |
| Certified Foreign Language B2+ | CEFR B2+ (certified) | EU-27 | `0.055000` | `0.3235 × ~0.17` external take-up (`~13–15M / 239–286M`) | `0.6873` | `0.25` |
| Certified Foreign Language C1+ | CEFR C1+ (certified) | EU-27 | `0.015000` | `0.2062 × ~0.073` external take-up (`~3.6–4.3M / 285.8M`) | `0.7374` | `0.25` |
| Certified Foreign Language B2+ | CEFR B2+ (certified) | World | `0.012137` | `~65M` cumulative unique B2+ holders `/ 5,355.5M` | `0.7440` | `0.20` |
| Certified Foreign Language C1+ | CEFR C1+ (certified) | World | `0.003361` | `~18M` cumulative unique C1+ holders `/ 5,355.5M` | `0.7650` | `0.20` |
| IELTS Band 7.0+ (active 2-yr) | Band 7.0–9.0 | World | `0.000381` | `4.0M × 2 yr × 0.85 unique × 0.30 (>=7.0) / 5,355.5M` | `0.7949` | `0.25` |
| TOEFL iBT 100+ (active 2-yr) | 100–120 (top 26%) | World | `0.000099` | `~1.2M × 2 yr × 0.85 unique × 0.26 / 5,355.5M` | `0.8134` | `0.20` |
| DELF B2 / DALF C1+ (lifetime cumulative) | DELF B2 or DALF C1/C2 | World | `0.000402` | `513k/yr × ~0.28 B2+ share × 15 cohorts / 5,355.5M` | `0.7942` | `0.20` |
| Cambridge B2 First / C1 Advanced (cumul.) | B2 First / C1 Advanced | World | `0.004901` | `7.0M/yr × ~0.25 CEQ B2/C1 × 15 cohorts / 5,355.5M` | `0.7598` | `0.20` |

### Confidence & What Would Change It
- **Self-reported AES (`0.35–0.40`):** High statistical precision on self-reported survey bands (`0.40` for `Proficient`, `0.35` where `Good` must split B1/B2).
- **Certified EU/World (`0.20–0.25`):** Would move into `0.40+` with (a) an AES or Eurobarometer question asking whether respondents hold an *external language certificate*, (b) disaggregated annual B2/C1 pass counts from Cambridge English, Goethe-Institut, Instituto Cervantes (DELE), and FEI, and (c) published unique annual TOEFL iBT test-taker totals.

---

## 2. Bar Admission, CPA/ACCA, Medical Licence & Registered Nurse

### Equivalent Chosen & Why
Each credential maps directly to **actively licensed / practising practitioners** divided by the working-age population (`15–64`, World Bank 2025) so career professionals compare cleanly on an adult basis:
- **Medical Licence & Registered Nurse/Midwife:** World Bank WDI / WHO `SH.MED.PHYS.ZS` and `SH.MED.NUMW.P3` (practising density per 1,000 total population), converted to total headcount and divided by `15–64` working-age adults.
- **Bar Admission:** National bar registers — ABA NLPS 2025 (`1,374,720` US active resident lawyers), BRAK 2026 (`~167,500` German Rechtsanwälte), SRA 2026 (`180,791` England & Wales practising solicitors), CCBE (`>1,000,000` lawyers across 46 European countries), and Eurostat `lfsa_egai2d` `OC26` (`6.084M` EU-27 legal, social & cultural professionals) — scaled to an EU-27 (`~900k`) and global (`~6.5M`) equivalent.
- **CPA / ACCA:** NASBA (`650,667` active US CPAs), ACCA (`266,100` qualified global members), and Eurostat `OC24` (`9.704M` EU-27 business/admin professionals) scaled to `~4.0M` statutory/chartered public accountants worldwide.

### Blocked Sources Skipped
- `americanbar.org` returned HTTP 403 Cloudflare (US NLPS 2025 figures verified via `legalnews.com` primary reporting); `bls.gov` returned HTTP 403 Akamai.

### Arithmetic & Implied `LI.100` Radii

| Credential | Region | Share (`15–64`) | Arithmetic | `LI.100` Radius | Conf. |
|---|---|---:|---|---:|---:|
| Medical Licence (Physicians) | World | `0.002855` | `1.8609/1k × 8,215.4M / 5,355.5M` | `0.7672` | `0.45` |
| Medical Licence (Physicians) | EU-27 | `0.006553` | `4.1513/1k × 451.1M / 285.8M` | `0.7558` | `0.45` |
| Medical Licence (Physicians) | USA | `0.005706` | `3.681/1k × 341.8M / 220.5M` | `0.7577` | `0.45` |
| Medical Licence (Physicians) | Germany | `0.007265` | `4.534/1k × 83.49M / 52.11M` | `0.7544` | `0.45` |
| Medical Licence (Physicians) | UK | `0.005212` | `3.301/1k × 69.49M / 44.01M` | `0.7590` | `0.45` |
| Medical Licence (Physicians) | China | `0.004466` | `3.112/1k × 1,406.6M / 980.1M` | `0.7611` | `0.45` |
| Medical Licence (Physicians) | India | `0.001057` | `0.723/1k × 1,463.9M / 1,001.7M` | `0.7809` | `0.45` |
| Medical Licence (Physicians) | Brazil | `0.003409` | `2.357/1k × 212.8M / 147.1M` | `0.7648` | `0.45` |
| Registered Nurse / Midwife | World | `0.006027` | `3.9287/1k × 8,215.4M / 5,355.5M` | `0.7570` | `0.45` |
| Registered Nurse / Midwife | EU-27 | `0.014183` | `8.985/1k × 451.1M / 285.8M` | `0.7391` | `0.45` |
| Registered Nurse / Midwife | USA | `0.020740` | `13.38/1k × 341.8M / 220.5M` | `0.7273` | `0.45` |
| Registered Nurse / Midwife | Germany | `0.019628` | `12.25/1k × 83.49M / 52.11M` | `0.7290` | `0.45` |
| Registered Nurse / Midwife | UK | `0.015078` | `9.549/1k × 69.49M / 44.01M` | `0.7372` | `0.45` |
| Registered Nurse / Midwife | China | `0.005261` | `3.666/1k × 1,406.6M / 980.1M` | `0.7588` | `0.45` |
| Registered Nurse / Midwife | India | `0.002514` | `1.720/1k × 1,463.9M / 1,001.7M` | `0.7690` | `0.45` |
| Registered Nurse / Midwife | Brazil | `0.007959` | `5.502/1k × 212.8M / 147.1M` | `0.7531` | `0.45` |
| Bar Admission (US active) | USA | `0.006235` | `1,374,720 / 220,498,172` | `0.7565` | `0.45` |
| German Bar (Rechtsanwälte) | Germany | `0.003214` | `~167,500 / 52,107,640` | `0.7656` | `0.45` |
| England & Wales Solicitors (UK basis) | UK | `0.004108` | `180,791 / 44,007,878` | `0.7622` | `0.40` |
| European Bar Admission (EU-27) | EU-27 | `0.003149` | `~900,000 / 285,788,232` | `0.7659` | `0.30` |
| Bar Admission (Global equivalent) | World | `0.001214` | `~6,500,000 / 5,355,513,094` | `0.7790` | `0.25` |
| US Active CPA (NASBA) | USA | `0.002951` | `650,667 / 220,498,172` | `0.7668` | `0.45` |
| ACCA Qualified Members (body only) | World | `0.000050` | `266,100 / 5,355,513,094` | `0.8228` | `0.45` |
| Global Chartered / CPA Equivalent | World | `0.000747` | `~4,000,000 / 5,355,513,094` | `0.7856` | `0.25` |

### Confidence & Doubts
- Country-level WB health (`0.45`), ABA/BRAK/NASBA/ACCA (`0.45`), and E&W SRA (`0.40`) rest on official registries; world lawyer (`0.25`) and global CPA (`0.25`) rolls would tighten if ILO 3-digit ISCO-08 (`261`, `2411`) country microdata were aggregated across India, China, Brazil, and ASEAN, and if dual-branch UK/civil-law judicial vs advocate scopes were normalised.

---

## 3. Gaokao Tiers

### Equivalent Chosen & Why
Rather than using Gaokao test-taker percentages alone (which inflate or distort selectivity across repeat test-takers — ~15–20% of the `13.42M` 2024 registrants), we map each admission tier onto **China's single-year age-18 birth cohort (`16,818,494` from WB 2025 `SP.POP.1519 / 5`)** while documenting the corresponding *per-sitter* share:
- **2024 MOE Statistical Bulletin intakes (`wpfork.com/93` digest):** `4,899,652` ordinary bachelor entrants + `109,619` vocational bachelor entrants (`= 5,009,271` 4-year `benke` entrants) + `5,679,401` short-cycle higher-vocational entrants (`= 10,688,672` total new HEI entrants; gross enrolment rate `60.8%`).
- **2024–2025 Gaokao registrants:** `13.42M` in 2024 (`chinadaily.com.cn`), `13.35M` in 2025 (`chinadaily.com.cn`).
- **Elite tiers:** Traditional *yiben* (first-tier / provincial special-control line proxy ~`13.5%` of sitters since most provinces merged `yiben` + `erben` into `本科批`), **Double First-Class** (`双一流`, `147` elite universities: `6%–7%` of sitters, midpoint `6.2%`, backed by British Council & Sixth Tone `+16k` in 2024 / `+20k` in 2025), and **Project 985** (`39` top universities: `~1.6%` national average).

### Arithmetic & Implied `LI.100` Radii

| Gaokao Tier | Region | Cohort Share (`16.82M`) | Per-Sitter Share (`13.42M`) | Arithmetic | `LI.100` Radius (`adolescence`) | Conf. |
|---|---|---:|---:|---|---:|---:|
| Any Tertiary Admission | China | `0.635531` | `79.6%` | `10,688,672 / 16,818,494` | `0.2992` | `0.40` |
| Four-Year Undergraduate (`Benke`) | China | `0.297843` | `37.3%` | `5,009,271 / 16,818,494` | `0.3815` | `0.40` |
| First-Tier (`Yiben` / Special-Control) | China | `0.107721` | `~13.5%` | `(13.42M × 0.135) / 16,818,494` | `0.4919` | `0.25` |
| Top-University (`Double First-Class`) | China | `0.049472` | `~6.2%` | `(13.42M × 0.062) / 16,818,494` | `0.5764` | `0.30` |
| Ultra-Elite (`Project 985`, top 39) | China | `0.012767` | `~1.6%` | `(13.42M × 0.016) / 16,818,494` | `0.7235` | `0.25` |

### Doubts & What Would Change Confidence
- `en.moe.gov.cn` timed out (`HTTP 000`) locally, so MOE 2024 intake was verified via `wpfork.com/93` alongside `chinadaily.com.cn`, British Council, and Sixth Tone.
- Provincial quota disparity is large (985 admissions are ~4–6% in Beijing/Shanghai/Tianjin vs ~1.0–1.4% in Henan/Guangdong), and formal *yiben* batches have largely been superseded by single undergraduate batches paired with special-control lines (`0.25` confidence). Provincial education-examination authority micro-releases for all 31 provinces would raise `yiben`/985 confidence to `0.45+`.

---

## 4. Cloud & Network Certifications (AWS, Azure, Cisco CCNA/CCNP) & PMP

### Equivalent Chosen & Why
Vendors divide between disclosed active counts and unpublished proprietary totals:
- **AWS Certification (verified disclosure, `0.45` confidence):** Amazon reports **1,050,000 unique AWS Certified individuals** holding `>1.42M` active certifications as of January 2025 (`aws.amazon.com/certification/`).
- **PMP (semi-disclosed, `0.35` confidence):** PMI's 2024 Annual Report documents **1,759,999 active PMI certifications** (all credentials incl. CAPM/ACP as of Dec 31, 2024), **211,917 PMPs bestowed in 2024**, and `>2.8M` cumulative PMI-certified professionals since 1984. Taking ~85% active share as PMP yields **~1,500,000** active PMP holders.
- **Azure & Cisco CCNA/CCNP (structural estimates, `0.20` confidence):** Neither Microsoft nor Cisco publishes live global active counts (`microsoft.com/investor/reports/ar24/` returned 403). We bound them against AWS (`1.05M`), EU-27 ICT professionals (`OC25 = 5,261,300` = `1.84%` of `15–64` in Eurostat 2024, implying ~`55–60M` global ICT pros), Microsoft's `>1.2M` cumulative `AZ-900` fundamentals milestone, and Cisco's estimated `45,000–48,000` active CCIEs (`591lab.com`).

### Arithmetic & Implied `LI.100` Radii

| Credential | Region | Share (`WLD 15–64`) | Arithmetic | `LI.100` Radius | Conf. |
|---|---|---:|---|---:|---:|
| AWS Certified (unique active) | World | `0.000196` | `1,050,000 / 5,355,513,094` | `0.8040` | `0.45` |
| Microsoft Azure (role-based active est.) | World | `0.000149` | `~800,000 / 5,355,513,094` | `0.8078` | `0.20` |
| Cisco CCNA (active est.) | World | `0.000112` | `~600,000 / 5,355,513,094` | `0.8117` | `0.20` |
| Cisco CCNP (active est.) | World | `0.000030` | `~160,000 / 5,355,513,094` | `0.8298` | `0.20` |
| PMI PMP (active est.) | World | `0.000280` | `~1,500,000 / 5,355,513,094` | `0.7991` | `0.35` |

### Doubts & What Would Change Confidence
- All five cluster tightly in `r = 0.799–0.830` despite `+/-40%` headcount uncertainty on Azure/Cisco because `prevalence_radius` compresses deep-tail log differences smoothly.
- Official Microsoft Learn active role-based headcount and Cisco 3-year active certification tables would raise Azure/CCNA/CCNP confidence from `0.20` to `0.45`.

---

## 5. Maritime (STCW Officer), Pilot (PPL/CPL/ATPL), Heavy Goods (C/CE) & Bus (D/DE) Licences

### Equivalent Chosen & Why
- **Maritime STCW Officer (World `15+`):** UNCTAD Review of Maritime Transport 2021 (citing BIMCO/ICS 2021) gives `857,540` officers out of `1,892,720` seafarers (`45.31%`). BIMCO/ICS 2026 (`bimco.org` press release) reports `2.57M` total seafarers and states that `22,747` additional officers/yr represent `2.0%`/yr growth — implying **~1,137,350** STCW-certified officers globally (`44.25%` of total seafarers).
- **Civil Pilots (World `15+`):** Anchored by four primary national registers covering **684,650** non-student pilots and **235,910** ATPLs (US FAA Dec 31, 2025: `174,155` PPL, `118,314` CPL, `181,742` ATPL; China CAAC `89,230` total / `29,995` ATPL; UK CAA `53,186` / `14,122` ATPL; India DGCA `25,001` / `10,051` ATPL) plus CAE 2025's **441,000** active working professional pilots (`382k` commercial + `59k` business aviation). Scaling to the rest of the world gives provisional active stocks of **~410,000 ATPL**, **~240,000 CPL-only**, and **~430,000 PPL**.
- **Heavy Goods (C/CE) & Bus (D/DE) Licences:** Germany KBA ZFER Jan 1, 2026 (`kba_2026.xlsx`) provides exact national administrative counts (`149,711 C + 3,743,498 CE = 3,893,209` and `51,896 D + 186,230 DE = 238,126` out of `69.45M` Germans `18+`). Cross-checking KBA `FE 4.2` by age alongside Eurostat `OC83` (`1,183.2k` total drivers in Germany, `8,298.9k` in EU-27) and IRU's 2025 European driver shortage (`502k` unfilled = `13%` of truck workforce -> `~3.86M` filled, `~4.4M` active HGV pool) exposes a major **grandfathering artefact**: over 2.19M German `CE` holders aged `45–49`+ hold legacy conversions rather than active commercial CPC Code 95 cards. Both the exact administrative KBA rates and the EU-27 active commercial Code 95 proxy are recorded.

### Arithmetic & Implied `LI.100` Radii

| Credential | Region | Population Basis | Share | Arithmetic | `LI.100` Radius | Conf. |
|---|---|---|---:|---|---:|---:|
| Maritime STCW Officer | World | `15+` (`6,210.1M`) | `0.000183` | `1,137,350 / 6,210,113,816` | `0.8050` | `0.40` |
| Pilot ATPL | World | `15+` (`6,210.1M`) | `0.000066` | `~410,000 / 6,210,113,816` | `0.8190` | `0.35` |
| Pilot CPL-only | World | `15+` (`6,210.1M`) | `0.000039` | `~240,000 / 6,210,113,816` | `0.8262` | `0.25` |
| Pilot PPL | World | `15+` (`6,210.1M`) | `0.000069` | `~430,000 / 6,210,113,816` | `0.8184` | `0.25` |
| Germany HGV C/CE (all ZFER) | Germany | `18+` (`69.45M`) | `0.056057` | `3,893,209 / 69,450,873` | `0.6847` | `0.45` |
| EU-27 Active HGV Code 95 | EU-27 | `15–64` (`285.8M`) | `0.015396` | `~4,400,000 / 285,788,232` | `0.7366` | `0.30` |
| Germany Bus D/DE (all ZFER) | Germany | `18+` (`69.45M`) | `0.003429` | `238,126 / 69,450,873` | `0.7647` | `0.45` |
| EU-27 Bus D/DE (extrapolated) | EU-27 | `18+` (`369.9M`) | `0.003400` | Scaled from DE `0.003429` & `OC83` | `0.7648` | `0.30` |

### Confidence & What Would Change It
- Full ICAO regional civil-aviation licence tables (`EASA`, Brazil `ANAC`, Canada `TC`, Australia `CASA`, Japan `JCAB`) would move CPL/PPL confidence from `0.25` to `0.45`. National EU driver-register dumps (`France SNPC`, `UK DVLA`, `Spain DGT`) and 3-digit Eurostat `OC833` microdata would confirm whether Germany's `0.343%` D/DE rate holds uniformly across EU-27 and isolate active `Code 95` CPC cardholders cleanly from legacy `Klasse 2/3` conversions.

---

## 6. Regional Equivalents for World-Level ISCED Records (`cred.isced.*`)

The shipped credential bank (`credentials_v1.jsonl`) stores single world-level shares for `cred.isced.1_primary` (`0.880`), `2_lower_secondary` (`0.779`), `3_upper_secondary` (`0.788`, EU 25–74 proxy), `5_tertiary` (`0.448`, EU 25–34 proxy), and `8_doctorate` (`0.013`, OECD 25–64 proxy). Mapping these to regional and national World Bank / OECD distributions shows where global proxies diverge sharply from regional reality:

| Level | Bank World Proxy | Lowest Region / Country | Highest Region / Country | Key Calibration Finding |
|---|---|---|---|---|
| `1_primary` (`child`) | `0.880` (`r = 0.118`) | Sub-Saharan Africa `0.689` (`r = 0.153`) | Europe & Central Asia `0.981` (`r = 0.103`) | Only SSA and MENA (`0.837`) sit materially below 94–98%. |
| `2_lower_secondary` (`adolescence`) | `0.779` (`r = 0.277`) | Sub-Saharan Africa `0.444` (`r = 0.338`) | North America `1.000` capped (`r = 0.250`), EAP `0.973` | Youth lower-secondary completion in SSA is <45% vs >89% in EU/EAP/NA. |
| `3_upper_secondary` (`adulthood`) | `0.788` (`r = 0.332`) | China `0.318` (`r = 0.453`), India `0.413` (`r = 0.418`) | USA `0.916` (`r = 0.312`), OECD `0.821` | EU 25–74 proxy (`78.8%`) severely overstates `25+` adults in CHN, IND, ZAF (`48.0%`). |
| `5_tertiary` (`adult` / `adulthood`) | `0.448` (`r = 0.407`) | Sub-Saharan Africa `0.093` GER (`r = 0.618`); China `0.077` BA+ (`r = 0.643`) | ECA `0.849` GER (`r = 0.322`); UK `0.396`, US `0.391` BA+ | Cohort flow (`GER 63.3%` in EAP) masks low older-adult degree stock (`7.68%` CHN `25+`). |
| `8_doctorate` (`adulthood`) | `0.013` (`r = 0.742`) | Indonesia `0.00041` (`r = 0.794`), India `0.00077` (`r = 0.785`), China `0.00120` | USA `0.0233` (`r = 0.724`), Germany `0.0203` (`r = 0.728`) | Population-weighted world share is **~0.30%** (`r = 0.767`) — bank OECD proxy overstates world rarity by ~4x. |

### Full Regional Breakdown & `LI.100` Radii

- **ISCED 1 (`cred.isced.1_primary`, cohort `child`):** EAP `0.9537` (`0.1067`), ECA `0.9813` (`0.1027`), EU-27 `0.9731` (`0.1039`), LCN `0.9645` (`0.1051`), MENA/AP `0.8368` (`0.1252`), NAC `0.9598` (`0.1058`), SAS `0.9436` (`0.1082`), SSF `0.6891` (`0.1526`) — all `confidence = 0.45`.
- **ISCED 2 (`cred.isced.2_lower_secondary`, cohort `adolescence`):** EAP `0.9730` (`0.2530`), ECA `0.9188` (`0.2592`), EU-27 `0.8918` (`0.2624`), LCN `0.8154` (`0.2722`), MENA/AP `0.6666` (`0.2940`), NAC `1.0000` capped from `100.78%` (`0.2500`), SAS `0.8655` (`0.2657`), SSF `0.4436` (`0.3383`) — all `confidence = 0.45`.
- **ISCED 3 (`cred.isced.3_upper_secondary`, cohort `adulthood`):** OECD `0.8209` (`0.3263`), USA `0.9162` (`0.3117`), DEU `0.8187` (`0.3267`), GBR `0.8046` (`0.3290`), FRA `0.7804` (`0.3331`), BRA `0.6173` (`0.3644`), ZAF `0.4796` (`0.3981`), IND `0.4134` (`0.4180`), CHN `0.3177` (`0.4531`) — all `confidence = 0.45`.
- **ISCED 5–8 Regional Gross Enrolment (`cred.isced.5_tertiary`, cohort `adult`, `confidence = 0.40`):** WLD `0.4362` (`0.4108`), EAP `0.6333` (`0.3610`), ECA `0.8489` (`0.3219`), LCN `0.5890` (`0.3707`), MENA/AP `0.2968` (`0.4622`), NAC `0.7904` (`0.3314`), SAS `0.3278` (`0.4489`), SSF `0.0927` (`0.6176`).
- **ISCED 6+ National Adult Bachelor+ (`cred.isced.5_tertiary`, cohort `adulthood`, `confidence = 0.45`):** GBR `0.3959` (`0.4237`), USA `0.3906` (`0.4255`), DEU `0.3053` (`0.4584`), FRA `0.2435` (`0.4886`), BRA `0.1719` (`0.5351`), IND `0.1488` (`0.5544`), ZAF `0.1435` (`0.5592`), CHN `0.0768` (`0.6427`).
- **ISCED 8 (`cred.isced.8_doctorate`, cohort `adulthood`):** USA `0.0233` (`0.7237`), DEU `0.0203` (`0.7280`), GBR `0.0181` (`0.7315`), OECD `0.0133` (`0.7412`), FRA `0.0109` (`0.7473`), BRA `0.0033` (`0.7650`), **World composite `0.0030` (`0.7665`, conf. `0.35`)**, ZAF `0.0020` (`0.7720`), CHN `0.0012` (`0.7792`), IND `0.00077` (`0.7852`), IDN `0.00041` (`0.7939`) — national rows `confidence = 0.45`.

### Confidence & What Would Change It
- National and regional rows sit at `0.40–0.45` (`0.35` on the blended world doctorate row); upgrading requires country-level `SE.TER.CUAT.ST.ZS` (inclusive of ISCED 5 short-cycle) and recent post-2020 Chinese Census/1% micro-census attainment tables, plus harmonised India NCO/ISCED 3 classifications between World Bank (`41.3%`) and OECD (`24.8%`).

---

## Primary Sources Index

All figures and URLs in `equivalence_2026-12-06.json` were verified via direct public HTTP retrieval on 2026-12-06 (without bypassing any anti-bot challenge):
- **World Bank WDI API:** `SP.POP.TOTL`, `SP.POP.1564.TO`, `SP.POP.0014.TO.ZS`, `SP.POP.1519.MA/FE`, `SH.MED.PHYS.ZS`, `SH.MED.NUMW.P3`, `SE.PRM.CMPT.ZS`, `SE.SEC.CMPT.LO.ZS`, `SE.TER.ENRR`, `SE.SEC.CUAT.UP.ZS`, `SE.TER.CUAT.BA.ZS`, `SE.TER.CUAT.DO.ZS` (`https://api.worldbank.org/v2/...`)
- **OECD SDMX API:** `DSD_EAG_LSO_EA@DF_LSO_NEAC_DISTR_EA` (`https://sdmx.oecd.org/public/rest/data/...`)
- **Eurostat Dissemination API:** `edat_aes_l21`, `edat_aes_l31`, `lfsa_egai2d`, `demo_pjangroup` (`https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/...`)
- **Language Frameworks & Testing:** ETS CEFR/IELTS-TOEFL mapping PDF (`ets.org`), 2025 TOEFL iBT Summary PDF (`ets.org`), IELTS global benchmark (`admissiontestportal.com`), Cambridge English 7M release (`cambridgeenglish.org`), DELF/DALF >513k (`delfb2.net`)
- **Legal & Accounting Registers:** ABA 2025 NLPS via Legal News (`legalnews.com`), BRAK Stellungnahme 2026-60 PDF (`brak.de`), SRA Population of Solicitors (`sra.org.uk`), CCBE (`ccbe.eu`), NASBA CPA count (`nasba.org`), ACCA About Us (`accaglobal.com`)
- **Gaokao & China Higher Ed:** China Daily 2024/2025 Gaokao (`chinadaily.com.cn`), 2024 MOE Statistical Bulletin digest (`wpfork.com/93`), British Council China (`opportunities-insight.britishcouncil.org`), Sixth Tone (`sixthtone.com`)
- **Tech & PM Certifications:** AWS Certification (`aws.amazon.com/certification/`), PMI 2024 Annual Report PDF (`pmi.org`), CCIE industry analysis (`591lab.com`)
- **Maritime, Aviation & Road:** BIMCO/ICS 2026 Seafarer Press Release (`bimco.org`), UNCTAD RMT 2021 PDF (`unctad.org`), FAA 2025 Civil Airmen XLSX (`faa.gov`), AviNews/CAE/Boeing pilot summary (`avi-go.com`, `cae.com`), KBA ZFER Jan 2026 XLSX (`kba.de`), IRU Driver Shortage (`iru.org`)

---

## Addendum (`LI.109`): Cohort-to-Global Rarity Translation (`UN WPP 2024 Revision`)

All **104** records in `equivalence_2026-12-06.json` were revisited to align `region` strings with `regions.json` (`"European Union"`, `"World"`, etc.), align bank IDs (`cred.isced.6_bachelors` for national `25+` Bachelor+ stock, `cred.ielts.overall_band` with `"7.0 or above"`), and add `share_cohort`, `share_global`, and `age_source`.

### UN World Population Prospects Reference Bands (`2025` Midyear via World Bank WDI)
Source: UN Population Division *World Population Prospects* (`https://population.un.org/wpp/`, WDI indicators `SP.POP.TOTL`, `SP.POP.1564.TO`, `SP.POP.0014.TO.ZS`, `SP.POP.0509`–`2529.MA/FE`). Across all five-year bands (`05–09` through `25–29`), the sum over the 7 World Bank regions (`EAS, ECS, LCN, MEA, NAC, SAS, SSF`) matches `WLD` to `1.00000`:
- `05–09`: `676,010,387` world (`4,052,125` DEU)
- `10–14`: `686,608,838` world (`3,841,178` DEU)
- `15–19`: `657,990,303` world (`3,842,082` DEU; `84,092,471` CHN)
- `20–24`: `623,054,636` world (`4,094,362` DEU)
- `25–29`: `601,377,217` world (`4,661,255` DEU)
- Totals: World `8,215,424,893` (`15–64`: `5,355,513,094`; `15+`: `6,210,117,110`; `25+`: `4,929,072,171`); Germany `83,491,249` (`15–64`: `52,107,640`; `15+`: `71,897,736`; `25+`: `63,961,292`).

### Representative Cohort-to-Global Examples Across `LI.107`
- **Multi-region weighted global sum (`sum_r share_r * cohort_pop_r / WLD_TOT`):**
  - `cred.isced.1_primary` single-year primary graduation cohort flow: `0.8780` weighted cohort rate -> **`0.014676`** (`~1.47%` of world population per single-year cohort).
  - `cred.isced.2_lower_secondary` single-year lower-secondary cohort flow: `0.7762` weighted cohort rate -> **`0.012703`** (`~1.27%` of world population per single-year cohort).
  - `cred.isced.5_tertiary` 5-year tertiary gross enrolment flow (`World`, `SE.TER.ENRR`): `sum_r (GER_r * pop_18_22_r) / WLD_TOT` = **`0.033490`** (`~3.35%` of world population in the 5-yr college cohort).
- **Gaokao single-year age-18 cohort (`CHN SP.POP.1519 / 5 = 16,818,494`):** Any tertiary `0.635531` cohort -> **`0.001301`** of world pop; `Benke` `0.297843` -> **`0.000610`**; *Yiben* `0.107721` -> **`0.000221`**; Double First-Class `0.049472` -> **`0.000101`**; Project 985 `0.012767` -> **`0.000026`**.
- **Adult global credentials (`WLD 15–64 = 5,355.5M` / `WLD 15+ = 6,210.1M`):** AWS `0.000196` working-age -> **`0.000128`** global; PMP `0.000280` -> **`0.000183`** global; STCW officers `0.000183` of `15+` -> **`0.000138`** global.

---

## 7. `LI.108` + `LI.109` + `LI.110` Sample 1: Equivalence-Class Stage Rarity (`12` Entries)

**Companion file:** `equivalence_li108_sample1_2026-12-06.json` (`12` entries for initial cloud review before scaling to `100` then `500`).

### `LI.110` Methodology Update: Equivalence-Class Rarity by Life Stage Worldwide
Under author ruling **`LI.110`**, rarity pertains strictly to the **equivalence class at the actor's life stage worldwide**, never the size of the actor's country or region ("a Liechtenstein PhD is no rarer than an Indian PhD"):
- Regional cohort figures (Germany, OECD, World Bank regions) act solely as `regional_input_share` inputs weighted by UN WPP 2024 Revision regional age-band populations to obtain **one global equivalence-class share per life stage** (`share_global_by_stage: {stage: share}`).
- Because an act advanced for its life stage is genuinely rarer (`LI.100`), each entry gives `share_global_by_stage` across the canonical `library.COHORTS` life stages where the credential occurs (using `"older age"` for the `"later life"` stage named in `COORDINATION.md`):
  - `early childhood` (`0–4`): `642,688,558` (`7.82%`)
  - `middle childhood` (`5–11`): `950,653,922` (`11.57%`)
  - `adolescence` (`12–17`, strictly `<18`): `806,759,485` (`9.82%`)
  - `young adulthood` (`18–29`): `1,487,627,974` (`18.11%`)
  - `adulthood` (`30–64`): `3,473,090,938` (`42.28%`)
  - `older age` (`65+`): `854,604,020` (`10.40%`)
  - **Sum = `8,215,424,897`** vs WB `SP.POP.TOTL` `8,215,424,893` (`7`-region sums match `WLD` to `1.000000` in every stage).

### Coarse-Field Balance Report (`LI.109 (1)`)

| Coarse Field | Level 1 | Level 2 | Level 3 | Total | Share of Sample |
|---|---:|---:|---:|---:|---:|
| `learning_education` | 3 | 0 | 0 | **3** | `25.0%` |
| `crafts_trades` | 1 | 1 | 1 | **3** | `25.0%` |
| `social_law_civic` | 0 | 1 | 1 | **2** | `16.7%` |
| `care_health` | 1 | 0 | 0 | **1** | `8.3%` |
| `sciences_scholarship` | 1 | 0 | 0 | **1** | `8.3%` |
| `arts_humanities` | 0 | 0 | 1 | **1** | `8.3%` |
| `sport` | 0 | 0 | 1 | **1** | `8.3%` |
| **Total** | **6** | **2** | **4** | **12** | **Max = `25.0%`** |

### Summary Table: Global Equivalence-Class Shares Across Stages (`LI.110`)

| Level | Field | Instrument (`id`) | Reg. Input | Class `share` | `share_global_by_stage` (`LI.100` radius `r`) | Conf. |
|---:|---|---|---:|---:|---|---:|
| 1 | `learning_education` | `cred.de.grundschulabschluss` | `0.9684` | `0.8727` | `middle childhood: 0.873 (0.1192)`, `adolescence: 0.855 (0.2670)`, `young adulthood: 0.835 (0.3241)`, `adulthood: 0.78 (0.3332)`, `older age: 0.62 (0.3638)` | `0.45` |
| 1 | `learning_education` | `cred.de.mittlerer_schulabschluss` | `0.756` | `0.7762` | `middle childhood: 0.005 (0.7595)`, `adolescence: 0.776 (0.2775)`, `young adulthood: 0.755 (0.3375)`, `adulthood: 0.68 (0.3515)`, `older age: 0.48 (0.3980)` | `0.45` |
| 1 | `learning_education` | `cred.de.abitur` | `0.3473` | `0.49` | `middle childhood: 5e-05 (0.8228)`, `adolescence: 0.045 (0.5867)`, `young adulthood: 0.49 (0.3952)`, `adulthood: 0.44 (0.4096)`, `older age: 0.28 (0.4700)` | `0.40` |
| 1 | `crafts_trades` | `cred.de.duale_berufsausbildung` | `0.4699` | `0.165` | `adolescence: 0.015 (0.7060)`, `young adulthood: 0.165 (0.5406)`, `adulthood: 0.145 (0.5578)`, `older age: 0.095 (0.6143)` | `0.30` |
| 1 | `care_health` | `cred.de.pflegefachkraft` | `0.01963` | `0.005979` | `young adulthood: 0.00431 (0.7616)`, `adulthood: 0.00691 (0.7551)`, `older age: 0.00187 (0.7730)` | `0.45` |
| 1 | `sciences_scholarship` | `cred.isced.7_masters` | `0.127` | `0.042` | `adolescence: 2e-06 (0.8670)`, `young adulthood: 0.045 (0.7033)`, `adulthood: 0.042 (0.7054)`, `older age: 0.018 (0.7317)` | `0.40` |
| 2 | `crafts_trades` | `cred.de.meisterbrief` | `0.01372` | `0.0045` | `young adulthood: 0.002 (0.7721)`, `adulthood: 0.0045 (0.7610)`, `older age: 0.003 (0.7665)` | `0.25` |
| 2 | `social_law_civic` | `cred.de.erstes_staatsexamen_praedikat` | `0.002477` | `0.00045` | `young adulthood: 0.00025 (0.8007)`, `adulthood: 0.00045 (0.7926)`, `older age: 0.00025 (0.8007)` | `0.25` |
| 3 | `arts_humanities` | `cred.award.booker_prize` | `—` | `6.334e-09` | `young adulthood: 6.72e-10 (0.9769)`, `adulthood: 6.33e-09 (0.9461)`, `older age: 1.76e-08 (0.9321)` | `0.35` |
| 3 | `sport` | `cred.award.olympic_medal` | `—` | `5.471e-06` | `adolescence: 1.24e-07 (0.9052)`, `young adulthood: 4.03e-06 (0.8574)`, `adulthood: 5.47e-06 (0.8532)`, `older age: 5.73e-06 (0.8525)` | `0.25` |
| 3 | `crafts_trades` | `cred.award.worldskills_medal` | `—` | `6.622e-07` | `adolescence: 3.1e-08 (0.9243)`, `young adulthood: 6.05e-07 (0.8834)`, `adulthood: 6.62e-07 (0.8822)`, `older age: 3.22e-07 (0.8921)` | `0.25` |
| 3 | `social_law_civic` | `cred.award.bundesverdienstkreuz` | `0.001365` | `0.0005` | `young adulthood: 3e-05 (0.8298)`, `adulthood: 0.0005 (0.7912)`, `older age: 0.0022 (0.7708)` | `0.25` |

### Entry Reference Notes, Domains & Stage Arithmetic (`LI.109 (3)` + `LI.110`)

1. **`cred.de.grundschulabschluss` (`Grundschulabschluss`, L1, `learning_education`):** Completion of German primary school (`ISCED 1`). Under `LI.110`, rarity is evaluated on the global `cred.isced.1_primary` class weighted across all 7 WB regions by UN WPP `middle childhood` populations (`SE.PRM.CMPT.ZS` 2024: `0.8727`, `r = 0.1192`; DE input `0.9684`), tapering slightly in older cohorts (`0.855` adolescence -> `0.78` adulthood -> `0.62` older age). Domains: `c.school_education` (`knowing`), `c.basic_skills` (`knowing`), `f.childhood_early_primary_school_teacher` (`knowing`).
2. **`cred.de.mittlerer_schulabschluss` (`Mittlerer Schulabschluss / Realschulabschluss`, L1, `learning_education`):** Intermediate secondary certificate (`ISCED 2`). Destatis `Absolvententabelle 2024` gives `43.1%` terminal MSA and `75.6%` `>= MSA`; 7-region WB `SE.SEC.CMPT.LO.ZS` weighted by UN WPP `adolescence` gives `0.7762` globally (`r = 0.2775`), while precocious completion during `middle childhood` (`<=11`, `0.005`) shifts radius to `r = 0.7595`. Domains: `c.school_education` (`knowing`), `c.basic_skills` (`knowing`), `f.certification_class_degree_licensure_taking` (`doing`).
3. **`cred.de.abitur` (`Abitur`, L1, `learning_education` — already in bank):** Academic university-entrance secondary certificate (`ISCED 3`). KMK 2024/25 reports `266,889` Abitur passes (`34.73%` of Germany's age-18 cohort; WB `SE.SEC.CUAT.UP.ZS` `25+`: DEU `81.9%`, USA `91.6%`, IND `41.3%`, CHN `31.8%`). Global `cred.isced.3_upper_secondary` class sits at `~0.49` (`young adulthood`, `r = 0.3952`) and `~0.44` (`adulthood`), climbing sharply to `r = 0.5867` in `adolescence` (`<18`, `~0.045`) and `r = 0.8228` in `middle childhood` (`~5e-05`). Domains: `c.school_education` (`knowing`), `c.higher_education` (`knowing`), `f.conducting_examination_investigation_study` (`doing`).
4. **`cred.de.duale_berufsausbildung` (`Duale Berufsausbildung / Gesellenbrief`, L1, `crafts_trades`):** German dual apprenticeship qualification (`ISCED 3–4`). Destatis `PD25_314_212` records `475,100` new contracts in 2024 (`~47.0%` cohort completion at `0.76`); weighted globally against OECD/non-OECD formal vocational tracks, the equivalence class is `~0.165` at `young adulthood` (`r = 0.5406`), `~0.145` (`adulthood`), and `~0.015` for completion under 18 (`adolescence`, `r = 0.7060`). Domains: `c.vocational_training` (`doing`), `c.skilled_trades` (`doing`), `c.business_administration` (`doing`), `f.handicraft_worker` (`doing`).
5. **`cred.de.pflegefachkraft` (`Pflegefachfrau / Pflegefachmann`, L1, `care_health`):** State-licensed general nursing qualification (`EQF 4`; Destatis `PD25_099_212`: `37,419` exam passes in 2024; `1.96%` of Germany `15–64`). Summing WB `SH.MED.NUMW.P3` across all 7 regions yields `~32.02M` nurses/midwives worldwide (`0.598%` of global `15–64`), split by career stage (~`20% / 75% / 5%`) into `0.00431` (`young adulthood`, `r = 0.7616`), `0.00691` (`adulthood`, `r = 0.7551`), and `0.00187` (`older age`, `r = 0.7730`). Domains: `c.healthcare_work` (`doing`), `c.eldercare` (`doing`), `c.care_of_ill_disabled` (`doing`), `f.midwifery_nursing_professional` (`doing`).
6. **`cred.isced.7_masters` (`Master's degree / Masterabschluss`, L1 global class, `sciences_scholarship`):** Weighted across WB `SE.TER.CUAT.MS.ZS` inputs (DEU `12.70%`, USA `15.00%`, GBR `14.37%`, FRA `13.46%`, IND `3.11%`, BRA `0.96%`, CHN `0.91%`) by UN WPP adults -> `~0.042` at `adulthood` (`r = 0.7054`), `~0.045` (`young adulthood`), `~0.018` (`older age`), and `~2e-06` (`adolescence` `<18` prodigies, `r = 0.8670`). Domains: `c.higher_education` (`knowing`), `c.research_training` (`knowing`), `f.conducting_examination_investigation_study` (`doing`).
7. **`cred.de.meisterbrief` (`Meisterbrief im Handwerk`, L2, `crafts_trades`):** Statutory master-craftsperson credential (`DQR/EQF 6`). `ZDH` 2024 records `20,426` Handwerksmeister passes (`~1.37%` of Germany `15–64`); weighted globally across formal trade-master licences, `~0.0045` at `adulthood` (`r = 0.7610`), `~0.0020` (`young adulthood`), `~0.0030` (`older age`). Domains: `c.skilled_trades` (`doing`), `c.construction_trades` (`doing`), `c.entrepreneurship` (`doing`), `c.teaching_profession` (`doing`), `f.handicraft_worker` (`doing`).
8. **`cred.de.erstes_staatsexamen_praedikat` (`Erstes Juristisches Staatsexamen mit Prädikat`, L2, `social_law_civic`):** Honours law examination (`>= 9.0/18` *vollbefriedigend*+; BFJ/JurCase 2024: `9,255` passes, `36.7%` *Prädikat* = `~0.248%` of German `15–64`). Scaled to the global top-third honours legal-qualifier class (`~37%` of `~6.5M` practitioners worldwide), `~0.00045` at `adulthood` (`r = 0.7926`) and `~0.00025` at `young adulthood` and `older age`. Domains: `c.legal_profession` (`knowing`), `c.legal_system` (`knowing`), `c.political_science` (`knowing`), `f.legal_professional` (`knowing`).
9. **`cred.award.booker_prize` (`The Booker Prize`, L3, `arts_humanities`):** Annual English-language fiction prize (`thebookerprizes.com`, `58` editions `1969–2026`, `~38` living unique laureates). Global stage shares highlight the age gradient: `young adulthood` (`<30`, `~1` living winner, `6.72e-10`, `r = 0.9769`), `adulthood` (`30–64`, `~22`, `6.33e-09`, `r = 0.9461`), `older age` (`65+`, `~15`, `1.76e-08`, `r = 0.9321`). Domains: `c.creative_writing` (`doing`), `c.media_publishing` (`doing`), `c.arts_humanities_studies` (`knowing`), `f.literary_literature_theory` (`knowing`), `f.composing_writing` (`doing`).
10. **`cred.award.olympic_medal` (`Olympic Medal`, L3, `sport`):** Summer & Winter Olympic medalist (`21,675` NOC medal events `1896–2026`, Paris 2024 = `1,044`; `~30,000` living individual medalists). Winning or holding an Olympic medal in `adolescence` (`<18`, `~100` living = `1.24e-07`, `r = 0.9052`) is ~44x rarer at stage than in `adulthood` (`~19,000` = `5.47e-06`, `r = 0.8532`). Domains: `c.sport_participation` (`doing`), `f.medal` (`doing`), `f.fame_hall_sport` (`doing`), `f.fitness_sport_worker` (`doing`).
11. **`cred.award.worldskills_medal` (`WorldSkills Medal (Gold/Silver/Bronze)`, L3, `crafts_trades`):** Biennial world championship of skilled trades (`WorldSkills Lyon 2024`: `227` G/S/B medals out of `1,333` competitors; `~3,500` living G/S/B medalists). Global stage shares run from `3.10e-08` in `adolescence` (`r = 0.9243`) to `6.05e-07` in `young adulthood` (`r = 0.8834`) and `6.62e-07` in `adulthood` (`r = 0.8822`). Domains: `c.skilled_trades` (`doing`), `c.vocational_training` (`doing`), `c.construction_trades` (`doing`), `f.handicraft_worker` (`doing`), `f.medal` (`doing`).
12. **`cred.award.bundesverdienstkreuz` (`Bundesverdienstkreuz / National Civil Order of Merit`, L3, `social_law_civic`):** Germany's general federal merit decoration (`264,620` awards `1951–2024` per `Bundespräsidialamt`, `~95,000` living = `0.1365%` of German `18+`). Mapped to the global national civil order of merit equivalence class under `LI.110`: `~0.0022` in `older age` (`r = 0.7708`), `~0.0005` in `adulthood` (`r = 0.7912`), and `~3.0e-05` in `young adulthood` (`r = 0.8298`). Domains: `c.volunteering` (`doing`), `c.political_participation` (`doing`), `c.public_administration` (`doing`), `f.civic_obligation_participation` (`doing`), `f.activity_volunteer` (`doing`).

### Cloud Ingest Dry-Run Verification (`tools/credentials_equivalence.py`)
Dry-run validated against `origin/claude/inspiring-cannon-uxvdxq` (`4d77003d`):
- `equivalence_2026-12-06.json` (`104` records): `{'created': 51, 'updated': 0, 'skipped': 53, 'rejected': 0}`
- `equivalence_li108_sample1_2026-12-06.json` (`12` `LI.110`/`LI.111` entries): `{'created': 11, 'updated': 0, 'skipped': 1, 'rejected': 0}` (`10` new records created from skeletons, `1` `cred.isced.7_masters` `World` global-class entry created, `1` `cred.de.abitur` skipped cleanly as existing sourced bank record; `validate_bank` clean).

---

## 8. `LI.111` Update & `LI.107` Skipped-Record Skeleton Resend (`25` Entries)

**Companion file:** `equivalence_li107_skeletons_2026-12-06.json` (`22` new `record` skeletons + `3` existing-bank `World` global-class updates for `cred.us.registered_nurse_licence`, `cred.acca.member`, `cred.faa.private_pilot_airplane`).

### `LI.111` Pure & Privileged Rarity Alignment
Under author ruling **`LI.111`**, both Sample 1 (`equivalence_li108_sample1_2026-12-06.json`) and the 25-entry skipped-record resend (`equivalence_li107_skeletons_2026-12-06.json`) store:
1. **`share_pure` (`= share`):** One pure, unprivileged equivalence-class share of the known global population (never multiplied by country population ratio).
2. **`share_global_by_stage`:** Soft life-stage factors across canonical `library.COHORTS` stage names (`middle childhood`, `adolescence`, `young adulthood`, `adulthood`, `older age`).
3. **`context_rates: [{context, share, source, confidence}]`:** Sourced base rates of access or attainment across regions, socioeconomic/provincial groups, and sex/demographic splits (World Bank WDI, Eurostat AES/LFS, Destatis, ZDH, BFJ, KBA, FAA, NASBA, SRA, BRAK) so downstream privileged scoring can cite measured base rates without inferring ability.
4. **Primary-domain-first ordering:** Every credential names the actual field it evidences as its first domain (e.g., `c.language_learning`, `c.healthcare_work`, `c.legal_profession`, `c.finance_accounting`, `c.it_operations`, `c.transport_logistics`), keeping `c.school_education`/`c.higher_education` second except for academic school-leaving/university-admission credentials.

### First-Domain Coarse Balance (`equivalence_li107_skeletons_2026-12-06.json`)

| First Coarse Domain (`domains[0].id`) | Coarse Field | Count | Share of Batch |
|---|---|---:|---:|
| `c.transport_logistics` | `transport_logistics` | **6** | `24.0%` |
| `c.language_learning` | `language` | **5** | `20.0%` |
| `c.higher_education` | `higher_education` | **5** | `20.0%` |
| `c.it_operations` | `it_technology` | **4** | `16.0%` |
| `c.healthcare_work` | `care_health` | **2** | `8.0%` |
| `c.finance_accounting` | `business` | **2** | `8.0%` |
| `c.legal_profession` | `social_law_civic` | **1** | `4.0%` |
| **Total** | **7 Fields** | **25** | **Max = `24.0%`** |

### Entries Overview (`share_pure` & Soft Stage Factors)

| Field / First Domain | Credential (`id`) | Region | `share_pure` | Stage Factors (`share_global_by_stage`) | Conf. |
|---|---|---|---:|---|---:|
| `c.language_learning` | `cred.lang.cefr_b2_certified` *(skeleton)* | World | `0.012137` | `adolescence 0.004`, `young adulthood 0.022`, `adulthood 0.009`, `older age 0.003` | `0.20` |
| `c.language_learning` | `cred.lang.cefr_c1_certified` *(skeleton)* | World | `0.003361` | `adolescence 0.0005`, `young adulthood 0.007`, `adulthood 0.0022`, `older age 0.0006` | `0.20` |
| `c.language_learning` | `cred.lang.delf_b2_dalf_c1` *(skeleton)* | World | `0.000402` | `adolescence 0.00018`, `young adulthood 0.00075`, `adulthood 0.0003`, `older age 8e-05` | `0.20` |
| `c.language_learning` | `cred.lang.goethe_b2_c1` *(skeleton)* | World | `0.000654` | `adolescence 0.0002`, `young adulthood 0.0012`, `adulthood 0.0005`, `older age 0.00015` | `0.15` |
| `c.language_learning` | `cred.lang.dele_b2_c1` *(skeleton)* | World | `0.000224` | `adolescence 8e-05`, `young adulthood 0.00045`, `adulthood 0.00016`, `older age 4e-05` | `0.15` |
| `c.healthcare_work` | `cred.prof.medical_licence` *(skeleton)* | World | `0.002855` | `young adulthood 0.00144`, `adulthood 0.00352`, `older age 0.00107` | `0.45` |
| `c.healthcare_work` | `cred.us.registered_nurse_licence` *(bank World)* | World | `0.006027` | `young adulthood 0.00434`, `adulthood 0.00697`, `older age 0.00189` | `0.45` |
| `c.legal_profession` | `cred.prof.bar_admission` *(skeleton)* | World | `0.001214` | `young adulthood 0.00079`, `adulthood 0.00142`, `older age 0.00046` | `0.25` |
| `c.finance_accounting` | `cred.prof.cpa_chartered_accountant` *(skeleton)* | World | `0.000747` | `young adulthood 0.00054`, `adulthood 0.00086`, `older age 0.00023` | `0.25` |
| `c.finance_accounting` | `cred.acca.member` *(bank World)* | World | `4.969e-05` | `young adulthood 4.47e-05`, `adulthood 5.36e-05`, `older age 1.56e-05` | `0.45` |
| `c.higher_education` | `cred.cn.gaokao_any_tertiary` *(skeleton)* | China | `0.436151` | `adolescence 0.03`, `young adulthood 0.436`, `adulthood 0.34`, `older age 0.16` | `0.40` |
| `c.higher_education` | `cred.cn.gaokao_benke` *(skeleton)* | China | `0.250` | `adolescence 0.008`, `young adulthood 0.25`, `adulthood 0.195`, `older age 0.085` | `0.35` |
| `c.higher_education` | `cred.cn.gaokao_yiben` *(skeleton)* | China | `0.075` | `adolescence 0.002`, `young adulthood 0.075`, `adulthood 0.055`, `older age 0.025` | `0.25` |
| `c.higher_education` | `cred.cn.gaokao_double_first_class` *(skeleton)* | China | `0.032` | `adolescence 0.0008`, `young adulthood 0.032`, `adulthood 0.022`, `older age 0.008` | `0.30` |
| `c.higher_education` | `cred.cn.gaokao_project_985` *(skeleton)* | China | `0.009` | `adolescence 0.0002`, `young adulthood 0.009`, `adulthood 0.006`, `older age 0.002` | `0.25` |
| `c.it_operations` | `cred.tech.aws_certified` *(skeleton)* | World | `0.000196` | `adolescence 5e-06`, `young adulthood 0.00038`, `adulthood 0.00014`, `older age 1e-05` | `0.45` |
| `c.it_operations` | `cred.tech.azure_certified` *(skeleton)* | World | `0.000149` | `adolescence 4e-06`, `young adulthood 0.00029`, `adulthood 0.000105`, `older age 8e-06` | `0.20` |
| `c.it_operations` | `cred.tech.cisco_ccna` *(skeleton)* | World | `0.000112` | `adolescence 5e-06`, `young adulthood 0.00022`, `adulthood 7.8e-05`, `older age 5e-06` | `0.20` |
| `c.it_operations` | `cred.tech.cisco_ccnp` *(skeleton)* | World | `2.988e-05` | `young adulthood 4.5e-05`, `adulthood 2.7e-05`, `older age 2e-06` | `0.20` |
| `c.transport_logistics` | `cred.transport.stcw_officer` *(skeleton)* | World | `0.000183` | `young adulthood 0.00023`, `adulthood 0.00021`, `older age 7e-05` | `0.40` |
| `c.transport_logistics` | `cred.transport.pilot_atpl` *(skeleton)* | World | `6.602e-05` | `young adulthood 4.5e-05`, `adulthood 9.5e-05`, `older age 1.5e-05` | `0.35` |
| `c.transport_logistics` | `cred.transport.pilot_cpl` *(skeleton)* | World | `3.865e-05` | `young adulthood 8e-05`, `adulthood 3.2e-05`, `older age 1e-05` | `0.25` |
| `c.transport_logistics` | `cred.faa.private_pilot_airplane` *(bank World)* | World | `6.924e-05` | `adolescence 2e-06`, `young adulthood 4.5e-05`, `adulthood 8e-05`, `older age 9.5e-05` | `0.25` |
| `c.transport_logistics` | `cred.transport.hgv_licence_eu` *(skeleton)* | European Union | `0.015396` | `young adulthood 0.008`, `adulthood 0.02`, `older age 0.004` | `0.30` |
| `c.transport_logistics` | `cred.transport.bus_licence_eu` *(skeleton)* | European Union | `0.003429` | `young adulthood 0.001`, `adulthood 0.0045`, `older age 0.0018` | `0.30` |

### Combined Cloud Ingest Verification (`tools/credentials_equivalence.py` on `4d77003d`)
Running all three files sequentially against `credentials_v1.jsonl` (`48` initial records):
- `equivalence_2026-12-06.json` (`104`): `{'created': 51, 'updated': 0, 'skipped': 53, 'rejected': 0}`
- `equivalence_li108_sample1_2026-12-06.json` (`12`): `{'created': 11, 'updated': 0, 'skipped': 1, 'rejected': 0}`
- `equivalence_li107_skeletons_2026-12-06.json` (`25`): **`{'created': 25, 'updated': 0, 'skipped': 0, 'rejected': 0}`**
- Resulting bank size: **80** unique records, **0 rejected**, `pytest -q tests/test_credentials_bank.py` -> **45 passed**.

---

## 9. `LI.114` Defect Remediation & `LI.108` Non-Learning Batch 2 (`22` New Records)

In response to cloud review `LI.114` (`origin/claude/inspiring-cannon-uxvdxq` `084914c3` & `origin/main` `77cf9ec`), all four schema/data defects across Sample 1 (`12` entries) and Skeletons (`25` entries) were resolved and verified alongside a `22`-entry non-`s.learning` expansion batch (`equivalence_li108_batch2_2026-12-06.json`).

### A. Fixes Applied to Sample 1 & Skeletons (`37` Entries)

1. **Inline Host Citations (`0` `note_citation_warnings`):** Every `note` now cites literal hostnames matching `note_citation_warnings` (including `kmk.org`, `zdh.de`, `faa.gov`, `kba.de`, `ets.org`, `iru.org`, `worldbank.org`, `europa.eu`, `bundespraesident.de`, `destatis.de`, `oecd.org`, `chinadaily.com.cn`, `sixthtone.com`, `jurcase.com`, `bundesjustizamt.de`, `nasba.org`, `legalnews.com`, `ccbe.eu`, `sra.org.uk`, `brak.de`, `wikipedia.org`, `worldskills.org`).
2. **Carried `context_rates` Cleanup (`0` dropped):** Removed all non-`_context_split` prefixes (`exam-sitter share:`, `occupation base:`, `annual candidate flow:`, `top expert ceiling:`, `equivalent profession:`, `body-only:`, `4-country aggregate`, `competition cycle:`, `prior 2021 census:`, `test-taker share:`) and unmapped sub-national strings (`Beijing/Tianjin/Shanghai`, `Henan/Guangdong/Anhui`) from `context_rates`, preserving all figures inside `arithmetic` and `doubts`. Fixed parenthesisation on `China`/`United States`/`India` 25+ bachelor stocks inside `cred.cn.gaokao_benke` so `_context_split` carries them cleanly.
3. **Reconciliation of `cred.de.mittlerer_schulabschluss`:** Destatis 2024 `75.6%` (`32.4%` Abitur + `0.1%` FHR + `43.1%` MSA) covers *general-education schools* (`allgemeinbildende Schulen`) only, excluding later upgrades through *Berufliche Schulen* / *Berufsfachschule*, while World Bank `SE.SEC.CMPT.LO.ZS` (`71.39%` DEU vs `77.62%` global weighted) is a gross intake ratio. Anchored Germany's regional attainment input to **OECD Education at a Glance 2025** (`DF_LSO_NEAC_DISTR_EA`: `1 - 14.0508% = 0.859492` of German adults 25–64 holding ISCED 3+ / `>= MSA`), placing Germany (`0.8595`) strictly above the `0.7762` global class share while documenting all three figures in `arithmetic`, `doubts`, and `note`. *(Note for cloud: `cred.de.mittlerer_schulabschluss` already ingested at `0.756` on `084914c3` should either be re-ingested from pre-`LI.114` or updated to `0.859492`.)*
4. **Attainment Ages (`typical_age`, `LI.113`):** Populated strictly from verified HTTP 200 primary sources measuring age at graduation/conferral (never confusing stock active-holder mean ages such as FAA Table 13's `45.2`–`50.2` yr active pilot means with licensure attainment ages):
   - `cred.de.grundschulabschluss`: **`10.0`** (statutory Grade 4 completion, WB `SE.PRM.DURS` DEU `4` yr from age `6`)
   - `cred.de.mittlerer_schulabschluss`: **`16.0`** (statutory Grade 10 ISCED 2 completion, WB `SE.SEC.DURS` & Destatis)
   - `cred.de.abitur`: **`19.0`** (statutory 4+9=13 yr schooling from age `6`, WB `SE.PRM.DURS`/`SE.SEC.DURS`)
   - `cred.de.pflegefachkraft`: **`24.0`** (Destatis Pflegeausbildungsstatistik `21241-04` 2025 median contract-start age `21` yr + 3-yr statutory training)
   - `cred.isced.7_masters`: **`26.3`** (Destatis `bestandenepruefungen-gruppen.html` Prüfungsjahr 2025 Master median age `26.3` yr)
   - `cred.de.erstes_staatsexamen_praedikat`: **`25.5`** (Destatis `bestandenepruefungen-gruppen.html` Prüfungsjahr 2025 Universitärer Abschluss/Staatsexamen median age `25.5` yr)
   - `cred.cn.gaokao_any_tertiary`, `cred.cn.gaokao_benke`, `cred.cn.gaokao_yiben`, `cred.cn.gaokao_double_first_class`, `cred.cn.gaokao_project_985`: **`18.0`** (China 6+6 yr from age 6, WB `SE.PRM.DURS`/`SE.SEC.DURS`)
   - Omitted cleanly on `cred.de.meisterbrief` (`ZDH` publishes no central Meister age), `cred.award.bundesverdienstkreuz` (`Bundespräsidialamt` publishes no age average), active-holder-only tables (`FAA` / `KBA`), and international awards/certifications lacking verified attainment-age primary tables.

### B. `LI.108` Non-Learning Expansion Batch 2 (`equivalence_li108_batch2_2026-12-06.json`, `22` Records)

All `22` new skeletons use non-`s.learning` first domains (`0` `s.learning` records added), backed by HTTP 200 primary datasets (`api.nobelprize.org`, `runrepeat.com`, `en.chessbase.com`, `ec.europa.eu` `ilc_scp07`/`ilc_scp19`/`cult_emp_sex`/`lfsa_egai2d`, `cfainstitute.org`, `api.worldbank.org`, `nfpa.org`, `who.int`, `scout.org`, `en.wikipedia.org` sovereign legislature table):

| Field (`s.*`) | New Records | Instruments (`id`) & Verified Anchors |
|---|---:|---|
| **`s.leisure`** | **5** | `cred.award.nobel_literature` (`123` laureates, `typical_age = 67.0`), `cred.sport.marathon_finisher` (`1.1M/yr`, `typical_age = 36.0`), `cred.chess.fide_rated_player` (`1,643,067` FIDE-rated), `cred.leisure.artistic_practitioner_weekly` (EU `ilc_scp07` `17.4%` weekly+), `cred.leisure.cultural_creative_worker` (EU `cult_emp_sex` `8,885.7k` `2025`) |
| **`s.work`** | **6** | `cred.work.cfa_charterholder` (`~194k` / `~200k` members), `cred.work.building_trades_worker` (EU ISCO 71 `7,528.6k`), `cred.work.electrical_trades_worker` (EU ISCO 74 `3,156.6k`), `cred.work.metal_machinery_worker` (EU ISCO 72 `7,446.7k`), `cred.work.skilled_agricultural_worker` (WB `26.07% * 58.19%` `2024`), `cred.work.personal_service_worker` (EU ISCO 51 `8,957.7k`) |
| **`s.public`** | **6** | `cred.award.nobel_peace` (`113` individual laureates, `typical_age = 62.0`), `cred.public.national_parliamentarian` (`46,569` seats across `276` sovereign chambers, `27.25%` women `SG.GEN.PARL.ZS`), `cred.public.volunteer_firefighter` (NFPA `676,900` US volunteers), `cred.public.commissioned_military_officer` (EU ISCO 01 `271.1k`), `cred.public.protective_services_officer` (EU ISCO 54 `3,149.8k`), `cred.public.active_civic_citizen` (EU `ilc_scp19` `AC43A` `7.2%`) |
| **`s.social`** | **3** | `cred.social.voluntary_blood_donor` (WHO `120.4M` global donations/yr), `cred.social.scout_movement_member` (WOSM `60M` youth + `5M` volunteers, `>500M` lifetime), `cred.social.formal_volunteer` (EU `ilc_scp19` `AC41A` `12.3%`) |
| **`s.self_care`** | **1** | `cred.self_care.health_associate_practitioner` (EU ISCO 32 `6,205.6k` allied health/paramedic/pharmacy techs) |
| **`s.family`** | **1** | `cred.family.personal_care_worker` (EU ISCO 53 `6,663.9k` child, elder & disability personal care aides) |

### C. Verification Against Cloud `084914c3` Validator
Sequential `tools/credentials_equivalence.py --write` from the pre-`LI.114` `48`-record bank across Sample 1 (`12`), Skeletons (`25`), and Batch 2 (`22`):
- **0 warnings** (`note_citation_warnings` empty on all `59` entries across all `3` files)
- **0 dropped `context_rates`** (`_context_split` `dropped = 0` across all `59` entries)
- **0 rejected** (`102` valid records total; `pytest -q tests/test_credentials*.py` -> **`119 passed`** on `/tmp/wt_cloud_084`)
- **Resulting `field_balance` (`102` records):** `s.learning` `41` (`40.2%`, down `-11.0 pp` from `51.2%`), `s.work` `20` (`19.6%`), `s.leisure` `10` (`9.8%`), `s.public` `8` (`7.8%`), `s.mobility` `7` (`6.9%`), `s.science` `4` (`3.9%`), `s.social` `4` (`3.9%`), `s.technology` `4` (`3.9%`), `s.self_care` `3` (`2.9%`), `s.family` `1` (`1.0%`).

---

## 10. `LI.116` Backfill on `equivalence_2026-12-06.json` (`22` `World` Entries)

In response to cloud coordination `LI.116` (`origin/main` `d9a678e`), updated all `22` `World` entries in `equivalence_2026-12-06.json` (plus standardized `age_source` across all `104` entries) to match Sample 1 and `LI.110`–`LI.113` structure:
1. **`age_source` edition & 6-stage breakdown:** Updated to cite `UN World Population Prospects (2024 Revision) via World Bank WDI 2025` with explicit 6-stage global population counts (`424` chars `<= 600`).
2. **`share_pure` & `share_global_by_stage`:** Populated across all `22` `World` entries (`16` matched directly from `equivalence_li107_skeletons_2026-12-06.json`; `6` remaining filled for `cred.ielts.overall_band`, `TOEFL iBT 100+`, `Cambridge English B2 First / C1 Advanced`, `PMI Project Management Professional`, `cred.isced.5_tertiary`, and `cred.isced.8_doctorate`, all checked against `prevalence_radius`).
3. **`typical_age` (`LI.113`) for `cred.isced.8_doctorate`:** Added `{"value": 30.7, "source": "Destatis Bestandene Abschlussprüfungen (bestandenepruefungen-gruppen.html, 2025): Promotionen median age 30.7 yr (destatis.de)"}`.
4. **Verification against `origin/claude/inspiring-cannon-uxvdxq` (`084914c3`):** Dry-run on `084914c3` (`{'created': 18, 'updated': 54, 'skipped': 32, 'rejected': 0}`) and sequential `--write` from pre-`LI.114` `48`-record bank (`8 created, 43 updated` on `equivalence_2026-12-06.json`, adding `share_global_by_stage`, `share_pure` on `cred.isced.5_tertiary` and `cred.isced.8_doctorate`, plus `typical_age` on `cred.isced.8_doctorate`; `119 passed` in cloud `tests/test_credentials*.py` and `45 passed` locally).





