# Life Image

A visual summary of what an entity (a person, a group, an organisation, a book, an AI) has known, done and caused,
drawn on a fixed circular basemap of domains in additive colour, and zoomable down to the individual pieces of
evidence behind it. Judged by outputs, not by self-perception or psychometrics.

Life Image is a subproject of this repository with its own releases and workflows. It may borrow from Benefuture
(domain model, reputation, privacy rules) but builds, tests and publishes without it. It is compatible with
Benefuture's records and works with today's systems: at its simplest, a language model reading a resume or a
prospectus fills the API contract, at the lowest evidence tier.

- Design and recorded decisions: [DESIGN.md](DESIGN.md).
- Origin: the author's concept document "Concept - Life Image" (2019).
- Plan: [PLAN.md](PLAN.md). Rulings and backpropagation: [BACKPROPAGATION.md](BACKPROPAGATION.md) (recorded before mechanisms change).
- Status (pre-v1.0, held by the project): a whole-of-life domain graph (16 sectors, 247 coarse fields placed on two
  judged axes and a judged radius; 1,634 fine domains across pools `v0`, `atus`, `gap`, and `gap2` from OpenAlex, ESCO/ISCO, Wikidata, the ATUS activity lexicon, and gap ontologies);
  relation types tested in batteries (layers A, B, D); synthetic regular people, organisations and public figures;
  predicted/measured images (static and an offline zoomable viewer with disclosure levels, group and comparison
  views). From the image's per-domain levels a classifier recovers a persona's archetype at about 0.8 (chance 0.125);
  estimation style is carried by grain and tier (about 0.55, chance 0.33). Details and every measurement: PLAN.md.

## Deterministic extractor (LI.119, probe)

