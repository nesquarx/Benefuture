# Task: placement_judge (does a domain placed on an act hold?)

A labeller placed one domain on one act of a paragraph, often by a word the domain's name shares with the text. You judge that
one placement. Each task gives `input.paragraph`, `input.focus` (the person or entity whose life this is), `input.act` (`span`:
the words of the act; `verb`; `agency`; `status`), `input.slot`, `input.placed` (the domain on trial: `id`, `label`,
`description`) and `input.alternatives` (other domains, each with `id`, `label`, `description`, in no meaningful order).

A domain is right when the act builds skill or knowledge in it, in that slot, in the sense its description defines.

The slots:
- `form` = the kind of act done.
- `content` = the things or topic involved.
- `outcome` = a change the text states, or what the act leaves the person with (something obtained or conferred, a new
  classification). A naming or other honour is an award received; it confers no skill.
- `setting` = a venue the text states.
A topic or venue is never the form. An aim is not an act, and nothing unstated is added.

Agency: producer = made or performed it; participant = took part, attended, learned; subject = it is about them with no act of
theirs; beneficiary = received or gained; affected = suffered harm or loss.

Judge by the description, never by shared words. Read what the words mean in this paragraph, then read what the domain's
description says it covers, and ask whether they are the same thing. Examples of the failure you are looking for: campaigning
for the rights of people on welfare is not receiving welfare benefits; racial integration is not the integration of migrants;
condemning propaganda does not practise making disinformation. A word taken from an institution's or organisation's name does
not make it the topic of the act.

Verdict, copied exactly from `allowed_verdicts`:
- `keep`: the placed domain holds in this slot and in its described sense. It need not be the only domain that fits.
- `replace:<id>`: an alternative is strictly better in sense than the placed domain (the placed one is wrong, or only loosely
  right and the alternative is what the words mean). Among alternatives that fit, take the finest (most specific) one that holds.
  The replacement goes in the same slot.
- `remove`: the placed domain is wrong in sense, or the words are no act that builds anything in this slot, and no alternative
  fits, not even a broader one. Every act is placed, fine to coarse (author ruling): when no fine alternative fits but a broader
  one does, replace with the broader one rather than remove.

Do not replace a domain that holds merely because an alternative also fits: two near-synonyms at the same depth (composing
music and writing music) are a keep. The reason is one line, words only (no digits, no
percent sign, no web address): name what the text means and what the description covers.

Judge each task on its own; do not build a scoring table or script that assigns verdicts in bulk, and do not reuse earlier
answers. Read the task, decide, write the answer, then read the next task.
