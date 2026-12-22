# Training bank audit standard (author, 2026-12-23)

Goal: an Opus auditor finds no categorical fault in 100 random entries. The same standard gates every extension of the bank (10k and beyond).

**Sample.** 100 entries, uniform at random, a fresh seed each round; entries from earlier rounds are not excluded. The auditor sees the entries and the domain cards, never the labeller's prompt or earlier audits.

**Entry-level checks.** An entry is faulty if any of these fail:
1. The statement is natural, specific, plausible and self-contained, names no real private person, and is not a restatement of the domain's name.
2. Every act recorded is stated in the statement and attributed to the right actor; other people's acts give the focus nothing.
3. Status is right (occurred, ongoing, planned, claimed, denied); purposes are not acts; unstated outcomes are absent.
4. Agency (producer, participant, subject, beneficiary, affected) fits what the focus did or underwent.
5. Each domain fits in the sense used and in its relation: form is the kind of act, content the things involved, outcome a stated change, setting the stated venue.
6. The most specific fitting domain is used; no coarser or unrelated one in its place; nothing important is missing.
7. Life stage and the subject are right.

**Categorical fault.** The same kind of error in 2 or more of the 100 entries, or a single instance of: a harm mislabelled as a choice or a gain, credit given for another's act, or a real private person identified. Kinds with one instance are listed as one-offs and do not fail the round, but the faulty-entry rate must also be at most 5 in 100.

**Set-level checks** (over the whole bank, by code and by the auditor's view of the sample): repeated sentence openings or templates, leaf-name leakage, agency and life-stage balance, leaf coverage, duplicates.

**Report.** `audits/round_<n>.md`: each category with a name, count, entry ids, one example, the rule or generation step that would prevent it, and whether code can detect it. Then one-offs, the faulty-entry rate, and PASS or FAIL.
