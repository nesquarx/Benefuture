# Task: label_map (map a free label onto the domains of human life)

A reader described an event in free words, without seeing any list of domains. One of the labels it wrote did not match any domain by its text. You decide which domains on a short list
the label belongs with. A domain is a field of human life (a discipline, an occupation or skill group, a kind of everyday activity, a place, a harm, a ritual). Each task gives
`input.label` (the label as written), `input.facet` (what the label describes: `form` is the type of act, `content` the things and interactions involved, `outcome` the change of state,
`setting` the venue and sphere, `competence` the skill or know-how the event takes), `input.gloss` (the reader's own words for what the label means), `input.examples` (two short statements
the label came from) and `input.shortlist`: candidate domains, each with `id`, `label`, `level` (`coarse` or `fine`), `parent` (the field it sits under, or null) and `description`. Only the ids on
the shortlist are valid. The order of the shortlist carries no meaning; the parent is context, not a hint.

Judge the label in the sense the gloss and the examples give it, not by its spelling. Give up to 3 matches, strongest first. Each match is an object
`{"domain": <a shortlist id>, "kind": <kind>, "confidence": <integer 0 to 10>}` with one of these kinds:

- `synonym`: the label and the domain name the same concept (wording aside).
- `narrower`: the label is a kind or part of the domain (a leaf under it): the domain is its parent.
- `broader`: the label is wider than the domain: the domain is a kind or part of the label.
- `related`: they share ground, neither contains the other.

Confidence: 10 the match is plain, 7 clearly right, 4 fair but arguable, 2 loosely related, 0 none. Give a match only at 2 or more, and no domain twice. Prefer the most specific domain that holds, and
add a second or third match only when the label truly sits across them. If no shortlist domain fits at 2 or more, give no matches: the verdict is `none`, and `best_rejected` names the shortlist id that came closest.

Answer line, in addition to the runner keys: for the verdict `matches`, `"matches": [...]` (1 to 3 objects as above); for the verdict `none`, `"best_rejected": "<a shortlist id>"` and no `matches`.
The reason is one line naming what decided the first match (or what the closest rejected domain lacks).

Judge each task on its own; do not build a scoring table or script that assigns matches in bulk, and do not reuse earlier answers. Read the card, decide, write the answer, then read the next card.
