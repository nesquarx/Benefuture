# Refinement log (LI.68)

A refinement candidate is a domain an agent found plausible for an event item that the membership rule did not accept. Sources (the last two are corpus aggregates, see "Blind answer feed" below):

- `unjudged`: the agent listed it as a secondary domain on a calibration control, and the gold set names it neither fair nor bad.
- `near_floor`: the agent rejected it with fit = floor - 1 (floor 4 for prompt v3, 5 for v4), and the gold set does not judge it.
- `blind_unmatched` (LI.70): a blind label of two-pass extraction (pass 1 never sees the domain set) that matched no domain and that the pass-2 mapper reviewed as a `new_domain_candidate` (a proposed label, gloss, nearest existing domains and a proposed parent; the record's `domain` is `new:<slug>`, `fit` the blind fit, `listed` the nearest domains). Labels reviewed as `noise` are not logged.
- `disputed`: only one of the two variants listed it, and the gold set does not judge it.
- `blind_frequency` (LI.76): a blind label's frequency per facet over a corpus of validated blind answers (not a candidate domain; counted by source in the summary only).
- `leaf_candidate` (LI.76): a blind label that matches no domain, seen on enough items, with its proposed parent.

`candidates_v1.jsonl` has one record per item, relation, domain, source, prompt version and variant (item id and text hash, fit, the
domains listed beside it). It is append-safe and sorted by key. `summary_v1.json` counts, per domain, how often it is a candidate
and from which source, and per (candidate, listed domain) pair how often they co-occur in an answer. The calibration judge
(`tools/build_membership_wide.py judge|refine`) and the ingest (`ingest kinds|snippets`) write both; `refine` backfills from existing
calibration answers.

How it feeds, by review (a recorded ruling), never automatically:

1. Gold-set completion: unjudged and near-floor domains on control items are reviewed and added to a control's `fair` or `bad` list,
   which tightens the membership battery's precision metric.
2. Fine-domain proposals: a domain that recurs as a candidate across items, or that candidates keep pointing near, suggests a
   missing or too-coarse fine domain.
3. Domain-domain links: a candidate that co-occurs with a listed domain across many answers is a proposed link between the two.

None of it changes memberships: a candidate enters a membership only by passing the floor in a later answer.

## Synonym log (LI.70)

`synonyms_v1.jsonl` is written by the two-pass ingest (`lifeimage/two_pass.py`): one record per (blind label, domain id) the mapper matched, with
`count` (observations: item, variant, pass-1 answer, label), distinct `items`, `kinds` (`exact`: the label equals the domain's label or an alias;
`synonym`: another wording of the same category), `relations`, `match_mean` (the mapper's confidence) and the `cells` that make a re-ingest
idempotent. It feeds domain aliases by review, never automatically: a `synonym` that recurs across items is a candidate alias of the domain.

## Blind answer feed (LI.76)

`lifeimage/domain_refine.py` (`python3 tools/domain_refine.py`) aggregates validated pass-1 answers of `blind.v5` and later (earlier versions are refused) over a corpus
(named, default `blind.v<N>`; an event is one event of one variant's answer, a label counts once per event). It makes no model call and never writes memberships. Outputs:

- `candidates_v1.jsonl` / `summary_v1.json`: records with source `blind_frequency` (one per facet and label: `events`, `items`, `world_frequency`, `matched` existing domains; the
  domain is `blind:<slug>`, a label namespace) and `leaf_candidate` (one per leaf: domain `new:<slug>`, `parent`, `parent_score`, `listed` the co-occurring existing domains,
  strongest first). Item = the corpus name, variant -1 (pooled over variants). A re-run on a corpus replaces that corpus's aggregates; other corpora and sources are kept.
- `label_cooccurrence_v1.json` (the latest corpus): `label_pairs` (labels sharing at least `refine.pair_min_count` events), `domain_pairs` (domains an event's labels resolve to,
  all kept), `domains` (events per domain), `labels` (events per label). The input to the LI.60 placement clean-up: compare each field's layout neighbours with the domains it
  co-occurs with in events.
- `blind_synonym_candidates_v1.jsonl`: a blind label that matches an existing domain label or alias, `exact_label`, `exact_alias` (the same text, case aside) or `normalised_label`,
  `normalised_alias` (the same after case, punctuation and spacing are dropped), with `new_alias` set where the spelling is not yet a label or alias of that domain. Matching is
  by text only. It feeds domain aliases by review, like the pass-2 synonym log.

A leaf candidate is a label matching no domain label or alias (and not already mapped in `synonyms_v1.jsonl`) seen on at least `refine.leaf_min_count` distinct items. Its proposed
parent is the strongest co-occurring existing domain (LI.71, placement by strongest tie): over the events carrying the label, the domain with the highest Dice score
2 x shared events / (label events + domain events), ties by shared events then id; a label with no co-occurring domain has none. The domains of an event are those its labels
match by label or alias or that the pass-2 synonym log already placed (placement evidence only). Its world frequency (the LI.76 world count) is the share of the corpus's events that
carry the label: a corpus frequency of the pilot sample, a stand-in until base rates from population data exist, a candidate input to radial position (LI.26, LI.72). Like every
record here it is reviewed, never applied automatically.

## Label map (LI.77, `label_map.v1`)

Wave 1's blind labels count as reaching a domain only on a label or alias text match, so 26 coarse fields look unreached for want of a mapping pass. `lifeimage/label_map.py`
(`python3 tools/label_map.py prepare|ingest`) is that pass. No model runs in the tool; the batches go to runners (`prompts/label_map.v1.md`, `prompts/RUNNER.md`).

- Label set: per facet, every blind label seen on at least `labelmap.min_count` distinct statements that matches no domain label or alias exactly or after normalisation. Record:
  `label_map_prepare_v1.json` (counts, shortlist recall, batch counts; the labels are rebuilt from the gitignored answers).
- Shortlist: the top `labelmap.shortlist_size` domains (sectors, coarse fields and fine domains) by TF-IDF cosine similarity of the label and its gloss to a domain's label, aliases, description
  and placement parent, plus up to `labelmap.parent_candidates` placement parents of those as parent-level candidates, so a label whose own domain is missed can still be placed under its
  field. Recall is measured on the known exact and normalised matches with the matching label or alias text hidden from the domain (the hardest fair test): the plain top 10 holds
  the domain for 0.65, the domain or an ancestor for 0.77; with the parent-level candidates the domain or an ancestor is on the shortlist for 0.92 (target 0.85).
- Task: the label, facet, gloss, two example statements and the shortlist; the runner returns up to 3 matches (domain id from the shortlist; kind `synonym`, `narrower`, `broader`, `related`;
  confidence 0 to 10) or `none` with the best rejected candidate. Main batches `label_map.v1.wave1.part<n>.jsonl` (25 tasks, variant 0); the check set `label_map.v1.wave1.check.part<n>.jsonl`
  (`labelmap.check_share`, 10% of the labels, variant 1: a different shortlist order) measures agreement on the top match.
- Ingest (`label_map.ingest`): kind `synonym` into the synonym log (cells `label_map|<facet>|<label>|<domain>`, match = confidence / 10); `narrower` into `leaf_candidate` records (item
  `label_map.wave1|<label>`, `parent` the matched domain, strongest tie by Dice score of events when several); `broader` and `related` into `label_map_relation` records (the matched domain,
  `kind`, `listed` the label's other matches: a domain-domain relation candidate); `label_map_v1.jsonl` (every label's matches), `label_map_events_v1.jsonl` (per event, the domains its
  labels map to, weight = label weight x confidence / 10) and `label_map_summary_v1.json`. Matches under `labelmap.min_confidence` are dropped. Nothing enters the canonical domain files.
- Predictions (pre-registered before any answer, `label_map_predictions.md`): coarse fields reached 221 to at least 240; event-level field-pair coverage (support 2 or more, the gap report's
  measure) 2.0% to at least 5%; check-sample agreement on the top match at least 70%.
