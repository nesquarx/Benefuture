# Reference extractions: 50 biography sentences (2026-12-22)

`reference_extractions_bio50.jsonl`, written by the lead (AI), status [P]: not author gold. One random sentence from each of 50 public figures in the `train` split (all 16 sectors, seed 20261222, pinned revisions, Wikipedia text under CC BY-SA 4.0). A named child, fragments and near-duplicates were dropped by hand from 64 drawn. Everything but the choice of domain labels is meant to be checkable against the sentence.

Rows 51-56 are childhood events, first dropped and then restored on the author's ruling (2026-12-22): the image paints childhood skills and domains too. `life_stage` marks them.

**Reading a row.** `sentence` is what is extracted; `previous_sentence` only resolves references. `events` holds the focus person's events (12 rows rightly have none). `not_about_focus` lists spans that belong to someone or something else, and why. `trap` names the failure the row tests.

**Rules applied**
1. The focus must do, undergo or receive the event. Otherwise it goes to `not_about_focus`, with its link to the focus. An event stated only in the previous sentence is not extracted here.
2. Each relation (form, content, outcome, setting) is a chain, finest first, weight decreasing (LI.71, LI.72, LI.145). `form` is the type of act; the topic goes in `content`. Every level is placed. `competence` is added only where the act shows skill.
3. An outcome is given only if stated; an empty list means not stated. Purposes are not outcomes.
4. `status` separates occurred, ongoing, planned, claimed and denied. A denied act or an unfinished programme gives no credit.
5. Honours and being written about make the focus `subject`: reputation, no competence.
6. `domain_id` is set only where an existing domain fits; null means none was chosen, not that none exists: search for one before proposing a new domain. `id_basis` says whether it was chosen by hand or matched by exact label.
7. `agency` uses the ruled set (`validate.py` BLIND_AGENCY: producer, participant, subject, beneficiary, affected). `agency_bank_vocab` maps it to the bank's names, lossily (subject becomes participant).

8. Childhood events are extracted like any other: skill and practice count from the age they started, long practice weighs by its duration, and decisions made by parents or others stay theirs.

**Use.** Every fifth row (05, 10, ... 50) may serve as a prompt example; the other 46 are for scoring only, so do not train on them. Regular scoring still uses the held-out biographies.
