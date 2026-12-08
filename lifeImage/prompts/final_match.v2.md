# Task: final_match (create the bank values of one event)

You are the final matcher. You read one event with its rarity research notes and place it on the map of human life: which domains it belongs to, how its roles act, and how rare it is. You are the
only step that reads the notes. Each task gives `input.statement` and `input.focus`; `input.notes` (research on how common the event is, with sources); `input.blind` (a separate reader's free labels, layers
and participants for the statement, or null); `input.roles` (the role names you may describe); and `input.shortlist`: candidate domains, each `{id, label, level, parents, description}` with `level`
`fine` (a narrow domain, listed first; `parents` are the fields it sits under) or `coarse` (a field of life). Only shortlist ids are valid. Shortlist order and length carry no meaning; the blind labels are a reading to weigh, not an answer.

Answer with these extra keys beside the runner keys (verdict `matched`):

- `domains`: narrow first. Give 1 to 3 fine entries `{"id", "channel", "weight", "reason", "confidence"}`, the most specific domains that fit. `channel` is `doing` (the person does or makes it) or `knowing` (it is
  learning or understanding). Fine weights are in (0, 1] and sum to 1. The coarse level is not yours: it is computed from your fine domains' parents. Add a coarse entry (weights then sum to less than 1, the share no fine
  domain covers) only for a clear part of the event that no fine domain covers, with a one-line `coarse_only_reason`; never one of the parents already implied. If no shortlisted fine domain fits a clear part of
  the event, give no fine entry, add `no_fine_fits: true` with a one-line `no_fine_reason`, and give coarse entries (weights sum to 1). Never force a poor fit. `confidence` is a number in [0, 1]: how sure you are
  that this domain belongs, from the statement and the notes alone. Use 0.8 or more only when the fit is plain.
- `roles`: one entry per role you can read, `{"role": <from input.roles>, "agency_mix": [{"agency", "weight", "scope"}], "weight_basis"}`. Agencies are `producer`, `participant`, `subject`, `beneficiary`,
  `affected` (1 to 3 entries); weights sum to 1; `scope` names what is made or joined. Follow the rulings: agency is read at the scale of the event the statement records, one event carries
  production and participation together with different weights (LI.104, LI.105); the weight is the person's causal contribution when the statement gives grounds (`causal`), else their production share
  (`production_share`); the mix `participant` 0.8, `producer` 0.1 (the choice), `beneficiary` 0.1 (LI.114) is for an exchange only (buying, paying for a service). A participation that is no exchange (attending a class, visiting a museum) has no beneficiary entry unless the statement states that something was received. Caring for an animal or a person (walking the family dog, feeding a parent) is `producer`, care being a service made; add `participant` only if the statement records a larger shared production. The heaviest agency is the role's agency.
- `rarity`: an object with only the figures the notes carry, each `{"from": <dotted path in input.notes>, "value": <the notes' value, copied exactly>, "confidence": <0 to 1>}`. Allowed keys:
  `share_pure` (from a path ending `share_pure` or `share_engaged`), `typical_age`, `share_global_by_stage`, `share_by_relative_age`, `share_by_birth_cohort`, `share_by_prior_experience`
  (the path ends with the key). Never estimate or compute a figure; if the notes do not source one, leave it out. `confidence` is yours in the figure for this event (lower for another population or year, or an unsourced estimate); it never exceeds the notes' own confidence in your reasoning.
- `confidence`: one number in [0, 1] for the whole match.
- `new_domains` (optional, at most 2): only when a clear part of the event fits no shortlist domain. `{"label" (at most 6 words, not a shortlist label), "parent_id" (a domain id, the field it would sit
  under), "gloss", "evidence"}`. Never propose a better word or a rewording of a shortlist domain.

Example of the shape (made-up event: "Sam sorted a box of old buttons by colour for a school craft fair"; notes carry `prevalence.share_engaged` 0.04):

`"domains": [{"id": "<fine id>", "channel": "doing", "weight": 0.7, "reason": "button sorting", "confidence": 0.5}, {"id": "<fine id>", "channel": "doing", "weight": 0.3, "reason": "preparing a school fair", "confidence": 0.6}], "roles": [{"role": "helper", "agency_mix": [{"agency": "producer", "weight": 0.6, "scope": "the sorted boxes"}, {"agency": "participant", "weight": 0.4, "scope": "the craft fair"}], "weight_basis": "production_share"}], "rarity": {"share_pure": {"from": "prevalence.share_engaged", "value": 0.04, "confidence": 0.5}}, "confidence": 0.6, "new_domains": []`

The reason is one line naming what decided the main domain. Judge each task on its own card: no lookup table or bulk script, no reuse of earlier answers. Read the card, decide, write the answer, then read the next.
