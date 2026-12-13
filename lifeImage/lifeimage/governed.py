"""Governed values: every default or threshold a rule falls back on, in one place, each with its source.

A value here is a threshold to be governed later; rules read it by name through `governed`.
"""

GOVERNED = {
    "responsibility.no_option_set": {
        "default": 0.5,
        "source": "LI.40 / LI.42: option set missing; neither full freedom nor coercion is assumed (midpoint).",
    },
    "responsibility.floor": {
        "default": 0.1,
        "source": "LI.40: responsibility when no less harmful alternative was open; coercion lowers it, never to 0.",
    },
    "levels.tone_k": {
        "default": 0.11975,
        "source": "LI.39: the tone map's constant; derived by `derive_tone_k` so the median 40-year-old persona of the generated "
                  "population has its typical touched coarse field at level 0.5 (mid-brightness). Absolute across people. "
                  "Re-derived on the directly named domains once a parent took only a faint log bleed (LI.136: 0.15012 before, the coarse field then aggregating its fine children). Earlier: fine evidence (LI.51: 0.16388 before, the coarse field now aggregating its fine children), and again when the fine level grew "
                  "786 -> 1503 cards (0.15862 before), and when the base fine set gained its third variant (0.15291 before), and when every coarse field gained a fine child (0.1509 before).",
    },
    "levels.saturation_measured": {
        "default": 1.0,
        "source": "LI.38: share of colour kept when every row behind a slice is a log or output (full).",
    },
    "levels.saturation_attested": {
        "default": 0.85,
        "source": "LI.38: share kept when a third party attests; assumption, slightly under a measurement.",
    },
    "levels.saturation_claimed": {
        "default": 0.5,
        "source": "LI.38: share kept when the person reports it themselves (pale); the earlier claimed-layer saturation.",
    },
    "membership.fit_floor": {
        "default": 4,
        "source": "LI.67: quality floor of the ranked stopping rule: a domain joins an event's membership in a relation only while its fit score "
                  "(0 no relation .. 10 the event plainly is that domain) is at least this; the first domain below it ends the list. 4 is the lowest "
                  "score the rubric calls a fair, if minor, categorisation (3 is `loosely related`, the layout_sim.judged_floor reading of 3 of 10 as "
                  "barely related). Assumption; calibrated by the membership.v3 control battery (`data/gold/membership_wide_predictions.md`), then governed.",
    },
    "membership.fit_floor.v4": {
        "default": 5,
        "source": "LI.67: quality floor of `membership.v4`, raised from 4 by the pre-registered rule after the v3 calibration battery failed "
                  "secondary precision (0.69 < 0.8) and single-domain padding (0.55 > 0.10) (`data/gold/membership_wide_predictions.md`, v3 judged). "
                  "5 is the lowest score the v4 scale calls a real secondary aspect a careful reader would accept. Assumption; calibrated by the "
                  "membership.v4 control battery, then governed. v3 answers keep `membership.fit_floor` (4).",
    },
    "blind.fit_floor": {
        "default": 4,
        "source": "LI.70: least fit (0-10) of a blind label in pass 1 of two-pass extraction. One below the membership floor of 5 (`membership.fit_floor.v4`) so "
                  "that near-floor categories are observed and reach the mapper's review; the floor of the memberships themselves is applied in pass 2. Assumption.",
    },
    "blind.max_labels": {
        "default": 6,
        "source": "LI.70: most blind labels per relation in pass 1 (a bound on the review load of pass 2, as the width of the v3 and v4 lists is bounded in practice). Assumption.",
    },
    "blind.v2.max_labels": {
        "default": 8,
        "source": "LI.71: most categories per relation in `blind.v2` (the author's 4 to 8, specific to generic). Enforced.",
    },
    "blind.v2.min_labels": {
        "default": 4,
        "source": "LI.71: fewest categories per relation the `blind.v2` prompt asks for. Measured (`two_pass.thin_relations`, pre-registered in "
                  "`data/gold/blind_v2_predictions.md`), not enforced: the author's own outcome example lists two, and a setting may be `unknown`. Assumption.",
    },
    "blind.v2.weight_tolerance": {
        "default": 0.02,
        "source": "LI.71: how far the weights of one `blind.v2` relation may sum from 1 (runners write two decimals, up to 8 of them). Assumption.",
    },
    "blind.v3.max_labels": {
        "default": 10,
        "source": "LI.72: most categories per relation and event in `blind.v3` (lists as long as the event supports; the author's lists run 4 to 9). Enforced.",
    },
    "blind.v3.min_labels": {
        "default": 5,
        "source": "LI.72: median categories the `blind.v3` prompt aims at for form (the author's commuter form lists 9). Measured, pre-registered in "
                  "`data/gold/blind_v3_predictions.md`, not enforced. Assumption.",
    },
    "blind.v3.max_events": {
        "default": 6,
        "source": "LI.72: most events one `blind.v3` answer may hold (a guard against a runaway split; statements are one to a few events). Enforced. Assumption.",
    },
    "blind.v3.ladder_min_labels": {
        "default": 3,
        "source": "LI.72: fewest entries of a list that can be flagged as an equal-step weight ladder (`validate.equal_step_ladders`; two entries are no ladder). "
                  "A flag in the quality report, never a rejection. Assumption.",
    },
    "blind.v4.min_form": {
        "default": 5,
        "source": "LI.73: fewest real categories of form per event in `blind.v4` (the v3 pilot gave a median of 3; the author's lists run 4 to 9). Enforced "
                  "unless the event's `short_reason` names the facet. Assumption.",
    },
    "blind.v4.min_content": {
        "default": 4,
        "source": "LI.73: fewest real categories of content per event in `blind.v4` (v3 median 2). Enforced unless the event's `short_reason` names the facet. Assumption.",
    },
    "blind.v4.min_outcome": {
        "default": 2,
        "source": "LI.73: fewest real categories of outcome per event in `blind.v4` (v3 median 1; the author's commuter and ballot outcomes list 2 and 4). Enforced "
                  "unless the event's `short_reason` names the facet. Assumption.",
    },
    "blind.v4.min_setting": {
        "default": 4,
        "source": "LI.73: fewest real categories of setting per event in `blind.v4`, `unknown` being no category (v3 median 1, `unknown` in 66 lists). Enforced "
                  "unless the event's `short_reason` names the facet. Assumption.",
    },
    "blind.v4.min_competence": {
        "default": 3,
        "source": "LI.73 (author): fewest real skill and know-how labels (`competence`) per event in `blind.v4` (the author's commuter lists five). Enforced unless "
                  "the event's `short_reason` names the facet. Assumption.",
    },
    "blind.v5.concrete_first_share": {
        "default": 0.5,
        "source": "LI.74 (blind.v4 verdict: competence was coarser than the author's fine skills): the share of a competence list, from the top and rounded up, "
                  "in which the event's declared concrete `sub_skill` must sit, so concrete sub-skills precede broader capabilities. Enforced. Assumption.",
    },
    "blind.v6.duration_units": {
        "default": ("second", "minute", "hour", "day", "week", "month", "year", "decade", "century", "generation"),
        "source": "LI.76: the units of a stated duration and of the `span_unit` (the scale an event's span is named in, from a breath to generations) in `blind.v6`'s "
                  "`quantities`. Enforced. Assumption: calendar units without fixed lengths, so no unit conversion is implied here (the cross-kind conversion is LI.76's "
                  "open design problem).",
    },
    "blind.v6.cost_units": {
        "default": ("second", "minute", "hour", "day", "week", "month", "year", "decade", "century", "generation", "kg", "g", "litre", "kwh", "km", "item", "portion"),
        "source": "LI.76: the units a stated cost may carry in `blind.v6`'s `quantities` besides a currency code (three capitals, e.g. EUR): the duration units (time spent) "
                  "and a short list of material units (mass, volume, energy, distance, items, portions). Enforced. Assumption; widened by review when stated costs need "
                  "another unit.",
    },
    "loop.min_statements": {
        "default": 3,
        "source": "LI.78: fewest statements a domain must have before the generation loop leaves it alone; below it, a batch asks for 3-5 typical statements. Assumption "
                  "(three is the smallest set that can differ in scale and span).",
    },
    "loop.statements_min": {
        "default": 3,
        "source": "LI.78: fewest statements a generation answer gives per domain (`gen_events.v1`). Enforced by the validator. Assumption.",
    },
    "loop.statements_max": {
        "default": 5,
        "source": "LI.78: most statements a generation answer gives per domain (`gen_events.v1`); bounds one domain's weight in the corpus. Enforced. Assumption.",
    },
    "loop.domains_per_batch": {
        "default": 25,
        "source": "LI.78 and the Life Image rule that a micro-task batch stays small (about 25 tasks, one per runner): domains per generation task. Assumption.",
    },
    "loop.round_domain_cap": {
        "default": 1500,
        "source": "LI.78: most domains one round generates for, and most new domains it may log before it halts for review (runaway guard). Assumption: about the size of "
                  "the fine list (1,634).",
    },
    "loop.round_statement_cap": {
        "default": 7500,
        "source": "LI.78: most statements one round may produce (1,500 domains x up to 5) before it halts for review. Assumption.",
    },
    "loop.max_rounds": {
        "default": 6,
        "source": "LI.78: rounds after which the loop halts for review whether or not it converged. Assumption.",
    },
    "loop.new_domain_rate_floor": {
        "default": 0.02,
        "source": "LI.78: new domains (leaf candidates, new senses) per mapped statement below which a round counts as quiet. Assumption; the wave-1 map logged 2,645 two-item "
                  "leaf candidates from 1,806 statements, so the first rounds are far above it.",
    },
    "loop.quiet_rounds": {
        "default": 2,
        "source": "LI.78: consecutive quiet rounds the convergence rule needs. Assumption (one quiet round can be chance).",
    },
    "loop.share_ge3_target": {
        "default": 0.95,
        "source": "LI.78: share of domains with at least `loop.min_statements` statements the convergence rule needs. Assumption.",
    },
    "loop.source_gain_floor": {
        "default": 0.01,
        "source": "LI.78: gain in a source database's coverage (ATUS, O*NET, ESCO) per round below which the source counts as saturated. Assumption.",
    },
    "loop.drift_sample": {
        "default": 100,
        "source": "LI.78: generated statements re-mapped with another variant each round to check the mapping agrees with itself. Assumption.",
    },
    "loop.drift_agreement_floor": {
        "default": 0.7,
        "source": "LI.78: least share of re-mapped statements whose two domain sets agree (`membership.agree_floor` Jaccard) before the loop halts for drift. Assumption.",
    },
    "loop.leaf_parent_score_floor": {
        "default": 0.4,
        "source": "LI.78 (`data/events/LOOP.md` Dry Run): least `parent_score` (strongest-tie Dice score against a domain) for a blind leaf candidate to enter the "
                  "generation loop's domain universe; filters noisy or ambiguous blind labels before round 1 spends its domain cap. Assumption (keeps ~30% of raw leaf rows).",
    },
    "refine.leaf_min_count": {
        "default": 2,
        "source": "LI.76 (the tuned extractors' outputs refine the domain maps): fewest distinct statements (items) a blind label matching no domain must be seen on to be "
                  "logged as a leaf candidate (`lifeimage/domain_refine.py`). Two, not one: a label seen on a single statement, in however many variants, is no pattern. "
                  "Assumption.",
    },
    "refine.li130_share": {
        "default": 0.7,
        "source": "LI.130 (author): refinement batches take their candidate domains at least this share from the six high-value fields "
                  "(education, policy and governance, health, academia, science, the arts) until Benefuture's measured contribution can rank fields; "
                  "each batch holds at least ceil(share * size) of them (`lifeimage/li130.py`, `tools/build_domain_refine_events_batch.py`).",
    },
    "refine.promote_upstream_overlap": {
        "default": 0.5,
        "source": "LI.126, lead review of refinement wave 1: two variants of a new-fine or reparent verdict agree when the sum of the minimum weights over the "
                  "upstream parents they share is at least this (`lifeimage/refine_promote.py`). Assumption.",
    },
    "refine.promote_min_conf": {
        "default": 0.5,
        "source": "LI.126, lead review of refinement wave 1: both variants' verdict confidences must exceed this for an agreed answer to be promoted "
                  "(`lifeimage/refine_promote.py`). Assumption: above a coin flip.",
    },
    "dedupe.name_jaccard": {
        "default": 0.5,
        "source": "LI.130, lead review of refinement wave 2 (finding 1): a proposal whose name words overlap an earlier wave's promotion at this Jaccard (or sit wholly "
                  "inside them) under shared parents (`refine.promote_upstream_overlap`) goes to the lead's dedupe review; the same name, or the same words under "
                  "synonym groups, is aliased at once (`lifeimage/refine_promote.py`). Assumption.",
    },
    "refine.arts_weight": {
        "default": 0.5,
        "source": "LI.131: the arts stay among the high-value fields but are selected at this fraction of the rate of the others, their measured downstream "
                  "effect being the weakest (`lifeimage/li130.py`). Assumption.",
    },
    "relevance.min_confidence": {
        "default": 0.6,
        "source": "LI.130 refinement wave 1 review (defect 3), `candidate_event_relevance.v1`: a runner's relevant / not-relevant answer sets a candidate event's `relevant` flag "
                  "only at or above this confidence; below it the answer is recorded and the flag stays null (`lifeimage/event_relevance.py`). Assumption: above a coin flip with margin.",
    },
    "source_first.min_share": {
        "default": 1e-6,
        "source": "LI.137, the source-first round (`lifeimage/source_first.py`): a class whose computed whole-population share is below this is not made an event; the share is rounded to seven decimals "
                  "(`candidate_rarity.compute`), so below one in a million it carries less than one significant digit. Assumption.",
    },
    "source_first.min_domain_overlap": {
        "default": 0.5,
        "source": "LI.137 (`lifeimage/source_first.py`): the least share of a fine domain's label words found in a class's label for the domain to be offered as a hint on a spec "
                  "(never shown to a runner; the final matcher decides from its own shortlist). Assumption.",
    },
    "source_first.depth.exact_confidence": {
        "default": 0.75,
        "source": "source-first depth round (`lifeimage/sf_depth.py`): P(the figure is within x2) for a frequency or duration the class's own wording fixes exactly (an interval named by the class: daily, every month; "
                  "a class range's midpoint). Assumption: wording that fixes the interval leaves the count per interval near one, above the depth gate `bank.gate.depth`.",
    },
    "source_first.depth.bound_confidence": {
        "default": 0.7,
        "source": "source-first depth round (`lifeimage/sf_depth.py`): P(within x2) for a figure that is the class's stated lower bound (at least once a day, within the last year, at least 30 minutes): the class counts people "
                  "at or above it, so the typical figure is the bound or a little above. Assumption; at the depth gate, so any lowering of it holds those events as candidates.",
    },
    "source_depth.runner_cap": {
        "default": 0.8,
        "source": "source-first depth round (`lifeimage/sf_depth.py`, `prompts/source_depth.v1.md`): the most confidence a runner's frequency or duration answer carries; a statement alone never sources a figure beyond it "
                  "(gaming guard: confidence is not the runner's to inflate). Assumption.",
    },
    "source_depth.agree_factor": {
        "default": 2.0,
        "source": "source-first depth round (`lifeimage/sf_depth.py`): the main and check answers of a depth figure must agree within this factor (rate per day, or minutes), else the figure is dropped to a candidate. "
                  "The depth confidences are P(within x2), so a pair further apart than x2 cannot both be right.",
    },
    "source_depth.min_runner_confidence": {
        "default": 0.3,
        "source": "P.LI140.7 (`lifeimage/sf_depth.py`): a runner depth figure whose own (lower of main and check) confidence is below this is dropped: the runner says it is guessing between very different cases. The figure's confidence "
                  "is never the runner's; this only keeps an admitted guess out of the back-test and the bank. Assumption (the sd1 pilot's lowest answered figure was 0.3).",
    },
    "source_depth.uncalibrated_cap": {
        "default": 0.6,
        "source": "P.LI140.7 (`lifeimage/sf_depth.py`): most confidence a runner depth figure carries until its field is calibrated by back-test (or when the estimate lies outside the range the back-test covered); below every depth gate "
                  "(`bank.gate.depth` 0.7, `bank.gate.depth_approx` 0.8), so it is held as a candidate, loudly. Mirrors `rarity.approx.uncalibrated_cap`. Assumption.",
    },
    "bank.gate.depth_approx": {
        "default": 0.8,
        "source": "P.LI140.7, lead reading by analogy to LI.141 (b) (`rarity` approximated tier): least calibrated P(within x4) for a runner-estimated (tier `approximated`) frequency or duration to enter a bank entry; the back-test "
                  "of the figure's field supplies the claim (`lifeimage/sf_depth_calibration.py`). Governed later; a source replaces the figure.",
    },
    "source_depth.calibration.min_n": {
        "default": 15,
        "source": "P.LI140.7 (`lifeimage/sf_depth_calibration.py`): fewest scored back-test cases (a figure at the runner-confidence floor, agreeing or not: the claim over all of them is the conservative one) for a field to count as calibrated. Assumption: 15 hits in 15 is the least that puts the "
                  "two-sided 95% Wilson lower bound at about 0.8, the gate; below it the field stays uncalibrated.",
    },
    "source_depth.calibration.range_margin": {
        "default": 2.0,
        "source": "P.LI140.7 (`lifeimage/sf_depth_calibration.py`): the calibrated claim covers estimates between the back-test's smallest truth divided by this and its largest times it (in minutes, or occurrences per day); an estimate "
                  "outside is a long-tail event the back-test never saw, so it is held. Assumption (the P(within x2) claim's own factor).",
    },
    "source_depth.calibration.wilson_z": {
        "default": 1.28,
        "source": "P.LI140.7 (`lifeimage/sf_depth_calibration.py`): z of the one-sided Wilson lower bound reported as the conservative P(within x2) claim (about 90%); mirrors `rarity.approx.wilson_z`. Reporting; the gate reads P(within x4). Assumption.",
    },
    "source_depth.calibration.report_z": {
        "default": 1.96,
        "source": "P.LI140.7 (`lifeimage/sf_depth_calibration.py`): z of the two-sided Wilson interval printed beside each hit rate of the depth back-test (about 95%). Reporting only. Assumption.",
    },
    "refine.pair_min_count": {
        "default": 2,
        "source": "LI.76, LI.60 (placement clean-up): fewest events two blind labels must share for the pair to be kept in `label_cooccurrence_v1.json` (`label_pairs`; the "
                  "domain pairs are kept whole). Assumption: a pair seen once is noise at the pilot corpus size.",
    },
    "labelmap.min_count": {
        "default": 2,
        "source": "LI.76, LI.77 (`label_map.v1`, `lifeimage/label_map.py`): fewest distinct statements a blind label of a facet must be seen on to be put to a runner for mapping onto domains "
                  "(the same bar as `refine.leaf_min_count`: a label on one statement is no pattern). Assumption.",
    },
    "labelmap.min_confidence": {
        "default": 2,
        "source": "LI.67, LI.68 (`label_map.v1`): lowest runner confidence (0 to 10) at which a label-to-domain match enters the per-event domain view, the synonym log or the refinement log; "
                  "above it the match counts in proportion to its confidence. 2 is the lowest score the fit rubric reads as loosely related (`membership.fit_floor` is 4 for a membership); "
                  "the view weights by confidence, so a low match counts little. Assumption.",
    },
    "labelmap.shortlist_size": {
        "default": 10,
        "source": "LI.77 (`label_map.v1`): domains (coarse and fine) in a label's shortlist, the top by TF-IDF similarity of label and gloss to a domain's label, aliases and description. "
                  "Chosen so that the shortlist holds the right domain for at least 0.85 of the known exact synonyms with the matching text hidden (`label_map.shortlist_recall`). Assumption.",
    },
    "labelmap.parent_candidates": {
        "default": 5,
        "source": "LI.77 (`label_map.v1`): most placement parents of the top candidates added to a shortlist as parent-level candidates, so that a label whose own domain is not in the top "
                  "similar ones can still be placed under its field as narrower. Chosen with `labelmap.shortlist_size` against the recall target (`label_map.shortlist_recall`). Assumption.",
    },
    "labelmap.text_weights": {
        "default": {"label": 3.0, "alias": 2.0, "description": 1.0, "parent": 1.5, "query_label": 2.0, "query_gloss": 1.0},
        "source": "LI.77 (`label_map.v1`): TF-IDF field weights of the shortlist: a domain's label, aliases, description and its placement parent's label (aliases at 0.7 of it), and the label "
                  "and the gloss of the query. Tried on the known exact synonyms with the matching text hidden (the parent weight raised the share found in the top 10 from 0.47 to 0.66; "
                  "character n-grams did not help). Assumption.",
    },
    "labelmap.check_share": {
        "default": 0.1,
        "source": "LI.77 (`label_map.v1`): share of the labels re-run as a second variant to measure agreement on the top match (`label_map.check_sample`). Cost bound, not a quality bar. Assumption.",
    },
    "fineaudit.support_protect": {
        "default": 5,
        "source": "LI.84 (`lifeimage/fine/audit.py`): least life-event support (statements whose blind labels matched the domain, the maximum of the label co-occurrence, synonym and blind-synonym logs) at which a keyword class flag "
                  "(historical, fictional, honorific, meta) is `review` and never `prune`: a domain that real statements reach is not removed by a keyword. 134 of 1,634 fine domains reach 5. Assumption.",
    },
    "fineaudit.mapped_min_weight": {
        "default": 0.1,
        "source": "LI.84 re-run on mapped support (task LI6, LI.77 `label_map.v1`): least weight a fine domain needs in an event's label-map view (`label_map_events_v1.jsonl`, label weight x match confidence / 10, summed) for the event to "
                  "count as the domain's support. The stricter of the label-map ingest's two measures (any positive weight, and over 0.1); a low weight is one weak label among many and should not protect a domain from a prune. Assumption.",
    },
    "fineaudit.reparent_min_name": {
        "default": 0.5,
        "source": "LI.84: least name-evidence score (IDF-weighted share of a fine label's words found in a field's label and aliases, half weight for its description, or 0.9 of the best sibling overlap) at which an "
                  "unparented fine domain is placed under the top field mechanically. Set on the hold-out of `calibrate_parent` (the 1,535 parented domains with their placement hidden). Assumption.",
    },
    "fineaudit.reparent_margin": {
        "default": 0.2,
        "source": "LI.84: least lead of the top field's name-evidence score over the runner-up for a single strong parent. Set with `fineaudit.reparent_min_name` on the same hold-out. Assumption.",
    },
    "fineaudit.reparent_min_cooc": {
        "default": 3,
        "source": "LI.84, LI.72 (a multi-parent leaf is placed by co-occurrence): fewest statements a (fine domain, field) pair must co-occur in for the pair to place an unparented domain. Same bar as `refine.pair_min_count` plus one. Assumption.",
    },
    "fineaudit.reparent_cooc_share": {
        "default": 0.6,
        "source": "LI.84: least share of an unparented domain's field co-occurrence the top field must hold (a single strong parent, not one of several). Assumption.",
    },
    "fineaudit.dup_jaccard": {
        "default": 0.8,
        "source": "LI.84: least Jaccard similarity of the stemmed words of two fine labels under one field for a near-duplicate (merge proposal). Same bar as the wording overlap in `weak_assoc.is_near_duplicate`, raised from 0.34 "
                  "because here the pairs are siblings. Assumption.",
    },
    "fineaudit.outlier_iqr": {
        "default": 1.5,
        "source": "LI.84: a coarse field with more fine children than Q3 + this times the interquartile range of children per field is a granularity outlier (Tukey's fence). Assumption.",
    },
    "fineaudit.max_label_words": {
        "default": 6,
        "source": "LI.84: most words of a fine label before it counts as verbose for the naming rule (the coarse labels run to 6; `blind.max_labels` is 6 as well). Assumption.",
    },
    "fineaudit.check_share": {
        "default": 0.15,
        "source": "LI.84: share of the mechanical prunes and resolutions sent to the runners as a check sample (precision of the rules), drawn by hash. Cost bound, not a quality bar. Assumption.",
    },
    "blind.v4.short_reason_ceiling": {
        "default": 0.15,
        "source": "LI.73: most share of facets (over all events) that may carry a `short_reason` before the minimums are read as unmet by the prompt rather than "
                  "by the statements. Measured (`two_pass.blind_v4_report`, `data/gold/blind_v4_predictions.md`), not enforced. Assumption.",
    },
    "membership.agree_floor": {
        "default": 0.5,
        "source": "LI.67: least Jaccard agreement of two variants' domain lists in one relation for the merged list to stand without escalation "
                  "(`lifeimage/membership_wide.py` ingest); a differing primary domain always escalates. Assumption.",
    },
    "membership.single_support_floor": {
        "default": 0.2,
        "source": "LI.67 widening, LI.68 logging: in the support-weighted union merge of the variants' lists, a domain listed by only one variant "
                  "stays in the merged membership only if its mean weight over the variants (0 where unlisted) is at least this; below it the domain "
                  "goes to the refinement log (source `disputed`). Chosen from the v4 calibration answers against the v1 gold (104 single-variant "
                  "domains over the controls): the smallest floor on a 0.01 grid at which the kept single-variant domains reach a judged "
                  "precision (fair over fair, bad and unsure) of 0.80 is 0.19, rounded to 0.2 (two variants: a lone listing keeps its domain "
                  "from weight 0.4 up). At 0.1 the kept share is 0.66 fair, at 0.15 0.67. Set before any re-score (`data/gold/membership_wide_predictions.md`); "
                  "tuned on the calibration data it is then scored on, so the kinds and snippets verdicts are the out-of-sample test. Assumption.",
    },
    "tiles.min_slice_px": {
        "default": 1.0,
        "source": "LI.52: a tile at zoom z ships a slice only when both its on-screen arc width (at mid radius) and its radial depth "
                  "are at least this many pixels at that zoom's resolution (256 px tiles). One pixel is the least a pixel grid can "
                  "show as its own colour; a narrower slice is drawn as its parent, whose level aggregates it (LI.51). Assumption; "
                  "Nyquist (2 px) would halve the detail shipped.",
    },
    "tiles.arc_tolerance_px": {
        "default": 0.25,
        "source": "LI.52: the most an arc's polygon may stray from the true circle, in pixels at the tile's zoom; sets vertex density "
                  "(no wasted vertices at low zoom). Assumption: a quarter pixel is invisible.",
    },
    "radius.band": {
        "default": 0.2,
        "source": "LI.26: a domain's radial band as a share of its ring's span (`render/basemap.py` BAND); assumption.",
    },
    "radius.sector_cap": {
        "default": 0.4,
        "source": "LI.26: the composite a sector's top rank reaches before fields lift outward (`radius.py` SECTOR_CAP); assumption.",
    },
    "radius.step_floor": {
        "default": 0.1,
        "source": "LI.26: the least share of the remaining radius a child moves outward of its parent (`radius.py` STEP_FLOOR); "
                  "keeps a child strictly outside its parent; assumption.",
    },
    "radius.step_span": {
        "default": 0.8,
        "source": "LI.26: the share of the remaining radius a child's own rank spans (`radius.py` STEP_SPAN); floor + span < 1; assumption.",
    },
    "radius.prerequisite_margin": {
        "default": 0.1,
        "source": "LI.26: inclusion asymmetry p(b|a) - p(a|b) that gives a co-membership direction (`radius.py` PREREQ_MARGIN); assumption.",
    },
    "layout_sim.pull_cap": {
        "default": 30.0,
        "source": "LI.55: degrees at which an attraction saturates (a Huber pull: linear inside, constant beyond), so one far link "
                  "cannot drag a field across the circle alone while several can; assumption (about the width of a sector's arc).",
    },
    "layout_sim.shift_budget": {
        "default": 300.0,
        "source": "LI.55 / LI.58: the shift (degrees from the prior angle) the median field's full attraction may cause. The angular spring is "
                  "weak by ruling (do not constrain angle too much): the prior is the stability term (LI.25) but may give way far (the budget "
                  "exceeds the shift_max guard, which bounds it in practice); a first run at 100 (k_polar 0.3) is kept in the predictions addendum; the radius, judged on its own scale, is held much harder (k_radial).",
    },
    "layout_sim.k_polar": {
        "default": 0.1,
        "source": "LI.58: stiffness of the weak angular spring to the prior angle (the axes angle, later the previous layout), relative to the median "
                  "field's total attraction (normalised to 1). Derived: pull_cap / shift_budget = 30 / 300, so a field pulled at saturation by the "
                  "median total attraction settles at the budget. This is the stability term of LI.25; the stability metrics show the drift it allows.",
    },
    "layout_sim.shift_max": {
        "default": 120.0,
        "source": "LI.58: hard limit on a field's shift from its prior angle (a third of the circle), a guard so a loose spring can never carry a "
                  "field to the opposite side; assumption.",
    },
    "layout_sim.k_repel": {
        "default": 2.0,
        "source": "LI.55: stiffness of the short-range repulsion between fields closer than the sum of their half-widths, relative to the "
                  "median field's total attraction; twice the attraction per degree so slices keep their order; assumption.",
    },
    "layout_sim.rep_floor": {
        "default": 0.4,
        "source": "LI.55: degrees added to the half-width sum of two fields as the repulsion range, so fields with no evidence (the "
                  "minimum slice) still keep a gap; about a quarter of the mean slot (360 / 247); assumption.",
    },
    "layout_sim.w_overlap": {"default": 1.0, "source": "LI.55: weight of overlap links (judged by runners, weight per link); the reference source."},
    "layout_sim.w_upstream": {"default": 1.0, "source": "LI.55: weight of field-to-field upstream links (a parent field is a close neighbour)."},
    "layout_sim.w_sector": {
        "default": 0.5,
        "source": "LI.55: weight of the pull of a field toward the circular mean of its sector (upstream links, by link weight); a sector is "
                  "broad, so its pull is half an overlap's; assumption.",
    },
    "layout_sim.w_comembership": {
        "default": 0.5,
        "source": "LI.55: weight of learnt conditional co-membership (annotations by runners, noisy, popularity-biased); half an overlap's; assumption.",
    },
    "layout_sim.w_fine": {
        "default": 0.75,
        "source": "LI.55: weight of shared fine children (fine cards linking both fields, a nearness signal from the fine level); assumption.",
    },
    "layout_sim.w_text": {
        "default": 0.5,
        "source": "LI.55: weight of textual nearness (TF-IDF cosine over label, aliases, description and fine children's labels); cheap and "
                  "partly derived from the same words the axes judges read, so half an overlap's; assumption.",
    },
    "layout_sim.w_judged": {
        "default": 0.75,
        "source": "LI.55: weight of judged pairwise relatedness (`relatedness.v1`: one runner verdict 0-10 per field pair, mean over two "
                  "variants scaled to [0,1], times their agreement); a direct judgement of the pair but cheap and a single reading, so the "
                  "weight of shared fine children, below an overlap's; assumption. Off (empty, degradation logged) until answers exist.",
    },
    "layout_sim.judged_floor": {
        "default": 0.3,
        "source": "LI.55: least judged relatedness score (0-1, a verdict of 3 of 10) that counts as signal; below it the pair is judged "
                  "unrelated or barely related, which is the absence of a pull, not a repulsion; assumption.",
    },
    "layout_sim.support_floor": {
        "default": 3,
        "source": "LI.55: least number of annotated items on which a co-membership row stands to count as signal (the file's median support is 2); assumption.",
    },
    "layout_sim.weight_cap": {
        "default": 3.0,
        "source": "LI.55: each source's weights are divided by their median over pairs with signal, then capped at this multiple, so no source's "
                  "tail dominates; assumption.",
    },
    "layout_sim.text_floor": {"default": 0.10, "source": "LI.55: least TF-IDF cosine that counts as textual signal; assumption."},
    "layout_sim.text_topk": {
        "default": 6,
        "source": "LI.55: a field keeps textual signal only to its k most similar fields (and a pair counts if either keeps it), so the dense "
                  "cosine matrix stays a nearness signal, not a haze; assumption.",
    },
    "layout_sim.inherited_stiffness": {
        "default": 0.25,
        "source": "LI.55: share of the polar stiffness a field keeps when it has no axes of its own (its angle is inherited from upstream); assumption.",
    },
    "layout_sim.seriation_lambda": {
        "default": 1.0 / 120.0,
        "source": "LI.60: price of one degree of displacement (slot angle from the axes-prior angle) in units of combined similarity in the "
                  "seriation cost -similarity + lambda x displacement. Derived from the guard, not tuned: a displacement the size of the guard "
                  "(120 degrees) costs one median-strength adjacency (normalised source similarity 1). A sweep is reported as sensitivity only.",
    },
    "layout_sim.seriation_guard": {
        "default": 120.0,
        "source": "LI.60 / LI.25 / LI.58: hard limit (degrees) on a field's displacement in the seriation order; the same value as the force "
                  "simulation's `layout_sim.shift_max` (a third of the circle), so the arms are held to one stability guard; assumption.",
    },
    "layout_sim.seriation_restarts": {
        "default": 8,
        "source": "LI.60: deterministic starts of the seriation heuristic besides the shipped order (3 greedy chains from the fields at "
                  "the first slots, the rest seeded double-bridge kicks of the best order so far); the best cost wins. Compute budget, assumption.",
    },
    "layout_sim.seriation_kick_seed": {
        "default": 60,
        "source": "LI.60: seed of the double-bridge kicks (a fixed number so the heuristic is deterministic); the value carries no meaning.",
    },
    "layout_sim.k_radial": {
        "default": 5.0,
        "source": "LI.58: stiffness of the strict radial spring to the judged radius (LI.26), relative to the median field's total attraction; "
                  "five times the weak angular spring's order of magnitude, so the radius stays at the prior.",
    },
    "layout_sim.radial_pull": {
        "default": 0.1,
        "source": "LI.55: share of the angular attraction that also acts radially (pulls linked fields to similar radii); small, as the radius "
                  "is judged on its own scale; assumption. The radial state is a diagnostic: bands in the build keep the judged radius.",
    },
}

