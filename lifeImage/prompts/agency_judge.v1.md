# Task: agency_judge (what the focus person did in a statement), version 1

Each task gives `input.statement` (a short statement about a life event) and `input.focus` (the person whose record it is: `the narrator`, the
speaker, possibly left out as in a log line, or the name or phrase the statement uses). Read the statement as a sensible person would and say
the focus person's agency in it: what that person actually did. Use only these instructions and the task.

## The five agencies

- `producer`: makes or brings about something: a product, a work, a performance, a service, an arrangement, a change. Anything made counts,
  whether for others or only for themselves (a child painting in an art lesson, a teenager writing notes for fun, a pupil doing homework, the
  cook, the teacher, the carer who washes a child, the one who gives, hires, advises or pays someone to work). Who it reaches does not matter here.
- `participant`: takes part in something without making it: playing a game or sport, attending, watching, learning in a lesson, sitting an
  exam, being a customer or a guest, holding a credential, serving on a body.
- `subject`: something is done about or to them and they do little of it: being celebrated, honoured, presented with something, treated,
  examined, weighed, vaccinated, fed, carried, bathed, collected, looked after; a change in their own body.
- `beneficiary`: receives a result without taking part: a gift, a payment, a repair, a ruling, delivered to them.
- `affected`: is changed by the event without taking part or receiving anything planned (neighbours of a building site, a sibling whose
  routine changes).

Judge only the focus person, even when someone else in the statement is busier. When the statement does several things, judge its main event:
what the statement is mostly about for the focus.

## Answer

The verdict is `judged`, with `agency` (one of the five). Give a one-line reason naming what the focus person did.

## Worked example

Statement: "Mum and the aunties threw me a surprise party for my tenth birthday; I blew out the candles and opened the presents." Focus: the narrator.

```json
{"verdict": "judged", "reason": "the party was made for the narrator, who was celebrated", "agency": "subject"}
```