Governed thresholds (default and source in `lifeimage/governed.py`): `detextract.lsa_rank` 800 (best of 100-800 on the calibration split), `detextract.fusion_weights` match 0.1, lexical 0.4, LSA 0.0, kNN 0.5 (grid on the calibration split), `detextract.knn_k` 10, `detextract.exemplar_weight` 1.0, `detextract.stage1_weights`, `detextract.precision_target` 0.88 (the hybrid LLM memberships' precision against gold), `detextract.escalate_below` 0.857 (the lowest confidence whose calibration-split precision reaches the target with at least 20 items). Gold splits: sha256 of the item id (`det_extract.split_of`); exemplars are bank statements (catalogue v1 and the seeded v2 draft with their field hints), never gold.

Parsimony audit (introduced, candidates for removal): the LSA stage (weight 0 on this gold; at high rank it matches lexical), the stage-1 n-gram match (weight 0.1; top-1 0.13 alone), the stored Platt-plus-isotonic calibrator (`data/library/detextract_calibration_v1.json`, refit by `tools/detextract_probe.py --write`). Native mechanisms reused: `Shortlister` card text and weights, `match_label`, `domain_index`.

## Build and test

Python 3.11+, with `jsonschema` and `pytest`; nothing from the parent repository is imported.

```
python -m pip install jsonschema pytest
pytest lifeImage/tests            # fast tier (default)
BF_TIER=full pytest lifeImage/tests   # every test; `-m full` runs the heavy tier alone
```

Tiers: tests marked `full` (large worlds, many seeds; `pyproject.toml` markers) are excluded by default (`addopts = -m 'not full'`), mirroring the parent repository's fast/full CI split.

- `schemas/`: JSON Schemas (draft 2020-12) for cards, tasks, answers and evidence rows; `lifeimage/validate.py` adds
  the rules a schema cannot state (weights sum to 1, tombstone successors, answers matching their tasks).
- `lifeimage/canonical.py`: canonical JSON and the content hash that keys the cache; volatile fields never enter it.
- `lifeimage/cache.py`, `lifeimage/tasks.py`: the answer cache (committed JSONL in `data/answers/`) and batch files
  built from cards with a fixed prompt prefix from `prompts/<task_type>.v<N>.md`. `prompts/RUNNER.md` tells a runner
  how to turn a batch file into an answers file; `validate_answers` checks it.
- `lifeimage/det_extract.py` (LI.119, probe stage): the deterministic event-to-domain extractor (four stages, fused, calibrated confidence, escalation below `detextract.escalate_below`); it reads the statement alone, never rarity research notes. `tools/detextract_probe.py` fits and measures it; results in `data/library/statements/detextract_probe.md`.
- `lifeimage/domain_refine.py` (LI.76): the refinement feed; validated blind answers (`blind.v5` and later) become label frequency, co-occurrence, synonym and leaf candidates in the refinement log (`tools/domain_refine.py`, `data/refinement/README.md`).
- `lifeimage/label_map.py` (LI.77): `label_map.v1`, the mapping pass for blind labels that match no domain text: label set, deterministic TF-IDF shortlist with parents, batches (25 tasks; a 10% second-variant check set), validator and ingest into the synonym log, refinement log and per-event domain view (`tools/label_map.py`, `data/refinement/label_map_predictions.md`); no model is run by the tool.
- `lifeimage/gold.py`: gold sets and the accuracy gate for serving a task type (default 0.9, governed).
- `lifeimage/cooccurrence.py`, `lifeimage/weak_assoc.py` (LI.60, LI.78, LI.79): life-level person-year co-occurrence (cross-event basis, `shuffled_null_cross`, and windowed directed temporal lift `directed_lift`); note the generator toy assumption in `eventgen/domains.py` (`_annual` draws annual survey kinds inside sampled `occasion_years` only, so `cooccurrence.py` conditions annual-dominant pairs on occasion person-years).
- `lifeimage/layout.py`, `lifeimage/migration.py`: angles, arcs and the stability invariants between basemap
  versions (containment, circular order, centre drift below a governed epsilon, tombstone gaps), and migration
  tables as sparse linear maps over domain-weight vectors.
- `lifeimage/layout_migration.py`, `lifeimage/render/basemap.py` (`LAYOUTS`, `build_v0(layout=)`): the coarse ring order is a pinned
  layout (default `seriation_v0`, version `0.0.0-draft+seriation_v0`, LI.66; `axes_v0` rebuilds the earlier basemap); the per-field angle
  migration and the stability exceptions (LI.25 targets exceeded, deferred to the clean-up) are in
  `data/coarse/layout_migration_seriation_v0.json`.

Each invariant has an acceptance test and a counterexample test (a deliberately bad version that must be rejected).
Governed defaults: `layout.EPSILON` (2 degrees), `layout.INSERT_WIDTH` (3 degrees), `gold.DEFAULT_THRESHOLD` (0.9), `blind.fit_floor` (4) and `blind.max_labels` (6, LI.70 pass 1 of two-pass extraction), `blind.v2.max_labels` (8), `blind.v2.min_labels` (4) and `blind.v2.weight_tolerance` (0.02) (LI.71 weighted categories, `blind.v2`), `blind.v3.max_labels` (10), `blind.v3.min_labels` (5), `blind.v3.max_events` (6) and `blind.v3.ladder_min_labels` (3) (LI.72 events and longer lists, `blind.v3`), `blind.v4.min_form` (5), `blind.v4.min_content` (4), `blind.v4.min_outcome` (2), `blind.v4.min_setting` (4), `blind.v4.min_competence` (3) and `blind.v4.short_reason_ceiling` (0.15) (LI.73 minimum list lengths, `blind.v4`), `blind.v5.concrete_first_share` (0.5, LI.74 concrete sub-skills first, `blind.v5`), `blind.v6.duration_units` and `blind.v6.cost_units` (LI.76 units of a stated duration and cost, `blind.v6` quantities), `refine.leaf_min_count` (2) and `refine.pair_min_count` (2) (LI.76 the refinement feed, `lifeimage/domain_refine.py`), `labelmap.min_count` (2), `labelmap.min_confidence` (2), `labelmap.shortlist_size` (10), `labelmap.parent_candidates` (5), `labelmap.text_weights` and `labelmap.check_share` (0.1) (LI.77 the label map, `lifeimage/label_map.py`), `fineaudit.support_protect` (5), `fineaudit.mapped_min_weight` (0.1), `fineaudit.reparent_min_name` (0.5), `fineaudit.reparent_margin` (0.2), `fineaudit.reparent_min_cooc` (3), `fineaudit.reparent_cooc_share` (0.6), `fineaudit.dup_jaccard` (0.8), `fineaudit.outlier_iqr` (1.5), `fineaudit.max_label_words` (6) and `fineaudit.check_share` (0.15) (LI.84 the fine audit, `lifeimage/fine/audit.py`), `fineexpand.thin_k` (3), `fineexpand.gap_k` (5), `fineexpand.min_tie` (0.5), `fineexpand.dup_jaccard` (0.8), `fineexpand.near_jaccard` (0.5), `fineexpand.target_children` (6), `fineexpand.leaf_min_items` (2), `fineexpand.leaf_min_parent_score` (0.4), `fineexpand.min_content_words` (1), `fineexpand.batch_tasks` (25) and `fineexpand.probe_size` (20) (LI.86 fine expansion: the thin-field bars, the tie and duplicate bars, the fill to the median and the task-step rule, `lifeimage/fine/expand.py`, `tools/fine_expand.py`), `membership.single_support_floor` (0.2, the support-weighted union merge of LI.67), `library.estimate_confidence_cap` (0.5, LI.101: the most confidence an unsourced prevalence estimate may claim, `lifeimage/library.py`), `bank.admit_confidence` (0.5, LI.121 provisional: the least confidence for a bank entry or field to be admitted; below it goes to `data/library/bank_v4_candidates.jsonl`, `lifeimage/bank_v4.py`), `depth.*` (LI.82/LI.90 event depth, `lifeimage/depth.py`, `tools/depth_calibrate.py`: the stage, tier, birth, baby, child, teen, adult-average and frontier anchors `depth.anchor.*`, `depth.default`, `depth.calibration.*`, the child-age cut-offs `depth.child_age_baby_max`, `depth.child_age_child_max`, `depth.child_age_teen_max`, `depth.child_age_*_max`, `depth.frontier_school_cap` and `_bump`, `depth.work_base` and `_slope_per_year`, the composite positioning weights and repetition scales `depth.composite.*` for LI.87, and the profile thresholds `depth.min_support`, `depth.profile_pad`, `depth.min_width`, `depth.bic_margin`, `depth.bell_min_weight`, `depth.bell_min_sep_sd`, `depth.bell_sd_floor`), `radius.*` (LI.100/LI.101 prevalence-based radial calibration: `radius.anchor.*` — `radius.anchor.universal`, `radius.anchor.baby`, `radius.anchor.child`, `radius.anchor.teen`, `radius.anchor.adult_common`, `radius.anchor.adult_rare`, `radius.anchor.exceptional`, `radius.anchor.unique` — plus `radius.p.adult_rare`, `radius.p.exceptional`, `radius.n_world`, `[P]` `radius.stage_typical_p`, `[P]` `radius.frequency_centre_only`, and `radius.fallback_invalid_p`), `rarity.privilege.softness` (0.5), `rarity.privilege.max_rarity_factor_up` (10.0), `rarity.privilege.max_rarity_factor_down` (1.778) `rarity.privilege.age_marker_reliability` (a table by life stage: early childhood 0.9, middle childhood 0.85, adolescence 0.75, young adulthood 0.6, adulthood 0.5, older age 0.6; LI.118) and `rarity.privilege.age_stage_upper` (the stage upper ages 2, 5, 12, 19, 34, 64, used only when an age is stated without a stage), `rarity.hetus_open_group_age` (72) and `rarity.hetus_reference_age` (47) (LI.111/LI.115/LI.117 the privileged rarity score, `lifeimage/credentials.py`; provisional defaults, to be set by Benefuture governance), `tessellation.*` (LI.81/LI.82/LI.89 overlapping tessellation, event-depth radial projection, & fuzzy-dot rendering: `tessellation.radial_bins`, `tessellation.fallback_half_span`, `tessellation.kernel_sigma`, `tessellation.point_radius`, `tessellation.bleed_point_radius`, `tessellation.bleed_weight`, `tessellation.point_hit_px`), `loop.*` (LI.78 the generation loop, `data/events/LOOP.md`: minimum statements per domain, statements per answer, domains per batch, round caps, maximum rounds, new-domain rate floor, quiet rounds, share target, source gain floor, drift sample and agreement floor).