# The reference pool of LI.39: generalist personas aged 40 on the generated population's calibration mix, fixed seeds,
# evidence as of the date below. The constant is derived on these seeds; tests check it on others.
REFERENCE_SEEDS = tuple(range(6000, 6040))
REFERENCE_AGE = 40
REFERENCE_AS_OF = "2026-11-24"
REFERENCE_LEVEL = 0.5


def derive_tone_k(seeds=REFERENCE_SEEDS):
    """The tone constant that puts the reference life's typical touched domain at `REFERENCE_LEVEL`.

    Per persona, the typical touched domain is the median, over the domains a solid imprint names directly (LI.136: a parent gets only a faint log bleed from its
    subdomains, so the anchor reads the named domain, fine or coarse), of the strongest channel's summed luminosity; the reference life is the median persona of that figure. Level = 1 - exp(-S / k),
    so k = S / -ln(1 - REFERENCE_LEVEL). Reads the untoned sums, so it does not depend on the constant it sets."""
    import math
    from statistics import median
    from .generators import life
    from .render import basemap as bmod
    cards = bmod.load_all_cards()
    typical = []
    for sd in seeds:
        p = life.generate_persona(seed=sd, archetype="generalist", age=REFERENCE_AGE, as_of=REFERENCE_AS_OF, pid=f"ref{sd}")
        from . import levels as lv
        raw = lv.raw_sums(p.rows, cards, lv.DEFAULT, REFERENCE_AS_OF)["solid"]
        direct = lv.touched_domains(p.rows, cards, lv.DEFAULT, REFERENCE_AS_OF)
        vals = [max(raw[d].values()) for d in direct if d in raw]
        if vals:
            typical.append(median(vals))
    return median(typical) / -math.log(1.0 - REFERENCE_LEVEL)


