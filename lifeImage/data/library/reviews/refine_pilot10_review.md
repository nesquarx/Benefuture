# Refinement pilot review, domain_refine_events v2, 10 tasks (lead)

One Haiku runner; validation passed. Verdicts: 7 accept_new_fine, 2 reparent_multi, 1 reject. 7 of the 10 candidates are in LI.130's fields.

- **Direction is right.** The new fine domains are real gaps: frailty under ageing, using AI assistants, ethnographic study, academic publishing, the secondary diploma and transcript, airports, arrest. The one rejection is right: "education sector" duplicates existing domains.
- **Parents are typed networks (LI.127).** Most answers give two upstream parents with weights and confidences, plus a typed secondary link (`via_purpose`, `via_content`). For example, academic publishing sits under research work (0.6) and publishing (0.4), with a purpose link to research training.
- **Candidate events are good.** Three per domain, each a different relation type, natural and concrete, with ages stated. They await rarity sourcing (LI.128); no statistic was invented.
- **Calibration is flat.** Event `naturalness` is 0.88–0.9 almost everywhere, so it carries little information. Watch it in the wave; if it stays flat, anchor it in the prompt with low-naturalness examples.
- Scale to the 100-task wave (LI.97).
