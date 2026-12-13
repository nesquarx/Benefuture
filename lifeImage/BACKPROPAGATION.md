# Life Image: rulings and backpropagation

The register of every author ruling for Life Image, and of findings that should flow back to Benefuture. Process
(author, 2026-11-23): a ruling is recorded here first, with its date and the documents it affects; mechanisms
(schemas, prompts, code, tests) change only after. Detail and reasoning stay in `DESIGN.md`, `PLAN.md` and
`RELATIONS.md`; this file is the index and the source of truth for what was ruled. Withdrawn items are marked, not
deleted. Numbering is stable (LI.n).

## Rulings

### Scope and process
- **LI.1** (2026-11-20) Separate subproject: own folder, workflows, releases; may borrow from Benefuture, must build
  and publish without it. DESIGN.
- **LI.2** (2026-11-20) Product: a library with an API contract, fillable at the simplest by a language model reading
  a resume or prospectus, rendering an infinitely zoomable image down to single pieces of evidence. DESIGN.
- **LI.3** (2026-11-20) Users: real entities on the real basemap; Benefuture simulations on a synthetic basemap until
  they adopt real domain subsets; one contract. DESIGN.
- **LI.4** (2026-11-20) Held by the project before v1.0; basemap data licence separate. DESIGN.
- **LI.5** (2026-11-20) Everything before v1.0 is open to experiment; [R] marks direction, not a freeze. DESIGN.
- **LI.6** (2026-11-20) Building and refining domains is mechanical and manageable by a small model. DESIGN, PLAN.
- **LI.7** (2026-11-20) Runner: Haiku subagents at low effort; an API runner may replace them behind the same task
  files. PLAN.
- **LI.8** (2026-11-21) Restricted runner agent type (`.claude/agents/lifeimage-runner.md`). PLAN.
- **LI.9** (2026-11-20) Gold sets: model-drafted labels reviewed by the author. PLAN.
- **LI.10** (2026-11-21) Review timing: the author reviews disputed cases only after final candidates and a battery;
  until then the lead session's reviews stand in. PLAN.
- **LI.11** (2026-11-20) AI tasks optimised for maximum cache hit. PLAN.
- **LI.12** (2026-11-20) The graph serves as cached classifier context until fine-tuning is possible. PLAN.
- **LI.13** (2026-11-20) The domain map can turn into or feed an embedding engine, and in time become analogous to
  Large Concept Model weights. PLAN.
- **LI.14** (2026-11-21) Graded round-trip decoys, progressively harder up to expected failure. PLAN.
- **LI.15** (2026-11-21) Data use: no real minors; anonymised or synthetic data fine; for extraction tests any data
  if identities are redacted and test data is not saved, except public figures; focus includes regular people.
  DESIGN.
- **LI.16** (2026-11-23) Rulings are recorded in this file before mechanisms change. This file.
- **LI.17** (2026-11-25) Source licences confirmed by the author: OpenAlex CC0 1.0; ISCO and ESCO CC BY 4.0. All
  three allow commercial use, modification and redistribution without fees; ISCO and ESCO require attribution, carried
  in `ATTRIBUTION.md` and with every release of the basemap. Candidate files built earlier keep the status recorded at
  build time; the next pool build carries `verified`. `lifeimage/fine/sources.py`.
- **LI.56** (2026-11-25; extends LI.17, LI.19) Further licences confirmed by the author. US public domain (17 U.S.C.
  105; no attribution required, credited as best practice; no implied endorsement): LCSH (Library of Congress), NIBRS
  offence codes (FBI), NAICS (Census/OMB), BLS Consumer Expenditure and CPI categories, and the BLS R-COICOP
  concordance. Princeton WordNet: WordNet 3.0 licence, commercial use allowed, verbatim copyright notice and disclaimer
  kept in every copy (Open English WordNet, CC BY 4.0, is an alternative). EuroVoc: CC BY 4.0 (some linked-data
  releases CC0); credit the Publications Office of the EU. COICOP itself: UN copyright, all rights reserved, so it is
  treated like ICATUS (internal calibration only, LI.19) and consumption domains come from the BLS R-COICOP
  concordance instead. Still open: MeSH terms and ShareAlike sources (UNESCO Thesaurus, schema.org).
  `lifeimage/fine/sources.py`, `ATTRIBUTION.md`.
- **LI.57** (2026-11-25; refines LI.4) The basemap data is released under a permissive share-and-use licence, so every
  source must be compatible with permissive redistribution. Consequences (lead reading): ShareAlike sources (UNESCO
  Thesaurus, schema.org) are excluded, as they would bind the basemap to their terms; attribution sources (CC BY,
  ODC-By, the WordNet notice) are compatible but rule out a pure CC0 release, so the basemap's licence is an
  attribution licence (CC BY 4.0 or equivalent) carrying `ATTRIBUTION.md`; MeSH is admissible with its credit line and
  a dated statement that the copy is not kept current, used only where Disease Ontology and MONDO fall short.
- **LI.18** (2026-11-25) Publishable means the whole library at v1.0: the API contract, the basemap data release,
  the viewers (LI.52, LI.53) and the Benefuture bridge together, not the basemap alone. PLAN.
- **LI.19** (2026-11-25; amends LI.17, LI.15) ICATUS is used only for internal calibration (a local benchmark,
  never distributed, never a source of shipped domains). Where it shows something is needed, the domain comes from the
  corresponding elements of the four open sources (OpenAlex, ESCO/ISCO, Wikidata, ATUS) and other openly licensed
  sources. PLAN, `lifeimage/fine/sources.py`.
- **LI.88** (2026-12-04; author, extends LI.16) Always commit author rulings (`lifeImage/BACKPROPAGATION.md`, plus
  affected `DESIGN.md` / `PLAN.md` ruling summaries) and coordination notes (`COORDINATION.md`) to `main` immediately so
  they are visible to everyone across all sessions and branches (implementation code continues on `wip/*` ->
  `claude/inspiring-cannon-uxvdxq`). `BACKPROPAGATION.md`, `COORDINATION.md`.

### Domains and basemap
- **LI.20** (2026-11-20) Domains concern everything, not only work: the backbone of Benefuture's behavioural
  transaction substrate, able to classify any life event or behaviour. DESIGN.
- **LI.21** (2026-11-21) Everything is a domain; membership is typed, partition of unity per relation type (L22,
  8.156); cross-cutting domains appear as spread patterns. DESIGN. (Withdrawn proposal: harm, transitions and
  consumption as row tags.)
- **LI.22** (2026-11-21) Domains are networks (tree-ish, DAG-ish, sometimes cyclic); "parent" is neither strong nor
  singular; each domain placed once, where closest. DESIGN.
- **LI.23** (2026-11-20) The whole domain space from the start, refined progressively; basemaps yearly; non-raster
  images update automatically. DESIGN.
- **LI.24** (2026-11-20) Top level by the concept's axes: abstract ↔ tangible, personal and social ↔ global and
  professional. DESIGN.
- **LI.25** (2026-11-21) The axes dictate sectors; domain pressure dictates slice widths, adjusted slightly each
  version (AI, mRNA widening); stability is gradual change, not frozen angles. DESIGN.
- **LI.26** (2026-11-20, refined 2026-11-21) Radius from complexity, difficulty and specificity; impact is colour
  intensity, not radius; a net new achievement gets a notch. DESIGN.
- **LI.55** (2026-11-25; refines LI.24, LI.25) Adjacent domains keep thematic similarity as far as possible; perfect
  gradation is not expected, but outliers that muddy the picture are fixed (seen in the coarse review: arts and
  religion beside mathematics and statistics, finding and securing housing among agriculture). Placement is settled
  by a physics simulation: polar springs to the judged axes' angles and radius, attraction along overlaps, upstream
  links and learnt co-membership, nearness, and repulsion keeping slices apart; the map sorts itself and the result is
  measured before adoption. DESIGN, PLAN.
- **LI.58** (2026-11-25; refines LI.55) In the layout simulation the angular spring is loose and the distance
  spring stricter. Angles settle first without collision; collision then turns on for an effective tessellation.
  Once tuned, the simulation becomes the de facto method of updating the basemap (each version starting from the
  previous layout as its prior). DESIGN, PLAN.
- **LI.59** (2026-11-25; refines LI.55) Where the layout simulation has no pairwise signal (96% of field pairs; 85-88% of the pairs a
  layout puts within two positions), pairs are judged directly: `relatedness.v1`, one card per pair, 0-10, three fixed
  calibration examples, two variants in opposite order, controls with existing signal and random far pairs to calibrate the scale.
  The answers enter the simulation as the optional 'judged' source (weight and floor governed; empty and loudly degraded until
  answers exist). PLAN (proposal, not a ruling).
- **LI.60** (2026-11-25; author, refines LI.55, LI.58) Order of layout work: circular seriation (global ring order over the
  combined similarity, angle penalty from the axes prior) runs after the fine refinement is merged, as a comparison arm on
  the blinded adjacency check. A further placement clean-up: build the event co-membership overlap list from a large sample,
  compare it with each field's layout neighbours, rank the fields with the most mismatch, find the position where each has
  the most matches, then a runner validates the move by seeing the current and suggested placement with both neighbour sets.
  PLAN.
