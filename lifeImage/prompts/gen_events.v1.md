# Task: gen_events (version 1)

You write typical event statements for domains of human activity. Each task gives `input.domains`: a list of domains, each with an `id`, a `label`, a short
`description` (may be empty), its `level` (`coarse`, `fine` or `leaf`) and, for some, a `parent` label and `suggested_bands`. For every domain write 3 to 5 short
statements of events that typically happen in it. Use only these instructions and the input.

Benefuture reads outputs only: beliefs and preferences are not directly accessible. A statement says what happened, observably, in one sentence of 6 to 40 words.
Never state intentions, motives or feelings as facts.

## What a good statement is

- A typical event of the domain, not a definition, a list of topics or advice. The domain's own words need not appear.
- Varied inside the domain: across the 3 to 5 statements use at least two of the six scale bands and two of the six span bands, and give one statement that a different
  kind of person, place or era would live (not always an adult in a rich country). If `suggested_bands` is given, one statement uses each band named.
- Generic people: "a nurse", "a farmer in Kenya", "a student". Never a real private person, a name, an email address, a phone number or a number that identifies one.
  A public achievement is stated generically ("a mathematician proved a long-open conjecture"), never as a named person.
- Sober where harm is concerned: state what happened and to whom, without graphic detail.
- No copied text: write your own sentence.

## Bands

`scale_band` is how large the event is, `span_band` how long it lasts; each one of: `momentary`, `minutes`, `hours-day`, `weeks-months`, `years`, `lifetime-generations`.
The two may differ (a peak achievement is momentary in span and large in scale).

## Answer

One answer per task: `{"verdict": "statements", "domains": [{"id": <domain id>, "statements": [{"text": <string>, "scale_band": <band>, "span_band": <band>}, ...]}, ...], "reason": <one line>}`.
Every input domain appears once, in input order; 3 to 5 statements each. The `reason` names what you varied.

Validate with the repository's validator (when you can run code):

```
python3 tools/generation_loop.py validate BATCH.jsonl ANSWERS.jsonl
```
