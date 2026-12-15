# Event statement catalogue: waves (LI.76, LI.77)

The catalogue aims at every endeavour imaginable, ultimately 10,000+ short statements, built in waves. Wave 1 is `catalogue_v1.jsonl` (development 90%) and
`catalogue_v1_heldout.jsonl` (10%, for author review; the draw seed is recorded in each held-out row as `heldout_seed`). Pre-registration:
`catalogue_v1_predictions.md`. Build: `python3 tools/build_event_catalogue.py`; check: `python3 tools/check_event_catalogue.py --report`.

## Schema (extensible across waves)

`{id, wave, text, scale_band, span_band, sector_hint, field_hints, harm, source, lang, extreme, shapes, seed}`

- `id`: `w<wave>-` + first 8 hex of sha1 of the normalised text. Stable across rebuilds and waves; a later wave never renumbers an earlier one, and a statement that
  reappears in a later wave keeps its id (it is dropped as a duplicate).
- `wave`: integer. A new wave is a new file `catalogue_v<n>.jsonl` (plus its held-out file) and may only add rows.
- `source`: `authored` (written for the catalogue), `eventgen` (paraphrased from the event generator catalogue or its calibration snippets), `seeded` (instantiated from a
  licence-cleared source record by a statement template).
- `seed`: `{db, record}` where the statement is seeded from a record (`atus` code, `esco_isco` code, `onet` code, `candidates_v0` id, `eventgen.catalog` kind key,
  calibration snippet `aggregates_v1.jsonl:<line>`); `null` for authored rows.
- `scale_band` (magnitude) and `span_band` (timespan of the stated event) use the six bands momentary, minutes, hours-day, weeks-months, years, lifetime-generations.
  In wave 1 the two coincide; a later wave assigns them independently (a peak achievement is a moment in span but large in scale).
- `lang`: `en` or one of es, hi, sw, ja, ar, pt. `extreme`: `trivial`, `peak` or null. `shapes`: heuristic tags (compound, quantity, repetition, profile, long-span).

## Gap report (run after each wave is mapped)

After wave n is mapped to domains, compare the source databases with the mapped events and list what is not covered. Dimensions:

1. Coarse fields (247): hint count per field, and fields whose mapped events fall mainly outside their own domain.
2. Fine and leaf domains: candidate pools (`data/fine/candidates_*.jsonl`) and accepted leaves with no event mapped to them.
3. Activities: time-use activity categories (ATUS and HETUS lists) and task lists (O\*NET tasks, ESCO skills and occupations) with no near event by label similarity.
4. Life stages: birth and early childhood, childhood and school, youth transitions, adult, later life, end of life.
5. Regions: the seven world regions and the six non-English languages; settings and practices per region (LI.62).
6. Harm types: offences, accidents, abuse, neglect, fraud, exploitation, environmental and self-directed harm, each at several bands (LI.54).
7. Magnitude and span bands, and their cross (a long span at small scale and the reverse); shapes (compound, quantities, repetition cues, profile-like).

The report is a table per dimension with the count, the target, and the list of empty cells (code: `tools/gap_report.py` with `lifeimage/gaps.py`, a successor of `tools/check_event_catalogue.py`;
no model is run). The first report is `gaps_wave1.md` with `gaps_wave1.json` (full lists and the wave-2 orders); each report pre-registers its predictions before it is computed.

## Generator that fills the gaps

Each empty cell becomes a generation order: dimension values plus a count. Generators, in order of preference:

1. Seeded templates (no model): a record from a licence-cleared database (time-use activity, occupation or task, candidate leaf domain) goes through a statement
   template for the cell's band, with the record logged in `seed`. Wave 1 uses ATUS third-tier activities, ESCO/ISCO occupation groups, O\*NET work activities and
   discipline candidates.
2. Event generator paraphrase (`lifeimage/eventgen`): kinds and calibration snippets with varied actor and place, band from the kind's timescale.
3. Authored or agent-written statements for cells the templates cannot reach (rare peaks, harm, long spans, languages), checked by the same script and, for harm and
   non-English rows, by author review of a held-out sample.

Every wave: pre-register the prediction (coverage, near-duplicates under 2%), build, check, hold out a fresh 10% with a recorded seed, and update this file.
Statements stay generic (no real private individuals; public-figure-style achievements are stated generically), harm is stated soberly without graphic detail, and
no copyrighted text is used.

## Wave-2 seeded draft (C1-C5, deterministic, no model)

`tools/fetch_onet_dwa.py` imports O*NET 31.0 Detailed Work Activities (`data/fine/sources/onet_dwa.jsonl`, 2,087 rows, CC BY 4.0). `lifeimage/wave2_templates.py` and `tools/build_wave2_seeded.py` build 444 deterministic Wave-2 seeded draft statements (`data/events/catalogue_v2_seeded_draft.jsonl`) covering `gaps_wave1.json` orders C1 (169 ATUS third-tier), C2 (40 HETUS weekday/weekend), C3 (69 ESCO/ISCO depth-2), C4 (66 ESCO skills), and C5 (100 O*NET DWAs stratified across GWAs), deduplicated against Wave 1 (near-duplicate rate `0.0000`, quantity cues in 406/444, repetition cues in 110/444).

## Recursive generation loop (LI.78)

Generated rounds are waves numbered 100 + round (`generated_r<NN>.jsonl`, source `generated`, seed `{db: domain, record: <domain id>}`); design, metrics, stopping rule and guards in `LOOP.md`, tools `tools/generation_loop.py`.
