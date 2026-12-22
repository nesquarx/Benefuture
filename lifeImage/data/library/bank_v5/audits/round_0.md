# Bank audit, round 0 (baseline, old format)

Sample: `audit0.jsonl`, 100 entries, all read against the domain cards. Ids omit the `lcev.` prefix. An entry can appear in several categories. Absent status, about_focus and relation chains are not counted. The old agency names (investigator, consumer, victim) are not counted as faults in themselves.

**Result: FAIL.** Faulty entries: **66 in 100** (limit 5). If category L1 is limited to its 15 severe cases, 57 in 100.

| | Entries |
|---|---|
| Statement itself bad (regenerate) | 25 |
| Label faults (relabel) | 59 |
| Both | 18 |
| Statement bad only | 7 |
| Labels bad only (statement can be kept) | 41 |
| Clean | 34 |

No real private person was identified. Life stage is not labelled in this format, so check 7 was only partly testable. Judgements of plausibility and of "most specific domain" are one auditor's; the counts in S1, L4 and L6 could move by a few entries either way.

## A. Statement faults (regenerate)

### S1. Implausible or contradictory scene: 9
- Ids: 30556499deeb.01, 6c8c10dee75b.02, 169c9a6806b4.03, 052b7bc7134c.02, c7fc3196b49f.03, 471765b3c4fe.01, 7fa232e9698c.03, 70353ceea46d.01, f05036cee8e9.00
- Example: `471765b3c4fe.01`: a deed's "origin in 18th-century Chandigarh", a city founded around 1950. Also: water *quality* data used to update *flood* works (`052b7bc7134c.02`); shells detonating "over crowds" called safe (`70353ceea46d.01`); jungle trekking "in Medan", a large city (`7fa232e9698c.03`); a trade agreement settling temple boundaries (`6c8c10dee75b.02`).
- Prevented by: Generate from a concrete situation, then add the place only if it matters; a separate plausibility check asks whether the act could achieve the stated aim in that place and time.
- Detectable by code: no; needs a model check

### S2. Not self-contained (reference to missing context): 7
- Ids: e52a96afc8e9.03, a2bd20b3b324.02, 03ec2e30356f.01, 86c8ad33df2d.03, c668995b2363.01, 803d562b3101.02, 68beecbb9a16.03
- Example: `86c8ad33df2d.03`: "applied *the same* rigorous health account standards". Also "the resulting data"; "a reading" with no kind given, so the tarot label cannot be derived from the text (`803d562b3101.02`).
- Prevented by: Generate each statement alone, never as a continuation of its siblings; the label must be derivable from the statement by a reader who has not seen the leaf.
- Detectable by code: partly: flag "the same", "the resulting", "such", "our/my" with a third-person focus; leaf derivability needs a blind relabel

### S3. Classification wording forced into the sentence: 7
- Ids: d761ba543052.03, 86c8ad33df2d.03, c668995b2363.01, 1e889a3f96cd.00, 252041ad97c2.03, 84ebaf1776a3.01, 2272e98c55cf.01
- Example: `84ebaf1776a3.01`: "Music and performing arts educator designed a curriculum..." (the leaf name as subject, no article). Also "braille textbooks produced with public publishing subsidies" (`d761ba543052.03`).
- Prevented by: Give the generator a situation, not the leaf label or its classification description; reject statements that repeat the label.
- Detectable by code: partly: content-word overlap with the label. 27 of 100 reach 0.6, but many of those are natural (reflexology), so use it as a flag, not a rejection

### S4. Job description instead of an event: 4
- Ids: f2f0955ab794.01, 0a569fcde7b8.01, ddef4cbe1f8a.01, 70353ceea46d.01
- Example: `f2f0955ab794.01`: "An ethologist observes and records the social hierarchy of wild primate groups in their natural habitat" is the definition of the field.
- Prevented by: Require one particular occasion with a detail that is not true of every member of the profession.
- Detectable by code: partly: opening "A/An <profession>" plus no name, number, place or time

### S5. Inconsistent or wrong voice: 2
- Ids: 2895717bb250.03, 03ec2e30356f.01
- Example: `03ec2e30356f.01`: "Rohit drafted... how *our* new triage system". `2895717bb250.03`: a preschool child's routine in an adult's reflective voice, with the focus given as "i".
- Prevented by: Fix narrator, focus and age before writing.
- Detectable by code: partly: first-person pronouns with a third-person focus; focus string absent from the statement

## B. Label faults (relabel)