def governed(name):
    """The governed default of `name`; unknown names raise KeyError."""
    return GOVERNED[name]["default"]


def membership_fit_floor(prompt_version):
    """The fit floor of a membership prompt version (LI.67): v3 keeps `membership.fit_floor`, v4 and later use `membership.fit_floor.v4`."""
    return governed("membership.fit_floor.v4") if prompt_version >= 4 else governed("membership.fit_floor")

# Event depth (LI.82, `lifeimage/depth.py`): anchors of the normalised depth in [0, 1] (0 the centre: a newborn's or preschooler's
# activity; 1 the rim: frontier work), the default, and the profile thresholds. All are assumptions to be governed; the ordering
# (stage ladder, credential tiers, frontier on top) follows the education ladder (ISCED 2011 levels 0-8) and the author's LI.82 examples.
_ISCED = "ISCED 2011 level ladder (0 early childhood, 1 primary, 2-3 secondary, 5-6 bachelor, 7 master, 8 doctoral) rescaled to [0, 1]; assumption."
GOVERNED_DEPTH = {
    "depth.anchor.birth": {"default": 0.05, "source": "LI.100/LI.90: birth/newborn sits at the baby core anchor (v0: 0.02)."},
    "depth.anchor.baby": {"default": 0.05, "source": "LI.100: average baby (ages 0-2) event anchor."},
    "depth.anchor.preschool": {"default": 0.05, "source": "LI.82/LI.100 (a child learning preschool science sits near the centre); " + _ISCED},
    "depth.anchor.child": {"default": 0.10, "source": "LI.100: average school-age child (ages 3-12) event anchor."},
    "depth.anchor.primary": {"default": 0.10, "source": "LI.100 (school-age child anchor 0.10; v0: 0.12); " + _ISCED},
    "depth.anchor.primary_end": {"default": 0.18, "source": "LI.100 transition toward teen anchor (v0: 0.20); " + _ISCED},
    "depth.anchor.teen": {"default": 0.25, "source": "LI.100: average teenager (ages 13-19) event anchor."},
    "depth.anchor.secondary": {"default": 0.25, "source": "LI.100 (teenager anchor 0.25; v0: 0.30); " + _ISCED},
    "depth.anchor.secondary_end": {"default": 0.28, "source": "LI.100 upper-secondary transition toward adult band (v0: 0.38); " + _ISCED},
    "depth.anchor.undergraduate": {"default": 0.45, "source": _ISCED},
    "depth.anchor.bachelor_end": {"default": 0.55, "source": _ISCED},
    "depth.anchor.graduate": {"default": 0.60, "source": _ISCED},
    "depth.anchor.doctoral": {"default": 0.75, "source": _ISCED},
    "depth.anchor.postdoctoral": {"default": 0.80, "source": _ISCED},
    "depth.anchor.vocational": {"default": 0.35, "source": "Assumption: vocational and on-the-job training sits between lower and upper secondary and a bachelor (ISCED 3-4)."},
    "depth.anchor.novice": {"default": 0.15, "source": "Dreyfus skill model (novice, advanced beginner), rescaled; assumption."},
    "depth.anchor.certified": {"default": 0.40, "source": "Dreyfus competent level; a certificate or licence marks entry-level competence; assumption."},
    "depth.anchor.experienced": {"default": 0.60, "source": "Dreyfus proficient/expert boundary; seniority words; assumption."},
    "depth.anchor.adult_average": {"default": 0.50, "source": "LI.90: average adult activities sit halfway from centre to rim."},
    "depth.anchor.master": {"default": 0.75, "source": "Dreyfus expert; master craftsperson, professor, chief; assumption."},
    "depth.anchor.world_class": {"default": 0.95, "source": "LI.90: one-time unique accomplishments, world records, and global awards rate near the outer edge."},
    "depth.anchor.frontier": {"default": 0.96, "source": "LI.82/LI.90: frontier research, breakthroughs, and unique discoveries sit at the outer edge."},
    "depth.anchor.routine": {"default": 0.20, "source": "Derived evidence only: a stated routine or daily habit is everyday competence; assumption."},
    "depth.anchor.trivial": {"default": 0.12, "source": "Derived evidence only: the catalogue's near-trivial flag (a breath, a sip); assumption."},
    "depth.anchor.peak": {"default": 0.85, "source": "Derived evidence only: the catalogue's rare-peak flag (an Olympic gold); assumption."},
    "depth.anchor.role_junior": {"default": 0.20, "source": "Derived evidence only: junior or student role words in a wave-1 answer's role layer; assumption."},
    "depth.anchor.role_senior": {"default": 0.60, "source": "Derived evidence only: senior or lead role words in a wave-1 answer's role layer; assumption."},
    "depth.default": {"default": 0.30, "source": "Everyday competence when the event states nothing about depth; flagged `default` in output, never counted as support; assumption."},
    "depth.child_age_baby_max": {"default": 2, "source": "LI.100: upper age bound (0-2 years) mapped to `baby` under v1 calibration."},
    "depth.child_age_child_max": {"default": 12, "source": "LI.100: upper age bound (3-12 years) mapped to `child` under v1 calibration."},
    "depth.child_age_teen_max": {"default": 19, "source": "LI.100: upper age bound (13-19 years) mapped to `teen` under v1 calibration."},
    "depth.child_age_preschool_max": {"default": 5, "source": "ISCED level 0 ends at the start of primary (5-6 years); an explicit age at or under this reads as preschool stage."},
    "depth.child_age_primary_max": {"default": 11, "source": "ISCED primary typically ends at 11-12; an explicit age at or under this reads as primary stage."},
    "depth.child_age_secondary_max": {"default": 17, "source": "Age of majority (UN CRC art. 1); an explicit age up to it reads as secondary stage."},
    "depth.frontier_school_cap": {"default": 0.5, "source": "Assumption: below this stage anchor a frontier word lifts depth by `depth.frontier_school_bump` only (a child's discovery is not frontier work)."},
    "depth.frontier_school_bump": {"default": 0.10, "source": "Assumption: lift of a frontier word on a school-stage event."},
    "depth.work_base": {"default": 0.20, "source": "Assumption: depth of a first job at the minimum working age; experience (age) is the only derived evidence for work kinds in the generator."},
    "depth.work_slope_per_year": {"default": 0.012, "source": "Assumption, low confidence: depth gained per year of age beyond the minimum working age (to about 0.6 at 50)."},
    "depth.min_support": {"default": 8, "source": "Assumption: fewest non-default events behind a domain's depth profile (a 5th-95th percentile span needs a spread); thinner domains get none."},
    "depth.profile_pad": {"default": 0.05, "source": "Assumption: share of the 5th-95th percentile spread added each side for the proposed r_min and r_max."},
    "depth.min_width": {"default": 0.05, "source": "Assumption: least proposed r_max - r_min (a domain whose events all sit at one depth still has a width)."},
    "depth.bic_margin": {"default": 2.0, "source": "Assumption: BIC advantage the dual bell needs over the diamond to be chosen (Kass and Raftery 1995: 2 is positive evidence)."},
    "depth.bell_min_weight": {"default": 0.15, "source": "Assumption: least mixture weight of either bell of a dual bell."},
    "depth.bell_min_sep_sd": {"default": 2.0, "source": "Assumption: least distance between the two bell centres, in pooled standard deviations."},
    "depth.bell_sd_floor": {"default": 0.03, "source": "Assumption: lower bound on a bell's standard deviation (anchors are discrete, so a bell cannot collapse on one)."},
    "depth.composite.weight_stated": {"default": 0.70, "source": "LI.87/LI.82: explicit stated stage/tier/frontier cue dominates weak structural fallback while still blending with repetition and domain positioning."},
    "depth.composite.weight_extractor": {"default": 0.45, "source": "LI.87: extractor depth guess or derived text cue share in composite event positioning."},
    "depth.composite.weight_domains": {"default": 0.25, "source": "LI.87: empirical `depth_profiles_v1` domain median share in composite event positioning."},
    "depth.composite.weight_domains_fallback": {"default": 0.15, "source": "LI.87: uncalibrated `card['radius']['composite']` v0 ring fallback weight when empirical domain profiles are absent."},
    "depth.composite.weight_repetition": {"default": 0.25, "source": "LI.87/LI.76: repetition-count signal share (world rarity + entity repetition) in composite event positioning."},
    "depth.composite.world_log10_scale": {"default": 9.0, "source": "LI.87/LI.76: log10 world repetition scale mapping population-common acts (~1e9) to core 0 and unique frontier acts (1) to rim 1."},
    "depth.composite.entity_nth": {"default": 0.40, "source": "LI.87/LI.76: depth contribution for an unnumbered repeat (`nth`) token from `blind.v6` quantities."},
    "depth.composite.entity_outlier_percentile_floor": {"default": 0.90, "source": "LI.87: personal repetition below this population percentile adds no rim lift; only extreme upper-tail outliers lift toward the edge."},
    "depth.composite.entity_outlier_log10_scale": {"default": 2.5, "source": "LI.87: log10 multiple above population median personal count (~316x) that reaches full rim lift."},
    "depth.calibration.daily_freq": {"default": 365.0, "source": "LI.90: high-regularity daily frequency (occurrences/year) anchoring universal actions near core."},
    "depth.calibration.lifetime_span_years": {"default": 80.0, "source": "LI.90: reference human lifespan (years) setting once-in-a-lifetime irregularity 1/80 per year."},
}


