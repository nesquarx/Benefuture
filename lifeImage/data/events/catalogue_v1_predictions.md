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
