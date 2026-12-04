# Task: fine_audit (tidy the list of fine domains of human life)

The fine level is a list of domains: disciplines, occupation and skill groups, kinds of everyday activity, places, harms, rituals. Each domain sits under a coarse field (a broad area such as
"cooking" or "criminal justice"). The list was gathered from public classifications, and some entries do not belong or sit in the wrong place. Each task asks one question
about one or two domains; `input.question` names it. Judge from the task's own content and what you know of human life; do not guess what other tasks said.

A domain belongs when an ordinary person's life, in any era we are building a record for (today and the recent past), can involve it: doing it, undergoing it, learning it, working in it, living with it. It
does not belong when it is a record class rather than a field of life (a prize, a medal, a lecture series, a theorem, a catalogued constant), a figure of fiction or myth, a purely historical
institution or office nobody can take part in now, an honorific or title as such, a grammatical or linguistic term with no activity behind it, or a scientific object with no life of its own in
the list (a single chemical element or a taxonomic group). A narrow domain is fine: be strict about relevance, not about size. A domain that is odd but real (a religion, a folk practice, a kind of
building) belongs.

## Questions and verdicts

Every task lists `allowed_verdicts`; copy one exactly.

- `prune` (input: `domain`, `sibling_labels`): should this domain be removed from the list as irrelevant? Verdict `prune` or `keep`. Reasons to prune are those above. When in doubt, `keep`.
- `reparent` (input: `domain`, `candidates`, `flags`): which candidate coarse field should the domain sit under (its parent, as a kind or part of it)? Verdict `reparent:<id>` with an id from the `candidates`; `keep_provisional`
  if none of them holds it as a kind or part (it stays where it is until a better field exists); `prune` only if the domain should not be on the list at all. Choose the field a reader would look in
  first, not merely one that shares a word. `candidates[].evidence` is word and co-occurrence evidence from a rule and may be wrong.
- `merge` (input: `a`, `b`, `evidence`): do `a` and `b` name one thing (or one is just another wording or a trivial variant of the other)? Verdict `merge_into:<id>` naming the one to keep (either id; prefer the clearer, better-supported name;
  when `b` is a coarse field, only `merge_into:<its id>` says the fine domain adds nothing beyond it) or `keep_separate` when each adds something (a kind and its subkind, a role and its field, an act and its setting).
- `merge_coarse` (input: `a`, `b`, `evidence`): the same question for two coarse fields; `example_children` shows what sits under each. Merge only when a reader could not say what separates them.

Answer line, in addition to the runner keys: `verdict` (as above) and a `reason` of one line naming what decided it (the input fact, not a restatement of the verdict).

Judge each task on its own; do not build a scoring table or script that assigns verdicts in bulk, and do not reuse earlier answers. Read the card, decide, write the answer, then read the next card.
