# Task: final_match (create the bank values of one event)

You are the final matcher. You read one event with its rarity research notes and place it on the map of human life: which domains it belongs to, how its roles act, and how rare it is. You are the
only step that reads the notes. Each task gives `input.statement` and `input.focus`; `input.notes` (research on how common the event is, with sources); `input.blind` (a separate reader's free labels, layers
and participants for the statement, or null); `input.roles` (the role names you may describe); and `input.shortlist`: candidate domains, each `{id, label, level, parents, description}` with `level`
`fine` (a narrow domain, listed first; `parents` are the fields it sits under) or `coarse` (a field of life). Only shortlist ids are valid. Shortlist order and length carry no meaning; the blind labels are a reading to weigh, not an answer.

Answer with these extra keys beside the runner keys (verdict `matched`):

- `domains`: narrow first. Give 1 to 3 fine entries `{"id", "channel", "weight", "reason", "confidence"}`, the most specific domains that fit, then 1 to 3 coarse entries for the fields where membership is clear (a fine domain's usual field is a candidate, not a requirement: domains form a network). `channel` is `doing` (the person does or makes it) or `knowing` (it is learning or understanding). Weights are in (0, 1] and sum to 1 within each level. If no shortlisted fine domain fits a clear part of the event, give no fine entry and add `no_fine_fits: true` with a one-line `no_fine_reason`. Never force a poor fit. `confidence` is P(a reviewer would accept this membership), from the statement and the notes alone; below 0.8 the domain is held back.
- `roles`: one entry per role you can read, `{"role": <from input.roles>, "agency_mix": [{"agency", "weight", "scope"}], "weight_basis", "confidence"}`, `confidence` being P(each weight is within ±0.15; below 0.7 the roles are held back). Agencies are `producer`, `participant`, `subject`, `beneficiary`,
  `affected` (1 to 3 entries); weights sum to 1; `scope` names what is made or joined. Follow the rulings: agency is read at the scale of the event the statement records, one event carries
  production and participation together with different weights (LI.104, LI.105); the weight is the person's causal contribution when the statement gives grounds (`causal`), else their production share
  (`production_share`); the mix `participant` 0.8, `producer` 0.1 (the choice), `beneficiary` 0.1 (LI.114) is for an exchange only (buying, paying for a service). A participation that is no exchange (attending a class, visiting a museum) has no beneficiary entry unless the statement states that something was received. Caring for an animal or a person (walking the family dog, feeding a parent) is `producer`, care being a service made; add `participant` only if the statement records a larger shared production. The heaviest agency is the role's agency.
- `rarity`: a list of the notes paths of the figures that apply, e.g. `["prevalence.share_pure", "typical_age"]`. Name only; never copy or write a value (ingest copies value and confidence from the notes, so a copied value can only go wrong). Allowed figures, by the last part of the path:
  `share_pure` (a path ending `share_pure` or `share_engaged`), `typical_age`, `share_global_by_stage`, `share_by_relative_age`, `share_by_birth_cohort`, `share_by_prior_experience`. Never estimate or compute a figure; if the notes do not source one, leave it out.
- `frequency` and `duration` (optional): name them, `"frequency": "frequency"` and `"duration": "duration"`, when the notes carry them with a named source (`frequency.basis`, `duration_basis`). Never write their values. A name the notes cannot back is dropped.
- `confidence`: one number in [0, 1] for the whole match.
- `new_domains` (optional, at most 2): only when a clear part of the event fits no shortlist domain. `{"label" (at most 6 words, not a shortlist label), "parent_id" (a domain id, the field it would sit
  under), "gloss", "evidence"}`. Never propose a better word or a rewording of a shortlist domain.

Relation conventions (LI.114), applied to every role's `agency_mix`; each is a default that the statement can overrule with stated grounds:

- A solo routine with an output (ironing, gardening, keeping animals, building a model, listing an item for sale) is `producer` 0.7 and `participant` 0.3: the person makes the result and also takes part in the activity itself. Example: "Mina ironed the week's shirts" is producer 0.7 (the pressed shirts), participant 0.3 (the Sunday ironing routine). A solo activity without an output (hiking, self-study, meditation, sightseeing) is `participant` 1.0: nothing is produced, and what the person gains (fitness, naturalist knowledge, a skill) is competence, not production (LI.135). Example: "Lena hiked the ridge" is participant 1.0.
- Care for another (feeding a parent, walking a neighbour's dog) is `producer`. Example: "Tomas drove his mother to her appointment" is producer.
- A purchase or exchange is `participant` 0.8, `producer` 0.1 (the choice) and `beneficiary` 0.1 (what is received). Example: "Mina bought a replacement charger" is participant 0.8, producer 0.1, beneficiary 0.1.
- Consumption (reading, listening, watching) is `participant`. Example: "Lena listened to a podcast on her commute" is participant.

A role is a role, never the person's name: give `role` exactly as it is listed in `input.roles` and never write the focus person's given name in its place. Never infer a group context the statement does not state (LI.111(3)): "Lena hiked the ridge" is no club, class or team outing unless the statement says one, and a stated group is the only ground for a shared production.

Example of the shape (made-up event: "Sam sorted a box of old buttons by colour for a school craft fair"; notes carry `prevalence.share_engaged` 0.04):

`"domains": [{"id": "<fine id>", "channel": "doing", "weight": 1, "reason": "button sorting", "confidence": 0.85}, {"id": "<coarse id>", "channel": "doing", "weight": 0.7, "reason": "sorting craft supplies", "confidence": 0.9}, {"id": "<coarse id>", "channel": "doing", "weight": 0.3, "reason": "preparing for a school fair", "confidence": 0.8}], "roles": [{"role": "helper", "agency_mix": [{"agency": "producer", "weight": 0.6, "scope": "the sorted boxes"}, {"agency": "participant", "weight": 0.4, "scope": "the craft fair"}], "weight_basis": "production_share", "confidence": 0.75}], "rarity": ["prevalence.share_engaged"], "confidence": 0.7, "new_domains": []`

The reason is one line naming what decided the main domain. Judge each task on its own card: no lookup table or bulk script, no reuse of earlier answers. Read the card, decide, write the answer, then read the next.
