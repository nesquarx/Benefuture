# Deterministic extractor probe (LI.119)

Gold items 384: calibration 177, test 207 (sha256 of the item id, `det_extract.split_of`); exemplars 2204 bank statements (never gold).

Pre-registration (before measuring): hypothesis, fused coarse top-1 beats cards-only lexical by at least 0.05 paired at z = 2 (met: +0.126, se 0.034). Prediction: fused coarse top-1 0.55-0.75, fine lower; 40-60% handled deterministically at LLM-level precision. Outcome: fused test top-1 0.512 (interval 0.44-0.58), slightly below the predicted range; at the escalation threshold (target precision 0.88 on cal) only 21% of test events are handled, at test precision 0.81 (calibration precision 0.935 did not hold: small n); 72% are handled at precision 0.63. The prediction was too optimistic. Gold caveat: heldout labels are authored field hints and coverage labels are unreviewed; exemplars from the same catalogue family share wording with the heldout set only partly (169 of 207 test items have no near-duplicate exemplar, and there accuracy is 0.44).

Baseline (the existing `Shortlister`, cards only, coarse via fine ancestors): top-1 cal 0.333, test 0.348; top-3 cal 0.463, test 0.517.

Rank sweep (cal top-1 of LSA / kNN): {"100": [0.266, 0.39], "200": [0.333, 0.407], "400": [0.395, 0.441], "800": [0.407, 0.475]}; chosen rank 800. k sweep (cal kNN top-1): {"5": 0.446, "10": 0.475, "20": 0.401, "40": 0.401}; chosen k 10.

Fusion weights (grid step 0.1 on cal top-1, top-3 as tie-break): {'match': 0.1, 'lexical': 0.4, 'lsa': 0.0, 'knn': 0.5}.

## Coarse-field accuracy (a true field among the top k; 150-ish items per split, see Wilson interval for the test top-1)

| stage | cal top-1 | cal top-3 | test top-1 | test top-3 | test top-1 95% interval |
|---|---|---|---|---|---|
| 1 match | 0.113 | 0.130 | 0.130 | 0.159 | 0.09-0.18 |
| 2 lexical, cards only | 0.356 | 0.486 | 0.386 | 0.570 | 0.32-0.45 |
| 2 lexical + exemplars | 0.435 | 0.638 | 0.449 | 0.657 | 0.38-0.52 |
| 3 LSA | 0.407 | 0.576 | 0.425 | 0.618 | 0.36-0.49 |
| 4 kNN (lex+LSA) | 0.475 | 0.576 | 0.406 | 0.599 | 0.34-0.47 |
| 4a kNN lexical space | 0.407 | 0.571 | 0.406 | 0.565 | 0.34-0.47 |
| 4b kNN LSA space | 0.395 | 0.514 | 0.362 | 0.522 | 0.30-0.43 |
| fused | 0.537 | 0.667 | 0.512 | 0.700 | 0.44-0.58 |
| baseline Shortlister (cards) | 0.333 | 0.463 | 0.348 | 0.517 | |

Paired on the test items: fused minus lexical-cards-only +0.126 (se 0.034, beats z=2: True); fused minus lexical+exemplars +0.063 (se 0.028, True); LSA minus lexical+exemplars -0.024 (se 0.026, False).

Fused test top-1 by source: coverage 0.607 (n=84), heldout 0.406 (n=101), controls 0.636 (n=22).

Leakage check: test items whose nearest exemplar has lexical cosine below 0.5 (novel wording): 169 of 207; fused top-1 there 0.444, on the rest 0.816.

Fine level: no fine-labelled gold exists, so fine exact accuracy is not measurable. Field-consistency of the fine ranking (the top fine domain sits under a true field / one of the top 3 does): test 0.275 / 0.411, against the coarse fused 0.512 / 0.700.

## Confidence

Expected calibration error (10 equal-width bins): cal 0.000 (fitted there), test 0.050. Brier test 0.203 (constant-rate baseline 0.250).

Test coverage versus precision by confidence threshold (the curve):

| confidence >= | coverage test | precision test | coverage cal | precision cal |
|---|---|---|---|---|
| 0.000 | 1.00 | 0.512 | 1.00 | 0.537 |
| 0.200 | 0.83 | 0.585 | 0.85 | 0.609 |
| 0.300 | 0.72 | 0.633 | 0.73 | 0.674 |
| 0.400 | 0.72 | 0.633 | 0.73 | 0.674 |
| 0.500 | 0.72 | 0.633 | 0.73 | 0.674 |
| 0.600 | 0.21 | 0.814 | 0.26 | 0.935 |
| 0.700 | 0.21 | 0.814 | 0.26 | 0.935 |
| 0.800 | 0.21 | 0.814 | 0.26 | 0.935 |
| 0.857 | 0.21 | 0.814 | 0.26 | 0.935 |
| 0.900 | 0.12 | 0.875 | 0.14 | 1.000 |

Escalation threshold `detextract.escalate_below` = 0.8571 (target: the lowest confidence whose cal-split precision over the items at or above it is at least 0.88 with at least 20 items; else the best precision available). At it: cal coverage 0.26, precision 0.935; test coverage 0.21, precision 0.814 (n=43).

Test quintiles by confidence (mean confidence, accuracy): 0.13/0.19; 0.42/0.48; 0.53/0.61; 0.55/0.49; 0.94/0.80.

## LSA versus lexical (test)

LSA right and lexical+exemplars wrong: 12; lexical right and LSA wrong: 17. Redacted (first four words, id): LSA wins [('Cultivating maize and beans ...', 'gold:ev.30'), ('Sending remittances to family ...', 'gold:ev.80'), ('Fishing at the lake ...', 'gold:ev.94'), ('Giving birth in a ...', 'gold:ev.136'), ('Mourning a spouse ...', 'gold:ev.139')]; lexical wins [('Forgetting to take blood ...', 'gold:ev.8'), ('Donating to a disaster ...', 'gold:ev.36'), ('Priest visiting a sick ...', 'gold:ev.57'), ('Scrolling a social feed ...', 'gold:ev.74'), ('Volunteering to count endangered ...', 'gold:ev.95')].

```json
{"lsa_rank": 800, "knn_k": 10, "weights": {"match": 0.1, "lexical": 0.4, "lsa": 0.0, "knn": 0.5}, "escalate_below": 0.8571428571428571, "how": "target"}
```