### L1. Purpose recorded as an act: 32
- Ids: f78c355b35a8.00, d975d48868dc.00, 5a6fa71c3724.01, 08ec80aab969.00, f4cac72c984a.03, 6c8c10dee75b.02, 7511d7ce6732.00, cb555dfee963.03, 4e6c33e83475.03, 6c8c10dee75b.00, 27b5b7cf1d44.03, 6102be962d4b.00, 5a6fa71c3724.03, 37a5db0587fc.00, c13fac9f0d36.03, 966de76ff24f.03, a2bd20b3b324.02, 2ad0e77dcc3f.02, eba1de4bb382.03, 471765b3c4fe.01, 92bed6b0d886.01, fb093d39acd6.00, 0a569fcde7b8.01, ddef4cbe1f8a.01, 6e7e4183ea0b.00, ba00ab2447fe.03, 70353ceea46d.01, 1e889a3f96cd.02, 8f92e38dcdcd.00, 245a108deb3b.03, f05036cee8e9.00, 672153b390ce.00
- Example: `fb093d39acd6.00`: "spent three years cross-referencing... *to publish*" becomes "I published".
- Prevented by: Mark "to X", "in order to", "for" clauses as purpose, never as an act, unless the statement says it happened.
- Detectable by code: yes: the proposition verb matches an infinitive after "to" (38 raw hits, about 6 of them legitimate or arguable); send hits to review

Severe cases, where the aim becomes an achieved result, a changed tense or a separate act (15): f78c355b35a8.00, f4cac72c984a.03, 4e6c33e83475.03, 6c8c10dee75b.00, 5a6fa71c3724.03, c13fac9f0d36.03, a2bd20b3b324.02, eba1de4bb382.03, fb093d39acd6.00, 0a569fcde7b8.01, ddef4cbe1f8a.01, 70353ceea46d.01, 1e889a3f96cd.02, f05036cee8e9.00, 672153b390ce.00. The other 17 restate the aim of the same act ("studying... to understand").

### L2. Act or actor invented: 5
- Ids: f78c355b35a8.00, 052b7bc7134c.02, b9402811518e.02, d761ba543052.03, 469aa3957af2.02
- Example: `469aa3957af2.02`: documented nests "for a municipal biodiversity report" becomes "Raul produced a municipal biodiversity report". `b9402811518e.02` has the subject "clinical interviews and psychological testing" and the verb "conducted".
- Prevented by: The verb must occur in the statement and its subject must be a stated being or organisation.
- Detectable by code: yes: verb stem absent from the statement (6 hits, 4 real; it misses `d761ba543052.03`, where the verb is present but the producing library is invented), and subject not a being

### L2b. Credit given for another's or an unnamed actor's act (critical: one instance fails): 3
- Ids: 490762e1ae99.02, fb093d39acd6.02, d2e3432b7b3b.02
- Example: `fb093d39acd6.02`: "before *it was submitted*" becomes "Candace submitted". `d2e3432b7b3b.02`: a report "filed" by nobody named becomes "Rani filed". `490762e1ae99.02`: the group could validate, and Vishal is credited.
- Prevented by: A passive with no agent has an unknown actor; a group's act is the group's; "allowing X to" is a possibility, not an act.
- Detectable by code: partly: passive verb whose recorded subject is the focus

### L3. Wrong or inconsistent agency: 9
- Ids: 562fdc0dda5a.02, 08ec80aab969.00, a202e3a308e6.02, cb555dfee963.03, 4e6c33e83475.03, 9a02d4637e92.02, 169c9a6806b4.03, 052b7bc7134c.02, 2895717bb250.03
- Example: `a202e3a308e6.02` (critical): Dina, a crash patient in emergency surgery, is "investigator" at entry level, so a harm undergone is recorded as something done. `169c9a6806b4.03`: a scholar applying expertise is "consumer".
- Prevented by: Derive entry agency from the focus's main proposition instead of labelling it separately; test each value against did / underwent / gained.
- Detectable by code: yes for inconsistency: entry agency absent from the focus's propositions (8 hits, all real). `08ec80aab969.00` is a cross-entry inconsistency (translating is participant there, producer in `8f92e38dcdcd.00`)

### L4. Primary domain is the topic, venue or another's act, not what the focus did: 12
- Ids: 30556499deeb.01, 07bb76b91695.03, d761ba543052.03, 10e6edaf31a7.02, 2ad0e77dcc3f.02, d2e3432b7b3b.02, 1e889a3f96cd.00, 803d562b3101.02, 1703c8cbc735.02, 1e889a3f96cd.02, 68beecbb9a16.03, fe702ac756b7.03
- Example: `07bb76b91695.03`: attending Fatima's graduation is filed under degree administration. `10e6edaf31a7.02`: buying a tapestry is filed as an exhibition. `fe702ac756b7.03`: receiving leave protection is filed as the legislature's organs.
- Prevented by: Label blind from the statement, not from the leaf it was generated for; ask for the kind of act first, then content, outcome and setting.
- Detectable by code: no directly; disagreement between a blind relabel and the seed leaf finds it

