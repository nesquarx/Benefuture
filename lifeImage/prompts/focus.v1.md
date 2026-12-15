# Task: focus (who a statement is about), version 1

Each task gives `input.statement` (a short statement about a life event) and `input.perspective` (the role of the person the statement was
written about, and a short description of who takes it). Say how the statement refers to that person. Use only these instructions and the task.

- When the person is the one speaking (the statement uses I, me, my, we, or is a log or diary line with the speaker left out, such as "Ran the
  class this morning"), the focus is `the narrator`.
- Otherwise the focus is the name or phrase the statement uses for that person, copied word for word as it first appears ("Kwame", "Ms Adeyemi",
  "the family's daughter").
- When the statement does not mention that person at all, the verdict is `absent` and there is no focus.

Do not judge what the person did; only find them in the text.

## Answer

The verdict is `found` with `focus` (one short phrase, as above), or `absent` with no focus. Give a one-line reason saying where the person
appears.

## Worked examples

Statement: "Washed Amara in the tub at six and dressed her in the green sleepsuit." Perspective: carer (an adult who looks after a baby).

```json
{"verdict": "found", "reason": "the carer is the unnamed speaker of the log line", "focus": "the narrator"}
```

Statement: "Mr Osei's tomatoes were judged best in show; his granddaughter Efua carried the basket to the table." Perspective: grower (the
person who raised the produce).

```json
{"verdict": "found", "reason": "the grower is named as the owner of the tomatoes", "focus": "Mr Osei"}
```