# Event generator thresholds and noise parameters (`eventgen/governed.py`).
from .eventgen.governed import GOVERNED_EVENTGEN  # noqa: E402

GOVERNED_TESSELLATION = {
    "tessellation.radial_bins": {
        "default": 10,
        "source": "LI.82: number of radial depth bands across [0, 1] when projecting event developmental/frontier depth onto a domain; assumption.",
    },
    "tessellation.fallback_half_span": {
        "default": 0.22,
        "source": "LI.81, LI.82: half-width around radius composite when a fine domain lacks an empirical depth profile; assumption.",
    },
    "tessellation.kernel_sigma": {
        "default": 0.08,
        "source": "LI.82: Gaussian radial kernel standard deviation around an event's normalized depth across radial bins; assumption.",
    },
    "tessellation.point_radius": {
        "default": 0.032,
        "source": "LI.89: base fuzzy-dot radius in normalised unit-disc coordinates for a direct event point; assumption.",
    },
    "tessellation.bleed_point_radius": {
        "default": 0.055,
        "source": "LI.89/LI.30: wider fuzzy-dot radius for subtle parent-domain bleed glow; assumption.",
    },
    "tessellation.bleed_weight": {
        "default": 0.25,
        "source": "LI.89/LI.30: intensity multiplier for parent-domain bleed points relative to direct event points; assumption.",
    },
    "render.parent_bleed_scale": {
        "default": 0.1,
        "source": "LI.136: scale of a parent domain's faint bleed level from its subdomains' events, level = scale x log(1 + sum of event weight x membership x link weight); assumption.",
    },
    "tessellation.point_hit_px": {
        "default": 22,
        "source": "LI.89: screen pixel search radius for closest-event hover/click hit calculation; assumption.",
    },
}

