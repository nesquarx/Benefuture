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
- **LI.91** (2026-12-05; author, extends LI.20, LI.71, LI.76, LI.84, LI.90) Domains need a practicality and depth screen. The current
  fine domains mix things done, things happening, things that are only categories, and items that belong several levels down placed as
  big ones (e.g. one hyper-specific cancer type under medicine; one Korean first-birthday celebration, `f.doljanchi`). The calibration
  and rarity rulings (LI.76 world repetition, LI.87, LI.90) are not being applied correctly to domains. PLAN, `data/fine/`.
- **LI.92** (2026-12-05; author, reinforces LI.67, LI.78) Event statements are produced first and extracted after; a statement is never
  written to fit an expected extraction. A generator may be given areas to cover, never how to cover them. The common-sense bar must
  hold: a planner produces a birthday celebration; someone celebrating their own birthday is its subject and gains only some
  experience of being celebrated, not of producing a birthday (likewise cooking and similar samples). PLAN, `eventgen/`, `prompts/`.
- **LI.93** (2026-12-05; author, extends LI.31, LI.32, LI.73) Event relationships need to be better. Badly named or structured domains
  hurt relationships, especially skill (competence) and impact: people taking courses currently show impact in teaching categories,
  which they do not have. Fitness is relatively good; childhood and teenage life is far too sparse. PLAN, `levels.py`, `eventgen/`.
- **LI.94** (2026-12-05; author, answers LI.91, refines LI.20) A domain is a field an event can relate to; the domains of interest for
  Life Image are fields in which one can gain meaningful skills or produce meaningful impact. DESIGN, PLAN, `data/fine/`.
- **LI.95** (2026-12-05; author, answers LI.91, with LI.90) Prevalence or rarity sets radius more than hierarchy depth; a domain's place
  in the hierarchy generally follows who engages with it or who is affected by it (as in Benefuture). DESIGN, PLAN.
- **LI.96** (2026-12-05; author, answers LI.92) Improve or drop the current event generator: build a large library of event types with
  metadata and structural placeholders, plus the things that can fill the placeholders; alternatives and improvements are welcome.
  PLAN, `eventgen/`.
- **LI.97** (2026-12-05; author, answers LI.96) Event sources: the event-type library with a statement writer (A) together with real
  statements (C) as the primary sources; free writing from area hints (B) fills the gaps that remain. Subagent runs are really tiny,
  task-controlled and always Haiku, and scale in stages: about 10 first, then 100 more, then 500 more, and so on. PLAN, CLAUDE.md
  (Life Image), `prompts/`.
