# Event statement catalogue v1: pre-registered predictions

Written before generating `catalogue_v1.jsonl` (task: LI.76 scale-spanning event list).

Prediction (confidence 0.6, ETA: at first build, same session):
1. All coverage requirements hold at the first full check: six magnitude bands >= 150 each; >= 30 near-trivial and >= 30 rare-peak statements;
   every coarse field (247) >= 4 statements and every sector (16) >= 40; harm share >= 15%; language share about 5% in six non-English languages;
   varied shapes (compound, quantities, repetition cues, profile-like, long-span) each present.
2. Duplicates or near-duplicates (normalised text similarity >= 0.9, `difflib.SequenceMatcher` ratio on lowercase alphanumerics) are under 2% of statements.
3. A 10% held-out split is drawn with a fixed seed (recorded in the build script and in the held-out file's first-row provenance).

Judged at the first check: if a requirement misses, the shortfall is topped up by authoring, never by relaxing the threshold.
Unvalidated: statements are authored without an LLM runner batch; the bands are assigned by the author of the statement, not measured.

## Outcome (recorded after the first build, same session)

Prediction 1 (all coverage requirements met at the first full check): not met at the first check. The first build missed the field minimum for about 70 fields and
the harm share (12.1%); both were topped up by authoring (`topup_*.txt`), thresholds unchanged, after which every requirement holds on the development set and on
the union. Prediction 2 (near-duplicates under 2%): met, 0.0% of the union at similarity >= 0.9 (23 near-duplicates dropped at build). Prediction 3: held-out seed
20261130 (the first of 20261128 + k whose development set still meets coverage), 201 rows.
Size: 2,007 statements (1,806 development, 201 held out), above the 1,500 target because the coverage floors (247 fields x 4, 6 bands x 150, 15% harm) plus the LI.77 seeded rows needed it.
Caveat: wave 1 sets `span_band` equal to `scale_band` for every row.
