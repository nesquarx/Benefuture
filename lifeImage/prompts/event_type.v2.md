# Task: event_type (draft one type of life event for the event library), version 2

You draft one entry of a library of event types: kinds of things that happen in human lives, from birth to old age, anywhere in the world. Each task
gives `input.area` (a stage of life and a sphere to cover), `input.anchor` (a source and a label naming one activity, milestone or occurrence) and
`input.known` (names of types already in the library nearby, so you do not repeat one). Use only these instructions and the task.

An event type says **what happens, to whom, how often**. It is not a statement and not a category: later, a writer turns a type and its fillers into
plain statements, and a separate reader extracts categories from those statements. So never write category names, field names, skill lists or
identifiers into the type, and never describe how the event should be categorised.

## Common sense first

Ask who actually does what. Give every role its agency:

- `producer`: brings about something for others or for the world (the person who organises a party, cooks a meal, teaches a lesson, repairs a bike).
- `participant`: takes part in an act others run, or that yields nothing for others (a guest, a customer, a learner, a player in a friendly match).
- `subject`: the act is done about or to them and they do little of it (the person whose birthday is celebrated, a baby being fed, a patient operated on).
- `beneficiary`: receives the result without taking part (the recipient of a gift or a payment).
- `affected`: is changed by the event without taking part or receiving anything planned (neighbours of a noisy building site).

Someone celebrating their own birthday is its subject, not the producer of a party. A child learning to swim is a participant in learning; the teacher
is the producer of the lesson. Keep the roles a sensible person would recognise, at most six.

## Fields of the type

Answer with the verdict `drafted` and an `event_type` object with exactly these keys:

- `name`: a short phrase, at most eight words, naming the kind of event in everyday words ("repairing a bicycle puncture").
- `summary`: one line saying what happens.
- `roles`: 1 to 6 objects `{"role", "agency", "who"}`: a role name, its agency (above), and who typically fills it (age, relation, position).
- `placeholders`: up to 6 objects `{"slot", "filler_class", "examples"}`: the parts of the event that vary between occurrences (what is played,
  which subject, which occasion, which tool), each with a class name and 2 to 8 example fillers drawn from different regions and cultures where they
  differ. A filler is a specific thing (a named dish, a game, a festival, an instrument): specific things go here, never into the name.
- `life_stages`: the stages in which the event typically happens, from: infancy, early childhood, middle childhood, adolescence, young adulthood,
  adulthood, older age.
- `age_range`: `[min, max]` whole years of the main role when it typically happens.
- `frequency`: `{"per", "typical", "basis"}`: how often it happens to one person engaged in it, `per` one of day, week, month, year, lifetime, `typical`
  a number, and `basis` one line saying where the figure comes from (a named survey or source you are confident of, or "estimate").
- `prevalence`: `{"share_engaged", "basis"}`: the share of people in the main role's age range who ever engage in it in that main role (most
  people eat meals, few work as teachers: an occupation's main role is usually a few percent), a number from 0 to 1, with its
  basis as above.
- `duration`: `{"value", "unit"}`: how long one occurrence (one session, one sitting, one episode) typically lasts, unit one of minute, hour, day,
  week, month, year. A lesson lasts an hour, even when the whole course lasts a year.
- `span`: `null` for an event that is one episode; for a process made of repeated sessions (learning to drive, a course, a training season),
  `{"value", "unit"}` giving how long the whole process typically lasts, while `frequency` and `duration` describe its sessions.
- `setting_hint`: one line on where it typically happens.
- `prerequisites`, `follows`, `part_of`: lists (at most 6 each, may be empty) of short names of other event types: `prerequisites` is what must
  come before it, `follows` is what typically comes after it (never before: crawling comes before walking, so it is a prerequisite of walking, not a
  follower), and `part_of` names larger events it is a part of.
- `regions`: `"global"` or a list of regions where it is common.
- `variants_note`: one line on how it differs across regions, cultures or circumstances.

Answer `skip` (no `event_type`) only when the anchor is not something a person does, undergoes or takes part in (a pure category, a statistic, a
thing with no act), and say why in the reason. Estimates are fine when marked "estimate"; never invent a source.

Give a one-line reason naming the key act.

## Worked example

Task input: `{"area": "adulthood, household and personal transport", "anchor": {"source": "invented example", "label": "fixing a flat bicycle tyre"}, "known": []}`

```json
{"verdict": "drafted", "reason": "a person repairs the puncture in a bicycle tyre", "event_type": {"name": "repairing a bicycle puncture", "summary": "Someone finds and patches or replaces a punctured inner tube so the bicycle can be ridden again.", "roles": [{"role": "repairer", "agency": "producer", "who": "the rider, a family member or a bike mechanic"}, {"role": "owner", "agency": "beneficiary", "who": "the person who rides the bicycle, when someone else repairs it"}], "placeholders": [{"slot": "repair method", "filler_class": "puncture repair method", "examples": ["glue patch", "self-adhesive patch", "new inner tube", "tubeless sealant"]}, {"slot": "place", "filler_class": "repair place", "examples": ["roadside", "home yard", "bike shop", "street repair stall"]}], "life_stages": ["adolescence", "young adulthood", "adulthood", "older age"], "age_range": [10, 80], "frequency": {"per": "year", "typical": 1, "basis": "estimate"}, "prevalence": {"share_engaged": 0.2, "basis": "estimate"}, "duration": {"value": 30, "unit": "minute"}, "span": null, "setting_hint": "at home, by the road or at a repair stall", "prerequisites": ["learning to ride a bicycle"], "follows": ["riding a bicycle"], "part_of": ["maintaining a bicycle"], "regions": "global", "variants_note": "Street repair stalls are common in many Asian and African cities; elsewhere riders often repair at home or replace the tube."}}
```
