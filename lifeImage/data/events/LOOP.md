# Recursive generation loop toward a world match (LI.78)

Design and tooling only: no batch has been run. Code `lifeimage/generation_loop.py`, command line `tools/generation_loop.py`, prompt `prompts/gen_events.v1.md`, tests
`tests/test_generation_loop.py`, thresholds under `loop.*` in `lifeimage/governed.py`. It extends the waves of `WAVES.md` (a generated round is a catalogue wave numbered 100 + round,
source `generated`) and consumes the gap report (`gaps_wave1.md`).

Aim: the domain list and the statement corpus converge on a list that a new batch of typical events no longer changes, which is the working meaning of a world match here.
That is a claim about this pipeline's own fixed point, not about the world: the generated statements are model-written, so the loop can confirm coverage and consistency, and
only the source databases (time use, occupations, skills) and real extracted events can show a gap the model shares. Their coverage is therefore a metric of each round.

## One round

1. Coverage count (`domain_universe`, `counts_from_gaps`, `counts_from_resolved`, `underserved`): statements mapped to each domain at three levels, the 247 coarse fields, the 1,634
   fine domains, the leaf candidates of the refinement log (`candidates_v1.jsonl`, distinct normalised labels, items summed over corpora). With the blind answers present the count is exact
   (distinct statements per domain through the upstream links); without them it is read from `gaps_wave1.json`, where coarse counts are events (an upper bound on statements, so the under-3
   count is a lower bound) and a reached fine domain has an unknown count of at least one.
2. Generation (`generation_orders`, `build_gen_batches`, prompt `gen_events.v1`): every domain below `loop.min_statements` (3) is ordered, coarse before fine before leaf, cut at
   `loop.round_domain_cap`; one task of `loop.domains_per_batch` (25) domains per batch, so each Haiku runner gets one small task; each domain gets 3 to 5 typical statements, varied in
   scale and span (two `suggested_bands` per domain rotate by hash), generic people only, no real private person. Statements are written in the catalogue's row schema (`to_rows`).
3. Blind map: the new statements go through the frozen blind prompt (`two_pass.build_blind_batches`, version 7, set `gen<NN>`); nothing about the domain list is in that prompt, so the
   map does not see the domain it was generated for.
4. Refine (`tools/domain_refine.py --blind-version 7 --sets gen<NN> --corpus gen<NN>.blind.v7`): synonyms of existing domains, leaf candidates under their strongest-tie parent, new
   senses (a label of an existing domain used in a different sense, from the review of the disputed placements). Proposals for review; the domain list is updated only by the author's or
   the membership rules' acceptance (as `domain_refine` already states).
5. Repeat on the updated list: new domains and still-thin domains are the next round's orders.

## Round metrics (`round_metrics`)

- new-domain rate: new domains (leaf candidates, new senses, accepted synonyms that add an alias are counted apart) per statement mapped in the round;
- share of domains with at least 3 statements, per level and overall (domains with an unknown count are reported apart, never counted as covered);
- source-database coverage per round: ATUS third-tier activities exact-matched (wave 1: 15.1%), O*NET work activities (0 of 9, a nine-record pool until the full list is added), ESCO
  skills and occupation groups, HETUS, as `gap_report` computes them; the rule reads the gain per round;
- drift: agreement of a re-map sample (below).

## Stopping rule (`stop_decision`, governed)

Converged when, for `loop.quiet_rounds` (2) rounds in a row, the new-domain rate is under `loop.new_domain_rate_floor` (0.02) and no source's coverage gained `loop.source_gain_floor`
(0.01), and the share of domains at the minimum is at least `loop.share_ge3_target` (0.95). Otherwise the loop continues, never past `loop.max_rounds` (6), which halts it for review.
All of these are thresholds to be governed later, with source and assumption in `governed.py`.

## Guards

- Runaway generation: per-round caps, `loop.round_domain_cap` (1,500 domains ordered, and new domains logged) and `loop.round_statement_cap` (7,500 statements); a round over a cap halts
  and waits for review, it does not truncate silently. The first round's 3,896 under-3 domains are cut to 1,500 and the rest roll into round 2.
- Generation validity (`validate_gen_answers`): every input domain once in order; 3 to 5 statements; 6 to 40 words; bands among the six; at least two scale and two span bands once a
  domain has four statements; a private-person pattern (email, link, long number, titled name) rejected; near-duplicates (ratio >= 0.9) rejected against the corpus and the batch. A
  batch with a problem is re-run, never patched.
