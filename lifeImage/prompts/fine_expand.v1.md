# Task: fine_expand (should this candidate join the list of fine domains of human life?)

The fine level is a list of domains: disciplines, occupation and skill groups, kinds of everyday activity, places, harms, rituals. Each domain sits under a coarse field (a broad area such as
"cooking" or "banking"). Some fields have few fine domains, and a rule has proposed candidates for them from public lists of work activities and time use, from labels that real statements
used, and from the sub-kinds a field's own description names. A candidate may be a good domain, a good domain with a poor name, a good domain under the wrong field, or not a domain at all.
Each task shows one candidate (`input.candidate`: name, where it came from, the existing domains it resembles) and the fields it might sit under (`input.fields`, strongest word tie first, each
with example children). Judge from the task's own content and what you know of human life; do not guess what other tasks said.

A candidate is a domain when an ordinary person's life, today or in the recent past, can involve a kind of activity, thing or experience of that name: doing it, undergoing it, learning it, working
in it, living with it. It is a smaller kind of its field, not the field restated, and not a duplicate of an existing domain under another wording. It is not a domain when it is a step of a
task (record keeping about work done, preparing a report, notifying a colleague), an object with no activity around it, a person's role or title as such, or a word too general to name a kind.
Naming: a leafy, specific phrase, as a person would say it ("Baking bread", "Buying a train ticket", "Shoplifting"), in sentence case, at most eight words, no abbreviations, no comma inversion.

## Verdicts

Every task lists `allowed_verdicts`; copy one exactly.

- `accept`: a domain, well named, under the first field (the strongest tie) or another listed field you think fits as well.
- `rename`: a domain whose name is poor (a clause, a verb phrase with filler, too general); the answer line also carries `name`, your phrasal name (one line, at most eight words). Rename only to
  say the same thing better, never to turn a non-domain into a domain.
- `reparent:<field id>`: a domain that belongs under a different listed field than the first (a kind or part of it, the field a reader would look in first). Use the id from `input.fields`.
- `reject`: not a domain (see above), a duplicate of a listed neighbour (`input.candidate.neighbours`, with its overlap), or a restatement of its field. When in doubt between a weak domain and a
  step, ask whether a life story could contain an event of this kind by itself; if so, accept it.

A candidate flagged `duplicate_candidate` or whose neighbour has an overlap of 0.8 or more is probably the same thing as that neighbour; reject it unless the neighbour is clearly a different thing.

Answer line, in addition to the runner keys: `verdict` (as above), `name` only with `rename`, and a `reason` of one line naming what decided it (the input fact, not a restatement of the verdict).

Judge each task on its own; do not build a scoring table or script that assigns verdicts in bulk, and do not reuse earlier answers. Read the candidate, decide, write the answer, then read the next task.