GOVERNED_RENDER = {
    "render.blur_per_granularity": {
        "default": 0.35,
        "source": "LI.134: render-spot blur sigma in cell edges, the cell edge being sqrt(pi / N) in unit-disc coordinates for N placed domains at the "
                  "image's finest level (`lifeimage/render/shape.py`, `blur_sigma`): the finer the image, the smaller the blur. At 0.35 two spots "
                  "one cell edge apart are 2.9 sigma apart: two peaks with a dip to about 0.7 of the peak (they merge at 2 sigma). Assumption.",
    },
}
GOVERNED.update(GOVERNED_RENDER)

GOVERNED.update(GOVERNED_EVENTGEN)
GOVERNED.update(GOVERNED_DEPTH)

# Fine expansion (LI.86, LI.54, `lifeimage/fine/expand.py`): thresholds of the subdomain candidate generator. All are assumptions to be governed.
GOVERNED_FINEEXPAND = {
    "fineexpand.thin_k": {
        "default": 3,
        "source": "LI.54 (every coarse field has fine domains) and LI.86: a coarse field with fewer fine children than this is thin, children counted by placement (a fine domain under its strongest-tie "
                  "upstream parent only, LI.72). 3 is the first quartile of the audit's any-link count in the v2 draft (`audit_v1.json`, granularity: Q1 3.0, median 6.0); by placement the quartiles are "
                  "2, 5 and 7, so the bar is just above the lower quartile. Assumption.",
    },
    "fineexpand.gap_k": {
        "default": 5,
        "source": "LI.86, LI.77: a field that wave 1 left unreached or thin in events (`gaps_wave1.json`) is also thin when it has fewer fine children than this (just under the median of 6). Assumption.",
    },
    "fineexpand.min_tie": {
        "default": 0.5,
        "source": "LI.71, LI.72 (a leaf sits under its strongest-tie parent): least name-evidence tie of a candidate with a field for the field to be a proposed parent. Same bar as "
                  "`fineaudit.reparent_min_name`, calibrated on a hold-out at precision 0.85 (`audit_v1.md`). Assumption.",
    },
    "fineexpand.dup_jaccard": {
        "default": 0.8,
        "source": "LI.84, LI.86: least Jaccard similarity of stemmed label words between a candidate and an existing domain (or coarse field) for the candidate to be a near-duplicate and dropped. "
                  "Same bar as `fineaudit.dup_jaccard`. Assumption.",
    },
    "fineexpand.near_jaccard": {
        "default": 0.5,
        "source": "LI.86: least Jaccard similarity at which an existing domain is listed beside a candidate as a neighbour for the reviewer (never a verdict). Assumption.",
    },
    "fineexpand.target_children": {
        "default": 6,
        "source": "LI.86, LI.84 (homogeneous granularity): the fine children a thin field is lifted to (the median per coarse field in the audit's any-link count is 6.0); a field takes at most "
                  "this minus its current children, and at least one, so a thin field is lifted to about the median and never padded past it. Assumption.",
    },
    "fineexpand.leaf_min_items": {
        "default": 2,
        "source": "LI.76 (`refine.leaf_min_count`): least statements a refinement leaf candidate was seen on to be proposed. Same bar. Assumption.",
    },
    "fineexpand.leaf_min_parent_score": {
        "default": 0.4,
        "source": "LI.78 (`loop.leaf_parent_score_floor`): least strongest-tie parent score of a refinement leaf candidate to be proposed. Same bar. Assumption.",
    },
    "fineexpand.min_content_words": {
        "default": 1,
        "source": "LI.86: least domain-bearing words (after the leading verb, generic nouns such as information, materials, reports, and task modifiers are dropped) for an O*NET work activity to name a "
                  "domain of activity and not a task step. A communication or paperwork verb needs two. Assumption.",
    },
    "fineexpand.batch_tasks": {
        "default": 25,
        "source": "LI.86 and `prompts/RUNNER.md`: tasks per runner batch (the size at which runners judge each task, as `fine_audit.v1`). Cost bound, not a quality bar.",
    },
    "fineexpand.probe_size": {
        "default": 20,
        "source": "LI.86 (as `fine_audit.v1` probes): tasks per probe kind mixed into the batches: DWAs the rule rejected as task steps, and candidates dropped as duplicates; a runner `accept` on either "
                  "measures a false rejection of the rule. Cost bound. Assumption.",
    },
}
GOVERNED["library.estimate_confidence_cap"] = {
    "default": 0.5,
    "source": "LI.101: the most confidence a prevalence estimate with no source behind it (a Haiku guess, `lifeimage/prevalence.py`) may claim; a published "
              "survey or statistic is not capped. Half: an unsourced guess is no better than a coin flip about its own accuracy. Assumption; to be calibrated "
              "against the real-data rows (`data/library/prevalence_predictions.md`).",
}
GOVERNED["agency.purchase.producer_weight"] = {
    "default": 0.1,
    "source": "LI.114: the `producer` weight of a plain purchase (scope: the choice of what to buy; purchasing is a skill), production-share basis; "
              "it rises toward about 0.3 only on stated grounds of skill, on the causal basis when the choice decided the outcome. "
              "Assumption; to be set by Benefuture governance.",
}
GOVERNED_RADIUS = {
    "radius.anchor.universal": {"default": 0.0, "source": "LI.100: what everyone of every age does all the time sits at the centre (r = 0)."},
    "radius.anchor.baby": {"default": 0.05, "source": "LI.100: average baby (ages 0-2) event sits at 0.05r."},
    "radius.anchor.child": {"default": 0.10, "source": "LI.100: average school-age child (ages 3-12) event sits at 0.10r."},
    "radius.anchor.teen": {"default": 0.25, "source": "LI.100: average teenager (ages 13-19) event sits at 0.25r."},
    "radius.anchor.adult_common": {"default": 0.30, "source": "LI.100: nearly all adults (~100%) sit at 0.30r (inner edge of the adult band)."},
    "radius.anchor.adult_rare": {"default": 0.70, "source": "LI.100: ~5% adult prevalence boundary sits at 0.70r."},
    "radius.anchor.exceptional": {"default": 0.75, "source": "LI.100: top 1% exceptional boundary sits at 0.75r."},
    "radius.anchor.unique": {"default": 1.0, "source": "LI.100: the one person in the world (p = 1 / N_world) sits at the outer rim (1.0r)."},
    "radius.p.adult_rare": {"default": 0.05, "source": "LI.100: prevalence boundary separating the adult log band (100%..5%) from the 5%..1% bridge."},
    "radius.p.exceptional": {"default": 0.01, "source": "LI.100: prevalence boundary entering the exceptional outer log band (p <= 1%)."},
    "radius.n_world": {"default": 8_000_000_000, "source": "LI.100: world population scale N_world anchoring unique p = 1/N_world at r = 1.0."},
    "radius.stage_typical_p": {"default": 1.0, "source": "[P] LI.100/LI7b unruled proposal: cohort prevalence anchoring baby/child/teen before log-interpolating outward to 0.75 at 1%."},
    "radius.frequency_centre_only": {"default": 1, "source": "[P] LI.100/LI7b unruled proposal: recurrence frequency enters only for the universal-daily centre condition (r = 0)."},
    "radius.fallback_invalid_p": {"default": 0.30, "source": "LI.100/LI7b: governed fallback radius when prevalence p is outside (0, 1] after loud degradation."},
    "rarity.privilege.softness": {"default": 0.5, "source": "LI.111/LI.112 author ruling, provisional (to be set by Benefuture governance): share of a context factor's raw log10 shift (log10 of the context rate over the pure share) that enters the privileged score (0.5: half)."},
    "rarity.privilege.max_rarity_factor_up": {"default": 10.0, "source": "LI.113 author ruling (renamed from LI.112 max_log_shift_up), provisional (to be set by Benefuture governance): largest factor by which the privileged p may fall (the score rise) when measured access is lower."},
    "rarity.privilege.max_rarity_factor_down": {"default": 1.778, "source": "LI.113 author ruling (renamed from LI.112 max_log_shift_down, 10^0.25), provisional (to be set by Benefuture governance): largest factor by which the privileged p may rise (the score fall) when measured access is higher; hard enough that identity cannot significantly disprivilege a legitimate outcome."},
    "rarity.privilege.age_marker_reliability": {"default": {"early childhood": 0.9, "middle childhood": 0.85, "adolescence": 0.75, "young adulthood": 0.6, "adulthood": 0.5, "older age": 0.6}, "source": "LI.118 (author: govern with plausible scaling); lead's stage values, provisional (to be set by Benefuture governance): weight (0-1) on the raw log10 shift of the age context rate by the actor's life stage, because age is a noisy marker of temporal-experience privilege, strongest where development dominates, weakest in adulthood, somewhat informative again in older age; no existing proxy-noise handling in credentials.py, so introduced here."},
    "rarity.privilege.age_stage_upper": {"default": {"infancy": 2, "early childhood": 5, "middle childhood": 12, "adolescence": 19, "young adulthood": 34, "adulthood": 64}, "source": "LI.118 assumption: upper age (years, inclusive) of each life stage, used only to read the age marker's reliability when the actor states an age but no stage; infancy reads the early childhood value, above the last bound is older age. Adolescence, middle childhood and infancy follow depth.child_age_teen_max, child_max and baby_max."},
    "rarity.hetus_open_group_age": {"default": 72.0, "source": "LI.117 assumption, low confidence: age at which the HETUS '65 years or over' participation rate is read (a group centre; Eurostat tus_00age)."},
    "rarity.hetus_reference_age": {"default": 47.0, "source": "LI.117 assumption, low confidence: age at which the HETUS 20-74 reference rate is read (the group centre; Eurostat tus_00age)."},
}

