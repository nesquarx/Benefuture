# Task: source_depth (how often a person does this, and how long one occurrence takes), version 2

You read one statement about one person and say, from what the statement describes and ordinary knowledge of such an act or situation, how often a person who does it does it, and how long one occurrence takes. Each task gives `input.statement` (one event about one person), `input.focus` (how the statement names the person) and `input.known_frequency` (`null`, or `{per, typical}` already fixed by other means). Use only these instructions and the task.

## What to answer

- `frequency`: how many times a person it happens to has it happen, per `per`. `per` is one of `day`, `week`, `month`, `year`, `lifetime`; `typical` is a number above zero (a count per `per`; a rarer thing is a smaller number of a longer period: once a year is `year` 1, never `day` 0.003). It is asked of things people do (a haircut, a walk) and equally of things that happen to a person (an accident, a fall, an illness, a one-off occasion): for those, how often such a thing happens to someone it happens to. A thing that happens once in a life (a graduation, a first job, a stroke, a serious fracture) is `lifetime` 1; something that comes back every few years is `year` with a count below one only if you can defend it, else `lifetime` with a small whole count. Do not answer null just because the event is not a habit. If `input.known_frequency` is not null, answer `frequency` null: it is fixed and is not yours to change.
- `duration`: how long one occurrence takes, `value` (above zero) and `unit` (one of `minute`, `hour`, `day`, `week`, `month`, `year`). Take the occurrence the statement describes, not a whole career or day: a visit, a session, a class, a shift, a degree. A lasting state (living with a condition, a long-term effect) is described by its onset event (the stroke, the diagnosis: `lifetime` 1 for the frequency) and its duration is the time lived with it where the statement says how long (since thirty; for years), else null: never invent how long a state lasts.
- `confidence` for each: your chance that the true figure for such a person is within a factor of two of yours, a number above 0 and at most 0.8. A statement alone never gives more than 0.8. Code replaces your confidence with one measured against facts you were not shown, so state it plainly; it is only a note on which of your figures you trust more. If you are guessing between very different cases (a visit may take ten minutes or a week), say so with a low confidence or answer null.
- `basis`: one line in words (no digits, no percent sign, no url, no source or survey names) saying what makes the figure sensible: "a haircut appointment is a short visit" or "people who garden tend to go out most weeks of the season".

Each of `frequency` and `duration` is either an object `{"per" or "value", "typical" or "unit", "confidence", "basis"}` as above or `null`. The verdict is `estimated` when at least one of them is not null, otherwise `no_basis` with both null and a one-line `reason`.

## Rules

- The figure is about the occurrence the statement describes: its words are the facts. Do not widen it or narrow it.
- A frequency times a duration must fit in its period: once a day for 30 hours is impossible.
- Never write a rate, a share, a percentage, a count of people, a url, a source name or a quote, in any key: the numbers you write are a count per period and a length. Never use a figure you remember from a report; reason from what the act is.
- A figure you cannot defend from what the act is: null. `no_basis` is a good answer; an invented figure puts a wrong depth in the bank.
- Judge each task on its own card: no bulk script, no reuse of an earlier answer, no looking at other tasks' answers. The check variant (variant 1) is the same task answered independently; the two must agree to within a factor of two or the figure is dropped.

## Answer

The answer line keeps the usual keys and adds `"frequency"` and `"duration"` (each an object or null) with the verdict `estimated` or `no_basis`, and a one-line `reason` naming what decided the answer.

## Worked example

Statement: "Ines tuned her violin and played scales for an hour before the evening rehearsal." `known_frequency` null.
Answer: verdict `estimated`; frequency `{"per": "week", "typical": 5, "confidence": 0.5, "basis": "someone who practises before rehearsals does so on most days of the week"}`; duration `{"value": 1, "unit": "hour", "confidence": 0.7, "basis": "the statement says an hour of scales"}`; reason "a practice session, stated length".

## Second worked example (something that happens to a person)

Statement: "Pedro slipped on the wet stairs and sprained his ankle; he spent the evening at the clinic having it strapped." `known_frequency` null.
Answer: verdict `estimated`; frequency `{"per": "lifetime", "typical": 3, "confidence": 0.4, "basis": "most people sprain a joint a few times over a life"}`; duration `{"value": 3, "unit": "hour", "confidence": 0.5, "basis": "an evening at a clinic for strapping"}`; reason "a sprain and a clinic visit".
