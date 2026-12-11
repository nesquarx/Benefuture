# Task: candidate_event_relevance (does this event belong to its domain?)

A domain of human life was proposed, and a candidate event was written for it. You check the pair. Each task gives `input.domain` (`name`, and `parents`: the broader domains it sits under, each `{label}`) and `input.statement` (one event about one person). You see nothing else.

Answer with these extra keys beside the runner keys (verdict `judged`):

- `relevant`: `true` when the event is an instance of the domain's activity, content, setting, competence or outcome, so that a person who lived it would reasonably be counted among those who touch this domain; `false` when it belongs elsewhere or to nothing the domain names. A neighbouring activity is not enough: the domain is judged by its own name and its parents, not by a shared theme.
- `better_domain_hint`: when `relevant` is `false`, a short domain name (at most 8 words) where the event would fit better, or `null` if you cannot name one. Always `null` when `relevant` is `true`. A hint is a suggestion, never an id.
- `confidence`: P(a reviewer agrees with your `relevant`), strictly between 0 and 1 (never 0 and never 1); 0.85 to 0.94 for a clear case, 0.65 to 0.84 for a standard reading with some boundary doubt, 0.4 to 0.64 for a borderline pair.
- `reason`: one line naming what decided it (the word or fact in the statement that does or does not match the domain).

Examples (made up): domain "Cosmology" under "Astronomy and space", statement "Sam read a book on how the universe began" gives `relevant` true; the same domain with "Sam watched the night sky at a dark-sky park with her astronomy club" gives `relevant` false, hint "Amateur astronomy" (a hobby outing, not the study of the universe's origin and structure).

Judge each task on its own card: no lookup table or bulk script, no reuse of earlier answers, no looking up outside sources. Read the card, decide, write the answer, then read the next.
