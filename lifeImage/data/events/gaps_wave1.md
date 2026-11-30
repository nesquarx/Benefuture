# Gap report, wave 1 (LI.77)

Written first: the pre-registration below, before any number was computed. The measured sections follow it and are filled in afterwards.

## Pre-registration (confidence 0.5, ETA: first run of `tools/gap_report.py`, same session)

Corpus: the 1,806 wave-1 development statements as mapped by `blind.v7` variant 0 (2,352 events). No model is run in this report.

Definitions fixed before the run:

- Mapped label set: every blind label of any facet (form, content, outcome, setting, competence) of the 2,352 events, normalised by `norm_label` (case, punctuation and
  spacing dropped).
- A source record is matched when its normalised label equals a mapped label (exact or normalised match, no fuzzy step). For ATUS: every activity of every tier
  (318 records), counted by distinct normalised text; HETUS: the 37 activity keys of `aggregates_v2_domains.jsonl` with underscores as spaces, frequency = mean
  `time.minutes.<key>` over strata; O\*NET: the task records in `data/fine/sources/onet.jsonl` (only 9 are in the repository; the full detailed-work-activity list is not,
  so the O\*NET rate is a rate over that small pool and says little about the whole database); ESCO: skills (84) and ISCO groups (183) of `data/fine/sources`.
- A near tier (token containment or Jaccard at least 0.5 after dropping stop words) is reported beside the exact tier, labelled as near, and never counts toward the verdicts.
- Harm types are the LI.77/WAVES list: offence, accident, abuse (including neglect), fraud, exploitation, environmental harm, self-directed harm; neglect is also reported alone.
  A harm type is reached when at least one harm-flagged statement carries a field of the type's field set (fixed in the tool) or a keyword of it; each type is also
  cross-tabulated with the six magnitude bands.
- Span band is assigned from the answers' `quantities.timespan` (duration value and unit, `span_unit`) where present, independently of the authored `scale_band`.

Predictions:

1. At least 50% of the distinct ATUS activities (all tiers) have a matching mapped label.
2. Fewer than 30% of the O\*NET task records have a matching mapped label.
3. Every harm type in the list above is reached in the mapped events.

Judged at the first run; a miss is reported as a miss, the thresholds and definitions stay.

