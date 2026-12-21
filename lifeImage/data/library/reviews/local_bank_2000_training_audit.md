# Local 2,000 bank as training and relation-mining material (LI.143), lead audit 2026-12-21

Data: `lifeImage/data/library/local_loop/` on main `6e04b18` (1,754 local events + 223 bank_v4 + 23 drafted), 463 proposals, 559 implication edges. Lead read 40 random local events.

## Fit for the extractor's failure types
- **Leaf domains (failure 2): good as prototypes.** 444 leaves, about 4 events each; 13 events name a domain absent from the graph and proposals; 15 duplicate statements. Labels are right by construction (each statement was written for its leaf), so they suit leaf prototypes and the step-2 shortlist and step-3 reranker positives, not evaluation.
- **Trivial-word coarse errors (failure 3): the bank feeds them.** 56% of statements share a word stem with their own leaf name (976/1,754): a model trained on it learns that the leaf's word decides the leaf. Sample cases: a museum visit about glaciers under glacial moraine documentation; a Celtic archaeologist under Celtic language studies. Hard negatives are absent.
- **Subject attribution (failure 1): no signal.** One actor per event; 16 of 1,754 mention a second person (a client, a son, a team); no statement about someone else that must be discarded; no (subject, verb, content) splits (the 2026-12-16 task's item 4 is not done).
- **Agency: about 10% wrong in the sample (4/40)** and skewed to producer (872, 50%): a client meeting a financial adviser as producer; learning bushcraft as producer competence; receiving a bionic hand as consumer rather than beneficiary.
- **Relation types (failure 4): subject-to-domain only.** `relation_type` is the subject's relation to the domain (setting, outcome, form, content, competence); there are no relations between people. The 559 implication edges are domain co-occurrence statistics (lift, conditional probability): a useful prior for the step-2 shortlist, not relation-type training.
- **Multi-label: thin.** 1,609 events carry one domain only (140 have one extra fine domain).
- **Style:** 374 first-person statements, the rest third-person present or past; closer to biography prose than the earlier "At NN," template (18 left), but no long, citation-laden or multi-clause sentences of the Wikipedia kind.

## To make it training material
1. Repair: map the 13 unknown domains, drop the 15 duplicates, re-judge agency (main/check), add a second domain where the event spans two.
2. Split every event into (subject, verb, content, agency per verb), the step-1 target.
3. Generate hard negatives per leaf: the leaf's word in an unrelated sense (failure 3), and the same event told about a second person so the subject must change or be discarded (failure 1).
4. Relations: mine people-to-people relations from Wikidata-backed biography sentences (public figures, no minors, evaluation articles held out), since the bank has none.
5. Keep gold and the Wikipedia evaluation articles out of training; score each failure type before and after.
