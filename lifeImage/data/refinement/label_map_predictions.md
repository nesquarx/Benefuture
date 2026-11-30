# Label map v1: pre-registration (LI.67, LI.68, LI.71, LI.76, LI.77)

Written before any answer exists. Confidence 0.5. No model is run in building the batches; the runs and the measured section come later.

## Pre-registration

Corpus: the wave-1 development statements as mapped by `blind.v7` variant 0 (1,806 statements, 2,352 events). The label set is every distinct blind label per facet (form, content,
outcome, setting, competence) seen on at least `labelmap.min_count` (2) distinct statements and not already matched, exactly or after normalisation, to a domain label or alias.
Each label is shown to one runner with a shortlist of the 10 domains (coarse and fine) most similar by TF-IDF over label, aliases and description (no model), each with its parent;
the runner returns up to 3 matches (synonym, narrower, broader, related, each with confidence 0 to 10) or none. A 10% sample is re-run as a second variant, and agreement is read on the top match.

Definitions fixed before the run:

- Coarse field reached: at least one mapped event reaches it, as in `data/events/gaps_wave1.md` (a coarse domain directly, or a fine domain through its placement parent), where an event now
  also takes the domains its labels map to (match confidence at least `labelmap.min_confidence`, weighted by label weight and confidence).
- Event-level field-pair coverage: the share of the 30,381 coarse field pairs that co-occur in at least 2 events (support at least 2), the gap report's measure.
- Check-sample agreement on the top match: of the check labels, the share whose highest-confidence match (or none) is the same domain (or none) in the main and the check run.
- Shortlist recall: the share of the known exact synonym matches whose domain lands in the top 10 when the matching label or alias text is hidden from that domain.

Predictions:

1. After mapping, coarse fields reached rises from 221 to at least 240.
2. Event-level field-pair coverage (support at least 2) rises from 2.0% to at least 5%.
3. Check-sample agreement on the top match is at least 70%.

Judged when the runs are ingested; a miss is reported as a miss and the thresholds and definitions stay.
