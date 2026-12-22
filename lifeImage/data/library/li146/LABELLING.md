# Comparison set: how to label a paragraph (LI.146)

One JSON line per paragraph: `{"id", "life_stage", "acts": [...], "new_domains": [...]}`. The person in focus is given.

Each thing the paragraph says someone did, underwent or received is an act:
`{"verb": as written, "span": the exact words, copied character for character, "actor": "focus"|"other", "status": "occurred"|"ongoing"|"planned"|"claimed"|"denied", "agency": "producer"|"participant"|"subject"|"beneficiary"|"affected", "relations": {"form": [], "content": [], "outcome": [], "setting": []}, "outcome_text": "" or the exact words stating a change, "no_leaf_fits": false, "life_stage": "birth"|"childhood"|"youth"|"adult"|"elder"|"unspecified"}`

- An aim is not an act. Nothing unstated is added. Praise and summaries of character ("is versatile") are not acts.
- Done by someone else, or by nobody named: actor "other", all relations empty.
- producer = made or performed it; participant = took part, attended, learned; subject = about them with no act of theirs; beneficiary = received or gained; affected = suffered harm or loss.
- form = the kind of act; content = the things or topic involved; outcome = a stated change only; setting = a stated venue only. A topic or venue is never the form.
- Name the most specific domain that fits in the sense used (its parents are added by code). If only a broad `c.` domain fits, set no_leaf_fits true. An empty relation is better than a loose one; every focus act has at least one domain.
- `new_domains`: where no fitting domain exists or an existing one is too thinly described to be found, `{"name", "description" (one plain line), "parents": [ids], "duplicate_of": id or null, "span"}`. A `duplicate_of` means: add `name` to that domain as an alias and improve its description.
- The paragraph's top-level `life_stage` is that of its main events.

Domains: `data/library/local_loop/bf_domain_graph_v1.json`, nodes `{id, label, level ("fine"|"coarse"), description, aliases}`, edges with rel "upstream" (child to parent). Search it with a script over labels, descriptions, aliases and neighbours; try synonyms before deciding nothing fits.