GOVERNED.update(GOVERNED_FINEEXPAND)
GOVERNED.update(GOVERNED_TESSELLATION)
GOVERNED.update(GOVERNED_RADIUS)

# LI.119 deterministic extractor (`lifeimage/det_extract.py`, probe stage). Defaults set on the calibration split only (`tools/detextract_probe.py`); see README (Deterministic extractor).
GOVERNED.update({
    "detextract.lsa_rank": {"default": 800, "source": "LI.119: rank of the truncated SVD of the stage-2 matrix (1,897 domains). Best of 100/200/400/800 on the calibration split (LSA top-1 0.27/0.33/0.40/0.41, still rising: at this rank LSA is close to lexical). Assumption."},
    "detextract.knn_k": {"default": 10, "source": "LI.119: neighbours voting in kNN label transfer. Best of 5/10/20/40 on the calibration split (kNN top-1 0.45/0.48/0.40/0.40). Assumption."},
    "detextract.fusion_weights": {"default": {"match": 0.1, "lexical": 0.4, "lsa": 0.0, "knn": 0.5}, "source": "LI.119: weights of the four stages in the fused score; grid of step 0.1 on calibration-split top-1 (top-3 as tie-break). LSA gets 0 here: it adds nothing the lexical and kNN stages do not already give on this gold. Assumption."},
    "detextract.exemplar_weight": {"default": 1.0, "source": "LI.119: term weight of one labelled exemplar statement relative to a domain label token (alias 2, description 1). Assumption."},
    "detextract.stage1_weights": {"default": {"exact_label": 1.0, "exact_alias": 0.9, "normalised_label": 0.8, "normalised_alias": 0.7, "len1": 0.6, "len2": 0.85, "len3": 1.0},
                                  "source": "LI.119: stage-1 score of a match by kind (exact label, exact alias, normalised label, normalised alias) and by n-gram length (1, 2, 3 or more words), divided by the root of the number of domains it names. Assumption."},
    "detextract.escalate_below": {"default": 0.8571428571428571, "source": "LI.119: confidence below which the statement goes to the LLM extractor: the lowest confidence whose calibration-split precision over the items at or above it reaches `detextract.precision_target` with at least 20 items (cal coverage 0.26, precision 0.935; test coverage 0.21, precision 0.814). Refit with the calibrator (`tools/detextract_probe.py --write`). Assumption."},
    "detextract.precision_target": {"default": 0.88, "source": "LI.119: precision the deterministic top-1 must reach on the calibration split at the escalation threshold: the hybrid LLM memberships' precision against gold "
                                    "(`data/gold/membership_wide_predictions.md`, v4 hybrid 0.881). Assumption."},
})
# LI.122 the final matcher (`lifeimage/final_match.py`): the only step that reads rarity research notes; creates bank v4 values. Defaults are provisional assumptions, to be set by Benefuture governance.
GOVERNED.update({
    "finalmatch.shortlist_k": {"default": 12, "source": "LI.122 assumption: most candidate domains per level (coarse, fine) on a final-match shortlist, so up to 24 in all; the union of the deterministic extractor's top domains, the domains matched from the blind labels and the generator's intended domains, padded with statement-similar domains. Same order of size as `labelmap.shortlist_size` (10) plus parents."},
    "finalmatch.det_top_k": {"default": 5, "source": "LI.122 assumption: top domains per level of `det_extract` that enter the shortlist (the extractor's own `top` default)."},
    "finalmatch.max_domains": {"default": 3, "source": "LI.122 assumption: most domains the matcher may give per level; the blind extractions give 3 to 5 labels per relation and a map point is read through its few heaviest domains."},
    "finalmatch.max_new_domains": {"default": 2, "source": "LI.122 gaming guard: most new-domain proposals one answer may carry (a runner proposing many domains is rejected, not truncated)."},
    "finalmatch.promote_min_variants": {"default": 2, "source": "LI.122: independent variant runs of one event that must each propose a matching label under the same parent before a proposal is promoted (the second-variant check)."},
    "finalmatch.promote_label_jaccard": {"default": 0.5, "source": "LI.122 assumption: least token Jaccard (`label_map` tokens) between two proposed labels for them to count as the same proposed domain; same bar as `fineexpand.near_jaccard`."},
    "finalmatch.check_share": {"default": 1.0, "source": "LI.122 assumption: share of the final-match tasks re-run as a check variant (variant 1, shortlist in another order). 1.0 while stages are small (10 to 100 tasks); `labelmap.check_share` (0.1) is the analogue at scale."},
})
GOVERNED["finalmatch.expand_bonus"] = {"default": 0.6, "source": "LI.119 T3 shortlist recall probe (data/library/li119/shortlist_recall_probe_r1_r6.json): support added to a fine domain that is a child of a top coarse candidate (or a parentless fine of the top sector) so it can reach the shortlist; lifts fine recall without displacing the extractor's rank-1 domains (a rank-2 extractor hit carries 0.5)."}
GOVERNED["finalmatch.expand_top_coarse"] = {"default": 5, "source": "LI.119 T3 shortlist recall probe (shortlist_recall_probe_r1_r6.json): top coarse candidates (by support) whose fine children are searched; equals `finalmatch.det_top_k`."}
GOVERNED["finalmatch.expand_sector_fines"] = {"default": 3, "source": "LI.119 T3 shortlist recall probe (shortlist_recall_probe_r1_r6.json): most parentless fines of the top candidate's sector that receive the expansion bonus."}
GOVERNED["finalmatch.denominator_min_share"] = {"default": 0.5, "source": "LI.111(1) plus the rarity gate's x2 claim: least share of the population that the denominator of a pure-rarity figure may be (pure rarity is the class's share of the known population; a denominator under half of it puts the figure more than x2 off). A figure stated as already converted to the whole population (cohort all, the subpopulation rate kept in context_rates or share_global_by_stage) is exempt. Provisional, to be set by Benefuture governance."}
GOVERNED["bank.gate.domain"] = {"default": 0.8, "source": "LI.124: least domain confidence, P(a reviewer would accept this membership), for a domain to enter a bank entry; below it the domain is a candidate with its reason (no renormalisation)."}
GOVERNED["bank.gate.rarity"] = {"default": 0.8, "source": "LI.124: least rarity confidence, P(the true share is within x2), for a rarity figure (share_pure first) to enter a bank entry; the entry needs share_pure at or above it."}
GOVERNED["bank.gate.relations"] = {"default": 0.7, "source": "LI.124: least relation-weight confidence, P(each weight within +/-0.15), for a role's agency mix to enter a bank entry."}
GOVERNED["bank.gate.depth"] = {"default": 0.7, "source": "LI.124: least frequency or duration confidence, P(within x2), for the figure to enter a bank entry."}
GOVERNED["bank.admit_confidence"] = {
    "default": 0.5,
    "source": "DEPRECATED by LI.124 (kept as an alias: the migrated v3 bank and `admit_bank` still use it; the final matcher uses the four `bank.gate.*` gates). LI.121 provisional (author: the bank holds no low-confidence entries): least `provenance.confidence` (and least per-field confidence) for an event-type "
              "entry or field to be admitted into `event_types_v4.jsonl`; below it, or with no stated confidence, it goes to `bank_v4_candidates.jsonl` for the later "
              "refinement mechanism. Equal to `library.estimate_confidence_cap`, so a plain unsourced estimate at its cap is admitted. To be set by Benefuture governance.",
}

