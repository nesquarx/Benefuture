# Depth v1 predictions (LI5c, recorded before any measurement; 2026-12-04)

Task: calibrate a normalised depth in [0,1] per event (LI.82) from evidence already in the event (text markers, flags, wave-1 answer
roles), with basis stated / derived / default, and a per-domain profile. Corpus: catalogue_v1 (1806), heldout (201), v2 seeded draft (444).
Domains: coarse fields (247) via `field_hints`; fine domains only where an event's rows name them (eventgen sample).

Basis definitions: stated = an explicit developmental stage, age, credential/tier or frontier marker in the text; derived = only indirect
evidence (the extreme flag, routine markers, role seniority in wave-1 answers); default = none (governed default, flagged, excluded from profiles).

| # | Prediction | Value | Confidence |
|---|---|---|---|
| P1 | Share of events with basis stated | 20% (range 10-35%) | 0.5 |
| P2 | Share derived | 12% (5-25%) | 0.4 |
| P3 | Share default (rest) | 68% (45-85%) | 0.5 |
| P4 | Median depth of school-learning domains (early childhood, school education), non-default events | 0.15 (0.05-0.30) | 0.6 |
| P5 | Median depth of research domains (science_research_work and kin), non-default events | 0.70 (0.5-0.85); few events, so may lack support | 0.35 |
| P6 | Coarse domains with any event of depth > 0.9 | 12 (4-30) | 0.4 |
| P7 | Coarse domains with a profile at the governed minimum support (8 non-default events) | 25 (8-60) of 247 | 0.3 |
| P8 | Among profiled domains, share fitting dual bell over diamond | 25% (10-50%) | 0.25 |
| P9 | Acceptance cases (preschool low, "discovered a new" high, Newtonian p95 < rim, defaults never stated, thin domain none) pass on first implementation | 4 of 5 | 0.6 |

ETA: implementation and measurement within this task (about 2 h). Judged in `depth_v1.md`.
