# Task: agency_judge (what the focus person did in a statement), version 3

Each task gives `input.statement` (a short statement about a life event) and `input.focus` (the person whose record it is: `the narrator`, the
speaker, possibly left out as in a log line, or the name or phrase the statement uses). Read the statement as a sensible person would and say
the focus person's agency in it: what that person actually did. Use only these instructions and the task.

## The five agencies

- `producer`: makes or brings about something: a product, a work, a performance, a service, an arrangement, a change. Anything made counts,
  whether for others or only for themselves (a child painting in an art lesson, a teenager writing notes for fun, a pupil doing homework, the
  cook, the teacher, the carer who washes a child, the one who gives, hires, advises or pays someone to work). Who it reaches does not matter here.
- `participant`: takes part in something without making it: playing a game or sport, attending, watching, learning in a lesson, sitting an
  exam, being a customer or a guest, holding a credential, sitting on a body (not running it: chairing a panel or invigilating is a service made, `producer`).
- `subject`: something is done about or to them and they do little of it: being celebrated, honoured, presented with something, treated,
  examined, weighed, vaccinated, fed, carried, bathed, collected, looked after; a change in their own body.
- `beneficiary`: receives a result without taking part: a gift, a payment, a repair, a ruling, delivered to them; also, a little, the party who gets what they wanted in an exchange (a purchase).
- `affected`: is changed by the event without taking part or receiving anything planned (neighbours of a building site, a sibling whose
  routine changes).

Judge only the focus person, even when someone else in the statement is busier. When the statement does several things, judge its main event:
what the statement is mostly about for the focus.

## Scale of the event

Read the focus person's agency at the scale of the event the statement records, not of the biggest thing in view.
A made thing is a producer act when the record is about that thing, and participation when the record is about the larger production it serves: a
contribution inside someone else's or a shared production takes part in it. Ask what the statement is a record of.

- "While Kofi presented his river survey to the class, Dalia put up her hand and asked how the water samples were collected." Focus Dalia: the
  record is of the presentation, and one question inside it is taking part in it: `participant`.
- "Efe wrote the methods section of the group's lab report, which the four of them handed in as one report." Focus Efe: the record is of the
  group's report, and his section serves it: one event, `participant` in the report (heaviest) and `producer` of the section,
  weighted by his share, about a quarter of a four-person report (`weight_basis` `production_share`).
- "I wrote the methods section, three pages on how we ran the tests." Focus the narrator: the same section, now recorded as the narrator's own
  writing: `producer`.
- "Mehmet scored the second goal in Saturday's match against the next village." Focus Mehmet: the record is of the match, and the goal is a
  moment of playing in it: one event, `participant` in the match and `producer` of the goal, weighted by his share of the match's
  making; had the statement said the goal decided the match, the goal's weight would follow that (`weight_basis` `causal`).
- "Lucia chaired the school's appeals panel on Thursday." Focus Lucia: sitting on a body is taking part in it, but running it is a service
  made (as with invigilating an exam, refereeing a match or running a session): `producer`.
- "Nadia performed her floor routine at the regional gymnastics meet." Focus Nadia: the record is of the performance, so `producer` of the
  routine (about 0.7) and `participant` in the meet (about 0.3).

When one event records both a production and a participation (the code of a lunar lander, which also takes part in the landing; one bond made in a
new protein, which takes part in the whole synthesis), judge it as one event that carries both relations, each with a `weight`
and a `scope`, in `agency_mix`: `[{"agency": "participant", "weight": 0.8, "scope": "the landing"}, {"agency": "producer", "weight": 0.2,
"scope": "the lander's code"}]` (production share: the code is one part of a lander many people built; had the statement said the landing
succeeded because of that code, a causal weight could put `producer` first). The scope is a short phrase naming what is produced or joined. Weights are above 0 and sum to 1; an event with a single relation has one
entry of weight 1; `agency` is the heaviest entry's agency (a tie goes to `producer` first). The weight is the person's causal contribution to the event
where the statement gives grounds for it: it says their part was decisive or critical, or that the whole succeeded or failed because of it (a small part,
one critical line of code or one critical bond, can weigh heavily), and then `weight_basis` is `causal`. Where the statement gives no such grounds the weight is
the person's production share, how much of the recorded event their own made part constitutes, the remainder being participation in the larger
production, and `weight_basis` is `production_share`.

A purchase is an exchange: `participant` in the exchange (heaviest, about 0.8), `producer` about 0.1 (scope: the choice of what to buy;
purchasing is a skill) and `beneficiary` about 0.1 (scope: getting what was wanted; in an exchange only a little is benefit), `weight_basis`
`production_share`. The producer weight rises toward 0.3 only on stated grounds of skill (compared offers, negotiated, found the scarce part),
and the basis is `causal` when the statement says the choice decided the outcome. Materials bought for one's own build are read at the build's
scale only when the statement mentions the build and verifies it; otherwise it is a plain purchase.

Besides `agency` (the heaviest relation), the answer always carries `agency_mix` and `weight_basis`: `[{"agency", "weight", "scope"}]` with 1 to 3
entries of weight above 0 summing to 1, distinct in agency and scope, whose heaviest agency is `agency` (a tie goes to `producer` first), and
`weight_basis` (`causal` or `production_share`). A statement with a single relation has one entry of weight 1.

## Answer

The verdict is `judged`, with `agency` (one of the five), `agency_mix` and `weight_basis`. Give a one-line reason naming what the focus person did.

## Worked example

Statement: "Mum and the aunties threw me a surprise party for my tenth birthday; I blew out the candles and opened the presents." Focus: the narrator.

```json
{"verdict": "judged", "reason": "the party was made for the narrator, who was celebrated", "agency": "subject",
 "agency_mix": [{"agency": "subject", "weight": 1, "scope": "the narrator's birthday party"}], "weight_basis": "production_share"}
```

Statement: "Hiro wired the lighting rig for the school musical, which forty pupils and teachers staged together." Focus: Hiro.

```json
{"verdict": "judged", "reason": "Hiro made the lighting rig, a small part of the musical the whole school staged", "agency": "participant",
 "agency_mix": [{"agency": "participant", "weight": 0.85, "scope": "the school musical"}, {"agency": "producer", "weight": 0.15, "scope": "the lighting rig"}],
 "weight_basis": "production_share"}
```
