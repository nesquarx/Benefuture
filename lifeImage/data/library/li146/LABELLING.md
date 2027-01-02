# Comparison set: how to label a paragraph (LI.146)

One JSON line per paragraph: `{"id", "life_stage", "acts": [...], "new_domains": [...]}`. The person in focus is given.

Each thing the paragraph says someone did, underwent or received is an act:
`{"verb": as written, "span": the exact words, copied character for character, "actor": "focus"|"other", "status": "occurred"|"ongoing"|"planned"|"claimed"|"denied", "agency": "producer"|"participant"|"subject"|"beneficiary"|"affected", "relations": {"form": [], "content": [], "outcome": [], "setting": []}, "outcome_text": "" or the exact words stating a change, "no_leaf_fits": false, "life_stage": "birth"|"childhood"|"youth"|"adult"|"elder"|"unspecified"}`

- An aim is not an act. Nothing unstated is added. Praise and summaries of character ("is versatile") are not acts.
- Done by someone else, or by nobody named: actor "other", all relations empty.
- producer = made or performed it; participant = took part, attended, learned; subject = about them with no act of theirs; beneficiary = received or gained; affected = suffered harm or loss.
- form = the kind of act; content = the things or topic involved; outcome = a stated change only; setting = a stated venue only. A topic or venue is never the form.
- Every act of the focus is placed, fine to coarse (author, 2026-12-22: parents left unmatched never build relations): name the most specific domain that fits in the sense used (code adds its parents); where only a broad `c.` domain fits, name it and set no_leaf_fits true. Never a loose domain: a focus act's placement is empty only with no_leaf_fits true and a `new_domains` proposal. A relation the act does not have (no stated outcome or venue) stays empty. `s.` section nodes are never placed.
- `new_domains`: where no fitting domain exists or an existing one is too thinly described to be found, `{"name", "description" (one plain line), "parents": [ids], "duplicate_of": id or null, "span"}`. A `duplicate_of` means: add `name` to that domain as an alias and improve its description.
- The paragraph's top-level `life_stage` is that of its main events.

Domains: `data/library/local_loop/bf_domain_graph_v1.json`, nodes `{id, label, level ("fine"|"coarse"), description, aliases}`, edges with rel "upstream" (child to parent). Search it with a script over labels, descriptions, aliases and neighbours; try synonyms before deciding nothing fits.

## Settled after the first two passes (lead, [P])

- Jobs, memberships, offices and family ties stated of the focus are acts; tastes and character traits are not. Jokes, hypotheticals and capabilities ("can create") are not acts.
- One verb over a list ("economist, professor and lawyer") is one act; separate verbs are separate acts.
- A thing as doer (a course, a facility) is actor "other". "other" acts give the doer's agency.
- Completing or studying is participant; gaining or receiving an award or degree is beneficiary. Coming under an influence is participant.
- An act that is itself the change also has an outcome (author): what it leaves the person with. Put its domain under `outcome`, the words that state it in `outcome_text`, and `"outcome_strength"`: "strong" for something obtained or conferred (gaining a degree: the certification), "weak" for a new classification (converting: being of that faith).
- A receipt or win, and being awarded, chosen, elected, nominated or honoured, is beneficiary; an injury or a withdrawal forced by one is affected. A question, a form's prompt or a held opinion ("I think ...") is no deed (an opinion is status "claimed"). What someone was only asked or invited to do is "planned"; what another alleges, criticises or reports is "claimed". "Was taught by" is the focus learning. `outcome_text` is copied from the paragraph character for character. A credential is the act's outcome: no outcome domain for it.
- A candidacy that may or may not have happened is status "claimed".
- `no_leaf_fits` is judged on the form, or on the content when there is no form.
- Life stage comes from the text's own cues and dates; university study without an age is youth.
- `duplicate_of` also covers a narrower term that helps a thin domain be found.
- Near-identical domains (the family-practice three, dental studies and studying dentistry, negotiation and negotiating) count as one: record them as `duplicate_of` so they are merged.
- A naming or other honour (a stadium, a sculpture) is an award the focus receives (author): actor "focus", agency beneficiary, outcome strength "weak"; it confers no skill, so no skill or topic domain. Put the honours domain (`f.honours_and_public_recognition`, or a finer award domain) under `outcome`, never under `form`.
- Credentials are not domains (author, LI.146(e)). For a degree, diploma, licence, certificate or test score, put the field studied under `content` (and the specialisation, if named) and the credential in `credential`: {`record`: its id in the credential bank (`data/library/credentials/credentials_v1.jsonl`), `patch`: the specialisation or null, `scores`: only scores the text states, `score_source`: `reported`, or `assumed_min_pass` for a scored credential with no score (author: withholding gains nothing), null otherwise}. Never place a level, test, licence or status node (`credential_node_map.jsonl`) as a domain. If the bank has no record, leave `credential` out and propose one under `new_domains` with the name, marked `"credential": true`. Abbreviations keep their case: ACT the test is not the verb act.