- **LI.61** (2026-11-25; author, scopes LI.57) Datasets used to generate synthetic events are calibration only and never
  shipped: the library consumes events either preformatted or categorised by an agent. The shipping licence rule (LI.57)
  does not bind them; their terms need only allow internal research use. Data constraints still hold (anonymised or
  synthetic, no identities kept except public figures, no real underage people identified). PLAN.
- **LI.62** (2026-11-25; author, extends LI.61) Event generation sources are global and multilingual, and include social
  media data available for research use (identities redacted; only derived, de-identified features kept, apart from public
  figures). The outcome is a dataset and generator that produce realistic events as text or preformatted records, covering
  essentially any part of the circle and re-targetable as domains are refined; generator and verifier are trained
  adversarially, the verifier judging real-world-ness against calibration sources. PLAN.
- **LI.63** (2026-11-26; author, scopes LI.61, LI.62) Life Image (basemap and library) is non-commercial, as is all of
  Benefuture. Event sources serve only as base data and verification for the non-ML visualisations: no model training and no
  ingestion of their rows. Non-commercial terms therefore permit their use; sources whose terms bar AI tools or training feed
  only statistics computed by code (no agent reads their rows). EVENT_SOURCE_SCOUT, PLAN.
- **LI.64** (2026-11-26; author, refines LI.61) Every event distribution or rate the generator uses keeps a sanitized
  snippet of the source statement that gives it (the sentence, table row with headers, or indicator definition), with its
  locator and retrieval date, for later recalibration and re-verification. No identities, no individual records, quotation
  length only. PLAN. Refined (author, same day): the snippets kept for calibration are action/event/outcome records, not
  factoids: someone (a de-identified role) doing something, and what resulted where known. The factual statement stays as
  the rate's provenance; event snippets are paraphrased from individual sources, never rows from sources barring AI use.
  Event snippets include short-term actions at any timescale (an hour's practice, a meal cooked, a trip to market), not
  only life transitions; each carries its timescale.
- **LI.65** (2026-11-26; author, refines LI.62, LI.64) Source statements and snippets may be of arbitrary detail, but every
  extracted or generated event is relational: event to domain (form, content, outcome, setting), entity to event
  (contribution, production, responsibility by freedom with the option set, impact per affected party, and the records
  acting for, under agreement, informed), event to event (part_of, causes, re_description, concurrent), with the relation
  metadata of LI.42 (valid and record time, counterfactual reference for outcomes, place and span). RELATIONS, PLAN.
- **LI.66** (2026-11-26; author, refines LI.55, LI.60) Seriation is adopted for the coarse ring order; its stability
  (displacement beyond the LI.25 guard targets) is refined in the placement clean-up.
  Exception list for the clean-up (author, 2026-11-27, "as long as we take care of it later"): the stability targets (mean
  25, p95 60, max 120 degrees) and the 200 px tiled-render missing-area tolerance raised 0.0015 -> 0.0020 after adoption
  (tests/test_tiles.py) are restored there.
  Adopted (2026-11-26): basemap `0.0.0-draft+seriation_v0` (pinned in `data/coarse/layout_seriation_v0.json`; the earlier order
  is `layout="axes_v0"`, version `0.0.0-draft`, still reproducible; no domain id moves, so the id migration is identity).
  Migration record `data/coarse/layout_migration_seriation_v0.json`: field centre shift from the axes angle 15.8 / 32.9 / 42.2
  (mean / p95 / max) before, 28.7 / 79.7 / 122.8 after; old to new centre shift 29.7 / 78.4 / 146.0. Exceptions, recorded and
  loud (`layout_stability`), deferred to the clean-up per LI.66: mean above 25, p95 above 60, and the maximum 2.8 degrees above
  the 120 guard (the pressure-width tiling adds to the slot displacement, which the seriation holds to 120). Tile load per
  worst 1024 x 768 viewport at z0 to z6 rose from 19.0 / 24.5 / 36.0 / 27.6 / 15.2 / 13.6 / 8.8 KB to 28.8 / 37.9 / 54.4 / 33.6 /
  22.1 / 17.7 / 9.0 KB (the order keeps fewer same-sector neighbours, so fewer slices merge into aggregates at coarse zoom);
  still far inside the 150 KB bound.
- **LI.67** (2026-11-26; author, refines LI.22, LI.65) Event memberships are wide: extraction and categorisation agents
  name the primary domain, then the next, and so on, until any further categorisation would be bad quality (a stopping
  rule, its threshold governed). Generated event kinds are categorised the same way, so co-membership covers more pairs.
  PLAN, prompts.
- **LI.68** (2026-11-26; author, refines LI.67) Plausible domains are logged as refinement candidates, not discarded:
  domains an agent lists that the gold set neither accepts nor rejects, and rejected domains just below the floor, go to a
  refinement log (item, relation, domain, fit, agent, variant) feeding gold-set completion, new fine domains and
  domain-domain links; they never enter memberships without passing the floor. PLAN.
- **LI.69** (2026-11-27; author, refines LI.67, LI.68) Membership v4 is adopted provisionally; the 55 domains its calibration
  gold neither accepts nor rejects are judged by runners, the author reviewing only disputed cases, and v4 is re-scored against
  the completed gold. Logging suggested (plausible) domains as refinement candidates is constant: every categorising or
  extraction run writes them. PLAN.
- **LI.70** (2026-11-27; author, refines LI.67, LI.68) Extraction runs in two passes. Pass 1 (blind): an agent suggests the
  event's possible categories without seeing the existing domains. Pass 2: an agent with the domain set allocates the matches,
  logs synonyms (blind label to domain) and reviews the non-matching suggestions as candidate new domain entries (to the
  refinement log). PLAN, prompts.
  Built (2026-11-27, not yet run): `blind.v1` and `map.v1` prompts, `lifeimage/two_pass.py`, validators in `validate.py` (pass 1 rejects domain ids,
  pass 2 rejects ids outside the pack, unranked or below-floor lists, domains no blind label matched and unmatched labels without a review),
  synonym log `data/refinement/synonyms_v1.jsonl`, refinement source `blind_unmatched`; the pass-2 pack carries the 1,897 coarse and fine domains
  (about 62k tokens); predictions in `data/gold/two_pass_predictions.md` (pilot: the 32 controls and 50 snippets). Adoption waits for the pilot.
  Merge and hybrid (2026-11-27, lead decision under LI.67 and LI.68; not yet an author ruling): the variants' lists are merged by a support-weighted union
  (`membership.single_support_floor` 0.2; a lone variant's domain below it goes to the refinement log as `disputed`), the intersection kept by name;
  judged on the v4 calibration (recall 0.963, precision 0.881, padding 0.138 against 0.96, 0.80, 0.35: met) and on the kinds and snippets (median
  listed 2 in form and content: met; field-pair coverage 0.93% against the pre-registered 3x of 0.655%: failed, the pure union of the two variants reaches
  only 1.85x). Diagnosis of the two-pass recall loss (`data/gold/two_pass_diagnosis.md`): most of it is pass 2 allocating a label to one fine domain; the
  hybrid `map.v2` (memberships from the event text with the blind labels as hints, a label matching several domains, `unlabelled_add`) is built, not run
  (`data/gold/two_pass_predictions.md`, hybrid section). Pair coverage beyond 1.85x needs more listed domains per event (a wider prompt or more variants).
- **LI.71** (2026-11-27; author, refines LI.22, LI.51, LI.67, LI.70) How domains and categorisation work:
  - Each relation is its own facet: form is the type of act (sale, retail, exchange, financial transaction); content is the
    things and interactions involved (bread, baked goods, food, direct person-to-person transaction); outcome is the concrete
    change of state for each party (money in, inventory spent; ticket obtained, seat booked, promise held); setting is the
    venue and sphere as far as the statement gives it (market, stall, point of sale, retail, commerce; otherwise unknown). The
    key action decides, not the actor's name or occupation. A domain may sit in several relations when it truly applies to
    each, but not by default.
  - Agents list categories from the most specific to the most generic, weight decreasing; the leafier the better, since
    parents and major relatives follow from the classification.
  - Domains form a graph, not a tree: a leaf can have several parents (a ticket is a document, a booking and a promissory
    note, and not a subdomain of travel, since tickets exist for other things), and senses are distinct domains (an issue
    ticket is a separate thing). Bread is a subdomain of baked goods, itself of food.
  - On the image a leaf colours its own pattern strongly at the edge, with some bleed to its parents and relations as the
    classification provides.
  - Placement (author, same day): a multi-parent leaf sits on the circle under the parent with the strongest tie (measured,
    e.g. by co-membership support); its other parents and co-domains need no placement of their own, since the event record
    paints the relevant co-domains anyway.
  - Worked examples (author's blind categories, decreasing weight): "A baker sells bread at the market": form sale, retail,
    exchange, financial transaction; content bread, baked goods, food, direct human-to-human transaction; outcome money
    input, inventory spent; setting market, stall/store/shop, point of sale, retail, commerce, business. "A woman buys a train
    ticket": form purchase, booking, travel planning, logistics; content ticket/pass, receipt, train, public transportation;
    outcome ticket obtained, promise obtained, seat booked, documentation; setting point of sale (rest unknown). PLAN,
    prompts, DESIGN.
- **LI.72** (2026-11-28; author, refines LI.71) Answers on leaf domains, and held-out categorisations:
  - Bleed is the natural spread that many processed events produce, not a rule: no bleed coefficient on relation links or
    parents (LI.30 stands).
  - A leaf's radius follows its uniqueness and complexity (the radius mechanism), not a fixed level.
  - A multi-parent leaf is placed by co-occurrence (the strongest-tie parent).
  - Senses are kept apart by distinct phrasal names (ticket, issue ticket), not by sense ids.
  - A leaf with no placed parent is impossible by construction; if it happens it stays off the image.
  - Is-a links are seeded from public ontologies, then grown from blind labels.
  - Categorisation lessons from the author's held-out examples: form names the act at every level including role, purpose
    and regularity (commuting, passenger, travel in bus, travel in public transport, transportation, going to work, work
    related activities, preparation for work, regular activity); content names the doing and what it involves (bus ride,
    vehicle ride, journey, getting on/off vehicle); outcome only what the statement supports, from the actor's perspective
    (commuter: journey made, time spent travelling; arrival at work rejected: not stated; passenger carried rejected:
    that is the bus's event); setting runs concrete to
    generic (inside bus, inside vehicle, public transport, vehicle traffic, road networks, surface travel). A compound
    statement is several events (growing maize and selling the surplus are two).
  - Author categorisations (gold, held out from prompts): "A commuter rides the bus to work" as above; "A woman casts her
    ballot at the polling station": form voting, civic participation, electoral process, decision making, democracy;
    content ballot, election, public decision; outcome vote cast, vote entered in count, ballot used, turnout counted;
    setting polling station, election, civic life, democratic polity.
  - Built (2026-11-28, not yet run): `blind.v3` (`prompts/blind.v3.md`, `validate.py` version 3, `two_pass.blind_v3_report`, `label_match.HELD_OUT` and
    `NEGATIVE_LABELS`), pre-registered in `data/gold/blind_v3_predictions.md`; the held-out commuter and ballot lists and the two rejected outcomes
    are judged, never prompted. LI.72 gives no accepted outcome for the commuter: the author's list is requested.
  - Built (2026-11-28, not yet run; refines the v3 pilot verdict in `data/gold/blind_v3_predictions.md`): `blind.v4` (`prompts/blind.v4.md`, `validate.py`
    version 4, `two_pass.blind_v4_report`): minimum list lengths enforced (form 5, content 4, setting 4, outcome 2; fewer only with a per-facet
    `short_reason`), outcome = what the event itself makes true for the actor (sequels and other entities' acts excluded; contrast example "a man posts a
    letter"), `unknown` a zero-weight terminator, content the activity first. The commuter's accepted outcomes "journey made" and "time spent travelling" are
    held-out labels, as are the commuter's five competences; `blind.v4` adds the fifth facet `competence` (skills and know-how the event requires of the acting entity). Pre-registered in `data/gold/blind_v4_predictions.md` (confidence 0.55). The prompt illustrates setting inference with a ferry, not
    the bus, so the held-out setting stays unprompted.
  - Open (author's question, lead's proposal pending ratification): a fifth relation for the expertise an event exercises
    or helps form (commuting: bus travel, recognising a bus, getting on and off, pedestrian navigation, reading street
    signs). PLAN, prompts, DESIGN.
- **LI.73** (2026-11-28; author, resolves the LI.72 open item) A fifth event relation, `competence`: the skills and
  knowledge the event exercises or demonstrates for the acting entity (commuting: bus travel, recognising a bus, getting on
  and off, pedestrian navigation, reading street signs). Name chosen by the lead over "uses" (collides with resources consumed,
  layer B production), "skill" (too narrow: excludes knowledge) and "exercise" (collides with physical exercise); `competence`
  follows ESCO's skills/competences and maps onto the skill domains already in the graph. Rules: only competences the event
  actually requires or shows, specific to generic with decreasing weight; weight by how much the event exercises each; it
  records exercise, not mastery (levels still come from accumulated evidence); it applies to the acting entity only (a
  teacher's event exercises teaching; the learner's own events build the learner's). It feeds the green (demonstrated skill)
  channel directly. Name confirmed by the author: `competence`, defined in prompts as the skills and know-how the event
  requires of the acting entity. PLAN, prompts, RELATIONS, DESIGN.
- **LI.74** (2026-11-28; author, refines LI.73, LI.36–LI.42) Competence has a basis: demonstrated or predicted. Demonstrated
  only from validated events (formal or attested records); competence from non-validated event types (claims, self-reports)
  and from profile statements (credentials, roles, enrolment, plans, self-assessment) is predicted (speculated) until
  validated. Demonstrated feeds the green channel, predicted the red; the evidence tier (claimed, attested, verified) decides
  the basis, so the basis follows the record's validation, not the agent's reading. Agents mark each statement's mode (event
  occurred, claim, plan, credential, role, self-assessment); the pipeline assigns the basis from mode and validation. PLAN,
  RELATIONS, prompts.
  - Built (2026-11-28, not yet run; refines the v4 pilot verdict in `data/gold/blind_v4_predictions.md`): `blind.v5` (`prompts/blind.v5.md`, `validate.py` version 5,
    `two_pass.blind_v5_report`, `two_pass.competence_basis`): per-event `mode` (the six values, required) and `layers` {role, purpose, sub_skill} (labels of the form and
    competence lists, or a declared `none`), form naming the actor's role and the purpose, competence naming concrete sub-skills first, the outcome contrast
    naming sequels and other entities' acts even when paraphrased, eight invented profile statements in the pilot controls (`data/gold/profile_statements_v0.jsonl`),
    the overlap metric reporting a number with near-copies, and `label_match.HELD_OUT_FRESH` (the slot for the author's fresh categorisations: the commuter and the ballot
    are now a development set, having guided three revisions). Pre-registered in `data/gold/blind_v5_predictions.md` (confidence 0.5).
- **LI.75** (2026-11-28; author, refines LI.71–LI.74) Fresh held-out categorisations (never in prompts), and what they show:
  - "Tutoring a neighbour in basic HTML, JavaScript and CSS for free": form tutoring, teaching, volunteer work, education,
    community outreach, pedagogy; content knowledge, information, skills, examples; outcome student taught, knowledge
    transferred, skill shared; setting neighbourhood; competence HTML, CSS, JavaScript, programming, user interface, web
    development, computers, typing, coding, teaching, communication.
  - "Visiting a doctor for a routine check-up": form doctor consultation, routine medical check-up, medical consultation,
    human-to-human interaction; content medical visit; outcome patient checks, medical advice; setting medical; competence
    health consciousness, in-person communication.
  - "Watches a basketball match on TV with friends": form watching basketball, watching sports, consuming media, watching
    TV, entertainment, friendly activity, group viewing, community activity; content basketball match, friends, TV; outcome
    basketball match watched, sports watched, TV watched, time spent with friends; setting not given; competence basketball
    knowledge (predicted), friendly social interaction (demonstrated).
  - Lessons: the basis is per competence label, not per event: an occurred event can demonstrate some competences and only
    suggest others (watching implies basketball knowledge without showing it). List length follows the event: a plain event
    may have one content or setting label, so minimum lengths are guidance, not quotas. Setting may stay at a broad sphere
    (neighbourhood, medical) or be omitted when the statement gives none. PLAN, prompts.
  - Built (2026-11-28, not yet run): `blind.v6` (`prompts/blind.v6.md`, `validate.py` version 6, `two_pass.blind_v6_report`): content is what the event engages, exchanges or
    consumes (things, information, people, media, the occasion); each competence label carries `basis_hint` (shown or implied) and `two_pass.competence_basis(mode, validation,
    hint)` is demonstrated only for an occurred event with a formal or attested record and a shown hint; the validator no longer rejects short lists (the report measures them).
    Pre-registered in `data/gold/blind_v6_predictions.md` (confidence 0.5; the fresh items have guided only the content revision).
- **LI.76** (2026-11-28; author) Event magnitude and quantities:
  - Membership shares stay a partition of unity per relation (padding domains only dilutes). How much an event counts is a
    separate per-channel magnitude: contribution to a domain = magnitude(channel) x relation weight(relation, channel,
    governed) x share. Agents never set magnitude; they extract stated quantities and the pipeline computes it (additive
    quantities so splitting an act does not multiply it; rarity; saturation per LI.36; counterfactual gap for impact per
    BP.15; evidence tier, unvalidated quantities staying predicted). The cross-kind conversion (minutes, money, people
    affected) is calibrated per channel on population data, never hand-set: the open design problem.
  - Downstream effects are their own events linked by causes, never edits to the recorded event (L101); impact credit and
    responsibility flow back through causal distribution.
  - Each event records its timespan (start, end, duration, recurrence; spans from a breath to generations), material costs if
    any (amounts, resources consumed), outcomes as stated, and repetition counts both for the entity (how often this entity
    has done it) and for the world (how common it is). The world count is computed from data (base rates, corpus frequency),
    not judged by the agent, and is a candidate input to radial position (uniqueness, LI.26/LI.72).
  - The tuned extractors' outputs refine the domain maps: blind labels feed the synonym log, leaf candidates (placed under the
    strongest co-occurring parent), domain-domain co-occurrence for the placement clean-up (LI.60), and world frequency.
  - A large event list spans the whole scale, from taking a breath to completing a PhD or winning an Olympic gold, and long
    spans such as farming a field for generations. PLAN, prompts, DESIGN.
  - Built (2026-11-28): the `quantities` block of `blind.v6` (timespan with duration, recurrence and a `span_unit` that reaches generations; costs; counts with `world` null,
    units governed: `blind.v6.duration_units`, `blind.v6.cost_units`), and the refinement feed `lifeimage/domain_refine.py` (`tools/domain_refine.py`): label frequency per facet, label
    and domain co-occurrence (`data/refinement/label_cooccurrence_v1.json`), synonym candidates by exact and normalised label or alias match, leaf candidates (`refine.leaf_min_count`)
    with the strongest co-occurring domain as proposed parent and the corpus world frequency, written to the refinement log as `blind_frequency` and `leaf_candidate`, never into
    memberships. Still open: the cross-kind conversion, and the world count from population base rates (the corpus frequency stands in).
  - Built (2026-11-29, awaiting the author): reference drafts for 30 held-out events from `data/events/catalogue_v1_heldout.jsonl` in the LI.71-LI.75 style with LI.76
    quantities, for the author to correct: sheet `data/gold/reference_drafts_v1.md`, records `data/gold/reference_drafts_v1.jsonl` (status draft); `tools/reference_sheet.py parse`
    reads the corrected sheet into `data/gold/reference_v1.jsonl` (status author, or skip). Their statements and multi-word labels never enter prompts (guard in
    `tests/test_reference_sheet.py`).
- **LI.77** (2026-11-28; author, extends LI.76) The event list aims at every endeavour imaginable: the ultimate list is 10,000+
  statements, built in waves. After each wave is mapped, the source databases (occupations, skills and tasks, activity and
  time-use classifications, subject headings, ontologies) are compared with the mapped events to find gaps (fields, leaves,
  activities, life stages, regions, harm types and magnitude bands with no or thin events), and generators fill those gaps.
  PLAN, DESIGN.
  - Built (2026-11-30): the first gap report, `data/events/gaps_wave1.md` and `gaps_wave1.json` (`tools/gap_report.py`, `lifeimage/gaps.py`, no model run): wave 1 leaves 26 coarse fields unreached
    and 36 thin, 1,256 of 1,634 fine domains without an event, 15% of ATUS activities with an exact mapped label (73% with a near one), no independent span for 91% of the statements that state one,
    and costs stated in 3% of statements; a wave-2 plan of 2,455 statements by gap class with seeds named (nothing generated); the field-pair sparsity (5% of pairs in an event) and a life-level
    co-occurrence proposal sized on the event generator (not built). Pre-registered predictions: ATUS at least 50% not met (15.1%), O\*NET under 30% met on a pool of nine, harm types all reached.
    Finding for the author: the 26 unreached fields all had 5 to 22 hinting statements, so unreached is a text-match gap until pass-2 mapping runs on the wave-1 labels.
  - Built (2026-11-30): `label_map.v1` (`lifeimage/label_map.py`, `tools/label_map.py`, `prompts/label_map.v1.md`, `data/refinement/label_map_predictions.md`): the mapping pass for wave 1's blind labels that match no
    domain text (5,114 labels on at least 2 statements; 5,093 tasks, 204 batches of 25, plus 509 check tasks in 21 batches), a deterministic TF-IDF shortlist of 10 domains with their parents and up to 5 parent-level
    candidates (recall on the 399 known matches with the matching text hidden: 0.65 in the top 10, 0.92 for the domain or an ancestor on the shortlist), and an ingest into the synonym log (synonym), the leaf
    candidates (narrower), relation candidates (broader, related) and a per-event domain view for mapped coverage. Not run: the batches await runners. Predictions pre-registered (fields reached 221 to at least 240,
    field-pair coverage 2.0% to at least 5%, check agreement at least 70%, confidence 0.5).
- **LI.78** (2026-11-30; author, extends LI.60, LI.76, LI.77) Weak associations (gambling with sport spectating, arts and
  humanities with history of science, home energy with emergency services, pairings inside the skilled trades) are bad, and
  the process that creates them is to be scrutinised before any co-occurrence feeds placement. Recursive generation toward a
  world match: once the domain list is further refined, a batch of events goes through every domain with fewer than 3
  statements and adds 3-5 typical events for it; those events are blind-mapped; domains are generated from the blind map
  (leaf candidates, synonyms, new senses); and the loop repeats on the new domain list. PLAN, DESIGN, WAVES.
  - Built (2026-11-30, awaiting the author): scrutiny `data/coarse/weak_assoc_scrutiny.md` (the six rejected pairs are hand-set kind lines: 91 of the top 100 are within-event bundles, 2 near-duplicate fields,
    0 chance), the cross-event basis for the reported top lift (none of the six remains; the new top 30 exposes two further generator artefacts, annual occasion years and the offence chain),
    and the loop design `data/events/LOOP.md` with `tools/generation_loop.py` (dry run: 3,896 domains under 3 statements, round 1 = 60 batches). No model run.
- **LI.79** (2026-11-30; author, refines LI.60, LI.78, RELATIONS layer C/D) Associations between domains are causal relations
  and will be treated as such: co-occurrence is evidence, not the relation. The target is typed, directed domain-domain
  relations (prerequisite, enables, causes, part-of) estimated from temporal order in lives (A before B within a window, against
  B's base rate) and from extracted event-to-event causes links, with the usual cautions (common causes, selection). Symmetric
  co-occurrence stays a stopgap until then. RELATIONS, PLAN.
- **LI.80** (2026-12-04; author, amends LI.24) Axes orientation: North (top, 90 deg) is personal/social, South (bottom, 270 deg)
  is public/global, East (right, 0 deg) is abstract, and West (left, 180 deg) is tangible (180-degree flip of both prior axes).
  DESIGN, PLAN, `layout.py`, `basemap.py`.
- **LI.81** (2026-12-04; author, amends LI.26, LI.51, LI.52) Overlapping multi-level full-circle tessellation: subdomains overlap
  their parents rather than occupying disjoint outer rings, and each hierarchy level (sectors, coarse fields, subdomains/leaves)
  generally tessellates the full circle `[0, R]` on its own, so the composite Life Image of all of humanity is a full white
  circle. DESIGN, PLAN, `basemap.py`, `tiles.py`.
- **LI.82** (2026-12-04; author, extends LI.26, LI.72, LI.76) Event-driven radial depth and non-uniform subdomain radial profiles:
  radial position reflects developmental/frontier depth of the supporting activity (e.g. a child learning preschool science sits
  near the centre; a researcher uncovering new facets of the same field sits at the outer rim). Subdomains map across the radial
  range `[r_min, r_max]` where their supporting events occur and take a non-uniform radial width/density profile (a diamond or
  stretched dual-bellcurve dictated by supporting events): e.g. Newtonian mechanics starts mid-close to centre and ends before
  the rim (rarely discovering new Newtonian mechanics today), while vehicle driving starts early-mid and tapers to a point at the
  rim (e.g. a megastructure carrier driver). DESIGN, PLAN, `radius.py`, `basemap.py`, `tiles.py`.
- **LI.84** (2026-12-04; author, extends LI.54, LI.78) Taxonomy cleanup and homogeneity: audit and prune irrelevant,
  historical, fictional, or oddly placed fine domains (e.g. `f.cursus_honorum` and noisy Wikidata subclasses), fix
  misplacements (including the 99 unparented overlap-fallback fine domains), and make subdomain granularity and naming
  homogeneous across sectors. PLAN, `data/fine/`.
- **LI.86** (2026-12-04; author, extends LI.77, LI.78) Scale up subdomains, sample event generator, and event bank: expand
  subdomain coverage across thin fields and scale up the sample event generator and event bank, coordinated across local and
  remote (`claude-cloud`) agents. PLAN, `WAVES.md`, `COORDINATION.md`.
- **LI.87** (2026-12-04; author, extends LI.26, LI.76, LI.82) Composite event positioning: an event's radial/map position is
  estimated jointly from three signals combined together rather than any single cue alone — (1) aggregated repetition counts
  (LI.76: world/population repetition count anchors the baseline, so an action taken daily by ~90% of the population stays near
  the centre — or near the middle via stage/domain positioning when regular for adults yet learned by children — never near
  the edge; rarer acts sit outward), while personal repetition counts feature asymmetrically (ordinary personal repetition adds
  no rim lift, whereas an extreme upper-tail personal outlier — doing it more times than anyone else, or making something
  uniquely contributive out of it — lifts toward the outer rim), (2) the extractor's depth/position guess (explicit
  stage/tier/frontier cues and/or extractor estimate), and (3) the positioning of the event's domains on the basemap
  (membership-weighted domain depth profiles and `radius.py` composites, plus angular anchors). Combination weights and
  missing-signal fallbacks are governed and loudly degraded when signals are absent. DESIGN, PLAN, `depth.py`, `levels.py`,
  `prompts/`.
- **LI.90** (2026-12-04; author, calibrates LI.82, LI.87) Radial depth calibration scale `[0, 1]`: (a) centre (`r ≈ 0.0`): birth,
  or actions everyone does highly regularly (population prevalence `p ≈ 1`, daily/high regularity); (b) halfway (`r ≈ 0.5`):
  average adult activities, or actions done highly regularly by ~half the population (`p ≈ 0.5`), or actions everyone does
  with half (log-measure) irregularity; (c) outer edge (`r ≈ 1.0`): one-time unique achievements and accomplishments, world
  records, global awards, and frontier breakthroughs. DESIGN, PLAN, `depth.py`, `governed.py`.
- **LI.27** (2026-11-20) The visual shape is expected to come out right by construction. PLAN.

### Image and channels
- **LI.30** (2026-11-21) Colour stays in the event's domains; none to neighbours, a little to major upstream
  domains. DESIGN.
- **LI.31** (2026-11-21) The image is a view over the colour-setting subset of relations; consumption gives at most
  capped expertise; outputs count more. DESIGN.
- **LI.32** (2026-11-21) Each channel projects through its own relations (mRNA expertise stable; impact moved from
  research to health to survival). DESIGN.
- **LI.33** (2026-11-21) Potential is predicted expertise and predicted impact, self-assessment included; red
  potential, green expertise, blue impact; the mix shows estimation, not worth. DESIGN.
- **LI.34** (2026-11-21) Two image versions: predicted/measured now; reputation positive/negative later. DESIGN.
- **LI.37** (2026-11-25; amends LI.33) Channels follow the source document's split. Red is knowledge and potential:
  taking in (reading, watching, attending), claims, self-assessment and predictions. Green is demonstrated skill:
  producing, or doing the thing under assessment. Blue is impact: what the product changes for others. Tests split by
  what they measure: a test of knowing makes red solid (claimed → measured tier); an assessment of doing is green. The
  produced/consumed field and a knowing/doing flag on tests choose between red and green. Estimation still reads in
  the image: grainy red never made solid, and red without green, mean knowing or claiming without doing. DESIGN.
- **LI.36** (2026-11-24) Channels are levels built from events: each event imprints its own variegated pattern on
  the circle (its memberships across related domains), its weight and decay set the pattern's luminosity, and these
  imprints add up per channel; the sum saturates like light, giving per-domain levels. A potential event (a claim or
  prediction) imprints with the level it claims, so red compares with green like for like. Replaces summing row
  magnitudes on one shared scale. DESIGN.
- **LI.38** (2026-11-25; amends LI.37; lead proposal adopted under the author's go-ahead "keep going" of 2026-11-25, not a direct author ruling) Grain marks claimed potential and predictions only: self-assessments, forecasts
  and claims of capability (rows of channel `prediction`). Tier (claimed, attested, measured) never makes grain; it
  shows only as reduced saturation of the solid colour (measured full, attested slightly less, self-reported pale).
  Knowledge taken in is solid red whatever its tier (pale when self-reported); an event reported by the person is
  placed by what it was (producing: green and blue, taking in: red) and drawn pale. DESIGN.
- **LI.39** (2026-11-25; amends LI.36; lead proposal adopted under the author's go-ahead "keep going" of 2026-11-25, not a direct author ruling) The tone map's constant is a governed value anchored to a reference life: the
  median 40-year-old persona of the generated population has its typical touched domain (median over directly
  imprinted domains of the strongest solid channel) at level 0.5, mid-brightness. The scale is absolute across people:
  a thinner life is dimmer, a richer one brighter, never normalised per person. Default and derivation live in
  `lifeimage/governed.py`. DESIGN.
- **LI.51** (2026-11-25; lead proposal under the author's go-ahead "keep going" of 2026-11-25 and the instruction to make evidence reach
  the fine level; not a direct author ruling; amends LI.30 and LI.36) Evidence reaches the fine level. A row names a fine domain
  where its coarse field has fine children; the imprint lands on it, a little bleeds to its upstream coarse field (LI.30), none to
  neighbours, and a coarse level is the re-saturated sum of its children and its own imprints (luminosities add, the tone map
  applies once), so a field holds a fine imprint whole, once. Fine domains are placed once inside their main parent's arc in outer
  rings and no coarse arc moves. The tone constant is re-derived on the coarse aggregate (0.15862, LI.39 rule unchanged). DESIGN.
- **LI.52** (2026-11-25) Detail follows resolution. At any view, enough basemap detail loads for the colouring to be
  full detail at that pixel resolution: a 200 by 200 disc loads simpler than a 4k by 4k one; zooming keeps adding
  detail as available and required, down to all that exists. Online and offline versions, each self-contained at a
  raster and a vector level, both recalibrating to new basemaps as released. Mechanism (lead proposal): a tiled vector
  basemap (map-tile pyramid; MVT/PMTiles candidate) carrying domain ids only, coloured from a per-entity levels file
  joined at view time; a slice too narrow to show at the current resolution is drawn as its parent, whose level already
  aggregates it (LI.51). DESIGN, PLAN.
- **LI.53** (2026-11-25; amends LI.52) Raster covers only 1x to 4x zoom; beyond that a viewer is looking for something
  in particular, which the vector version serves, with selection and search of specific items. The viewer is treated as
  a map: its experience and features follow map conventions (search and fly-to, selection with an information panel,
  labels by zoom, layer toggles per channel, legend, zoom and position indicator, linkable views). DESIGN, PLAN.
- **LI.54** (2026-11-25; amends LI.35, LI.34) Before v1.0 every coarse field has fine domains, harm included (no
  field is held at coarse level), and the reputation version with negative records exists alongside the
  predicted/measured one. DESIGN, PLAN.
- **LI.35** (2026-11-20) The negative channel comes later; the contract carries sign, tiers and revocation from v0.
  DESIGN.
- **LI.83** (2026-12-04; author, reinforces LI.21, LI.37) Dual-domain imprinting for learning: learning about a subject leaves
  imprints in both the Learning domain (`rel = "form"`) and the subject domain (`rel = "content"`), e.g. learning about physics
  imprints both Learning and Physics. DESIGN, PLAN, `levels.py`, `generators/`, `playground.py`.
- **LI.85** (2026-12-04; author, extends LI.52, LI.53) Viewer and Playground visuals and event inspection: (1) eliminate
  double lines at MVT tile-clipping boundaries inside domain sectors; (2) every sample event displays a human-readable
  plaintext line, and clicking an event in the right-hand inspector expands to show its full details; (3) support softer domain
  edges (subtle edge blur) for visual continuity; (4) domain borders stay off at rest and appear only on hover or selection
  (with an optional off-by-default toggle for the full basemap grid); (5) paint the viewport exterior outside the circular
  disc dark grey (`#333`) so the disc rim is clearly legible without permanent borders. DESIGN, PLAN, `playground.py`.
- **LI.89** (2026-12-04; author, amends LI.36, LI.51, LI.81, LI.82, LI.85) Event-as-point-set fuzzy-dot rendering and
  closest-event hit highlighting: an event record does not light up whole domain wedges; instead it finds its position(s)
  `(r, θ)` inside its member domain areas from positioning estimates (`LI.87` composite radial depth + domain profile/angular
  footprint) and is represented as a set of points rendered as soft fuzzy dots (additive glows on black), with subtle bleed
  reaching out slightly to parent domains (`LI.30`, `LI.51`). Hit calculation (hover and click) highlights the closest event
  point and inspects that event (falling back to domain inspection only where no event point is near). DESIGN, PLAN,
  `levels.py`, `playground.py`.

### Relations
- **LI.40** (2026-11-23) Responsibility follows freedom at the moment of producing the outcome; the outcome is
  recorded as it is; the volition record is the option set (alternatives and their harm); self-defence judged by the
  ways of defence available. RELATIONS. Lead's reading, pending confirmation: beneficiaries who only receive carry
  no responsibility.
- **LI.41** (2026-11-23) Production is required whenever contribution is above 0 (produced) or the participant
  receives the output (consumed); a vote produces. RELATIONS.
- **LI.42** (2026-11-23) Relation metadata: each property needs a consumer; proposed set in `RELATIONS.md`
  ("Relation metadata"), adopted with this ruling as the basis for the contract update.

### Synthetic generator
- **LI.50** (2026-11-25; lead proposal adopted under the author's go-ahead "keep going" of 2026-11-25, not a direct author ruling) The generator's self-estimates follow the self-assessment literature, as world parameters with
  ranges and sources in `lifeimage/generators/params.py`, never tuned to make a battery pass: bias is domain-specific
  (larger over-estimation where skill is low and feedback sparse, little where feedback is frequent, a
  better-than-average shift, under-estimation among the highly skilled), replacing a uniform small error. PLAN.

## Governed thresholds proposed (not rulings)

- **GT.1** Responsibility with no recorded option set: 0.5; with options, 0.1 (no less harmful alternative) to 1 (a
  harmless one existed). `lifeimage/governed.py`; each use of the default logged.
- **GT.2** (LI.67, proposed) Quality floor of the ranked stopping rule for event memberships: fit score 4 of 10 (`membership.fit_floor`), and the least
  Jaccard agreement of two variants' domain lists for a merged membership to stand unescalated, 0.5 (`membership.agree_floor`). Both are
  assumptions until the control battery (`data/gold/membership_wide_predictions.md`) is judged; prompts `membership.v3`, `extract.v2`.

## Candidate backpropagations to Benefuture

Each moves to `docs/BACKPROPAGATION.md` when confirmed by the work or the author.

- **BP.1** Domain versioning: rules to split, merge and retire domains, with reputation split by weights
  (parallel to identity Fork and Merge, L123–L124). PLAN item 1.
- **BP.2** Declared seeds against `!declared` (L22): seeding from editorial taxonomies stays score-only until relearnt
  from co-occurrence. PLAN item 2.
- **BP.3** A specificity and difficulty ordinal for domains (novelty L159, accolades L122, predictability). PLAN 3.
- **BP.4** Bootstrap from today's records: evidence tiers as truth levels for the score-only start. PLAN 4.
- **BP.5** Real overlap weights to replace M3c's synthetic bootstrap network. PLAN 5.
- **BP.6** Disclosure levels make L133's query types concrete. PLAN 6.
- **BP.7** The task pipeline as Benefuture's metric-model process applied to itself. PLAN 7.
- **BP.8** Domain profiles as sparse simplex vectors; L101's no-transfer rule should cover similarity. PLAN 8.
- **BP.9** The graph as memory (L22 `Rel ← Mem`) made operational. PLAN 9.
- **BP.10** One substrate for behaviour: gaps in the graph are unpriceable behaviour. PLAN 10.
- **BP.11** Two relation vocabularies in Lean (`RelationshipType`, `RelationType` 8.156) to reconcile. PLAN 11.
- **BP.12** 8.156's "communicative" behaves as a form, not a relation type. RELATIONS.
- **BP.13** An event↔event layer (part_of, causes, re_description, concurrent), native to transaction-log chains
  (L95). RELATIONS.
- **BP.14** Value routing is additive (conservation); culpability is not (degree of responsibility). RELATIONS.
- **BP.15** Outcome measured against the predicted counterfactual credits prevention. RELATIONS.
- **BP.16** L96 `Responsibility(Informed, Counterfactual, Severity, Duty)` needs a freedom term (alternatives
  available), from LI.40. RELATIONS.

### Eventgen increment 3 findings (proposals, for the author's review; not rulings)
- **P.EG3.1** Time-use and labour-force sources disagree where a person's day at work is concerned: India's 2019 time-use survey reports more men aged 15-29 working on a diary day than the
  ILO modelled labour-force curve has employed (any work activity counts in a diary, a week's reference in a labour-force survey). The generator ties diary work to the career and caps it at the
  share employed, recorded as degraded; a cross-source reconciliation (own-account and unpaid family work) belongs in `docs/CALIBRATION`-style notes for the event sources.
- **P.EG3.2** No retrievable source gives the share of first births before first marriage (OECD SF2.4 and DHS STATcompiler returned no usable indicator; Eurostat `demo_fagec` gives births
  by the mother's legal marital status). The assumed target was removed; the sourced births-outside-marriage share replaces it and calibrates the relative hazard of unmarried women
  per region. Candidate for a later increment: DHS marital-status and birth-history aggregates when reachable.
- **P.EG3.3** A single normal marriage-age spread cannot give both the singulate mean age and the share married by 18 (India: 16.8% against 22.3%); the early-component mixture solved
  from the stratum's own share fixes it (22.8%). Candidate home: RELATIONS (event model notes) and the corpus's marriage-age statistics.
- **P.EG3.4** Field pairs co-occur inside one event only (2.1% of the 30381 pairs at 2000 x 3): LI.60's co-membership overlap list will be sparse for most pairs. Composite events
  (a trip that includes shopping and a meal; a workday with its commute, already linked part_of) and life-level co-membership (fields touched in the same person-year) are candidates.

### LI.130 in-field pool from international classifications (proposal, not a ruling)
- **P.LI130.5** The in-field candidate pool of the seven LI.130/LI.131 fields ran dry in refinement wave 2 (138 eligible; academia 3, early childhood 2). `tools/build_standard_candidates.py` adds a sourced pool,
  `data/library/li130/standard_candidates.jsonl`, from ISCED 2011 (levels, programme categories, early childhood level 0 criteria), ISCED-F 2013 detailed fields, ISCO-08 unit groups, COFOG groups, the OECD FORD
  (Frascati 2015, Table 2.2), the UNESCO Framework for Cultural Statistics 2009 and the System of Health Accounts 2011 functions (ICHA-HC). Each row carries its standard, code, edition and the URL fetched
  (`standard_sources.json` holds status, SHA-256 and the phrases that confirmed each source); an exact label match with an existing card is dropped, a close one is kept with `near_existing` as an alias candidate for the
  runner to rule on. The ICD/ICHI route for health was not used: SHA 2011 was fetchable. The wave 2 builder takes the pool as a source (`standard`); wave 1 selection is unchanged.

### LI.140 Source-first growth from the cached tables (proposal, not a ruling)
- **P.LI140.1** The domain-first path sourced 8 of 103 candidate events; the bank's earlier entries came largely table-first. `tools/build_source_first_plan.py` plans 51 official tables, `tools/fetch_source_tables.py` caches them, and `lifeimage/source_first.py` audits every indicator class against the bank and pending candidates: 1029 classes, 89 used, 13 held back (whole tables whose bank mention names no class: `hlth_ehis_al1e`, `isoc_ci_ac_i`), 598 excluded with a stated reason, 329 unused and usable (301 in the seven LI.130/131 fields). Predicted 180 usable (65% interval 110-260); found 329, so the prediction was low. Caveat: three education tables give near-sibling classes (enrolled, graduated, doctoral per field), 174 of the 329.
- **P.LI140.2** Each usable class becomes one spec (share recomputed by code from its cube, LI.137; domains by label overlap, governed `source_first.min_domain_overlap`; floor `source_first.min_share`). A new kind `source_statement.v1` has a runner draft one plain statement per class, never shown a rate, url or domain. Pilot of 10 for lead review (LI.97), then 100, then 500. Introduced mechanism, candidate for removal if hand-written action hints prove enough.
- **P.LI140.3** Arithmetic: 329 x 0.61 (stage 6 admission) = about 201 new entries; bank 196 + 201 = about 397; 500 is not reachable on these Eurostat tables alone (gap about 103). More needs: adapters for World Bank indicators, UNESCO UIS, WHO GHO, OECD and ILO (all reachable), more Eurostat families, and the sourced stage 7 events.
- **P.LI140.4** Finding needing a ruling: bank entries `li119.r1.10` and `li119.r2.08` cite `ilc_scp03` AC523A/AC522A for 2022, but the cached EU-27 cube holds values for 2015 only, with codes AC523H and AC522A; AC523H = 40.9 matches r1.10's figure (year and code mislabelled), AC522A = 40.7 differs from r2.08's 42.8. Correct the notes or drop the entries.
- **P.LI140.5** Population groups 16+ and 16-74 use 0.8 of the Y15-19 group for age 16 (stated in the denominator text); approximation, to be replaced by a single-age table if one is cached.
- **P.LI140.6** [P] (2026-12-13; lead, closes the depth gap of the sf1 round) Source-first events carried a sourced share and no frequency or duration, so the 80 events that passed rarity were held `depth: not drawable` and sf1 admitted 0 of 329. Parsimony first: `lifeimage/sf_depth.py` reads only what a class's own wording fixes (an interval: daily, every month, at least once a week, within the last year; a stated count: 10 books or more, 5 to 9 books; a stated length: at least 30 minutes a day), each figure at governed `source_first.depth.exact_confidence` (0.75) or `bound_confidence` (0.7) with a basis line quoting the words; no table's reference period is assumed. Everything else goes to a new runner kind `source_depth.v1` (statement in; frequency per/typical and duration value/unit out, each with a confidence capped by `source_depth.runner_cap` 0.8 and a words-only basis, or `no_basis`; code validates enumerations, bounds, that frequency x duration fits its period, and that code's frequency is never restated; a check variant must agree within `source_depth.agree_factor` x2, the lower confidence wins). Both reach `final_match` as notes (`enrich`, applied in `stage_report` after the match, so no matcher input or hash changes), where the existing `fill_depth` reads them under the depth gate `bank.gate.depth`. Measured: of the 80 held, the wording fixes a frequency for 23 and a duration for 1 (walking or cycling at least 30 minutes a day), so code alone makes 1 drawable; the length of an occurrence is almost never in an official table's wording, so duration is the runner's. Gaming: a runner inflating confidence (capped, gated, min over variants), an impossible figure (fit check), a statistic or source smuggled into the basis (linted), a confident guess dressed as a source (no source field exists; the figure's origin is `runner` or `wording`), over-reading wording (each rule names its words; a count class such as "less than 5 books" has no window frequency). Introduced mechanism, candidate for removal if runner depth is later sourced elsewhere (time-use tables for duration). Pilot: `source_depth.v1.sd1.pilot10[.check]` (LI.97), 10 tasks, one per table first.
- **P.LI140.7** [P] (2026-12-13; lead, extends P.LI140.6 after the sd1 pilot) Depth v2: runner depth confidence from calibration, not self-report. Predictions stated before building (sharp claims, confidences committed, LI.124): (1) honest back-test size: bank entries with sourced depth 0 usable (one entry mentions depth and says its bases describe another activity), duration truth from the cached-by-fetch Eurostat HETUS participation time for the 17 time-use classes (17 cases, 80% interval 14-17, confidence 0.7) and frequency truth where the wording fixes it exactly outside time use (about 7, interval 5-9, confidence 0.7): about 24 truth cards, below the 30 asked, confidence 0.8 that fewer than 30 exist. (2) Of the 80 depth-held sf1 events, if runners answer like the pilot (agreement within x2 in 8 of 8 pairs): the runner's frequency for the 58 cannot be calibrated (about 7 frequency cases, under the minimum), so they stay held; the 22 whose frequency the wording fixes need a calibrated duration: P(duration calibration reaches P(within x4) >= 0.8 on about 17 cases from time use) = 0.5, and then 17 to 19 of the 22 pass; so the expected count is about 9, with 0.5 on 0 and 0.5 on 15 to 20. Actuals are appended below when measurable.
  Built and measured (P.LI140.7, same day). (A) `schemas/answer.schema.json` allows null `frequency`/`duration` for task type `source_depth` only (other kinds still reject null); red test first. (B) `prompts/source_depth.v2.md` (v1 unchanged): frequency also for things that happen to a person (an accident, an illness, a one-off occasion; once in a life is `lifetime` 1), a lasting state by its onset event and its duration only where the statement gives the time lived with it, else null; the no-digits basis rule, the 0.8 cap and the known-frequency rule stay. (C) `lifeimage/sf_depth_calibration.py`: confidence is computed from a back-test, never the runner's. Truth: HETUS participation time (`tus_00age`, PTP_TIME, median of 18 countries, round 2010, fetched by `tools/fetch_hetus.py --time`) for 16 usable time-use events (30 to 441 minutes; a 17th is excluded, its statement states the length), and exactly-worded frequencies outside time use (1 usable of 5; 4 statements state the interval and are excluded loudly); 8 lower-bound frequency cases are a consistency check only; bank entries with sourced depth 0 (the bank's depth is a stated estimate). A back-test of 25 events, not 30 (cards: statement, focus, known frequency as production; a frequency case hides the interval). Code computes P(within x2) and P(within x4) with Wilson intervals, the one-sided claim for x2, a leave-one-out constant-guess baseline (the constant about one hour scores 10/16 within x2 and 13/16 within x4 on these truths, so a runner must beat it), and the covered range (15 to 882 minutes with margin x2). Calibrated means at least `source_depth.calibration.min_n` 15 scored cases (a figure at runner confidence at least `source_depth.min_runner_confidence` 0.3; cases where the check variant disagrees stay in the hit rate, production drops them, so the claim is conservative) and P(within x2) above the baseline's. A calibrated figure gets tier `approximated` and `confidence` = P(within x4); the gate is `bank.gate.depth_approx` 0.8 (lead reading by analogy to LI.141 (b): P(within x4) >= 0.8, as that back-test's 26/31 point estimate was read, with the Wilson interval reported), applied in `final_match.build_record`; the tier shows in the entry's provenance notes line. Until a field is calibrated (or when an estimate lies outside the covered range) the runner's confidence is capped at `source_depth.uncalibrated_cap` 0.6, under every gate, and a DEGRADED warning names it. Frequency stays uncalibrated for now: one exact case. (D) Built, not run: `source_depth.v2.sd2.pilot10[.check]` (10 held events none in the v1 pilot, 7 needing a runner frequency, 3 with known frequency) and `source_depth.v2.bt1.part{1,2}[.check]` (13 + 12 cards, manifest role `backtest`, answers never feed an event's depth); `python3 tools/source_depth.py --calibrate` scores the back-test answers once they exist. Gaming guards: a constant or typical-figure runner (baseline skill test; covered range; abstentions and disagreements reported, counted as no hit), a runner reading the figure off the statement (leaking statements excluded, loudly), a runner confident above its worth (capped, and replaced by the measured claim), a long-tail event estimated as typical (outside the covered range: held), a bound class passed off as truth (bounds never enter a hit rate), back-test answers leaking into events (manifest role). Actuals against the predictions: back-test size 25 (predicted about 24, interval for the pieces: 16 duration against 14-17 predicted, 1 frequency against 5-9: low; the exactly-worded frequency statements mostly state their own interval). Pass count of the 80 is not measurable until the back-test runs; the structural bounds are that no frequency can pass by a runner (one exact case, so it is uncalibrated), so at most 23 of the 80 (the 22 whose wording fixes the frequency, plus the one already drawable) can pass; of the 8 pilot pairs that agreed, 6 durations lie inside the covered range (two, a two-day absence and a ten-minute item, do not), so with the pilot's agreement (8/8) and range hit rate (6/8) a calibrated duration admits about 16 of the 22, and P(the calibration reaches the gate) stays 0.5. Findings: (1) the HETUS-class events themselves (17) have a sourced duration (the participating-day time) and a sourced frequency (once a day on a diary day): reading those into their notes directly outranks any estimate, and would also make them drawable; proposed, not built (introduced mechanism). (2) Frequency truth needs statements that do not state the interval: a rewrite round (LI.127 style) of the exactly-worded classes with the interval removed would give the back-test 5 or more frequency cases; proposed. (3) A `depth_tier` row field (as `rarity_tier`) would show approximated depth in the bank row; held to avoid colliding with the rarity gate work (wip/li141-gates), the notes line carries it for now.
- **P.LI140.8** [P] (2026-12-13; lead task, extends P.LI140.6-7: sources over estimates) Sourced depth from HETUS time use: the runner classifies, code reads the figure. (1) Confound checked first, on the 16 duration back-test cases (`data/batches/library/source_depth.v2.bt1.*`): HETUS PTP_TIME is minutes per diary day among the people who did the activity that day, a sum of the day's episodes. If that were the failure, runners (who answer one occurrence) would sit BELOW the truth; they sit above it in 12 of 16 (3 below, 1 equal), median x1.83 over, rank correlation with the truth 0.08, within x2 7/16 (leaf activities only, 13 cases: 6/13; within x4 10/13). So the sum-of-episodes reading does not explain the failure. What does: the cards narrate one specific, often long occurrence (an afternoon, an evening) while the truth is the class's participating-day average, and 3 of the 16 classes are aggregates (all leisure 325 min against a choir rehearsal, employment with travel 438 min against a commute) where no occurrence matches the class; the runners show no rank skill at the class average either. Verdict: mostly the measure (class day-time against a narrated occurrence), not only the runners; the figure that suits the bank's entry is exactly the class's day-time, which is sourced, not estimated. No per-episode figure exists: the dataset `tus_00age` offers three units only (PTP_RT, PTP_TIME, TIME_SP = their product; checked against the live API), so per-day time is the finest sourced duration. (2) Built (`lifeimage/sf_hetus.py`, `prompts/hetus_match.v1.md`, `tools/hetus_match.py`, schema keys `activity` and `fit`): task kind `hetus_match` (statement and focus in; one activity code of the cube's 44 specific activities (aggregates and catch-alls are never offered), or none, a fit `exact` or `broader`, a reason in words; no figure and no confidence by the runner; the check variant must name the same code, else no figure, and the weaker fit wins). Code reads the median over countries (2010, age and sex total) of minutes per participating diary day as the duration and the share doing it on a diary day as a daily frequency (only where the class wording fixes none: the wording stays first); every basis says per diary day, not per occurrence. Confidence by fit (LI.141(a) by analogy, governed): `source_depth.hetus.fit.exact` 0.8 (specific activity, survey median over countries), `source_depth.hetus.fit.proxy` 0.65 (broader), under the depth gate 0.7, so a proxy is held. Aggregates and catch-alls (`BROAD`) are never offered to the runner and are proxies by code where a table-first class is one. Table-first HETUS classes need no runner: their own activity is read (14 of the 17 are specific and drawable, 3 are aggregates and stay held). (3) Measured, against predictions stated before building: table-first events admitted 14 of 17 (predicted 14, interval 13-15, confidence 0.7: held); held-for-depth events 290 to 276. The pilot `hetus_match.v1.hm1.pilot10[.check]` (10 depth-held source-first events, one per table, 7 plausible-match tables then 3 expected non-matches as controls) is built, not run (LI.97). Lead reading of how many held events have an evidently matching activity: of the 290 now held (the 80 of P.LI140.6 grew to 290 after the LI.141/142 gates), about 54 (interval 40-70, confidence 0.5) have one, of which about 40 at an exact fit: the 17 table-first, the 17 occupation events (a work shift, the job activity, exact class with a population that differs), about 6 physical-activity and artistic events (sports, walking, hobbies), 3 book-reading classes, 9 public-website classes (computing, a proxy), 1 informal care; none of the 171 education events (a graduation or an enrolment is a status, not time use) nor the health-service visits (the catch-all personal-care class is a proxy). Predicted drawable after a full match stage: about 30 of the 290 (interval 20-45, confidence 0.5). (4) Gaming: picking a broad activity to get any figure (aggregates and catch-alls are proxies by code; the runner can only downgrade; a proxy is under the gate); a per-day sum standing in for an occurrence (every basis says per diary day, not per occurrence; the figure is a day's total, and an occurrence is never claimed); a runner choosing the activity by the figure it wants (it is never shown a figure or a rate; the prompt is codes and labels); a smuggled number in the reason (rejected); a code off the list, the total or an unspecified-time code (rejected); disagreeing check variant (no figure); a matched event whose class wording fixes a frequency keeps the wording's. Findings not built: (a) for the HETUS table-first classes the wording rule reads `on an average day` as once a day at 0.75, whereas the sourced participation rate says otherwise (e.g. cleaning the dwelling is done by 37% of people on a diary day); the sourced rate would be the better frequency there, and the wording rule should not read a share-of-people-on-a-day table as a count per day (proposal; needs a ruling because it changes `code_depth`). (b) A participation rate is the share of people on a day, not the frequency among those who do the thing, so a daily frequency from it understates for habitual participants; an upward bias to be calibrated if a per-person source is found (the Eurostat tables hold none). (c) The event statements were written to narrate a specific long occurrence, so the figure the bank draws is the class's day-time rather than the narrated one; if the narrated length matters, statements and figures are two different things.
- **P.LI140.9** [P] (2026-12-13; lead task, extends P.LI140.6-8: standards over estimates) Sourced depth for the education events. (1) Counts: of the 276 events held `depth: not drawable`, 181 are education: 76 completing a tertiary programme in a field (`educ_uoe_grad02_ed58`, levels 5-8 together), 20 completing a doctorate (`educ_uoe_grad02_ed8`), 75 being enrolled in a tertiary programme in a field (`educ_uoe_enrt03`) = the 171 of the task; and 5 children enrolled in early childhood education by age (`educ_uoe_enrp02`) and 5 teaching posts by level (`educ_uoe_perp01`), which name no programme. No held event is an adult-education-survey class (participation, hours), so no reference period needs reading yet. (2) Sources, by code, cached with url, retrieval date, table and dimensions (`tools/fetch_edu_depth.py`, `data/library/sources/README.md`): Eurostat enrolled and graduates by ISCED level and field (EU-27, 2024) and by country (field total); the European Commission's ECTS page paragraph (60 credits a year; short-cycle 90-120, bachelor's 180 or 240, master's 90 or 120 credits; the page gives none for the doctorate); UNESCO UIS theoretical duration for levels 0 to 4 (national values; it has no indicator for tertiary levels); Eurostat `trng_aes_151` instruction hours (cached for the participation classes to come). Not reachable: the ISCED 2011 text (UIS 404, UNESDOC 403 behind a challenge); Eurostat's own glossary and metadata give no programme durations. So the doctoral duration is derived, never typed. (3) Mapping (`lifeimage/sf_edu.py`): a class that names its levels is read by code, no runner: duration = the mean nominal duration of the levels weighted by that field's graduates (a completion) or enrolled students (an enrolment) at each level, from the same year's tables (the level mix is sourced and exact for the class; stale-year classes are held); levels 5 to 7 are the midpoints of the ECTS ranges over 60 credits (within x1.17 of either end); the doctoral level is derived: enrolled / graduates of the level (stock over flow = time spent per graduate), divided by the bias that ratio shows at levels 5 to 7 over their nominal duration (x1.4 to x1.9, since it counts dropouts and part-timers). Back-test of the derivation: every reporting country and level of 5 to 7 (97 cases), each country's ratio over the bias of the other two levels against the standard: P(within x2) 0.92 (Wilson 0.85-0.96), within x4 0.99, median error x1.27. The doctorate itself cannot be tested, so the claim pays a governed band `source_depth.edu.doctoral_bias_band` x2 for the assumption that its bias equals levels 5 to 7: confidence P(within x4) = back-test P(within x2) = 0.918, tier `approximated`, gate `bank.gate.depth_approx` 0.8; a mixed class stays `sourced` at 0.8 (`source_depth.edu.fit.exact`, LI.141(a) by analogy) while the derived doctoral share of its weight is at most `source_depth.edu.max_approx_share` 0.2 (LI.141(c) by analogy: 0.8 + 0.2 x 4 = 1.6 inside x2), else `approximated` at 0.918. A thin doctoral cell (under `source_depth.edu.min_graduates` 50) falls back to the all-field ratio, said in the derivation. Frequency is lifetime 1 by the event's nature (a completion or an enrolment in a programme happens once in a life; two awards count twice), at `source_first.depth.exact_confidence` 0.75, tier `nature`. DEVIATION from the task's wording: for an enrolment stock the task said `per year 1`; a duration of 3.5 years once a year fails the fit check every other depth path applies (frequency x duration inside its period), so an enrolment is lifetime 1 with the programme's nominal duration; one governed rule (`_frequency`) if the lead rules otherwise. A class that names no level (children by age, teachers by level) goes to a runner kind `edu_level_match` (`prompts/edu_level_match.v1.md`, schema key `level`): the runner picks ED0-ED8 or none with a fit and states no figure; code reads the level's duration (UIS median over the 27 for 0-4, ECTS for 5-7, derived for 8); the check variant must name the same level, the weaker fit wins, a proxy (0.65, `source_depth.edu.fit.proxy`) is under the gate. Pilot `edu_level_match.v1.el1.pilot10[.check]` (5 early childhood enrolment classes, 5 teacher classes as negative controls) is built, not run (LI.97). (4) Predictions stated before building (confidence 0.6): of the 171 about 135 drawable from code alone (interval 110-151), the doctoral 20 and some mixed classes expected held for want of a calibrated derivation; the 10 runner classes 0. Actual, from a scratch rebuild (`tools/final_match_ingest.py --all --write` in a scratch bank, no bank output committed): 171 of 171 depth-complete and admitted (0 held for depth; the prediction was low because the 97-case country back-test, which I had not planned, clears the approximated gate: the doctoral 20 are admitted at 0.918, the 151 mixed-level classes at 0.8: each has a doctoral share under 0.2, so the derived rule for a large doctoral share never fired); the 10 runner classes stay held (needs the pilot). The README of sources and the governed list carry the thresholds. (5) Gaming and guards: picking a longer programme to inflate depth (the level is the class's own for the 171; weights are the table's counts, never chosen; a runner may only name a level from the list, never sees a figure, is checked by an independent variant that must name the same level, and a `broader` fit is a proxy under the gate; the derivation's band is governed, not tuned to a class); an attempt or a stock treated as a completion (a completion class is a graduates table and weights by graduates, an enrolment class by enrolled students, each basis names which, an enrolment is a status over the programme's nominal length and never completed years; a class from another year than the cached weights is held); a derived figure dressed as a standard (tier `approximated`, `derived`, the derivation and its assumption in `duration_derivation` and the entry's notes line); the nominal duration read as observed time (every basis says nominal; observed enrolled-years per graduate run x1.4 to x1.9 above it); a basis over the matcher's 300 characters (the class is held, loudly, rather than shortened silently). (6) Findings, not built: (a) a doctoral duration standard (ISCED 2011 text, or a UIS doctoral indicator) would replace the derivation; the assumption is the weakest link and untestable here; (b) the education events' statements narrate a graduation day while the figure is the programme's length: the same measure question as P.LI140.8 (c); (c) `trng_aes_151` gives hours per participant in the survey year for formal and non-formal learning (a sourced duration for AES classes when they enter the plan; the reference period of each participation class, last 12 months or four weeks, is in the table's own title and read by code when those classes arrive). Introduced mechanism (candidate for removal if a duration standard is sourced): the derived doctoral level and the weights; parsimony check: no native mechanism covers the case (the bank's depth has no sourced standard field).
