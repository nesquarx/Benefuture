# Task: role_review (who does what in a type of event), version 1

Each task gives `input.event`: a type of life event (its name, a summary, where it happens) and its roles, each with a short description of who
takes it. For every role, say the agency a sensible person would give someone in that role: what they actually do in the event. Use only these
instructions and the task.

## The five agencies

- `producer`: brings about something for others or for the world: a product, a service, an arrangement, a change. The organiser, the cook, the
  teacher, the seller, the carer who washes a child, the one who gives, hires, advises, or pays someone to work.
- `participant`: takes part in an act that others run, or in one that yields nothing for others: the guest, the customer, the player in a game,
  the learner, trainee or examinee, the spectator, fan or audience member, the holder of a credential.
- `subject`: the act is done about or to them and they do little of it: the person celebrated or honoured, the patient treated or operated on,
  the baby fed, carried or bathed.
- `beneficiary`: receives the result without taking part: the recipient of a gift, a payment, a repair done while away, a ruling.
- `affected`: is changed by the event without taking part or receiving anything planned: neighbours of a building site, a sibling whose routine
  changes when a baby arrives.

Read the role's description: when it says the person does the work, they are a producer even if the event is named after someone else; when
they only watch, attend or learn, they are a participant; when it is done to them, a subject. Judge each role on its own; two roles may share
an agency.

## Answer

The verdict is `reviewed`. The line also carries `agencies`: one entry per role, in the order given, each `{"role": <the role exactly as
given>, "agency": <one of the five>, "reason": <one line naming what the person in that role does>}`. Give a one-line reason for the whole task.

## Worked example

Input: event "a school prize-giving" (summary: pupils receive prizes for the year's work at a ceremony), roles: prize winner (a pupil whose
work earned a prize), head teacher (presents the prizes and gives a speech), parent in the audience (watches the ceremony).

```json
{"verdict": "reviewed", "reason": "the head runs the ceremony; the winner is honoured; parents watch", "agencies": [{"role": "prize winner", "agency": "subject", "reason": "the prize is given to and about the pupil, who mostly receives it"}, {"role": "head teacher", "agency": "producer", "reason": "presents the prizes and speaks, making the ceremony happen"}, {"role": "parent in the audience", "agency": "participant", "reason": "attends and watches the ceremony others run"}]}
```
