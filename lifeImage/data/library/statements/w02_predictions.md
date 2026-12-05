# w02 predictions (pre-registered 2026-12-05, before the statements exist)

100 statements, writer statement.v2 (own act unmistakable), one perspective per library type not used in w01 (producer 42, participant 33,
subject 10, beneficiary 8, affected 7), extracted by blind.v8 (affected added) in four batches of 25. Confidence 0.6 each; ETA two hours.

1. Agency agreement overall at least 0.80, with its 95% interval reported (n = 100).
2. Producer agreement at least 0.90; subject at least 0.70; affected and beneficiary are the weakest (each under 0.70).
3. No more than 5 statements where a non-producer's form names making or running the thing (the w01 diner failure).
4. At least 95 of 100 statements validate on the first or second writer attempt.

## Verdicts (2026-12-05, after blind.v8 on the 100 statements; `w02.agency_check.json`)

1. Missed: agency agrees on 63 of 100 (Wilson 95% interval 0.53 to 0.72). Collapsing the classes does not rescue it: 64 with three classes
   (producer, participant, receiving), 79 with two (producer or not), so the main confusion is producer against non-producer.
2. Partly: producer 37/42 (0.88, under 0.90); subject 2/10 (missed); affected 0/7 and beneficiary 1/8 were the weakest as predicted.
3. Met: 2 statements where a non-producer's first form names making or running the thing (at most 5).
4. Met: all 100 validated with no writer fix.

Diagnosis (lead's reading of the 37 disagreements; an estimate, not adjudicated by a second reader):
- About 16 are truth-label faults in the library's role agencies or genuine overlaps: a teacher reviewing projects, an adviser, a helper reading
  with a sibling, an artist painting, a giver of pocket money and an employer hiring were labelled non-producers; learners in lessons were
  labelled subject; spectators, an audience and a family at a sports day were labelled affected where they take part as watchers.
- About 4 are writer drift: the statement for local residents, a site owner or a document owner narrates someone else's act, so the extractor
  follows that actor.
- About 8 are extractor faults: infants being fed or vaccinated read as participants; a visitor sitting with a new mother read as producer.
- The rest are borderline (a crawler, a carer holding a tricycle seat).
The extractor reads the most active entity in the text, and nothing tells it whose record the statement belongs to.