### L5. Second domain unrelated or in the wrong sense: 12
- Ids: 7511d7ce6732.00, 4e6c33e83475.03, 169c9a6806b4.03, b9402811518e.02, 27b5b7cf1d44.03, d761ba543052.03, fb093d39acd6.02, 2ad0e77dcc3f.02, eba1de4bb382.03, fb093d39acd6.00, c668995b2363.01, 252041ad97c2.03
- Example: `d761ba543052.03`: borrowing library books is labelled Borrowing and debt. `27b5b7cf1d44.03`: a historical linguistics seminar is labelled Language learning. `7511d7ce6732.00`: reflexology is labelled Counselling, therapy and social work.
- Prevented by: Choose from the card's description, not its name; state the relation; leave it empty if none fits.
- Detectable by code: partly: a list of confusable pairs (therapy, borrowing, language, climate, research training) routed to review

### L6. More specific or important domain missing: 8
- Ids: fb80f1de62f9.02, 08ec80aab969.00, 8b98f99ba836.00, cb555dfee963.03, 10e6edaf31a7.02, 8f92e38dcdcd.00, 3f817d8db6ac.01, 84ebaf1776a3.01
- Example: `fb80f1de62f9.02`: tracing family migration in census records has only History, though Genealogical research and family history exists. `08ec80aab969.00` and `8f92e38dcdcd.00`: translating uses Language learning, though Translating between languages exists.
- Prevented by: Retrieve the nearest fine leaves for each act before accepting a coarse one.
- Detectable by code: partly: a coarse label where a fine leaf ranks higher by retrieval

## C. One-offs
- `31b60ed9c338.03`: "spent the afternoon in the archive" is recorded as an act of its own; it is time and setting.
- Near-duplicate pair: `5a6fa71c3724.01` and `5a6fa71c3724.03` are the same sentence with a different subject, and they are labelled differently (investigator, producer).

## D. Set-level observations
- Families: 6 seed families appear twice even in 100 random entries, some with near-identical content. Deduplicate within families and keep one family on one side of any train/test split.
- Templates: 6 entries open "I spent the..." ("I spent the last three years analyzing the ... shifts in ... to trace ..." twice, almost word for word). 48 statements contain an infinitive "to <verb>" phrase, usually the closing purpose, which is what feeds L1.
- Place stamping: about 46 statements name a city or country, usually with no bearing on the event, and often with a name from another region. Each is possible; the pattern is artificial and trains the model to expect a place.
- Balance: entry agency is producer 36, investigator 34, participant 15, consumer 9, beneficiary 6. Harm to the focus is rare (two injuries, one diagnosis, one sleep disorder). No denied, planned or merely claimed acts are evident. The sample leans heavily to scholars and professionals.
- Life stage: only 5 statements give an age, so most entries could not support a life stage label.
- Second domain is empty in 38 entries.
- Domain cards: 816 of 2,438 fine leaves have descriptions of three words or fewer, and some are fragments of a source sentence ("Community health pilot programs: santo domingo"; "Observing ecological phenological shifts: last decade"; "Non-academic after-school care: academic pressure"). A labeller cannot judge fit from these. Some leaves also look minted from a single sentence. Repair the cards before relabelling.

## E. Order of work
1. Repair the fragment descriptions.
2. Regenerate the 25 bad statements: situation first, no label in the prompt, no default place or closing purpose.
3. Relabel everything blind to the seed leaf, with entry agency derived from propositions.
4. Gate by code: L1 infinitives, L2 verbs, L3 consistency, label overlap, family duplicates. Send S1, L4 and L5 to a model check.

## F. Clean entries (34)
771c16d9d94f.03, 847dbb4d753a.02, 7d87875a3940.01, 569dd2d0a61e.01, 04ee37692e92.00, 6c8f2056c576.01, 30aeddff7eca.03, 88f698cccaae.00, cdbf3717f8ec.01, e816a760cefc.01, 3ddfae101dee.00, 1644f3e49c41.00, de63a277b53b.02, 4da27704f7e9.02, b0d9a80de60e.00, 613f455a535b.01, 9b93be5a2880.02, 42f275bc5e96.00, 01252bd15cfa.02, 7fa232e9698c.01, ff2da474b29d.01, 8a45e7d55c11.00, 8f92e38dcdcd.01, 88f487d2df68.02, 03871d21c308.00, 8d131a3f5948.03, 7741c1fdf8fc.01, d59cb8c1ab6f.01, 716b7dd1eaeb.00, 0b01524debf0.03, 15fca0448055.02, cc6b5eb0daa2.00, 9428a22468f8.00, f3f20ca8ea26.03

(`31b60ed9c338.03` is counted as faulty through its one-off.)
