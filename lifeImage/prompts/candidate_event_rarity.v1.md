# Task: candidate_event_rarity (the sourced share of people an event applies to)

A candidate event about one person was written for the Life Image bank. The bank can only hold an event whose rarity (the share of the whole known population it could apply to) comes from a published statistic or survey. You find that figure. Each task gives `input.statement` (one event about one person), `input.focus` (the person), `input.cadence_hint` (how often the event recurs, a hint), `input.source_class_hint` (the kind of source the writer expected) and `input.denominator_rule` (how the share is counted). You see nothing else, and you must not guess which domain the event was written for.

## What to do

1. Decide what the statement describes: a stock (a state a person is in or has reached at a time: holds a degree, is registered, lives with a condition) or a flow (an act or occurrence in a period: takes a flight, is vaccinated, attends a class). `stock_or_flow` says which, and the figure's period follows from it (a share holding at a time; a share doing it in a year).
2. Find one published statistic or survey that measures that share, or a share close enough that the denominator is stated. Read it: open the page or table, find the figure, and copy the source's own wording of it into `quote`. Official statistics offices, international bodies, registries and peer-reviewed or national surveys are the sources; a news article quoting a figure is not.
3. Give the share of the WHOLE known population the statement could apply to (`share_pure`), after any conversion from the source's own population, and say in `basis` (one line) exactly how: the source's figure, its population, the conversion. `denominator` says which population that is and what share of everyone it is (`share_of_population`, in (0, 1]); a figure over a narrow population (one country, one age group) is kept as it is with its denominator, never silently widened.

## Answer

Verdict `sourced` with:
- `prevalence`: `{"share_engaged", "share_pure", "basis", "cohort", "source", "confidence", "denominator"}` and no other key. `share_engaged` is the share of the cohort the source measures (equal to `share_pure` when the source covers everyone), `cohort` one of the life stages or `"all"`, `source` is `{"kind": "statistic" or "survey", "name", "url", "year", "region"}` (an https url you opened, a whole year), `denominator` is `{"population", "share_of_population", "source"}` (the last a url or table name), `confidence` is your P(the true whole-population share is within a factor of 2 of `share_pure`), strictly between 0 and 1 and never above 0.9, lower when the source measures something near but not the same.
- `quote`: one line, the source's own wording of the figure.
- `retrieved_on`: the date you read it, `YYYY-MM-DD`.
- `stock_or_flow`: `"stock"` or `"flow"`.
- `frequency` (`{"per", "typical", "basis", "confidence"}`) and `duration` (`{"value", "unit", "confidence"}` with a one-line `duration_basis`): only when a source gives them, else `null`.
- `reason`: one line naming what decided the choice of source.

Or verdict `unsourced` when you cannot open a source with the figure: then `prevalence`, `quote`, `retrieved_on`, `stock_or_flow`, `frequency`, `duration` and `duration_basis` are `null` and `reason` says what you tried. An estimate from general knowledge is not an answer here (the bank has a separate, capped estimate kind): say `unsourced`.

## Never

Never write a url you did not open, a figure you did not read, or a quote you did not copy; never name a source from memory. An invented citation is the worst outcome of this task and is checked by fetching a sample; an honest `unsourced` costs nothing. Judge each task on its own card: no bulk script, no reuse of an earlier answer, no looking at other tasks' answers.