# LI.139 rarity approximated from sourced anchors (`lifeimage/rarity_approx.py`, `lifeimage/event_rarity.py`): every coefficient of the share, interval and claim confidence is a threshold to be governed.
# Defaults are provisional assumptions until the back-test (`tools/rarity_calibration.py`, pilot answers) has measured them; the confidence mapping stays UNCALIBRATED, and capped under the gate, until then.
GOVERNED.update({
    "rarity.approx.anchors_min": {"default": 6, "source": "LI.139: fewest nearest anchors a task shows (domain overlap first, then text similarity). Enough that a subset, a sibling and a superset are usually all on the card. Assumption."},
    "rarity.approx.anchors_max": {"default": 10, "source": "LI.139: most anchors a task shows; more only dilutes a Haiku runner's attention (LI.97: tasks stay tiny). Assumption."},
    "rarity.approx.picks_max": {"default": 3, "source": "LI.139: most anchors one answer may pick; a longer chain of loose analogies is a guess with extra steps. Assumption."},
    "rarity.approx.factor_max": {"default": 1000.0, "source": "LI.139 gaming guard: most a factor may scale an anchor up (or down, as the reciprocal); a larger leap is no relation to that anchor. Assumption."},
    "rarity.approx.sibling_factor_max": {"default": 10.0, "source": "LI.139 gaming guard: a comparable sibling is within this factor of its anchor either way; a sibling needing more is a subset or superset of something else. Assumption."},
    "rarity.approx.band_max_ratio": {"default": 10.0, "source": "LI.139: widest low-to-high band (high / low) a pick may state; a wider band says no basis, which is its own answer. Assumption."},
    "rarity.approx.band_z": {"default": 1.645, "source": "LI.139: the stated low-high band is read as a 90% interval of a log-normal error, so its log-sd is ln(high/low) / (2 x this z). Assumption."},
    "rarity.approx.sigma.subset": {"default": 0.5, "source": "LI.139: log-sd (natural log) of the error of anchor x factor when the event is a subset of the anchor's class (the class is known, the fraction is guessed). Assumption, to be fitted by the back-test."},
    "rarity.approx.sigma.sibling": {"default": 1.0, "source": "LI.139: log-sd of the error through a comparable sibling (a neighbour class's rate carries over loosely). Assumption, to be fitted by the back-test."},
    "rarity.approx.sigma.superset": {"default": 0.8, "source": "LI.139: log-sd of the error when the anchor's class is a part of the event (a floor for the event). Assumption, to be fitted by the back-test."},
    "rarity.approx.anchor_independence": {"default": 0.5, "source": "LI.139: how independent the errors of several anchors are, n_eff = 1 + this x (n - 1); 0 means the anchors share one error, 1 fully independent. Assumption (anchors near one event share their blind spots)."},
    "rarity.approx.single_spread": {"default": 0.7, "source": "LI.139: log-spread charged when the answers hold one value only (no disagreement can be measured, so none is assumed to be absent). Assumption."},
    "rarity.approx.interval_z": {"default": 1.0, "source": "LI.139: multiples of the spread between anchors and variants (log-sd) that widen the reported interval beyond the stated bands. Assumption."},
    "rarity.approx.min_variants": {"default": 2, "source": "LI.126 two variants: an event gets an approximated rate only when this many variants each pick anchors (one variant saying no_basis leaves it unsourced)."},
    "rarity.approx.uncalibrated_cap": {"default": 0.6, "source": "LI.139: most claim confidence the mapping may give until it is calibrated by back-test; below `bank.gate.rarity`, so an uncalibrated approximation cannot enter the bank. The 0.5 rule (LI.124) forbids a coin-flip claim; this is a named, conservative one. Assumption."},
    "rarity.approx.min_calibration_n": {"default": 30, "source": "LI.139: least held-out cases for the confidence mapping to count as calibrated; below it the mapping stays capped. Assumption (a 90% lower bound can clear 0.8 only from about 12 hits in 12 and above; 30 gives the isotonic bins room)."},
    "rarity.approx.wilson_z": {"default": 1.28, "source": "LI.139: z of the one-sided Wilson lower bound on a calibration bin's observed within-x2 coverage (about 90%), the claim being the conservative end so it is honest, not hopeful. Assumption."},
    "rarity.approx.report_z": {"default": 1.96, "source": "LI.139: z of the two-sided Wilson interval printed beside each coverage of the back-test report (about 95%). Reporting only; no gate reads it. Assumption."},
    "rarity.approx.max_confidence": {"default": 0.9, "source": "LI.139: most claim confidence an approximation may carry even when calibrated (truth levels never reach 1, author ruling 8.33). Assumption."},
})