- **LI.98** (2026-12-05; author, approves the lead's proposal after the w02 agency check, extends LI.92-93) The extractor is told whose record a
  statement belongs to (its focus: the narrator or a named person; a record's owner is itself a recorded fact, so outputs-only holds) and gives an
  agency for every participant, not one per statement. The library's role agencies are reviewed under tightened definitions (a spectator takes
  part; whoever gives, hires or advises produces). The writer keeps the record's owner as the grammatical focus of the statement. The change is
  re-measured on the same statements. `prompts/blind.*`, `prompts/statement.*`, `data/library/`.
- **LI.99** (2026-12-05; author, rules on the lead's question after the LI.98 re-measure, amends LI.92-93's producer definition) Any made thing
  counts as production: a child painting in an art lesson, a teenager writing travel notes for fun and a pupil doing homework produce. Reach is
  impact: who a product reaches, not whether it was made for others, sets its impact (a work kept to oneself produces with little or no reach).
  The producer is no longer defined as making for others or the world. `prompts/blind.*`, `prompts/role_review.*`, `lifeimage/review.py`.
- **LI.100** (2026-12-05; author, narrows LI.90) Radial calibration anchors: what everyone of every age does all the time sits at the centre
  (`r = 0`); the average baby's events at `0.05r`, the average adolescent's at `0.1r`, the average teenager's at `0.25r`; the average adult's
  between `0.3r` and `0.7r`; the exceptional from the top 1% at `0.75r` out to the truly unique at the edge (`1.0r`), on a log scale.
  Confirmed by the author the same day: adolescent means the school-age child (about 3 to 12; baby 0 to 2, teenager 13 to 19); within the adult
  band radius follows log prevalence among adults, from nearly all adults at `0.3r` to about 5% at `0.7r`, then 5% to 1% bridges `0.7r` to
  `0.75r` with no jump. Exceptional band (lead's formula, consistent with the ruling): `r = 0.75 + 0.25 * log(0.01 / p) / log(0.01 * N_world)`
  for prevalence `p <= 0.01` (1 in 10^4 at about 0.81, 1 in 10^6 at about 0.87, the one person in the world at 1.0). `governed.py` (`radius.*`),
  `depth.py`, DESIGN.
- **LI.101** (2026-12-05; author, extends LI.76, LI.96, LI.100) Prevalence baselines are part of the event bank's metadata: each event type
  carries how many people do it and how often, with its source and confidence, so radius (LI.100) follows from the bank, not from the
  extractor alone. Once the extractors are more reliable, a reference extraction bank is built: deterministic algorithms extract the standard
  matches from it, and only exceptions and contested extractions go to the neural extractors, whose settled answers grow the bank.
  `data/library/`, `lifeimage/library.py`, `depth.py`, PLAN.
- **LI.102** (2026-12-05; author, with LI.101) Standardized academic and professional credentials and scorecards (qualifications, licences,
  certifications, standardized test scores) are a reliable source for the deterministic bank: they are matched deterministically rather than
  read by the neural extractors. `data/library/`, credentials, PLAN.
- **LI.103** (2026-12-06; author, refines LI.100) The centre is for what people do from birth at every age; chatting is not done before age 2 to 3,
  so it is not near the centre. Lead's reading: an act that becomes near-universal only from a later stage sits by that onset stage's anchor
  (chatting, universal from early childhood, by the child anchor), not at `r = 0`. `data/library/sources/hetus_map.json` (`type_cohort`), `depth.py`.
- **LI.104** (2026-12-06; author, refines LI.99) A contribution inside a larger production is participation: a classmate asking one question
  during another pupil's presentation participates in it. And an individual production can itself be participation in a larger context.
  Lead's reading [P]: agency is relative to the event the record is about. The same made thing is a producer act when the record is about
  that thing (my section of the report), and participation when the record is about the larger production it serves (the group's report,
  the presentation, the match). The extractor and the judge read agency at the scale of the event the statement records. ~~A statement that
  records both yields two events.~~ (withdrawn by LI.105) `prompts/blind.v11.md`, `prompts/agency_judge.v2.md`, `data/library/statements/w02_predictions.md` (item 20).
- **LI.105** (2026-12-06; author, refines LI.104) The statement is not split into two events: one event carries both a production and a
  participation relation, with different weights. Examples: someone writing the code of a lunar lander; synthesising a single bond in a new
  protein. Lead's reading [P]: the event records `agency_mix: [{agency, weight, scope}]` (weights sum to 1; scope names what is produced or
  joined: the code, the landing), and `layers.agency` stays the heaviest relation for continuity. Weight (author, same day): the person's
  causal contribution to the event where it is available (as in causal distribution); otherwise the production share, how much of the recorded
  event the person's own made part constitutes. Lead's reading: the fallback is recorded loudly (`weight_basis: causal | production_share`),
  as a coarser substitute, never silently. `prompts/blind.v11.md`, `prompts/agency_judge.v2.md`, `lifeimage/validate.py`.
- **LI.106** (2026-12-06; author, refines LI.101-102) A PhD achievement is its own rarity, but the thesis comes with its own rarity, generally
  far rarer and often near unique. Lead's reading [P]: the credential and the work it certifies are two made things with two prevalences.
  The credential record carries the share holding it (doctorate, OECD 25-64, 1.3%, radius about 0.74); the work (thesis, dissertation,
  a master's thesis, a patent behind a licence) is its own producer event whose rarity is that of its content, estimated per work and near
  unique by default (radius near the edge by the LI.100 exceptional formula), never inherited from the credential's share. The bank records
  which works a credential implies (`implies_work`), so the matcher emits the credential event and leaves the work to extraction.
  `lifeimage/credentials.py`, `data/library/credentials/`, `depth.py`.
- **LI.107** (2026-12-06; author, follows LI.101-102, LI.106) Have the local agent research provisional credential-equivalent rarities, write a
  report with its reasoning, then use those. Lead's reading [P]: where a credential has no sourced holder share (language certificates, bar
  admission, CPA, Gaokao tiers, cloud certifications, maritime licences, a region without its own figure), its rarity is provisional by equivalence:
  map it to an equivalent with a known share (a CEFR level, an ISCED level, a licence category, a profession's head count per population, an
  admission tier) and state the mapping, the arithmetic and the doubts in `lifeImage/data/library/credentials/EQUIVALENCE_REPORT.md`. Bank records
  then carry the provisional share as an estimate (`basis` names the report section, confidence at or under `library.estimate_confidence_cap`),
  replaced by a sourced figure when one is found.
- **LI.108** (2026-12-06; author, extends LI.107) Expand the credential equivalence records to the academic systems of all major and populous
  countries, and to other established awards and scholarships: rarity, generous domain membership suggestions and explanation notes, so the
  set also serves as reference for future fine-tuning. Done fractally incremental. Lead's reading [P]: coarse to fine, each level complete before
  the next deepens it: (1) every country above about 20 million people plus the remaining G20, at the level of its system's main stages and
  exit credentials (mapped to ISCED); (2) within each, the graded or tiered credentials (honours classes, grade bands, selective tracks, top
  institutions' admission); (3) awards and scholarships by reach (national merit scholarships and olympiads; international ones such as Rhodes,
  Fulbright, Chevening, the International Science Olympiads; field prizes up to the Nobel, Fields and Turing); then finer as data allows. Each
  record carries rarity with its arithmetic, generous domain suggestions (every domain the credential plausibly evidences, from the coarse and fine
  vocabularies, each with its LI.37 channel and a one-line reason) and an explanation note in plain words (what it is, who holds it, why this rarity).
  Stages follow LI.97 sizes; each stage is reviewed before the next.
- **LI.109** (2026-12-06; author, refines LI.107-108) The expansion must not get STEM-heavy. Age-specific rarity needs to be translated to global
  rarity via regional age distributions. The notes should cite sources. Lead's reading [P]: (1) coverage is balanced by design across the coarse
  fields (arts, humanities, crafts and trades, care, sport, social and civic, religion, business, as well as science, technology, engineering and
  mathematics), with a per-stage count by field reported and no field above about a quarter of entries; (2) a share within an age cohort is
  converted to a global share as the sum over regions of (cohort share in region x region's population in that age band) / world population,
  with age bands from UN World Population Prospects and the arithmetic shown; both the cohort share and the global share are stored, with the
  age-distribution source; (3) every note names its sources inline (the issuer or statistic, year), matching the entry's URLs. ~~Open: which share
  the radius uses when both exist (lead's default: the cohort share sets the LI.100 stage anchor, the global share decides the exceptional band).~~
  Settled by LI.110.
- **LI.110** (2026-12-06; author, refines LI.100, LI.103, LI.109) Radius is both life stage and rarity. An act advanced for the actor's life stage
  gets extra rarity: a middle-school child publishing a paper in an international journal is rarer than a middle-aged professor doing it. The basic
  skill of breathing sits nearly at the centre (barring only people on life support). Rarity pertains to the equivalence class: a Liechtenstein PhD
  does not become rarer than an Indian PhD through population distribution. Lead's reading [P]: the rarity `p` is the share, among people at the
  actor's own life stage worldwide, who have done an act of the same equivalence class (LI.107); it is computed once per class and stage from
  regional cohort shares weighted by regional age distributions (LI.109), never from the size of the actor's country or region. Regional shares
  are inputs to that global class share, not separate rarities for the radius. The radius then follows LI.100 from that `p` and the stage: a
  near-universal act at the actor's stage sits by the stage anchor (breathing near the centre), and the same act done at an earlier stage, where
  it is rarer, sits further out (stage softened to one privileged factor by LI.111). `depth.py` (`prevalence_radius`), `lifeimage/credentials.py` (`credential_radius_detail`), `data/library/credentials/`.
- **LI.111** (2026-12-06; author, refines LI.110) The life-stage adjustment is soft, not strong; so are regional adjustments. Privileged rarity:
  a pure, unprivileged reading puts an act (publishing a paper) at a single rarity; more context (age group, regional socioeconomics, community and
  birth demographics, known challenges) affects the privileged rarity. Serve both the pure and the best-known privileged score. The same academic
  production from a first-world Ashkenazi man of 30 and from a tribal Santhal woman of 15 changes the privileged rarity landscape; it is always
  relative to much peripheral information, but may be a valuable measure of potential, while the pure score speaks for a neutral outcome relative
  to the known noosphere. Lead's reading [P]: (1) pure rarity is the equivalence class's share of the known population, one number per class
  (LI.110: never by country size), and gives the pure radius by LI.100; (2) privileged rarity starts from the pure share and applies soft,
  bounded factors from known context (life stage, regional socioeconomics, community and demographic base rates of access, known challenges),
  each factor sourced, with its confidence, and the total shift capped by a governed threshold, so context moves the score but never
  dominates it; with no context, privileged equals pure; (3) context enters only as stated by the person or their records (outputs only), never
  inferred from a name or appearance, and group factors are measured base rates of access or attainment, never assumptions about ability;
  (4) both scores are served side by side, the privileged one with its factors listed, so a reader sees what moved it. Supersedes the strong
  stage reading in LI.110 (stage becomes one soft factor). `lifeimage/credentials.py`, `depth.py`, `governed.py`.
- **LI.112** (2026-12-06; author, settles LI.111's softness) Soft enough that underprivileged talents can be highlighted, hard enough that identity
  politics cannot significantly disprivilege a legitimate outcome; a classic Benefuture governed parameter. Lead's reading [P]: the privilege
  adjustment is asymmetric and governed: an upward shift (an outcome achieved against lower measured access) may move the privileged score by up
  to `rarity.privilege.max_log_shift_up` (default 1.0 decade), a downward shift (an outcome achieved with higher measured access) by at most
  `rarity.privilege.max_log_shift_down` (default 0.25 decade), with `rarity.privilege.softness` (0.5) damping both; the pure score is always served
  beside it and never altered, so a legitimate outcome keeps its pure standing whatever the context. All three are governed thresholds: their
  defaults are provisional, to be set by Benefuture's own governance (candidates resolved against predicted outcomes, ruling 8.134), not by Life Image.
- **LI.113** (2026-12-06; author, refines LI.111-112) Do not use decades; use age percentages: a ten-year shift is unimaginable for a 7-year-old
  and inconsequential for a 70-year-old. Lead's reading [P]: the life-stage factor reads the actor's age relative to the typical age of the act
  (the median age at which people do or attain it), as a percentage: doing at 15 what is typical at 30 is doing it at 50% of the typical age, the
  same relative advance as at 35 for something typical at 70. The factor grows with the relative advance, not with years. (Note: the LI.112 caps
  are in powers of ten of rarity, not years of age; they are renamed `max_rarity_factor_up` (x10) and `max_rarity_factor_down` (x1.8) so no
  reader takes them for ages.) Typical ages come from the credential or event record (`typical_age`, with source); a record without one skips the
  stage factor and lists it as unsourced. Author (same day): the median-achievement rule is fine (typical age = median age of attainment).
- **LI.114** (2026-12-07; author, settles three LI.104-105 scale cases) Agreed with the lead's readings: a solo floor routine at a meet is
  `producer` of the routine (heaviest) with `participant` in the meet; chairing a panel and invigilating an exam are `producer` (running a session
  and supervising candidates are services made; "serving on a body" covers sitting in it, not running it). Buying materials for one's own build is
  `participant` (and affected) of the purchase unless the build is mentioned and verified; only then is it read at the build's scale. Purchasing is a
  skill one gets better at, so a purchase may carry a tiny `producer` weight; the lead proposes the weight [P, below]. PROMPTS (blind.v12,
  agency_judge.v3).
  - Lead's proposal [P]: a plain purchase reads `participant` in the exchange with `producer` 0.1 (scope: the choice of what to buy), production
    share basis; the producer weight rises only on stated grounds of skill (compared offers, negotiated, found the scarce part), to at most about
    0.3, on the causal basis when the statement says the choice decided the outcome. The default 0.1 is a governed threshold
    (`agency.purchase.producer_weight`).
  - Author (same day): not precisely beneficiary, it is an exchange, but the purchaser gets what they want, so a little benefit. Settled
    mix for a plain purchase: `participant` 0.8 (the exchange), `producer` 0.1 (the choice), `beneficiary` 0.1 (getting what was wanted).
- **LI.115** (2026-12-07; author, replaces LI.113's slope) Age is a noisy marker of temporal-experience privilege: adjust for it as for any other
  privilege. Lead's reading [P]: the special `age_advance_slope` is retired; the actor's age enters privileged rarity as one more context rate (the
  attainment share at the actor's relative age or life stage, from `share_by_relative_age` or `share_global_by_stage`), through the same
  `softness x log10(rate/p)` rule and the same caps (LI.112), discounted for the marker's noise like any other proxy. Pure rarity is unchanged.
  CREDENTIALS (rarity_scores), governed thresholds.
- **LI.116** (2026-12-07; author) The 20 pre-LI.110 `World` equivalence entries without an `age_source` are backfilled by the local agent, not
  accepted as legacy; until then the ingest keeps them and flags them.
- **LI.117** (2026-12-07; author, sharpens LI.115) Treat age as just another privilege: a 45-year-old non-digital-native's first acquisition of
  programming may well be less privileged than a 13-year-old who has programmed since age 5. Lead's reading [P]: age carries no direction of its
  own; no rule may make an older actor never rarer (or never less rare) than a younger one. The age context reads the attainment rate for people of
  the actor's age and, where sourced, birth cohort (cohort exposure such as digital nativity is part of the age privilege); stated prior experience
  (years since the actor first did it) is temporal-experience privilege and enters the same way. Without a sourced age rate there is no age factor
  (listed unsourced); no assumed age-profile shape substitutes for data. Same softness and caps (LI.112). ACTOR RADIUS, CREDENTIALS.
- **LI.118** (2026-12-08; author) `rarity.privilege.age_marker_reliability` (provisional 0.7): just govern it, with plausible scaling. Lead's
  reading [P]: age is a stronger marker of temporal experience where development dominates and a weaker one in adulthood, so the governed
  reliability scales by life stage: early childhood 0.9, middle childhood 0.85, adolescence 0.75, young adulthood 0.6, adulthood 0.5, older age 0.6
  (age-related change makes it somewhat informative again); a governed table, default by stage, source LI.118, for Benefuture governance to tune.
- **LI.119** (2026-12-08; author) Event-domain expansion loop ("GANesque"), run by the local agent with its lightest model tier ("hydrogen": local
  runs Gemini; our Haiku is its hydrogen): (1) generate events, each with provisional rarity research notes; the notes are hidden from the blind
  extractor but used by the matcher; (2) blind-extract the generated events; (3) see whether new domains arise; (4) find which domains lack events;
  (5) generate events for them; recurse. Alongside, build a deterministic extractor that reports a confidence; below a governed confidence it
  escalates to an LLM extractor, which can later be a symbolic model. DESIGN, PLAN, tools. Lead's notes [P]: the escalation threshold is a governed
  threshold; the deterministic extractor is scored against held-out gold it never reads (gold stays out of its construction), so its confidence is
  calibrated, not asserted; the blind/matcher separation follows the existing runner read restrictions.
  - Author (same day): the final matcher, which creates the bank values, reads the notes. The deterministic matcher does not; it can only match a
    given event with the bank.
- **LI.120** (2026-12-08; author) The bank holds relations with rarity, domain and weights: everything needed to draw onto the map. Lead's reading
  [P]: a bank entry is an event type with, per role, an `agency_mix` (agency, weight, scope, `weight_basis`); domains `{id, channel, weight, reason}`
  at coarse and fine level (angle, colour, spread); rarity (`share_pure`, sourced privileged inputs per LI.111-118, `typical_age`) for the radius;
  frequency and duration for depth; sources, confidence and the final matcher's notes (stored, never shown to either extractor). `event_types_v3`
  lacks the mix, domain weights and rarity fields; the bank schema (v4) adds them. Keep one very small research note, for the whole framework (not per
  entry), on how Life Image pieces can be
  reused for Benefuture (`lifeImage/BF_REUSE.md`).
- **LI.121** (2026-12-08; author) The bank holds no low-confidence entries; a bank refinement mechanism comes later. Lead's reading [P]: a governed
  admission floor (`bank.admit_confidence`, provisional 0.5) on an entry's confidence and on each field's (domain, rarity figure); anything below it,
  or with no stated confidence, goes to a candidates file with its reason and sources, never into the bank. The later refinement mechanism consumes
  the candidates (new evidence, re-extraction, the final matcher) and promotes or retires them. PLAN.
- **LI.122** (2026-12-08; author) Build the bank with the final matcher and grow the domain map. The lead personally looks through the first 100
  bank entries to ensure the direction is correct and to fine-tune, then reviews 50 random samples at 500, 1,000 and onward. PROCESS (CLAUDE.md,
  PLAN). Lead's reading [P]: "onward" is each doubling (2,000, 4,000, ...) unless the author says otherwise; each review records its findings and
  any prompt or threshold changes before the next stage runs.
- **LI.123** (2026-12-08; author) Fine domains first: narrow down as much as possible, then go wider; more than one coarse domain is fine where
  membership is clear. Domains are a network, not a tree: parentage is soft membership (are shrimps a subdomain of fisheries or cooking?), so do not
  go hard on it. Let classification place; reassess parentage from how the bank evolves. The bank captures real-life relationships and is not
  constrained to our version of domains, which grow along with the bank. Lead's reading [P]: the final matcher picks fines first, then coarse
  domains by clear membership (each with a reason), with no parent requirement; each entry records `parent_overlap` (which chosen coarse domains
  are current parents of its fines), and the refinement mechanism re-weights fine-to-coarse membership from bank co-occurrence. FINAL MATCHER, REFINEMENT.
- **LI.124** (2026-12-08; author) Predictions and bank confidences name a sharp claim with a committed confidence (never P0.5 on a range); a bare
  0.5 gate is weird. Adopted: every bank confidence names its claim and tolerance, and each gate is governed by the cost of a wrong entry against a
  missing one: domain membership P(a reviewer accepts it) >= 0.8; prevalence and rarity P(true share within x2) >= 0.8; relation weights P(each
  within +/-0.15) >= 0.7; frequency and duration P(within x2) >= 0.7. These replace the single `bank.admit_confidence` 0.5. Each escalation layer
  (deterministic matcher, LLM extractor, final matcher, bank admission) is built for strong credence: failing is acceptable as long as it is not
  unexpected, so each layer states its expected failure rate, which is monitored against reviews and check variants; a failure rate beyond its
  stated bound is a loud degradation. Confidences are calibrated against lead reviews and check agreement. FINAL MATCHER, BANK, NOTES FORMAT.
- **LI.125** (2026-12-08; author, direction) The domain map and the life image are built universally, but their greatest utility is in talents and
  accomplishments in the academic, professional, educational and industrial settings of each field. So the work always keeps a good-enough universal
  event spread, and in parallel concentrates on high-value targets where applicability would be significant, especially, from a Benefuture view, the
  domains that can provide high future value. The domain map keeps negative-utility domains too (deception, crime, fraud and so on), because a
  negative reputation image is planned. Lead's reading [P]: generation runs two tracks: a universal floor (every sector and life stage above a
  governed minimum share of events) and a high-value track weighted toward accomplishments in every field (not STEM-heavy, LI.109), ranked by
  expected future value. Negative domains keep the actor's role explicit (perpetrator, victim, investigator), since reputation reads the
  perpetrator's outputs; victims are not marked negative. GENERATION, DOMAIN MAP, PLAN.
- **LI.126** (2026-12-09; author, relayed by local on main, COORDINATION) V1 targets: at least 10,000 bank events, 5,000 in the universal sphere and
  5,000 in high-impact domains, each with a definite pure rarity and privileged rarities where published. Domain aliasing and low- or no-GPU local
  embeddings are endorsed directions (embeddings stay deferred until that phase is unlocked). Domains are refined until blind extraction proposes
  novel domains for fewer than 1 in 2,000 events, with a clear pathway that promotes validated proposals into the canonical packs. An end-to-end
  test pipeline paints a person's public data and general time-use, academic, professional, educational and industrial outcomes onto a map at
  99% extraction fidelity or better, with a refinement pathway for the rest; steady-state shape about 85% high confidence (local layers), 10%
  moderate, 4% low (escalated), at most 1% abstained. Lead's reading [P]: LI.122's review milestones continue at 500 and 1,000 entries and onward;
  fidelity is measured on held-out labelled people, never on the generator's own intent. PLAN, BANK, EXTRACTION.
- **LI.127** (2026-12-10; author, relayed by local) Bulk event generation never produces nonsensical or mechanically awkward statements ("produced
  an exam", "consumed a birthday"): statements pass a deterministic verb-object and role linter and a fluency check, and carry verified pure and
  privileged rarities wherever the source tables publish them. Domains form a typed network (several parents through different relation types:
  upstream, content, purpose, setting, overlap), never a strict tree; refinement proposes typed multi-parent links (restates LI.22). GENERATION,
  DOMAIN MAP.
- **LI.128** (2026-12-10; author, relayed by local) A refinement batch that considers candidate domains also generates 3 to 5 concrete candidate
  events per domain, showing its different relation types (form, content, outcome or purpose, setting, competence, impacted). They pass the linter
  and enter the bank refinement queue awaiting rarity sourcing and matching; no statistic or URL is ever invented. REFINEMENT, GENERATION.
- **LI.129** (2026-12-10; author, relayed by local) Every refinement verdict, alias, typed link, candidate-event attribute and bank-event field
  carries an explicit calibrated confidence strictly between 0 and 1 (extends LI.124: direct exact-class official statistics rate about 0.80 to
  0.88). CONFIDENCE, BANK.
- **LI.130** (2026-12-11; author, sharpens LI.125) Benefuture's concerns are simulated by common sense for now: education, policy, health,
  academia, science and the arts, generally what has global, generational downstream impact (research validation welcome). So the work goes
  harder after more subdomains, events, credentials and standardisations in these fields, so that resumes, background checks, academic
  transcripts and testimonials are placed on the image with more confidence and accuracy. Lead's reading [P]: the high-value track (LI.125)
  is weighted to these six fields until Benefuture's measured contribution can rank fields; refinement batches (LI.128) and generation
  rounds take them first; the credential bank (LI.102) extends to their standard qualifications, licences, grades and awards, each with
  its issuing body and published rates; the end-to-end fidelity test (LI.126) uses document types from these fields first. GENERATION,
  REFINEMENT, CREDENTIALS, PLAN.
- **LI.131** (2026-12-11; author, answers the lead's two questions on LI.130) Yes to both: early childhood (development, care and pre-primary
  education) joins the high-value fields as a seventh, on the strength of its evidence (`lifeImage/research/bf_downstream_fields.md`); the
  arts stay, weighted lower than the other fields, since their measured downstream effect is the weakest. GENERATION, REFINEMENT, PLAN.
- **LI.132** (2026-12-11; lead reading [P], from LI.122 and the stage 6 re-match) A lead review action (hold, correction, withdrawal)
  belongs to the stage whose match it reviewed. When a later stage re-matches the event on corrected inputs, the earlier actions on it
  lapse: each lapse is reported in the ingest report (event, action, superseding stage), never applied to the new match and never dropped
  silently; the new match is reviewed afresh. FINAL MATCH, REVIEW.
- **LI.133** (2026-12-11; author) When local is back, it sets up the neurosymbolic path
  (`lifeImage/data/library/li119/LOCAL_NEUROSYMBOLIC_EXTRACTOR_NOTE.md`) and a fully local generate, extract, refine, generate loop on
  the best LLM its Mac can run; slow token speed is acceptable since it runs around the clock. Local takes over expanding the bank and
  the domains; the cloud or local sample-tests and fine-tunes after every milestone. PLAN, COORDINATION.
- **LI.134** (2026-12-11; author) Periodically refine and refresh the sample event lists for the different life and entity paths,
  then render and test those images for the expected pattern-like shapes. The more granular the image, the less blur the render
  spots need. RENDER, TESTS, PLAN.
- **LI.135** (2026-12-11; author, refines LI.114) The producer share needs an output: a hike produces nothing; one participates, and may
  gain skills (naturalist knowledge, fitness), which are competence, not production. Lead reading [P]: a solo routine with an output
  (ironing: pressed clothes; gardening: plants; keeping hens: eggs; building a model; listing an item for sale) stays producer 0.7 /
  participant 0.3; a solo activity without one (hiking, self-study, meditation, sightseeing) is participant, its gains recorded as
  competence relations. RELATIONS.
- **LI.136** (2026-12-11; author, amends LI.30 and LI.89) Parent-like domains get a very faint bleed from events in their subdomains,
  weighted by overlap or membership and by event weight, and the bleed is log-cumulative. Event weights are calibrated so that
  decomposition conserves them: a PhD broken into its five-year detailed transcript carries the same total weight as the PhD, neither
  more nor less. RENDER, WEIGHTS.
- **LI.137** [P] (2026-12-11; amended by LI.139 for events without a source; lead, from LI.63, LI.64 and the no-invented-statistics rule) Candidate events get their rarity
  (`share_pure`) the way the bank's did: computed by code from cached official tables (registry cubes, with denominators), each rate
  keeping its LI.64 snippet, locator and retrieval date. Where no cached table covers an event, a sourcing agent with web access
  finds the official table and caches it with its snippet; code then computes. A micro-task runner never supplies a rate, a url or
  a quote from recall, so the Haiku rarity task kind (`candidate_event_rarity.v1`) is not dispatched: it is listed in the
  parsimony audit as introduced and a candidate for removal. An event without a sourced rate stays a candidate below the rarity
  gate (LI.124), never admitted on an estimate. PIPELINE.
- **LI.138** [P] (2026-12-12; lead, from Filatov and Filatov 2015, arXiv:1502.06124, which the concept document cites) The circle is a
  projection of a higher-dimensional relatedness space, and the paper's argument (Johnson-Lindenstrauss) says a 1D angle plus a
  radius cannot hold its distances. Three measured checks, no mechanism change: (1) the intrinsic dimensionality of the layout's
  own signal matrix (`layout_sim.signals`: overlaps, upstream links, co-membership, shared children, textual nearness), by PCA
  spectrum; (2) neighbourhood preservation from that matrix to the circle (the share of each field's k nearest signal
  neighbours that stay among its k nearest on the circle), reported per sector so muddy outliers (LI.55) are found by measure;
  (3) the paper's stability criterion, read as LI.25 asks: pairwise angular distances change gradually between layout versions
  as the bank grows. What the angle loses is carried by each event's multi-domain imprint (LI.36), so low preservation is a
  finding about the projection, not a defect, unless it is uneven between sectors. PLACEMENT.
- **LI.139** (2026-12-12; author, amends LI.137) Where sourcing is not available, rarity is an educated guess approximated through the
  prevalence of similar events, and the pipeline and prompts make ways for it. Lead reading: an estimate is built from sourced anchors
  (bank and registry rates with LI.64 provenance), never from a recalled number. The estimator names its anchors, how the event relates
  to each (a subset of the anchor's class, a comparable sibling, a superset) and the factor it applies, with its reason; code computes
  the share, its interval and the claim's confidence (P(true share within x2), LI.124) from the anchors' spread and relation. The row is
  tagged `approximated` with its anchors, stays below every sourced rate in precedence, and is replaced when a source appears. The
  estimate's confidence is calibrated by back-testing on held-out sourced rates; the LI.124 gates stay as they are. The derivation and the
  approximation method (anchors, relations, factors, reasons, interval, calibration version) go in the entry's notes, not new structured
  fields; the row carries only its tier (author, 2026-12-12). PIPELINE.
- **LI.141** (2026-12-13; author, amends LI.124 and LI.139) Rarity gates by tier, and all-age normalisation. (a) Sourced rarity
  confidence is scored by rule from the source's fit, and the 0.8 gate on P(true share within x2) stays: the exact class and population
  0.9, another population or year 0.8, a proxy 0.6 to 0.7 (author approved the lead's proposal). (b) The gate for approximated rarity is
  looser; lead reading: P(true share within x4) >= 0.8, a governed threshold, which the back-test of 40 events supports (26/31 within x4,
  Wilson 67-93%); the row stays tagged `approximated`, and a source replaces it. (c) A rate sourced for an age group that is not the whole
  population is normalised to all-age rarity by approximation: the sourced group's rate, plus an approximated rate (LI.139, similar
  events, a reasoned zero where the event cannot occur) for the rest of the population, weighted by population shares; the derivation
  goes in the notes. Lead reading: the row stays `sourced` while the approximated part is a small share of the all-age rate (a governed
  share, default 0.2), else it is `approximated`; the earlier convention (outside group counted as zero, `share_pure = share_engaged`
  over a subgroup denominator, 11 bank entries) is replaced. PIPELINE.
- **LI.142** (2026-12-13; author, extends LI.139) Rarity may be approximated through derived sources: sourced figures composed by
  arithmetic, with each assumption that bridges them stated and logged (a branch's doctorates = total doctorates x the branch's share of
  doctoral students, assuming the average completion rate holds for the branch). Lead reading: the composition and every assumption go in
  the notes, the row is tagged `approximated`; code, not the runner, does the arithmetic from the cited figures; a derivation ranks above
  a similarity estimate and below a direct source; its confidence comes from its own back-test (derivations of rates that are also
  sourced directly), with the LI.141 approximated gate until that back-test exists. PIPELINE.
- **LI.143** [P] (2026-12-19; author direction, recorded for further refinement; refines the 2026-12-16 Ian Fleming task in COORDINATION) The extractor becomes a three-step pipeline run by a
  small local model (about 5 GB) and embedding models as the workhorses, replacing the 20 GB local model only on evidence. (1) The small model parses each sentence into propositions
  (subject, verbs, contents, agency per verb), each tied to its span, and decontextualises what does not pertain to the single subject; the original sentence travels with it.
  (2) A deterministic step floats every existing domain association of the verbs and contents: a lexicon from the bank, descriptions and accepted promotions, plus nearest
  neighbours over the domain descriptions under a pinned embedding model (cached by hash). (3) A cross-encoder reranker prunes; the small model relates the survivors, settles
  uncertain leaves (abstaining at the parent below a governed confidence) and suggests new domains, which the promotion process incorporates. Lead notes for refinement: measure
  each step on its own (subject attribution; gold-leaf recall of the shortlist, target >= 0.95 at about 30 candidates; final precision and recall by the four failure types:
  wrong subject, leaf miss, wrong coarse from a trivial word, relation type); distil the small model from a stronger teacher on step-1 parses; step-3 decisions may update step-2
  associations, with gold frozen for evaluation only; retire the 20 GB model where the small stack is equivalent within a stated margin. PIPELINE.
- **LI.144** (2026-12-21; author, extends LI.143) Extractor training plan. (a) Local cleans the 2,000 bank first, per the lead audit
  (`data/library/reviews/local_bank_2000_training_audit.md`): unknown domains, duplicates, agency re-judged, second domains, (subject, verb, content) splits, hard negatives.
  (b) A list of 100+ Wikipedia biographies (good articles, public figures, no minors) spread across the domain angles. (c) A random biography-paragraph getter for testing.
  (d) The extractor is trained to come close to a frontier LLM on extraction, with as much of it deterministic as possible. Lead reading: paragraphs are fetched by pinned
  revision and cached, drawn by seed (reproducible); frontier labels for the same paragraphs are stored as the reference; people are split into train and held-out sets so no
  test paragraph's subject is seen in training; agreement with the frontier is scored per failure type (wrong subject, leaf miss, wrong coarse, relation type, agency), with the
  deterministic share of decisions reported beside it. Staging (author, 2026-12-21): the first target is to match the cleaned bank's quality; frontier reference labels come only once the extractor at least matches it. PIPELINE.
  Amendment (author, 2026-12-22): childhood events of the biographies' adult subjects are kept, since the image paints childhood skills and domains too. "No minors" limits whose
  biography is used, not which part of an adult's life is read.
  Amendment (author, 2026-12-22): the everyday (`mundane_cache`) biographies are open-licensed and stay in the repository, with contact details masked (emails, phones, street addresses,
  websites, handles). `mask_contact_details` in the fetcher applies it on every write; `tests/test_contact_mask.py` guards the committed cache.
- **LI.145** (2026-12-21; lead ruling at the author's request, from a literature and leaderboard search; the author may override) Models and libraries for the LI.143/LI.144
  extractor, each slot with a default and a challenger, decided by a bake-off on the cleaned bank's held-out split per failure type. Pre-step (deterministic): spaCy (transformer
  English pipeline) for sentences, dependencies and lemmas, a coreference resolver (fastcoref or spaCy's coreference component) so pronouns resolve to the subject before step 1;
  GLiNER for person and organisation spans. Step 1: Qwen 3.6 small (about 4-9B at 4-bit, under 5 GB; local already runs Qwen 3.6) on mlx-lm with grammar-constrained JSON
  (Outlines on MLX), LoRA-distilled with mlx-lm; challenger Gemma 4 edge. Step 2: Qwen3-Embedding-0.6B (best quality per GB on MTEB; challenger granite-embedding-english-r2,
  149M), exact nearest-neighbour search in numpy over the domain descriptions (about 2,700 domains: no approximate index, deterministic order), a lemma lexicon with rapidfuzz,
  embeddings cached by content hash with the model revision pinned; fine-tuning with sentence-transformers (multiple-negatives ranking loss with the bank's hard negatives).
  Step 3: Qwen3-Reranker-0.6B as cross-encoder pruner (fine-tuned as a sentence-transformers CrossEncoder; challenger the Nemotron 3.5 rerank 1B); relation candidates from
  GLiREL over the step-1 entities, confirmed by the small model; confidences calibrated by isotonic regression (scikit-learn) on held-out events, and each gate a governed
  threshold. Memory: about 1.2 GB for the two 0.6B models plus the small model fits the 32 GB Mac. Reasons: JSON reliability in small models comes from constrained decoding more
  than size; sub-8B Qwen models lead a 2026 extraction study; Qwen3 embedding and reranker share a family and lead open rankings at small sizes. PIPELINE.
  Amendment (2026-12-22; author asked for a wider search outside the Qwen family): the bake-off enters two or three candidates per slot, not one challenger.
  Step 1: Qwen 3.6 small, Gemma 4 E4B, and NuExtract 3 (4B, extraction-tuned on a Qwen3.5 base; vendor table: 0.65 against Gemma 4 E4B 0.54 and Ministral 3 3B 0.24 on
  structured extraction; an extraction-tuned model is the likeliest strong start for LoRA). Phi and SmolLM were not found in comparable results and enter only if a source
  shows them competitive. GLiNER2 (205M/340M, CPU, one schema for entities, structures and relations) is tried as the rule-leaning path for simple sentences and as a
  replacement for GLiNER plus GLiREL. Step 2: Qwen3-Embedding-0.6B, EmbeddingGemma (300M; second among sub-1B English on MTEB per its authors), jina-embeddings-v5-text-small
  (677M; vendor 67.0 MMTEB against 64.3), and BGE-M3 (568M; dense plus sparse lexical output, a fit for the lexicon); granite-r2 kept as the small CPU
  baseline. Step 3: Qwen3-Reranker-0.6B, mxbai-rerank-base-v2 (0.5B, Apache-2.0) and bge-reranker-v2-m3 (568M); jina-reranker-v3.5 scores highest in reported tables and is a full
  candidate (author, 2026-12-22: the base setup is wholly non-commercial, so non-commercial licences are acceptable); Nemotron 3.5 rerank stays. Most figures are vendor-reported on different datasets: the bake-off decides, and
  every candidate runs on CPU so the GitHub runner tier tests all of them (step 1 through llama.cpp GGUF).
  Placement order (author, 2026-12-22, applying LI.71/LI.72): every level is placed, fine to coarse, as in the author's worked examples (bread, baked goods, food; inside bus,
  inside vehicle, public transport, ... surface travel). For each facet (form, content, outcome, setting) step 2 shortlists candidates at every level, and step 3 returns an
  ordered chain from the leaf to the most generic, weight decreasing, each level matched explicitly, since unmatched parents would never build relations. Leaf-first is a
  matter of order and weight, not of omitting coarse levels: the chain is checked against the domain graph (each coarser entry an is-a ancestor or a recorded relative of a
  finer one, otherwise a proposed new link for the promotion process), and a coarse entry with no finer entry beneath it in the same facet is flagged as the trivial-word
  failure. Scored per level (leaf, fine, coarse recall and precision per facet) on the cleaned bank and the LI.71/LI.72 gold.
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

- **LI.146** (2026-12-22; author; supersedes generating bank sentences from domain names) The bank restarts from real text. (a) Cached biography paragraphs (more fetched if needed) are labelled by the neurosymbolic pipeline and tuned until it matches a small comparison set made by Opus (`data/library/li146/`). Lead measures, accepted with the restart: a tuning set and a sealed test set sharing no person; two independent Opus passes give the agreement ceiling; the four failure types (who it is about, finest domain, relation, agency) are scored separately with pass marks fixed before tuning; then the bank grows, the pipeline trains on it and is fine-tuned, with unsure or disagreeing entries checked and never trained on unchecked. (b) Domains: each extraction suggests missing or thin domains. A suggestion that duplicates one is added to it as an alias and its description improved so it can be found (author: never just dropped); a new one is kept once two different texts ask for it. Instead of inventing sentences, a cheap model finds real ones: it writes queries and picks sentences, code fetches the page and keeps only verbatim text with link and licence, contact details masked, labelled blind to the domain searched for. Sentences found this way never enter the sealed test set. The old bank is kept, out of training.
  (c) Outcome (author, 2026-12-22): an act that is itself a change has an outcome. Gaining a degree: the obtained certification, strong. Converting: the new classification, weaker.
  (d) Honours (author, 2026-12-22): having something named after you is an award. It confers no skill, only acknowledges a contribution, and is weak as measured real output.
  (e) Credentials (author, 2026-12-24): a credential is not a domain but a statement about a position in domains. Known credentials are standardised templates with room for specialised patches: a template fixes the shape (the domains of a common curriculum or test sections and their weights), the depth (rarity distance from the centre, the main measure of depth) and the maximum intensity; a patch adds the specialisation (a PhD's thesis field). A scored credential (CAT, SAT) is pro-rated against the template's maximum per section. Lead reading, to confirm: levels (bachelor's, doctorate) become template depth rather than domain leaves; tests, licences and statuses (NEET) leave the domain graph for the template bank; real activities (test preparation, supervising doctoral students) stay as domains; an act's content is the field studied and its outcome a credential instance (template, patch, score, issuer, strength), as in (c). Missing scores (author, 2026-12-24): a scored credential reported without its score is taken at the template's minimum pass score, so withholding a weak score gains nothing; where a credential has no pass mark (a percentile-only test), the minimum is the lowest reported score band (author, 2026-12-25, confirmed): a bare mention of such a test (ACT, TOEFL, GMAT with no score) attaches a generic per-test template at the floor of the issuer's lowest published band, never a higher band record nor a score the text does not give. Depth of a degree (author, 2026-12-24, refining a first reading of 'level and field'): the shape paints both. The achievement sits at the level's rarity (a doctorate is a PhD-level achievement); the knowledge shown sits on each content domain at its own rarity at that level (level share × field share), and a specialised patch at its own, rarer still.
