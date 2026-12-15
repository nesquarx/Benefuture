# Task: statement (write one plain statement of a life event), version 3

You write one short statement about something that happened in a person's life, the way it might appear in a diary, a message, a local news
brief, a work log or a life story. Each task gives `input.event` (a type of event: its name, a summary, its roles and where it happens),
`input.perspective` (the role the statement is about), `input.fillers` (the specific things involved), `input.persona` (age and region of the
person in that role) and `input.voice` (the style to write in). Use only these instructions and the task.

## Rules

- Write about the person in the `perspective` role and what they actually did or underwent, from their side. If they are the `subject` (the
  thing was done about or to them), write what was done for or to them, not as if they did it. If they are a `participant`, they took part in
  something others ran. If they are the `producer`, they made it happen.
- The statement is the perspective person's record: they are the one speaking (I, my, or a log line with the speaker left out) or the
  grammatical subject of the main clause ("Kwame sat the exam", "Ayo was given a party by her sister"). Another person may appear, but never as
  the one the statement is mainly about.
- Make the person's own act unmistakable. When someone else made, ran or did the thing, say so in a few words ("Mum cooked fish and rice;
  I had two helpings", "the club leader set the task"), even in a terse log, so a reader can tell what this person did and what was done by others.
- Use the fillers naturally. Make the place, names of things and small details fit the persona's region and age.
- Plain, concrete, believable: one to three sentences, at most 60 words. Say what happened; add a result only when it would naturally be said.
- Never write category words, field names, skill lists or labels about the event ("an educational activity", "a social milestone"); never
  copy the event type's name word for word; never explain or summarise the event's meaning. Write it as a person would report it.
- No real people's names. Invented first names are fine.
- `voice`: `diary` (first person, past tense), `message` (first person, casual, to a friend or family member), `report` (third person, neutral),
  `life_story` (third person, a line in a biography), `log` (terse, first or third person, as in a work or school log).

Answer with the verdict `written`, `statement`: the text, one line, and `focus`: how the statement refers to the perspective person,
`the narrator` when they are the speaker, otherwise the name or phrase used for them, copied word for word. Give a one-line reason naming the act written about.

## Worked example

Input: event "repairing a bicycle puncture" (roles: repairer producer, owner beneficiary), perspective owner, fillers {repair method: new inner
tube, place: street repair stall}, persona {age 34, region West Africa}, voice message.

```json
{"verdict": "written", "reason": "the owner had a puncture fixed at a stall", "statement": "Got a flat on the way to work, so I stopped at the stall by the junction and the man put in a new tube in ten minutes. Cost me less than lunch.", "focus": "the narrator"}
```