- Drift: each round re-maps `loop.drift_sample` (100) generated statements with another variant (`drift_sample`, `drift_report`); agreement is the Jaccard of the two domain sets at
  `membership.agree_floor`; under `loop.drift_agreement_floor` (0.7) the loop halts. A second drift check is the share of generated statements that the blind map places in the domain
  they were generated for (the loop's own round trip), reported per level.
- Self-confirmation: the generator sees domain labels, the mapper does not; a domain whose statements map elsewhere is a finding (sense drift or a poor label), not a failure.

## Dry run on the current data

`python3 tools/generation_loop.py dry-run` (basis `gaps_wave1.json`; no model):

| Level | Domains | Under 3 statements (known) | Count unknown (at least 1) |
|---|---|---|---|
| coarse fields | 247 | 62 (26 unreached, 36 thin; a lower bound, events stand for statements) | 0 |
| fine domains | 1,634 | 1,256 (no mapped event; a lower bound: of the 378 reached, those with 1 or 2 are not known here) | 378 |
| leaf candidates (`parent_score >= 0.4`) | 1,500 (3,422 filtered out of 4,922) | 837 (down from 2,578 unfiltered) | 0 |
| total | 3,381 | 2,155 (down from 3,896 unfiltered) | 378 |

Round 1 orders 1,500 domains (62 coarse, 1,256 fine, 182 leaf) in 60 batches of 25, cutting 655 (down from 2,396 unfiltered) for round 2; uncapped it is 87 batches (down from 156). Expected output 4,500 to 7,500 statements. The governed parent-score floor (`loop.leaf_parent_score_floor = 0.4`) filters out 3,422 noisy/low-score leaf candidates before ordering (`domain_universe(..., min_parent_score=0.0)` retains all 4,922).

## Pre-registered predictions for round 1 (not run)

Confidence 0.6 as one bundle; ETA one day of runner time after the batches exist.
1. At least 90% of generation answers pass the validator on the first run (the near-duplicate and variation checks are the likely failures).
2. After round 1 mapped, the share of coarse and fine domains at 3 statements reaches at least 0.8 (now 0.75 for coarse counting events as statements, at most 0.23 for fine).
3. The new-domain rate of round 1 is above 0.1 (wave 1 logged 2,645 two-item leaf candidates over 1,806 statements), and falls under 0.02 by round 4 to 5 or the loop halts at `loop.max_rounds`.
4. Drift agreement of the re-map sample is at least 0.7.
5. ATUS exact coverage rises from 15.1% by at least 10 points over the loop (the generated statements for the time-use fields are the main path), and O*NET stays low until its full list is loaded.

## Addendum before round 1: targets after label_map and LI5b (pre-registered 2026-12-05, before the label_map ingest)

Round 1's targets are rebuilt after the label_map.v1 ingest (mapped coverage) and LI5b's accepted candidates (`loop_targets_v1.json`, 648 targets now). Confidence 0.6 each; ETA when the dispatcher's label_map ingest lands.
6. Fine domains with no mapped event fall from 1,256 to at most 900 once wave-1 labels are mapped to fine domains (label_map shortlist recall 0.92; most of the gap is mapping, not coverage).
7. The rebuilt round-1 target set (under 3 statements, leaf floor 0.4, plus accepted LI5b candidates) is between 900 and 1,500 domains, so round 1 fits in at most 60 batches of 25 without the cap cutting it.
8. Fine domains LI5a flagged for pruning (34) gain no mapped support; if more than 3 gain support of 3 or more, the prune rule is too loose and is revised before the fine_audit batches run.

## From co-occurrence to typed, directed relations (LI.79)

The loop's maps also feed domain-domain relations. Association between domains is a causal relation, to be treated as such eventually; co-occurrence is evidence, not the relation.
Path (not built here; design in `data/coarse/weak_assoc_scrutiny.md`): symmetric co-occurrence of generated and mapped events, then temporal order (A before B within a window against B's
base rate, per ordered pair; `cooccurrence.Counts.before` keeps the order and the report carries it), then extracted layer-D `causes`, `part_of` and `enables` links lifted to domain
pairs, then typed edges (prerequisite, enables, causes, part-of).

For this loop: generated statements are single events and carry no order; only the blind map's relational block (links between events of one statement) and the generator's lives give
order, so the loop does not by itself produce directed evidence. A generation order that asks for a short sequence per domain (what comes before and after a typical event) is a possible
later prompt, and its output is model-written, so it would be a hypothesis. Cautions: common causes (life stage), selection (what the model thinks typical), and generator bundling
(a statement that names two domains in one sentence is a bundle, as `sports_event` names betting).

## Not built

The label-mapping pass (`label_map.v1`, another task) will supply the mapping of blind labels to domains that step 4 should read; until it lands the refine step uses the exact and
normalised label matches of `domain_refine`. No runner has been given a batch; round 1 starts on the author's go-ahead after review of this design and of the prompt.