# LI.141 rarity gates by tier and all-age normalisation; LI.142 rarity by derivation. Every value is a threshold to be governed; defaults are the author's (LI.141 a) or the lead's provisional readings.
GOVERNED["rarity.fit.exact"] = {"default": 0.9, "source": "LI.141(a) author-approved: sourced rarity confidence, P(true share within x2), when the source's class and population are the event's own (exact class and population)."}
GOVERNED["rarity.fit.other"] = {"default": 0.8, "source": "LI.141(a) author-approved: sourced rarity confidence when the class is exact but the population or year differs (a survey group, a median over countries, an earlier year)."}
GOVERNED["rarity.fit.proxy"] = {"default": 0.65, "source": "LI.141(a) author-approved range 0.6 to 0.7 (midpoint): sourced rarity confidence when the source's unit is a proxy of the event (a count of procedures, applications or per-language pupils for persons)."}
GOVERNED["bank.gate.rarity_approx"] = {"default": 0.8, "source": "LI.141(b), lead reading: least rarity confidence for an approximated figure to enter a bank entry, P(the true share is within x4); the back-test of 40 events had 26 of 31 within x4 (Wilson 67-93%). The sourced gate `bank.gate.rarity` (x2) is unchanged."}
GOVERNED["rarity.approx.tolerance"] = {"default": 4.0, "source": "LI.141(b): the factor of the approximated tier's claim (x4); the sourced tier's is x2."}
GOVERNED["rarity.allage.max_approx_share"] = {"default": 0.2, "source": "LI.141(c), lead reading: a row stays `sourced` while the approximated outside-group part is under this share of its all-age rate, else `approximated`. At 0.2 an outside part wrong by x4 moves the total by 0.8 + 0.2 x 4 = 1.6 at most, inside x2."}
GOVERNED["rarity.allage.outside_zero_min_group_share"] = {"default": 0.5, "source": "LI.141(c) fallback guard: while the outside group is counted zero (no approximation yet), a group under this share of the population can put the all-age rate more than x2 off (the outside rate may match the group's), so the claim is capped under the rarity gate. Assumption."}
GOVERNED["rarity.derive.max_ops"] = {"default": 3, "source": "LI.142 gaming guard: most operations in one derivation chain; a longer chain is a story with extra steps (each factor adds error the claim would have to pay). Assumption."}
GOVERNED["rarity.derive.max_figures"] = {"default": 4, "source": "LI.142 gaming guard: most registry figures one derivation cites. Assumption."}
GOVERNED["rarity.derive.max_assumptions"] = {"default": 3, "source": "LI.142 gaming guard: most bridging assumptions one derivation states; each is shown in the notes and pays its band in the claim. Assumption."}
GOVERNED["rarity.derive.assumption_total_max"] = {"default": 3.0, "source": "LI.142 gaming guard: the product of the assumption factors stays within this factor either way, so no assumption chain can silently inflate or deflate the result beyond the claim's own x4. Assumption."}
GOVERNED["rarity.derive.band_max_ratio"] = {"default": 4.0, "source": "LI.142: widest low-to-high band of one assumption (tighter than an anchor's); a wider band says the assumption bridges nothing. Assumption."}
GOVERNED["rarity.approx.min_bin_n"] = {"default": 8, "source": "LI.141(b) fix: fewest held-out cases in a calibration bin before it is pooled into the bin below it (the monotone step lets one thin top bin lower every claim: one hit in one case has a one-sided Wilson lower bound of 0.38). Assumption."}

# P.LI140.8 sourced depth from HETUS time use (`lifeimage/sf_hetus.py`). Both are thresholds to be governed; by analogy to LI.141(a).
GOVERNED["source_depth.hetus.fit.exact"] = {"default": 0.8, "source": "P.LI140.8, by analogy to LI.141(a) `rarity.fit.other`: confidence (P(within x2)) of a HETUS time-use figure when the activity is the event's own (a specific activity, fit exact) but the figure is the survey's median over countries for the 2010 round and for all adults. Assumption; the depth gate `bank.gate.depth` is 0.7."}
GOVERNED["source_depth.hetus.fit.proxy"] = {"default": 0.65, "source": "P.LI140.8, by analogy to LI.141(a) `rarity.fit.proxy` (0.6 to 0.7, midpoint): confidence of a HETUS figure when the activity is broader than the event (an aggregate, a catch-all, or a runner's `broader` fit). Under `bank.gate.depth`, so a proxy waits as a candidate. Assumption."}

# P.LI140.9 sourced depth for education events (`lifeimage/sf_edu.py`). Thresholds to be governed; by analogy to LI.141(a) and (c).
GOVERNED["source_depth.edu.fit.exact"] = {"default": 0.8, "source": "P.LI140.9, by analogy to LI.141(a) `rarity.fit.other`: confidence (P(within x2)) of a nominal programme duration from the European Commission's ECTS credit ranges (midpoint of the range, within x1.17 of either end) weighted by the class's own level mix from the same year's Eurostat tables (the exact class and population); the doctoral part, derived, may be at most `source_depth.edu.max_approx_share` of the weight. Assumption; the depth gate `bank.gate.depth` is 0.7."}
GOVERNED["source_depth.edu.fit.proxy"] = {"default": 0.65, "source": "P.LI140.9, by analogy to LI.141(a) `rarity.fit.proxy` (0.6 to 0.7, midpoint): confidence of an education duration when a runner named a level at a `broader` fit (the event is part of the level, or the level also covers quite different things). Under `bank.gate.depth`, so a proxy waits as a candidate. Assumption."}
GOVERNED["source_depth.edu.max_approx_share"] = {"default": 0.2, "source": "P.LI140.9, by analogy to LI.141(c) `rarity.allage.max_approx_share`: a mixed-level class stays `sourced` while the derived doctoral level is under this share of its weight (a doctoral duration wrong by x4 then moves the mean by 0.8 + 0.2 x 4 = 1.6 at most, inside x2), else its duration is `approximated` (gated on the back-test claim). Assumption."}
GOVERNED["source_depth.edu.doctoral_bias_band"] = {"default": 2.0, "source": "P.LI140.9: the factor the untestable assumption of the doctoral derivation (that the stock-over-flow ratio of doctoral education runs above its nominal duration by the same bias as levels 5 to 7) may cost; the claim P(within x4) of the derived doctoral duration is the back-test's P(within x4 / this band) = P(within x2). Assumption, to be replaced by a source of doctoral duration."}
GOVERNED["source_depth.edu.min_graduates"] = {"default": 50, "source": "P.LI140.9: fewest doctoral graduates in a field's cell (EU-27, one year) for its own enrolled / graduates ratio to stand; a thinner cell falls back, loudly in the basis, to the all-field doctoral ratio. Assumption (a count below 50 moves by more than x1.2 on a unit of rounding or one institution)."}
