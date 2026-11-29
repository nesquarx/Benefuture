# Runner-strength check: is the low-effort runner the ceiling? (pre-registered)

Written before any strong answer was produced.

## Question
`blind.v5` fresh and control answers so far came from a low-effort runner. Does a stronger runner (the answering agent here, working one task at a time
under `prompts/RUNNER.md`, on the same prompt) categorise the 3 fresh items and the commuter and ballot controls closer to the author's categorisations?

## Prediction
- Hypothesis: with a stronger runner on the same `blind.v5` prompt, the mean fresh `label_match` share (partial counts 0.5, as `blind_v5_report`) across facets rises by
  at least 0.10 over the low-effort v5 (0.59 mean over the 14 fresh cells; 3 items x facets with author labels).
- Metric: mean over the same 14 fresh (item, facet) cells, same measure as `blind_v5_report`; direction: strong minus low-effort; smallest effect that matters: +0.10.
- Confidence: 0.5. ETA: when the lead has run the `label_match.v1.strong_v5` batches with the usual judge.
- Scale of evidence: 14 cells, 2 variants, one judge run: a paired difference of this size is indicative, not significant (no z-test is claimed).
- If the rise is below 0.10, the low-effort runner is close to the ceiling for this prompt and the gap is the prompt's or the vocabulary's; if at or above, runner strength
  matters and further prompt gains should be read against a strong runner.

## Caveats (written in advance)
- The answering agent has read the author's examples in `lifeImage/BACKPROPAGATION.md` (LI.71 onwards), so the strong answers are an upper bound,
  not a clean runner comparison.
- Order followed: the fresh items were answered before reading LI.75 in BACKPROPAGATION. Not avoided: while reading `lifeimage/label_match.py` (to
  plan the label_match batches) the agent's tool output included the `HELD_OUT_FRESH` author labels for the three fresh items before any answer was
  written. The fresh strong answers are therefore contaminated by the author's fresh categorisations; read the fresh gain as an upper bound with an
  unknown, probably large, leak. The controls (commuter, ballot) are development items already seen by every prompt revision.
- Same prompt, same input hashes; only the runner differs. Variants were answered independently, one task at a time.
