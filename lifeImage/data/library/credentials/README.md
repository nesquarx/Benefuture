# Credentials and scorecards bank (LI.102)

`credentials_v1.jsonl` is the source of truth: one record per standard instrument, validated by `lifeimage/credentials.py` (`load_bank`).
The scratch generator that first wrote it is not kept; edit the JSONL (or ingest with the tool below) and run
`python3 -m pytest -q tests/test_credentials_bank.py tests/test_credentials_equivalence.py`.

- `prevalence`: the library v3 shape; a scorecard (`test_score`, `ranking`) names its `band`. Every basis states its population.
- `prevalence_by_region` (optional): the same shape plus a `region` from `regions.json`. Provenance and inputs only (LI.110): it never changes the radius;
  rarity belongs to the equivalence class. `credential_radius_detail(record, stage)` reads `prevalence.share_global_by_stage[stage]` (else the record share at its own cohort, else a loud `stage_fallback`).
- `implies_work` (optional, LI.106): the work a credential certifies, always `agency: producer`, `rarity: per_work`.
- `local_fetch_2026-12-06.json`: figures fetched by the local agent, the raw input of the sourced records.
- Equivalence figures (LI.107) enter only as provisional estimates through `tools/credentials_equivalence.py` (dry run by default,
  `--write` to apply); a basis starting "equivalence:" marks them, confidence is capped, and a sourced prevalence is never overwritten.
- `note` (<= 600 characters) and `level` (1 national system stage, 2 graded or tiered credential, 3 award or scholarship) are optional (LI.108); `domains` entries take an optional `reason` and their ids must be in the coarse or fine vocabulary; kinds `award` and `scholarship` state their population in the prevalence basis.
- LI.146(e) template fields (optional): `domains[].weight` and `proxy_for`; `sections` (per scored part: `min`, `max`, `min_pass`, `max_intensity`, its `domains`, provenance); `patches` (specialisations, may `extends` another, with `field_share` of the parent); `shape_provenance`. Each new number is `{url, note}` or `{assumed: true, note}`. `instantiate()` builds an instance; see `../li146/CREDENTIALS.md`.
- `field_shares.json`: graduates by ISCED-F broad field and ISCED level (OECD), the graph domain-to-field map and field words; it lets any field patch a qualification.
