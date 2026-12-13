# Prevalence sources (LI.101)

- `hetus_tus_00age_ptp_rt.json`: Eurostat HETUS, dataset tus_00age, unit PTP_RT (participation rate, % of people doing the activity on an average
  diary day), sex total, all age groups, 22 countries, rounds 2000 and 2010 (values exist for 2010 only in the release of 2024-03-22). Fetched by
  `tools/fetch_hetus.py`; the file keeps the URL and retrieval date (2026-12-05) beside the API response, unchanged.
- `hetus_map.json`: the reviewed mapping from library types to table rows (3 types), with cohort, confidence and a fit note per row. Only per-day
  types fit a per-day rate.
- **Not reachable:** the BLS American Time Use Survey tables (`https://www.bls.gov/news.release/atus.t01.htm` and `atus.t02.htm`) answered HTTP 403
  `Access Denied` to the build agent; no figure from them is used, and the refusal was not worked around.
- `hetus_tus_00age_ptp_time.json` (P.LI140.7): the same cube with unit PTP_TIME (participation time, hh:mm per diary day among those who did the activity), fetched by `tools/fetch_hetus.py --time`, retrieval date beside the URL, response unchanged. Read only as the duration truth of the depth back-test (`lifeimage/sf_depth_calibration.py`), never shown to a runner.
- Eurostat `tus_00age` offers exactly three units (checked against the live API 2026-12-13): PTP_RT (participation rate), PTP_TIME (participation time) and TIME_SP (population-average time, their product, not cached as redundant). There is no per-episode figure: every HETUS duration is minutes per diary day, a sum of that day's episodes, and every rate a share of people on a diary day. P.LI140.8 reads both cached cubes as sourced depth (`lifeimage/sf_hetus.py`), documented per diary day, not per occurrence.
