# Credential templates (LI.146(e), prototype, [P])

A credential is a statement about a position in domains, not a domain. There is one bank: LI.102
(`data/library/credentials/credentials_v1.jsonl`, `lifeimage/credentials.py`), extended by LI.146(e). A record is the template.
Tests: `tests/test_li146_credentials.py`, `tests/test_li146_cred_templates.py`.

## What a record gives

| template part | record field |
| --- | --- |
| shape | `domains[{id, channel, weight?, proxy_for?}]` (weight defaults to 1) |
| depth | LI.100 radius (rarity distance from the centre) of `prevalence`; for content under a patch, of level share x `patches[].field_share.share` (LI.146(e), below) |
| scored parts | `sections[{name, domains, min, max, min_pass, max_intensity, provenance, min_pass_provenance}]` (new) |
| total score | `scale {min, max}` |
| specialisation | `patches {key: {aliases, domains, extends?, provenance}}` (new) |
| assumption flags | `shape_provenance` and the provenance blocks: `{url, note}` or `{assumed: true, note}` (new) |

`instantiate(record, patch=None, scores=None, issuer=None)`: intensity is `max_intensity x weight x (score - min) / (max - min)`, the score's position in its range (a score at the bottom of a 60-90 scale paints nothing)
(1 when unscored); a domain reached twice takes the larger. An unreported section takes `min_pass`, recorded as `credential_min_pass`. `score_source` is `reported`
only when every section was, else `assumed_min_pass`; `null` when unscored. It returns `achievement {level, depth, domains}` and
`domains [{domain, intensity, depth}]`. An unknown patch adds no content and records `degraded`. A `test_score` without `sections` is pro-rated over its whole scale, taking the scale minimum when unreported
(loudly; not the record's lowest band, which would be generous). Rankings take no scores.

## The three records

| record | shape | depth p (radius) | score |
| --- | --- | --- | --- |
| `cred.sat.total` (was `cred.sat.total_1500_plus`) | reading and writing: `c.reading`, `f.writing`; maths: `c.mathematics` | 0.0152 (0.70): takers over one world year-cohort | 200-800 per section; minimum 200 (assumed: no pass mark), so 0.25 |
| `cred.isced.8_doctorate` | `c.higher_education`, `c.science_research_work`; patch `english_literature` (literary theory, research methods, literary history); thesis patches `victorian_fiction`, `book_history` extend it | 0.0133 (0.74): doctorates, OECD adults 25-64; content deeper (below) | completion |
| `cred.prof.medical_licence` | the record's four domains, plus `c.medicine_science` 0.8 (assumed) | 0.0029 (0.77): physicians over people 15-64 | threshold |

The SAT record's depth is now that of having sat the test, not of scoring 1500 or above (the old bands stay on `scale`).

## Two paintings: achievement and knowledge (LI.146(e), author ruling 2026-12-24)

A credential paints two things, never collapsed into one depth:

1. `achievement`: the credential at its level's rarity (a doctorate: 1.329% of adults), on the level point. For a qualification the
   record's own domains (`c.higher_education`, `c.science_research_work`) are that point.
2. `domains`: each content domain at its own rarity at that level. For a qualification the content comes from patches; for a test or
   licence it is the record's domains, at the record's depth.

| what | share of adults | radius | source |
| --- | --- | --- | --- |
| doctorate (achievement) | 0.013292 | 0.74 | OECD 2025 |
| English literature at doctoral level | x 1,017 / 58,131 = 0.00023 | 0.80 | [NSF table 3-1](https://ncses.nsf.gov/pubs/nsf25349/assets/data-tables/tables/nsf25349-tab003-001.pdf), US 2024, "English language and literature, letters"; an approximation for the world |
| Victorian fiction thesis | x 0.1 | 0.83 | assumed |
| book history thesis | x 0.02 | 0.86 | assumed |

A patch's `field_share` is its share of the patch it extends. A missing share keeps the parent's depth and records `degraded`
(`credential_field_share`); an assumed one records `credential_assumed_share`.

## Every record (LI.146(d,e))

- **Field patch.** On any qualification a patch that names a field (a graph domain id, its label, or a field word such as
  "nursing") adds that domain at level share x field share. Shares: OECD 2024 graduates by ISCED-F broad field and ISCED level
  (`data/library/credentials/field_shares.json`, covering ISCED 3 vocational, 4, 5, 6, 7, 8). The domain-to-field map is ours.
  A broad field's share bounds a narrower domain's from above, so the depth is a lower bound. No share (levels 0-2, frame
  `none`, a domain outside the fields): the level's depth with `credential_field_share`. Named patches (the doctorate's) come first.
- **The field studied.** Attaching a credential sets `patch` to the act's first content (then form) domain that has a sourced
  graduate share at the qualification's level; the domain stays in its slot (`field_patch`, `li146_credential_attach.py`).
  An already attached credential gains a missing patch the same way (64 of 91 in the bank files).
- **Shapes.** Education levels keep a coarse achievement point. Every other record has fine domains; each carries
  `shape_provenance`, assumed unless it cites a syllabus or blueprint (USMLE, ACT maths, GMAT, PISA, IELTS, TOEFL).
- **Generic per-test templates.** A bare "ACT", "TOEFL" or "GMAT" (and the `f.act` node) resolves to `cred.act.composite`,
  `cred.toefl.ibt` or `cred.gmat.focus`; a stated band keeps its band record. None has a pass mark, so each section takes the floor
  of the issuer's lowest published band: ACT 1 of 36 (range
  [1-12](https://www.act.org/content/act/en/college-and-career-readiness/standards/mathematics-standards.html)), TOEFL 0 of 30
  ([below the lowest named level](https://www.ets.org/content/ets-org/ca/en/toefl/score-users/ibt/interpret-scores.html)), GMAT
  60 of 90 (GMAC publishes no bands: the scale minimum). Takers over one world year-cohort: ACT 1.05%, GMAT 0.07% (exams),
  TOEFL 0.19% (assumed).
- **Sections.** All `test_score` records have them. Band records (ACT 30+, TOEFL 100+, GMAT 705+, PISA level 5+) take the band
  floor; IELTS band 1, GRE and SAT the scale floor, the national entrance examination 25 of 100.
- **New records.** Medical specialty board, teaching licence, national university entrance examination, apprenticeship
  completion, first-class honours (an award). Dean's list: no sourced prevalence, so no record.

## Open questions

1. Reference population: world (SAT, licence) against OECD (doctorate).
2. Depth barely separates them (achievements 0.70 SAT, 0.74 doctorate, 0.77 licence): are LI.100 stage anchors right for credentials? Should a reported score band deepen it?
3. Proposed domains: Literary history (now proxied by `f.anglistics_and_anglophone_literary_studies`), Victorian literature (now `c.linguistics_literature`).
4. For the graph agent: `f.poetics_and_literary_theory` and `f.literary_literature_theory` look like near-duplicates (the English
   literature patch uses the former).
5. Should a scored credential reported without a score keep outcome strength `strong` (as now)?
6. Resolved (author, 2026-12-25): a bare test name takes the lowest reported band, read as the lowest band the issuer describes above the bottom of the scale: ACT 13 per section, TOEFL reading 4, listening 9, speaking 16, writing 13. GMAT publishes no bands, so its scale minimum (paints nothing). A capitalised "ACT" meaning the Australian Capital Territory would still attach the test (open).
7. Should a narrow-field table (Eurostat ISCED-F detailed fields) deepen nursing, medicine or law beyond their broad field?
