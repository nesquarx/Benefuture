# Fine audit v1: predictions (LI.84, task LI5a)

Written before any rule was run on `fine_v0.jsonl`. Facts known at writing time, from reading the files only: 1,634 fine domains; 720 carry a Wikidata anchor; 48 carry the
generic description "<kind> class seen in public records"; 99 have only overlap links (no upstream); label case is mixed (about 830 lower case, 540 sentence case,
110 title case, the rest other); life-event support for fine domains exists only in `data/refinement/` (label co-occurrence, synonym and blind-synonym logs) and covers a few hundred domains.

Rules are deterministic (`lifeimage/fine/audit.py`); a flag carries a rule id and evidence. Severity: `prune` (a class rule hits and the domain has no event support),
`review` (a class rule hits with support, or a duplicate, misplacement or outlier rule hits), `info` (naming or support notes, never a verdict on their own).

| Quantity | Predicted | Range | Confidence | ETA |
|---|---|---|---|---|
| flagged historical (keyword/regex on label or description) | 35 | 15 to 80 | 0.5 | this run |
| flagged fictional or mythical | 30 | 10 to 70 | 0.45 | this run |
| flagged honorific, title or award | 45 | 25 to 80 | 0.6 | this run |
| flagged meta (Wikimedia, template, "class seen in public records", abstract classes) | 40 | 20 to 90 | 0.5 | this run |
| distinct domains with at least one class flag (the four above) | 150 | 90 to 260 | 0.55 | this run |
| of these, `prune` severity (no event support) | 120 | 70 to 220 | 0.55 | this run |
| domains with no event support in the refinement files | 1,200 | 1,000 to 1,400 | 0.75 | this run |
| unparented (overlap-only) domains | 99 | exact | 0.99 | this run |
| unparented resolved mechanically (a single strong parent) | 40 | 20 to 70 | 0.45 | this run |
| unparented needing review (borderline) | 59 | 29 to 79 | 0.45 | this run |
| naming deviations from sentence case (labels not already sentence case) | 1,080 | 900 to 1,300 | 0.7 | this run |
| structural naming deviations (comma inversion, parentheses, ampersand, over 6 words) | 130 | 60 to 250 | 0.5 | this run |
| near-duplicate fine pairs (same parent, token containment or Jaccard at least 0.8) | 40 | 15 to 100 | 0.4 | this run |
| granularity outliers (coarse parents with children above Q3 + 1.5 IQR, or with a single child) | 45 | 20 to 90 | 0.4 | this run |
| fine domains under a sector only (no field), a misplacement | 90 | 40 to 160 | 0.4 | this run |

Judgement rule: a prediction holds when the measured count is inside the range; "exact" holds only on equality. Grace: a miss within a factor 1.5 of the range is reported as near, not as a failure of the method; a larger miss is logged as a lesson.

The decisive predictions for the author are the class flags: the keyword rules are blunt, so the expected precision is about 0.7 on a hand sample of 20; the borderline batches (`prompts/fine_audit.v1.md`) exist to catch the rest.
Gaming and failure: a keyword rule fires on a domain that is plainly relevant (a "Roman Catholic" church, a "film" studies field); supported domains are therefore never `prune`, only `review`, and
the draft never deletes: v0 stays intact and every removal is a migration row with its reason.
