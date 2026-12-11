# Shape report at bank size 196

Bank `data/library/event_types_v4_events.jsonl` sha256 `fb10246fccd65ba8`, seed 134, basemap `0.0.0-draft+tessellation_v1`, 1634 placed domains, blur sigma 0.0153 (unit-disc coordinates).

## scientist (person)
Expected: Image concentrates in science and learning (academia); radius deepens along the career.

Measured: target sector share 0.67, radial centroid 0.57, effective sectors 4.5, time-radius correlation 0.89.
- holds: target_share >= 0.45 (measured 0.67)
- holds: radial_centroid >= 0.45 (measured 0.57)
- holds: progression >= 0.5 (measured 0.89)

## carer (person)
Expected: Image concentrates in family and self-care (care); mid-radius, no frontier.

Measured: target sector share 0.67, radial centroid 0.41, effective sectors 6.0, time-radius correlation 0.18.
- holds: target_share >= 0.45 (measured 0.67)
- holds: radial_centroid <= 0.65 (measured 0.41)

## early_childhood (person)
Expected: Image sits near the centre and spreads over many sectors (a little of everything, nothing deep).

Measured: target sector share 0.54, radial centroid 0.31, effective sectors 9.7, time-radius correlation 0.22.
- holds: radial_centroid <= 0.35 (measured 0.31)
- holds: effective_sectors >= 5.0 (measured 9.68)

## shift_worker (person)
Expected: Image concentrates in work and mobility, mid-radius.

Measured: target sector share 0.61, radial centroid 0.42, effective sectors 6.3, time-radius correlation 0.41.
- holds: target_share >= 0.45 (measured 0.61)
- holds: radial_centroid <= 0.6 (measured 0.42)

## retiree (person)
Expected: Image concentrates in leisure, self-care and social life.

Measured: target sector share 0.68, radial centroid 0.46, effective sectors 8.0, time-radius correlation 0.53.
- holds: target_share >= 0.45 (measured 0.68)

## research_lab (entity)
Expected: Entity image in science, learning and technology, deepening with its history.

Measured: target sector share 0.66, radial centroid 0.51, effective sectors 5.5, time-radius correlation 0.35.
- holds: target_share >= 0.45 (measured 0.66)
- holds: radial_centroid >= 0.4 (measured 0.51)
- holds: progression >= 0.3 (measured 0.35)

## primary_school (entity)
Expected: Entity image in learning (and family), staying at mid-radius: it teaches the basics.

Measured: target sector share 0.73, radial centroid 0.40, effective sectors 4.0, time-radius correlation 0.53.
- holds: target_share >= 0.4 (measured 0.73)
- holds: radial_centroid <= 0.6 (measured 0.40)

## care_home (entity)
Expected: Entity image in self-care and family (care).

Measured: target sector share 0.68, radial centroid 0.42, effective sectors 5.3, time-radius correlation 0.46.
- holds: target_share >= 0.45 (measured 0.68)
- holds: radial_centroid <= 0.65 (measured 0.42)
