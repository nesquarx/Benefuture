# Credential templates (LI.146(e), prototype, [P])

A credential is a statement about a position in domains, not a domain. Code: `lifeimage/li146_credentials.py`
(`load_templates`, `validate_template`, `instantiate`); tests: `tests/test_li146_credentials.py`.

## Template (`credential_templates.jsonl`)

| field | meaning |
| --- | --- |
| `id`, `name`, `aliases`, `kind` | `kind`: `test`, `degree`, `licence` |
| `scoring` | `scored`, `threshold`, `completion` |
| `stage`, `depth {p, provenance}` | depth is `depth.prevalence_radius(stage, p)` (LI.100): rarity distance from the centre |
| `sections[] {name, max_intensity, domains[{id, weight, proxy_for?}], score?}` | the shape; `score {min, max, min_pass, scale_provenance, min_pass_provenance}` |
| `total {min, max}` | optional: a reported total is pro-rated against it |
| `patches {key: {aliases, domains, provenance}}` | the specialisation, added at full intensity; core unchanged |
| `proposals[]` | domains the template needs and the graph lacks |

Each number is `{url, note}` or `{assumed: true, note}`. Domain ids are those of the cleaned graph.
Intensity = `max_intensity x weight x fraction`; fraction is score / section max, or 1 when unscored; a domain in two parts takes the larger.
An unreported section takes `min_pass`. `score_source` is `reported` only when every section was, else `assumed_min_pass`; `null` when unscored.
An unknown patch gives the core and a `degraded` entry.

## The three templates

| template | shape | depth p (radius) | score |
| --- | --- | --- | --- |
| SAT | reading and writing: `c.reading`, `f.writing`; maths: `c.mathematics` | 0.0152 (0.70): takers over one world year-cohort | 200-800 per section; minimum 200 (assumed: no pass mark), so 0.25 |
| PhD, English literature | literary theory, research methods, literary history, equal weights (assumed); patches Victorian fiction, book history | 0.0133 (0.74): doctorates, OECD adults 25-64, any field | completion |
| Medical licence | `f.doctor_medical` 1.0, `c.medicine_science` 0.8 (assumed) | 0.0029 (0.77): physicians over people 15-64 | threshold |

## In an act

The act's content is the field studied; its outcome is the instance:

```json
{"outcome_text": "scored 1500 on the SAT", "outcome_strength": "strong",
 "outcome": {"credential": {"template": "tmpl.sat", "patch": null, "score": {"total": 1500}, "issuer": "College Board", "score_source": "reported"}}}
```

`score` is `{section: n}`, `{"total": n}` or `null`; `score_source` is `reported`, `assumed_min_pass`, or `null` for unscored credentials.
The extractor does not emit this yet.

## Gaming

Withholding a score yields the minimum, never more than any true score (tested). Not covered: an invented score (needs verification
or a lower truth level for self-report); reporting only a total hides a weak section; a licence that lapsed or was revoked still reads as held.

## Node map (`credential_node_map.jsonl`)

50 fine nodes classified: activity 21, level 15, licence 7, test 5, status 2. The graph is not changed.

## Open questions

1. PhD depth: the level's rarity (used) or level x field? US share of English language and literature among research doctorates, 2024:
   1,017 of 58,131 ([NSF table 3-1](https://ncses.nsf.gov/pubs/nsf25349/assets/data-tables/tables/nsf25349-tab003-001.pdf)), which would give p = 0.00023.
2. Reference population: world (SAT, licence) against OECD (doctorate).
3. Depth barely separates the three (0.70 to 0.77): are LI.100 stage anchors right for credentials?
4. A bank of LI.102 credential records (`lifeimage/credentials.py`, SAT bands included) already exists: merge, or keep it for prevalence only?
5. Proposed domains: Literary history (now proxied by `f.anglistics_and_anglophone_literary_studies`), Victorian literature (now `c.linguistics_literature`).
6. `f.poetics_and_literary_theory` and `f.literary_literature_theory` look like near-duplicates.
7. Should a scored credential reported without a score keep outcome strength `strong` (as now)?
