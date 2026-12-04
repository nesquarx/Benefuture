# Depth v1: calibration results and judgement of the predictions (LI5c)

Predictions: `depth_v1_predictions.md` (recorded before measuring). Run: `python3 tools/depth_calibrate.py` (deterministic; `--check` compares the files on
disk with a fresh run). Outputs: `depth_v1.jsonl` (one line per catalogue event: id, depth, basis, evidence), `depth_profiles_v1.json` (per-domain profiles and
the domains left without one). Contract with the layout (LI4c): each event carries normalised `depth` in [0, 1] with `depth_basis`; the per-domain quantiles
and the `[r_min, r_max]` proposal feed the geometry.

## Measured (2451 catalogue events: v1 1806, held-out 201, v2 seeded draft 444; plus 10507 eventgen rows, 3 regions x 60 people, seed 1)

| Basis | Catalogue events | Share | Eventgen rows |
|---|---|---|---|
| stated | 128 | 5.2% | 1137 (10.8%) |
| derived | 321 | 13.1% | 823 (7.8%) |
| default | 2002 | 81.7% | 8547 (81.3%) |

Defaults carry the governed depth 0.30, are flagged `default`, and never enter a quantile, a span, a shape fit or the support count of a profile.

## Judged

| # | Prediction | Measured | Verdict |
|---|---|---|---|
| P1 | stated 20% (10-35%) | 5.2% | Missed, below range. Most statements describe an act without a stage, tier or novelty marker; the first marker set also over-fired (8.9%) on template role words and occupation-group names (chief executives, specialist), which were removed as false evidence. |
| P2 | derived 12% (5-25%) | 13.1% | Hit. |
| P3 | default 68% (45-85%) | 81.7% | Hit (inside the range, high side). |
| P4 | school-learning median 0.15 (0.05-0.30) | 0.20 (n 17 non-default catalogue events in the two school domains) | Hit. |
| P5 | research median 0.70 (0.5-0.85) | 0.75 (n 29) | Hit. |
| P6 | domains with an event above 0.9: 12 (4-30) | 11 | Hit. |
| P7 | profiles at support 8: 25 (8-60) | 57 (55 coarse, 2 fine) | Missed, above range: the eventgen rows supply the support of the education and work domains, the catalogue alone gives far fewer. |
| P8 | dual-bell share 25% (10-50%) | 15 of 57 = 26% | Hit. Caveat: anchors are discrete, so a bimodal fit often reflects two anchors (a stage and a default-adjacent tier), not two populations. |
| P9 | acceptance cases pass first time: 4 of 5 | 5 of 5 after one fix to the shape fit (the first diamond used the quantile span and lost to the dual bell on a true triangle) | Missed in the other direction: the fit bug was found by the shape test, not before. |

## What this means for the layout

- Depth is evidence-poor for most events: four in five carry the default. The profile of a domain therefore rests on a small stated or derived minority;
  `n` and `n_default` are in every profile and thin domains (190 or so of 247 coarse fields) are listed in `no_profile` with their counts. The layout should
  treat a missing profile as "uniform radial profile", not as zero depth.
- More support needs more events that state a stage or novelty (the LI.86 scale-up: ask for them in wave-3 statements) or a cheap second source (answer role and
  competence labels at larger scale). Competence basis (shown or implied) is not used: it has no monotone link to depth.
- The eventgen kinds state education stages by construction (stated), use age as experience for work (derived, low confidence) and are otherwise default.
