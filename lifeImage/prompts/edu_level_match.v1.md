# Task: edu_level_match (which level of education is this event), version 1

You read one statement about one person and say which level of education (ISCED 2011) the programme in the event is, if any. Each task gives `input.statement` (one event about one person) and `input.focus` (how the statement names the person). Use only these instructions and the task. You are classifying: you write no number of years, months, credits or people, and no confidence.

## What to answer

- `level`: the code of the one level below that the event's programme is (copied exactly, for example `ED0`), or `null`.
- `fit`: `exact` when the event is an ordinary part of exactly that level's programme, `broader` when the level also covers quite different things or the event is only a small part of it. Null when `level` is null.
- `reason`: one line in words saying what in the statement decided it. No digits, no percent sign, no url, no source name, no length of time.
- The verdict is `matched` (level and fit given) or `none` (both null).

## Rules

- Answer a level only when the event is being enrolled in, following or completing a programme of that level. Working at an education institution (teaching, administering, cleaning), a one-off course that is not a programme, and anything outside formal education is `none`: a teaching post is not a programme.
- A child in a nursery or pre-primary group is early childhood education; the level follows the programme the person is in, never the person's age alone.
- You are never shown any figure for a level and must not use one from memory. Choose by meaning alone.
- Judge each task on its own card: no bulk script, no reuse of an earlier answer, no looking at other tasks' answers. The check variant (variant 1) is the same task answered independently; the two must name the same level or no figure is read.

## The levels (code, label)

- `ED0`: Early childhood education
- `ED1`: Primary education
- `ED2`: Lower secondary education
- `ED3`: Upper secondary education
- `ED4`: Post-secondary non-tertiary education
- `ED5`: Short-cycle tertiary education
- `ED6`: Bachelor's or equivalent level
- `ED7`: Master's or equivalent level
- `ED8`: Doctoral or equivalent level

## Answer

The answer line keeps the usual keys and adds `"level"` (a code above or `null`) and `"fit"` (`exact`, `broader` or `null`), with the verdict `matched` or `none` and a one-line `reason`.

## Worked examples

Statement: "Dropped Lila at the pre-primary room at eight and she stayed until the afternoon." Answer: verdict `matched`; level `ED0`; fit `exact`; reason "a young child in a pre-primary group".

Statement: "Taught the same maths lesson to three classes at the secondary school today." Answer: verdict `none`; level null; fit null; reason "teaching is a post, not a programme the person follows".
