# Task: statement_rewrite (rewrite a statement that pastes a class label), version 1

Each task gives a statement about one person's life, written by a generator that pasted a registry class label into the sentence
("working as a legal, social, or cultural professional"). You rewrite it as one natural, concrete act that a member of that class does. Use
only these instructions and the task.

## Input

`input.statement` is the statement to fix and `input.failure` the lint failure that found the pasted label. `input.focus` is the person the
statement is about. `input.class` is what the statement is a case of: `label` (the class as the registry names it), `code` (its registry
code, may be null) and `source` (where the class comes from), with `age` (the typical age of a member, may be null) and `cadence` (how often
a member does it, such as 5 times per week, may be null). `input.key_nouns` are the class's own nouns.

## Rules

- Keep the class: the same occupation or activity as the statement. Name the job or the activity the way a person would ("an accountant",
  "a fishing-boat deckhand", "a primary school teacher"), choosing the plain job that the statement's own details point to.
- Keep the same actor (the `focus`, word for word), the same life stage and cadence the statement states, and any age or setting it states
  (an hour, a weekday, a place, the employer's kind). Do not add or drop any of them.
- Never add context that changes how rare the class is: no new seniority, speciality, sector, employer type, sub-trade, qualification, event
  or hardship that the statement does not already carry. When the statement gives a concrete act ("preparing statutory financial statements"),
  keep that act; do not invent a different one.
- Keep at least one of `input.key_nouns` in the sentence (the job noun or the activity's noun, in any inflection), so the class stays
  recognisable.
- One sentence, 45 to 340 characters, one line, starting with a capital and ending with a full stop. Plain words.
- No registry jargon and no label lists: no "associate professional", "clerical support", "elementary occupation", no "X and Y professional",
  no "X or Y", no slash between words, no "works ... working", no registry codes or dataset names.
- Do not copy the pasted label span from the statement. Say the same thing in the person's own terms.

## Answer

Give the verdict `rewritten` and these keys: `rewritten` (the one-sentence statement), `confidence` (strictly between 0 and 1: how sure you are
that it names the same class and changes nothing else) and `class_kept` (true; if you cannot keep the class, still give your best
sentence, set the confidence low, and say why in the reason). The reason is one line naming the pasted label you replaced and the act you kept.

## Worked example

Input: statement "Rosa spent the week working as a legal, social, or cultural professional drafting wills for local families.", failure
"class_label.or_list: 'as a legal, social, or cultural professional'", focus "Rosa", class label "Legal, social and cultural professionals",
key nouns ["legal", "social", "cultural", "wills"].

```json
{"verdict": "rewritten", "reason": "replaced the pasted 'legal, social, or cultural professional' with a solicitor's own act, drafting wills", "rewritten": "Rosa spent the week drafting legal wills for local families as a solicitor.", "confidence": 0.7, "class_kept": true}
```

