# Category audit of the cleaned, enriched bank (LI.144), 2026-12-22

Bank: `data/library/li144/bank_events_enriched.jsonl` (1,739 events) at main 6202467. Whole-bank counts plus a random sample of 30 (seed 20261222), read by the lead. Rates from 30 items are rough (±0.15).

Whole bank: primary domain fine 1,696, coarse 43; one primary plus at most one second domain (1,044 have one); no form/content/outcome/setting chains. Agency changed by enrichment on 658 (38%); the two agency judges disagree on 413 (24%). 611 events have a proposition whose subject is not the focus.

Issues found (to fix):
1. No per-facet chains (LI.71/LI.72; LI.145 placement order). The bank cannot train or score fine-to-coarse placement until each event carries a chain per facet. Largest gap.
2. Sense collisions on a shared word: seismic tomography placed on cross-sectional imaging (medical); forensic document examination on graphology (personality reading). About 2 in 30.
3. Topic placed instead of the act (form): research on festival attendance placed on live cultural events; bridge-joint failure documentation on classical mechanics, not structural failure analysis; using a visa waiver placed on diplomatic relations (the diplomats' act, not the subject's: failure 1 at the domain level). About 4 in 30.
4. Coarse primaries where a leaf exists: court complaint on legal system (civil litigation), excavation training on history of science (archaeological fieldwork). 43 in the bank.
5. Propositions without an about-subject flag: other actors and objects as subjects (the doctor adjusted the dosage; the gastrectomy reduces capacity; the workshop taught). Purpose clauses ("to model sea-level rise") are listed as performed acts; they are intended outcomes.
6. Agency unstable: producer and investigator split inconsistently for the same kind of act (measuring ice velocity investigator; sequencing DNA to reconstruct history producer); fitting one's own hearing aid marked producer.
7. Second domains are a mix of setting, content and topic with no relation type (statistics, disaster experience, religious community).

Step 2 bake-off (local, CPU, 508 held out, with lexicon): granite-r2 leaf@1 0.55, @30 0.96, wrong coarse 0.27, sense error 0.40; Qwen3-Embedding-0.6B 0.51, 0.95, 0.28, 0.26; BGE-M3 0.40, 0.90, 0.39, 0.33; EmbeddingGemma errored. The labels being scored carry issues 2-4, so these are upper bounds against a flawed gold.
