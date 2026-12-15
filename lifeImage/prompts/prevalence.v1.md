# Task: prevalence (how many people do this), version 1

Each task gives `input.event`: a type of life event (its name, a summary, its roles, the life stages and ages it usually happens in, how often it
recurs, the regions it belongs to). Estimate the share of the cohort of people who do or undergo it. Use only these instructions, the task and your general
knowledge of how people live.

## What to give

- `cohort`: the population your share is of: one of the event's `life_stages` (the stage whose people the event is most typical of), or `"all"` when
  the event concerns people of every age. Pick the cohort first, then estimate the share of that cohort.
- `share_engaged`: the share of that cohort who ever do it, or regularly do it as `frequency` says (an event that recurs weekly: the share who do it
  at all in a normal year; a once-in-a-life event: the share who go through it by the end of the stage). A number above 0 and up to 1. Think of
  the whole world's people of that cohort, not one country.
- `confidence`: how sure you are of that share, from 0 to 0.5. 0.5 is the most you may claim, because this is an estimate without a source. Give
  low confidence (0.1 to 0.2) when the share varies a lot by region, income, culture or era, or when you have no feel for the figure; 0.3 to 0.5
  only when the event is close to universal or close to unknown to nearly everyone, and you would stand behind the order of magnitude.
- `reason`: one line saying what the share rests on (what most people in the cohort do, and where it differs).

Never cite a source and never invent one: no survey, statistic, agency, year or link. The runner records every answer as an estimate; a named source would
be rejected. Do not look anything up; if you do not know, give a small confidence, not a made-up reference.

## Answer

The verdict is `estimated`. The line also carries `prevalence`: `{"cohort": <as above>, "share_engaged": <number>, "confidence": <number up to 0.5>,
"reason": <one line>}` and no other key. Give a one-line reason for the whole task too.

## Worked example

Input: event "saying first words" (summary: an infant says its first recognisable word), life stages: infancy, ages 0 to 2, recurs once in a lifetime.

```json
{"verdict": "estimated", "reason": "nearly every infant speaks first words in the first two years", "prevalence": {"cohort": "infancy", "share_engaged": 0.95, "confidence": 0.5, "reason": "almost all infants without a major impairment say a first word by two, in every region"}}
```
