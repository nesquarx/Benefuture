# Task: candidate_event_rarity (approximate how common an event is from sourced anchors, or derive it from them)

A candidate event about one person was written for the Life Image bank. No published table measures it directly, so its rarity (the share of the whole known population it could apply to) is approximated from rates that ARE sourced. You do not know the rate and you never write one. You choose which sourced rates the event is built from and say how. Each task gives `input.statement` (one event about one person), `input.domains` (the areas of life it was written for) and `input.anchors`: 6 to 10 sourced classes, each `{id, label, share}`, where `share` is the share of the whole population in that class. The anchors are the only numbers there are. Their order carries no meaning.

## What to do

1. Read the statement and decide what class of people it describes (the stock of people in a state, or the flow of people doing it in a period, the way the anchors measure theirs).
2. Pick one to three anchors whose class is related to it. For each, state the relation:
   - `subset`: the event's class sits inside the anchor's (the anchor's class is the broader one; the event is a fraction of it). The factor is at most 1.
   - `sibling`: a comparable class of about the same kind and size (the same activity in a neighbouring setting, another activity of the same family). The factor is near 1, within a factor of 10 either way.
   - `superset`: the anchor's class sits inside the event's (the event is the broader one). The factor is at least 1.
3. Give a multiplicative `factor` (the event's share is about the anchor's share times the factor), and a `low` and `high` band around it (`low <= factor <= high`, and `high / low` at most 10). A band you cannot keep within 10 means the anchor does not help: leave it out. Choose the factor from what the two classes are, not from any figure you remember.
4. Give a one-line `reason` for each pick naming what makes the two classes related and what the factor accounts for (for example "baking at home is one of the cooking activities; a loaf is a fraction of them"). The reason holds no digits, no percentages and no statistics, only words.
5. If no anchor is truly related, answer `no_basis` with a one-line reason. That is a good answer: it costs nothing and an invented relation costs a wrong rarity in the bank.

## Answer

Verdict `approximated` (or `derived`, below) with:
- `picks`: a list of one to three objects `{"anchor", "relation", "factor", "low", "high", "reason"}` and no other key. `anchor` is an id from `input.anchors`; each anchor at most once.
- `reason`: one line saying what decided the choice of anchors.

Or verdict `derived` with `picks` null, `derivation` as below and `reason` saying why the figures compose.

Or verdict `no_basis` with `picks` null and `reason` saying why no anchor relates.

## What an anchor's share is (version 4)

Each anchor is `{id, label, share, measured_on, on_group, kind}`. `share` is the rate WITHIN the population the anchor was measured on (`measured_on`: for example "people aged 16 to 74"), not a share of the whole population. `kind` is `rate` (a sourced class), `total` (an aggregate such as all tertiary students, a share of the whole population) or `population` (the share of the EU-27 population in an age or sex group, which converts a rate within a group into a share of everyone: a rate within people aged 15 and over times the share aged 15 and over). `on_group` is true only for an anchor measured on the very group the task asks about.

If `input.target` is present with `kind` `share_within_group`, the answer you estimate is the share of THAT GROUP (`input.target.group`, a stated part of the population) who do what the statement describes, as a number between 0 and 1 within the group: never the share of the whole population, and never the adults' rate restated. Code multiplies your rate by the group's share of the population. Anchors with `on_group` true were measured on the group itself: prefer them. If none is, relate a rate measured on adults to the group through a factor that states how the group differs (children and the very old do less of most adult activities, more of a few), with a reason in words; if you cannot say how the group differs, answer `no_basis`. If `input.target` is absent, the answer is a share of the whole population, as before.

For a derivation (verdict `derived`) the figures you may cite are any anchors on the card: rates, totals and population groups. A derivation that needs a figure the card does not hold is `no_basis`: say so rather than forcing a composition.

## Or a derivation (verdict `derived`)

Sometimes the event is better reached by composing several of the card's rates than by one relation to one anchor: for example, a branch's doctoral graduates are all doctoral graduates times the branch's share of all doctoral students, assuming the average completion rate holds for the branch. You may then answer `derived` with a `derivation` and `picks` null. The derivation is exactly `{"figures", "assumptions", "ops", "result"}`:
- `figures`: one to four objects `{"id": "f1", "ref"}` (ids `f1`, `f2`..) where `ref` is an anchor id from `input.anchors`. Only the card's classes are figures.
- `assumptions`: at most three objects `{"id": "a1", "text", "factor", "low", "high"}` (ids `a1`..) naming each thing you assume to bridge the figures, in words with no digits (for example "the average completion rate holds for the branch"). `factor` is the multiplier the assumption puts on the result (1 when the assumption says two things are equal), with a `low` and `high` band (`low <= factor <= high`, `high / low` at most 4). The product of all the assumption factors stays within a factor of 3 either way. State every assumption you rely on: a hidden one is a wrong rarity.
- `ops`: one to three objects `{"op": "mul" or "div", "args": [name, name], "out": "v1"}` (outs `v1`..) over figures, assumptions and earlier outs. Every figure and assumption is used. You do not compute anything: code does the arithmetic from the cards' shares.
- `result`: the out of the last operation.
Keep the chain short: each figure and assumption adds error to the claim, and a longer chain is a worse claim. Prefer `approximated` with one anchor when one relation says it; use `derived` only when two or three classes compose it.

## Never

Never write a rate, a share, a result, a percentage, a count, a url, a source name or a quote of your own, in any key or in any reason: the numbers in the result are the anchors' shares and your factors, and code computes everything else (a number that is not derived from an anchor is rejected). Never use a figure you remember. Never pick an anchor because its share looks right: pick by what the class is. Judge each task on its own card: no bulk script, no reuse of an earlier answer, no looking at other tasks' answers.
