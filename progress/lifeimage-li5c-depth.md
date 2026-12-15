# lifeimage-li5c-depth (LI.82 event depth and per-domain radial profiles)

Status: DONE. Full suite: 2017 passed, 7 skipped, 1 xfailed (baseline 2001 passed). The eventgen golden fingerprint was regenerated for an intended output change (rows gain depth; only rows1 and rows2 hashes moved) and the governed-values test lists the `depth.` prefix as unitless (counts and ages).

## Goal and acceptance checks
Each event carries a normalised `depth` in [0, 1] with `depth_basis` (stated | derived | default); per-domain depth quantiles and an `[r_min, r_max]` proposal with a
shape fit (diamond or dual bell) feed the layout geometry (LI4c, local agent). Acceptance: preschool learning low, "discovered a new" research high, a Newtonian-like
learning domain ends before the rim, defaults never pass as stated, a thin domain gets no profile, full suite green (baseline 2001 passed).

## Predictions
`lifeImage/data/events/depth_v1_predictions.md` (before measuring); judged in `lifeImage/data/events/depth_v1.md` (6 hit, 3 missed: stated share 5.2% against 20%, profile count 57
against 25, first-implementation passes).

## Built
- `lifeimage/depth.py`: `event_depth` (text markers plus extreme flag and wave-1 role text as derived evidence), `kind_depth` (eventgen kinds), `check_depth`/`check_fields`,
  `quantile`, `fit_shape`, `build_profiles`. Competence basis is not used (no monotone link to depth).
- `lifeimage/governed.py`: `GOVERNED_DEPTH` (`depth.*`, anchors and profile thresholds) listed in `README.md` Governed thresholds.
- Schema: optional `depth` and `depth_basis` on `schemas/evidence.schema.json` (`dependentRequired` both or neither; a default must equal the governed default, in `validate_evidence`);
  `tools/check_event_catalogue.py` allows the two optional keys. Old rows and catalogues validate unchanged.
- `tools/depth_calibrate.py` writes `data/events/depth_v1.jsonl` (sidecar; the catalogues are not edited) and `data/events/depth_profiles_v1.json`; prints basis counts loudly; `--check` for drift.
- Generators: `eventgen.events.make_row` and `wave2_templates.make_row` emit depth with basis. LI.83 dual imprint: not added here; every eventgen kind already carries form (the learning
  or education domain) and content (the subject) memberships, and local's LI4d may cover the playground; this task adds depth only.

## Open
- Four in five events carry the default: more depth evidence needs wave-3 statements that state a stage or novelty (LI.86) or the larger answer set (role layer).
- The profile of a fine domain exists only where eventgen rows name it (2 fine profiles); catalogue events carry coarse `field_hints` only.

## Resume
`git checkout wip/li5c-depth; cd lifeImage; python3 tools/depth_calibrate.py --check; python3 -m pytest -q`
