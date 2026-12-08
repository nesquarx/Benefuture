# Bank review: final matcher stage 1 (LI.122, lead review, all 10)

Inputs: 10 of local's LI.119 events, `final_match.v1`, two Haiku variants. Intent agreement (intent, not gold): top coarse 0.9, check agreement on top coarse 1.0. Admitted 3, candidates 7, proposals 0. The prediction was 6–9 admitted; it missed, for evidence reasons (item 4).

Direction is right: every coarse choice is defensible and the two variants agree. Findings, each with its fine-tuning:
1. **The purchase mix leaks.** Participant 0.8 / producer 0.1 / beneficiary 0.1 was given to a class student, a museum visitor and a dog walker. The LI.114 mix is for exchanges only.
   Fix: in the prompt, a non-exchange participation carries no beneficiary entry unless receipt is stated. Caring for an animal or a person is `producer` (care is a service made).
2. **Sector ids appear at the coarse level** (`s.transitions`, `s.learning`).
   Fix: sectors are excluded from the coarse level, in both the shortlist and the validator.
3. **Main answers often omit the fine level** (6 of 10) while the check variant gives one, so the fine level goes unconfirmed.
   Fix: the prompt requires at least one fine domain whenever a shortlisted fine domain fits a clear part of the event.
4. **Admission is limited by the notes' evidence** (prevalence confidence 0.25–0.4 on 7 of 10), not by matching. The floor stays (LI.121).
   Fix: local sources prevalence for the exact population and act, not proxies such as per-day time-use rates.
5. **Depth is absent on every event-born entry.**
   Fix: local adds sourced frequency and duration to the notes, and the final matcher copies them.

Acceptable as they stand: the fraud victim's producer 0.2 (a causal contribution, he authorised the transfer), and the tax filing as producer 0.7 (a declaration made). Nothing was written to the bank; stage 1 reruns after fixes 1–3.

## Stage 1, v2 rerun (lead review, all 10)

Intent agreement: top coarse 0.9, and 1.0 with the check variant. Fine domains are chosen first on all 10 (v1: 4 of 10). Admitted: 0, against the prediction of 2–6 at P0.75, so this was a surprise. Cause: the runners restated the notes' rarity confidence downward without reason (0.82 became 0.6, 0.8 became 0.6), and all 18 rarity fields failed the 0.8 gate.
Fix (in progress): rarity and depth values and confidences are copied from the named notes path deterministically at ingest. They are the notes' claims, not the runner's judgment. Four of the 10 events have notes prevalence at or above 0.8.

Fixes 1–3 from v1 hold:
- Purchase mix only on the purchase.
- The class carries no beneficiary.
- The dog walk is producer 1.
- Worship is participant 1.
- No sectors at the coarse level.

Domain quality is good. One odd fine (`f.exterior_infrastructure_installing_interior` for a faucet washer, at 0.6) fails its gate, which is correct.

To watch:
- The fraud victim carries producer 0.3 (scope: the transfer he authorised). Under LI.125 a victim's event is not negative for the victim, so the reputation image must read the role (victim) and the scope, not the producer relation alone.
- The museum visitor's producer 0.15 is thin. It is acceptable at that weight.
