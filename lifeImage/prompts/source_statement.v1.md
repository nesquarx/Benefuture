# Task: source_statement (write one plain statement of a person in a described situation), version 1

You write one short statement about something that happened to or was done by one person, the way it might appear in a diary, a message, a local news brief, a work log or a life story.
Each task gives `input.item`: `what` (the situation the statement must be about, in plain words), `table_title` (the name of the official table the situation comes from, for context only), `age_hint`
(about how old the person is), `voice` (the style to write in) and `population` (the kind of people the situation is counted among). Use only these instructions and the task.

## Rules

- Write about one person, a single act or situation that matches `what` exactly: its words are the facts. Do not add a second act, do not widen it ("a student" is not "a student of fine arts"), and do not
  narrow it to something `what` does not say. If `what` ends in a category after a colon, the statement is about that category.
- Say what the person did or underwent, observably. Never state intentions, feelings or beliefs as facts ("Marta was proud" is not a record); something said or reported is fine ("she told the nurse").
- The person is the one the statement is about: they are the speaker (I, my, or a log line with the speaker left out) or the grammatical subject of the main clause ("Kwame sat the exam"). When the
  person is too young to write (a child in a nursery), a parent, carer or teacher writes it about them and the child is still the grammatical subject. Another person may appear but never as the
  one the statement is mainly about.
- Make the person's own act unmistakable. When someone else did the main thing (a nurse took the sample), say so in a few words.
- Plain, concrete, believable: one or two sentences, 8 to 45 words. Use invented first names, a place and one small detail that fit the person's age and a European or world setting; the setting never
  changes what `what` says. A reader who sees only your statement should be able to tell what happened without knowing the table.
- Never write numbers about how common the situation is, and never use words from statistics or sources: no percent, share, survey, statistic, indicator, category, class, table, ISCED, Eurostat.
  Never copy `what` or `table_title` word for word; say it as a person would report it. No real people's names, no real organisations' names.
  Name a qualification the way people do (a two-year diploma, a bachelor's, a master's, a doctorate), never by a classification term such as "tertiary programme" or "short-cycle".
  Keep every detail consistent with the situation: a language studied as a foreign language is not the language of the place you set it in.
- `voice`: `diary` (first person, past tense), `message` (first person, casual, to a friend or family member), `report` (third person, neutral), `life_story` (third person, a line in a biography),
  `log` (terse, first or third person, as in a work or school log).

Answer with the verdict `written`, `statement`: the text, one line, and `focus`: how the statement refers to the person, `the narrator` when they are the speaker, otherwise the name or phrase the
statement uses for them, copied word for word. Give a one-line `reason` naming the act written about.

## Worked example

Input: `what` "had a cervical smear test within the last year", age_hint 41, voice message.

```json
{"verdict": "written", "reason": "the narrator had the smear test at a clinic visit", "statement": "Finally got my smear test done this morning, the nurse at the health centre was quick and kind. Home by ten.", "focus": "the narrator"}
```

Judge each task on its own: no lookup table or bulk script, no reuse of earlier answers, no looking up outside sources. Read the task, write the statement, then read the next.
