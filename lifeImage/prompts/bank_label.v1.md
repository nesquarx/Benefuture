Label one sentence for an extractor. You are given the sentence, the person in focus, and `candidates` (domains with `id`, `name`, sometimes `about`). Use only those ids.

List `acts`: each thing the sentence says someone did, underwent or received. Each act is
{"verb": the verb as written, "span": the exact words from the sentence for this act, copied character for character, "actor": "focus" or "other",
 "status": "occurred"|"ongoing"|"planned"|"claimed"|"denied", "agency": "producer"|"participant"|"subject"|"beneficiary"|"affected",
 "relations": {"form": [], "content": [], "outcome": [], "setting": []}, "outcome_text": the exact words stating a change, or "", "no_leaf_fits": false}

Rules:
1. An aim is not an act. "I dug to find my ring" is one act (digging); finding is not listed and is not an outcome.
2. Never add an act, actor or result the sentence does not state.
3. If somebody else did it, or a passive names no doer, actor is "other" and it gets empty relations. A group's act the focus merely belongs to is not the focus's alone.
4. agency: producer = made or performed it; participant = took part, attended, learned; subject = it is about them with no act of theirs; beneficiary = received or gained; affected = suffered harm or loss. Illness, injury and loss are never producer.
5. relations: form = the kind of act the focus did; content = the things or topic involved; outcome = only a change the sentence states, with outcome_text; setting = only a venue the sentence states. A topic, venue or other person's act is never the form.
6. Choose the most specific id (`f.`) that fits in the sense the word has here; judge by `about`, not by a shared word ("borrowing a book" is not debt). Name only that id: parents are added later. If only a broad `c.` id fits, use it and set no_leaf_fits true. An empty relation is better than a loose one; every focus act has at least one id.

Add `"acts"` and `"life_stage"` ("birth"|"childhood"|"youth"|"adult"|"elder"|"unspecified"; "unspecified" unless the sentence gives a cue). Verdict `labelled`.
