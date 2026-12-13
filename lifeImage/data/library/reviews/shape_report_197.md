# Shape report at bank size 197

Bank `data/library/event_types_v4_events.jsonl` sha256 `0fb163fedf6850dd`, seed 134, basemap `0.0.0-draft+tessellation_v1`, 1634 placed domains, blur sigma 0.0153 (unit-disc coordinates).

## scientist (person)
Expected: Image concentrates in science and learning (academia); radius deepens along the career.

Measured: target sector share 0.68, radial centroid 0.57, effective sectors 4.3, time-radius correlation 0.99.
- holds: target_share >= 0.45 (measured 0.68)
- holds: radial_centroid >= 0.45 (measured 0.57)
- holds: progression >= 0.5 (measured 0.99)
- degraded: 2 of 19 in-path slots had no bank entry whose domains all host the scheduled depth

## carer (person)
Expected: Image concentrates in family and self-care (care); mid-radius, no frontier.

Measured: target sector share 0.59, radial centroid 0.39, effective sectors 7.0, time-radius correlation 0.95.
- holds: target_share >= 0.45 (measured 0.59)
- holds: radial_centroid <= 0.65 (measured 0.39)
- degraded: 3 of 18 in-path slots had no bank entry whose domains all host the scheduled depth

## early_childhood (person)
Expected: Image sits near the centre and spreads over many sectors (a little of everything, nothing deep).

Measured: target sector share 0.60, radial centroid 0.13, effective sectors 9.5, time-radius correlation 0.87.
- holds: radial_centroid <= 0.3 (measured 0.13)
- holds: effective_sectors >= 5.0 (measured 9.46)
- degraded: 2 of 14 in-path slots had no bank entry whose domains all host the scheduled depth

## shift_worker (person)
Expected: Image concentrates in work and mobility, mid-radius.

Measured: target sector share 0.62, radial centroid 0.33, effective sectors 7.2, time-radius correlation 0.97.
- holds: target_share >= 0.45 (measured 0.62)
- holds: radial_centroid <= 0.6 (measured 0.33)

## retiree (person)
Expected: Image concentrates in leisure, self-care and social life.

Measured: target sector share 0.64, radial centroid 0.46, effective sectors 6.5, time-radius correlation 0.97.
- holds: target_share >= 0.45 (measured 0.64)

## research_lab (entity)
Expected: Entity image in science, learning and technology, deepening with its history.

Measured: target sector share 0.77, radial centroid 0.59, effective sectors 3.4, time-radius correlation 0.99.
- holds: target_share >= 0.45 (measured 0.77)
- holds: radial_centroid >= 0.4 (measured 0.59)
- holds: progression >= 0.5 (measured 0.99)
- degraded: 2 of 22 in-path slots had no bank entry whose domains all host the scheduled depth

## primary_school (entity)
Expected: Entity image in learning (and family), staying at mid-radius: it teaches the basics.

Measured: target sector share 0.72, radial centroid 0.29, effective sectors 4.8, time-radius correlation 0.97.
- holds: target_share >= 0.4 (measured 0.72)
- holds: radial_centroid <= 0.6 (measured 0.29)
- degraded: 7 of 20 in-path slots had no bank entry whose domains all host the scheduled depth

## care_home (entity)
Expected: Entity image in self-care and family (care).

Measured: target sector share 0.63, radial centroid 0.41, effective sectors 6.4, time-radius correlation 0.94.
- holds: target_share >= 0.45 (measured 0.63)
- holds: radial_centroid <= 0.65 (measured 0.41)
- degraded: 5 of 20 in-path slots had no bank entry whose domains all host the scheduled depth
