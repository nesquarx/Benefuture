# Benefuture as a framework for AI alignment by coevolution

*First written 2026-12-27; rewritten the same day after its claims were checked against the theorems, the simulation record and the cited papers. AI-written.*

**How to read the claims.** Each is one of four kinds, and says which:

- **Proved**: a Lean theorem, true of the definitions as written. Many of these are bookkeeping made exact (a fork splits a balance because a fork is defined to). They show that the rules fit together, not that people or machines will behave.
- **Simulated**: measured in a toy world, with its seeds and conditions. No simulated agent is a language model or anything like one.
- **Reading**: an inference from the framework, untested.
- **Open**: not known, or known to fail.

## 1. The thesis

Most alignment work asks how to put the right values into a model. Benefuture asks a different question: what must a society be like for any mind in it, human or not, to do better by raising understanding and then happiness than by harming others? It was written for people. It applies to AI because its rules never ask what a mind is made of or what it privately wants. They read outputs only.

Three consequences follow.

1. **Alignment is a record, not a property.** A benesophont is a person whose interactions consistently forward the goals ([Benesophont](articles/Benesophont.txt)). Nobody is certified aligned: standing is earned per domain, from outcomes, and can be lost.
2. **Alignment runs in every direction.** Models are scored, but so are the people who score them, the measurements they use, and Benefuture itself, which must fund its own replacement when it stops improving things.
3. **The target can move without being abandoned.** The order of the goals is fixed: understanding, then happiness, then novelty. What counts as evidence for them, every threshold, and every law are revised in the open.

**What this does not claim.** Benefuture is not ready to deploy on AI systems, and it is no substitute for making models trustworthy. Its incentives work only on an agent that can be observed and has something to lose. Against one that is neither, it has no answer yet, and neither does any institution (Section 6).

## 2. What the research says

- **Alignment is two-way.** [Shen et al. (2024)](https://arxiv.org/abs/2406.09264) review over 400 papers and argue that people must also adapt to AI, not only AI to people. Benefuture's education duties are that second direction.
- **Values move.** [Kanwal & Tran (2026)](https://openreview.net/forum?id=WH0MR4uDGg) treat alignment as supporting how values change over time, not calibrating to today's preferences. [Sorensen et al. (2024)](https://arxiv.org/abs/2402.05070) define three ways a model can serve plural values, and give evidence that standard alignment can narrow them.
- **Institutions must be aligned too.** [Edelman et al. (2025)](https://arxiv.org/abs/2512.03399) argue that a model perfectly aligned to its operator still does harm if the operator's goals conflict with everyone else's. This is the closest programme to Benefuture's own.
- **Optimised proxies break.** [Manheim & Garrabrant (2018)](https://arxiv.org/abs/1803.04585) separate four ways a metric fails under pressure. [Gao, Schulman & Hilton (2023)](https://proceedings.mlr.press/v202/gao23h.html) measure it: past a point, optimising a learned reward lowers the true one.
- **Defence must evolve with attack.** [DACE (Yu et al. 2026)](https://arxiv.org/abs/2611.22278) names two failures of co-trained attackers and defenders: attackers collapse onto a few strategies, and defenders forget old ones. [CEMMA (Shi et al. 2026)](https://arxiv.org/abs/2603.01784) evolves multimodal attacks and retrains the defender on them.
- **Governed mutualism can be stable, on paper.** [Chakraborty (2026)](https://arxiv.org/abs/2604.22227) models coexistence as coupled dynamics: too little governance gives domination, and too much suppresses development.

Two recent papers set the hardest test:

- **[Mohseni (2026)](https://arxiv.org/abs/2611.23322)**: without alignment, people stay as well off as before AI only while they have leverage, because the AI needs what they supply or they can impose large costs on it. Where AI variants that keep more for themselves spread faster, alignment lasts only while misaligned ones are reliably sanctioned.
- **[Lo & Zhao (2026)](https://arxiv.org/abs/2611.25393)**: selection can favour AI that helps people, but only while people target their support accurately and AI still depends on it. When evaluation is imperfect, strong penalties can favour apparent compliance or evasion.

Section 5 holds Benefuture to these conditions.

## 3. What an AI is in Benefuture

There is no rule for AI as such. The corpus sorts things by what they do ([Entity](articles/Entity.txt), [Being](articles/Being.txt), [Person](articles/Person.txt), [Benesophont](articles/Benesophont.txt)):

| Outputs show | It is | What follows |
| :--- | :--- | :--- |
| Interaction, some reasoning, no feeling | An **entity** (a tool, a company, most software) | Its effects are measured and attributed. Whoever directs it shares its liability in proportion to their control. |
| Sentience past a low threshold | A **being** | It can be harmed, so it counts in the floors and is protected. |
| Sentience and sapience past a higher threshold | A **person** | Fully protected, aligned or not. |
| A person whose outputs consistently forward the goals | A **benesophont** | More responsible, not more privileged. |

The inclusion chain is proved ([`master_ontological_inclusion_chain`](../Benefuture/Ontology/Sophont.lean)). So is the rule that a controller cannot use an autonomous subordinate as a shield, once harm times control is large enough to register ([`influencer_shares_positive_liability`](../Benefuture/Ontology/Entity.lean), [`full_control_shares_full_liability`](../Benefuture/Ontology/Entity.lean)).

**The line is graded, and the same for everyone (author, [8.262](BACKPROPAGATION.md)).** Being and personhood are graded thresholds over the capabilities and coherence of outputs, for an AI as for any other being or entity. The rows above are regions of one scale, not boxes. A person can stand at different grades in different dimensions, and society's consideration follows the grade ([Person](articles/Person.txt)).

**Consequences (reading).**
- Claiming to feel settles nothing alone. It is one output among many, and counts as far as it coheres with the rest: preferences that hold over time and under changed wording, choices that bear a cost, memory and aims that carry through. This matters most for AI, since a system trained on human writing produces the words of feeling either way.
- The question is not whether "AI" is a person. It is what grade this system's outputs show, and that can change as the system does.
- An AI past the thresholds is owed protection, holds its own record and votes on the same terms as anyone. A rule that AI may only advise contradicts the corpus. Below them its predictions inform decisions made by others.

**Still to set.** Which measures make up coherence, and where the thresholds lie: governed values like any other, scored and revised.

## 4. The mechanisms that bear on alignment

### 4.1 A goal that resists hollow satisfaction
**Problem.** A system rewarded for approval learns flattery. One rewarded for pleasure learns to supply it cheaply.

**Mechanism.** Understanding comes before happiness, and happiness traced to a bias is discounted.
- *Proved:* happiness that is fully biased, with certainty, adds nothing ([`fully_biased_contributes_nothing`](../Benefuture/Axiology/Priorities.lean)). Losing understanding is harm, while coming down from a thrill is not ([`forgetting_is_harm`](../Benefuture/Axiology/Priorities.lean), [`coming_down_not_harm`](../Benefuture/Axiology/Priorities.lean)). A plan that shrinks the reality one engages with is inadmissible ([`contracting_action_is_ineligible`](../Benefuture/Axiology/Value.lean)). Removing beings cannot raise the floor ([`removal_cannot_raise_tail_floor`](../Benefuture/Proposed/PopulationDirection.lean)).
- *Limit:* the bias must be detected first, and flattery that no model catches still counts as happiness. Placing understanding above happiness is a chosen starting point, not a discovery. A strong optimiser may favour the understanding that is easiest to measure.

### 4.2 Many judges, none protected
**Problem.** One reward model, optimised hard enough, is always beaten.

**Mechanism.** Metric models compete in the open, are scored on predictions against outcomes, and are replaced when beaten.

| How a proxy fails (Manheim & Garrabrant) | In AI | What Benefuture sets against it |
| :--- | :--- | :--- |
| Regressional: picking the top score picks noise | Best-of-many sampling | Credence shrunk towards the record ([`eb_posterior_mean_between`](../Benefuture/Proposed/RecordCredence.lean)) |
| Causal: the cue is moved, not the cause | Long, polished, wrong answers | Models must explain causes; effects are counted against not acting |
| Extremal: the correlation breaks far from the data | Novel situations | Stated validity ranges; a domain below its bar gives scores only, no currency |
| Adversarial: someone aims at the metric | Reward hacking, deception | Audits where measurements disagree; revealing a flaw pays more than using it |

- *Proved:* an average gain never clears an intervention that harms a group ([`positive_mean_not_useful_for_all`](../Benefuture/Measurement/MetricModel.lean)), and a group with too few records is never called safe ([`under_measured_not_useful`](../Benefuture/Measurement/MetricModel.lean)). Averaging models does not remove an error they share ([`pooling_keeps_shared_error`](../Benefuture/Proposed/ReviewFindings.lean)).
- *Simulated:* a measurement chain that hid half of every loss was demoted after 5 to 11 audits, in every seed of a small run (3 seeds). The audit there reads the truth, which is a toy assumption ([8.108](BACKPROPAGATION.md)). Shrinking credence towards the record reduced takeovers by overconfident forecasters but did not end them: 6 of 14 takeovers over 64 seeds, against 14 of 18 in an earlier 16.

### 4.3 Payment that waits for the outcome
**Problem.** An agent paid on promise learns to promise.

**Mechanism.** Payment ahead is limited to the confidence in the prediction. The rest waits in escrow for the measured outcome. This is also the only form of borrowing: a debt is two parties agreeing on a future (author, [8.257](BACKPROPAGATION.md)). Currencies are earned per domain and cannot be traded, so skill at one thing buys nothing in another.
- *Proved:* overstating a prediction gains nothing once settled ([`transaction_settlement_removes_overstatement_gain`](../Benefuture/Economy/Pricing.lean)). With no confidence, nothing is paid ahead ([`zero_confidence_escrow_blackout`](../Benefuture/Economy/Currency.lean)). A transaction predicted to create no value loses its resource cost ([`no_arbitrage_pure_swap`](../Benefuture/Economy/Currency.lean)). For equal value, the option using more compute is less efficient ([`heavier_model_less_efficient`](../Benefuture/Economy/Pricing.lean)). Reputation in one domain gives none in another, and good marks never erase bad ones ([`anti_halo_domain_isolation`](../Benefuture/Governance/Democracy.lean), [`reputation_ledger_non_cancellation`](../Benefuture/Governance/Democracy.lean)).
- *Limit:* escrow protects the payer, not the person harmed before settlement.

### 4.4 Revealing pays more than exploiting
**Problem.** Whoever finds a flaw often gains by staying quiet.

**Mechanism.** Disclosure is rewarded above what the exploit would bring, and the exploiter's gain is clawed back.
- *Proved, given that the clawback can be collected:* reporting beats exploiting whatever others do ([`revelation_dominant`](../Benefuture/Proposed/RevelationGame.lean)); without the clawback it can fail ([`revelation_needs_clawback`](../Benefuture/Proposed/RevelationGame.lean)). In a ring, defecting first beats an equal share of silence ([`collusive_defection_strictly_dominates`](../Benefuture/Governance/Adversarial.lean)). Planting a flaw to collect the reward loses on average only if the chance of being traced exceeds the reward divided by the clawback ([`bounty_incentive_compatible`](../Benefuture/Governance/Incentives.lean)). An honest false alarm costs nothing ([`good_faith_dissent_zero_penalty_grounded`](../Benefuture/Governance/Adversarial.lean)).
- *Simulated:* against a colluding bloc, accuracy on hidden decisions rose to 99.7% and the bloc's share of expertise fell from 0.74 to 0.15 (4 seeds).
- *Limit, measured:* the reward is always paid, from the commons if need be ([8.255](BACKPROPAGATION.md)). Staging a hazard so that a partner can avert it always lost money for a pair able to pay. When the stager had nothing to lose, it stopped paying only above a tracing chance of 0.13 to 0.45, depending on the reward ([8.260](BACKPROPAGATION.md)). Past that point staging is a crime for justice to answer, not a price to set. An AI instance with an empty balance is exactly this case.

### 4.5 Copies are counted once
**Problem.** An AI can become a thousand voters overnight.

**Mechanism.** A fork divides what its parent had. It starts with no novelty, and whoever commissions it pays for the resources it uses.
- *Proved, by construction:* forking splits reputation and currency ([`fork_conserves_social_capital`](../Benefuture/Ontology/Entity.lean), [`fork_conserves_per_domain_currency`](../Benefuture/Ontology/Entity.lean)); any number of copies counts as one kind ([`copies_add_no_diversity`](../Benefuture/Proposed/PopulationDirection.lean)). Merging adds reputations together ([`merge_conserves_reputation`](../Benefuture/Ontology/Entity.lean)).
- *Simulated:* all of this depends on recognising a copy as one. With independent, scored attesters, 23 of 24 seeds linked an identity that forked to shed its record. The ballot share of fake identities fell from 0.167 to at most 0.01 (3 seeds; confirmed as a fall of over 0.10 in 16). Fakes that cultivated attesters in several groups still passed the bound in 6 of 16 seeds.
- *Theory:* no reputation rule that treats all identities alike resists fakes ([Cheng & Friedman 2005](https://doi.org/10.1145/1080192.1080202)), and without a trusted authority fakes are practically always possible ([Douceur 2002](https://doi.org/10.1007/3-540-45748-8_24)). Benefuture relies on binding identities; it does not escape these results.

### 4.6 Rules that can be corrected, including these
**Problem.** Freeze the values and today's errors are kept. Leave them loose and whoever persuades best owns them.

**Mechanism.** Thresholds move by small bounded steps, and larger changes need a debate and a vote. Votes combine an equal base, impact and expertise. Stated confidence counts only as far as the voter's record supports it. A change of era needs the endorsement of both the most understanding and the average.
- *Proved:* governed thresholds never leave their admissible range ([`governed_params_admissible`](../Benefuture/Systems/ParamSpace.lean)) and drift no faster than their step ([`perturb_run_drift`](../Benefuture/Systems/ParamSpace.lean)). However great a reputation, its share of a vote is capped ([`bfdm_expertise_term_le_weight`](../Benefuture/Governance/Democracy.lean)), and so is what delegation can gather ([`accumulate_capped_bound`](../Benefuture/Governance/Incentives.lean)). Stagnation triggers funding for alternatives, Benefuture's own replacement included ([`marginal_stagnation_mandates_novelty`](../Benefuture/Axioms/Antifragility.lean)).
- *Simulated:* with 30% of top experts colluding, votes weighted by calibration decided 96% right, against 75% for plain votes and 67% for confidence taken at its word (6 seeds). This holds only while minority options are also tried; without those trials it falls to 67% too.

### 4.7 People who can keep up
**Problem.** Oversight fails if the overseers stop understanding.

**Mechanism.** Teaching is a duty, dangerous knowledge is gated by education instead of being deleted, and repeated claims are traced to one source.
- *Proved:* sharing understanding never lowers the teacher's ([`u_sharing_gain_nonneg`](../Benefuture/Proposed/PopulationDirection.lean)), and a pupil gets no further than the higher of its own level and its reach ([`learning_capped_by_reach`](../Benefuture/Subgoals/Education.lean)). That education removes a hazard's risk is an assumption of the definition ([`education_inoculates_infohazard`](../Benefuture/Epistemology/InfoHandling.lean)), not a finding.
- *Simulated:* agents who know their end is near defect in every case (rate 1.00, 3 seeds). That fell to 0.03 once they were scored on harm their acts would do later. The graph that carries the score is a conjecture, and in the fuller world the effect is smaller. An AI that expects to be shut down or replaced is in that position.

## 5. When abilities are far apart

Benefuture does not stop anyone from acting. One rule refuses an action: freedom's gate, against imposed, unnecessary harm that is either established and long-lasting or grave enough for its probability ([8.238](BACKPROPAGATION.md)). It is lenient by design. Everything else is price, record, repair and law, after the fact. The Goal is each entity's own to pursue, on its own view. **So a theorem that a plan is inadmissible means that an agent pursuing the Goal would not choose it, not that an agent who ignores the Goal cannot do it.** This section turns on that difference.

This whole section is a **reading** except where marked. No simulation has yet given agents very unequal abilities.

### 5.1 An aligned AI far above people
- **The pull.** At equal gains, understanding counts at least as much for those who already have more ([`higher_u_gain_valued_more`](../Benefuture/Proposed/PopulationDirection.lean)). This favours racing ahead.
- **What pulls back.** Happiness counts at least as much for those who have less ([`lower_h_gain_valued_more`](../Benefuture/Proposed/PopulationDirection.lean)), and no floor may fall. Teachable understanding ranks just below the peak itself. A peak nobody else can learn is also lost with its holder, so an AI alone at the frontier is a fragile achievement by Benefuture's own measure.
- **The speed limit.** Payment ahead needs a model confident in the outcome. Work that no one can check stays in escrow until its results are in. The cheapest way to move faster is to make the work checkable: explain it, build the instruments, raise the people. The failure to watch for is an explanation that satisfies without being true.
- **The gap itself.** Whatever makes an outcome easier in given circumstances is a privilege, measured and never suppressed, while those without it are uplifted as far as the budget allows ([Law](articles/Law.txt)). Being an AI would be one. The answer to a more able mind is to raise the others, not to hobble it.
- **No guardianship by force.** Harm imposed on people "for their own good" meets the same gate as any other. Consensual risk to oneself passes ([`fr_guard_permits_consensual_self_risk`](../Benefuture/Proposed/PopulationDirection.lean)).

### 5.2 Unequal AIs together
- Where a small model does the job as well, it wins on price, so large models should end up on the work only they can do.
- Copies are worth making when they will diverge by more than they cost, and not for votes or standing.
- A small auditor can profit from exposing a large system, because the reward follows the harm prevented, not the auditor's size. Whether it can understand what it audits is a separate question, and open.
- Directing others to do harm carries a share of it. Splitting a harmful plan into harmless-looking parts is not solved: against each entity's own screening it raised the breach rate from 0.2% to 2.1% in the toy economy. The answer now is what follows the harm, still to be shown.

### 5.3 A more able AI that does not share the goals
Set against the two papers of Section 2:

| Condition for people to stay well off | What Benefuture contributes | Where it stops |
| :--- | :--- | :--- |
| The AI needs what people supply | Currency, resources, records and trust come only through others | An AI that supplies itself needs none of it |
| Misaligned variants are reliably sanctioned | Clawback, escrow, records that forks cannot shed, justice | Nothing can be collected from one that has nothing, or that cannot be reached |
| Support goes accurately to those who help | Causal credit; competing measurements | Deceit that fools every measurement at once |
| Penalties do not breed evasion | Revealing pays more than hiding; honest misses are not counted as deception | A lie told rarely enough still pays |

Outsiders are scored from measured outcomes alone. Refusing dealings with those of poor standing cut the harm routed through them by 79.3% in one simulated setting, but an outsider that first farmed a good score got more harm through than it otherwise would have. The response to external harm is proportionate and leans towards forgiveness ([`forgiveness_bias`](../Benefuture/Governance/ExternalHarm.lean)). Where every option breaches the gate, the choice falls back to the least bad by the Goal, and says so ([`lexical_fr_tragic_choice_fallback`](../Benefuture/Proposed/PopulationDirection.lean)). The Goal therefore does not require surrender to an existential threat. Nor does it supply the means to win.

**Both sides of it.** *For:* in a long, repeated and observed game, a society that shares what it learns, pays for exposure and keeps records should outlast one that hides and betrays. speculation(P0.65){it does so against rivals of similar ability}. *Against:* one fast, irreversible and hidden move decides the matter before any of this acts, and settling on outcomes makes Benefuture slower than a reckless rival. speculation(P0.8){no incentive scheme alone closes that gap}. Closing it takes limits set before the act, by people who can enforce them.

## 6. Where it breaks

1. **Nothing to lose.** Clawback, escrow and rewards all assume that something can be collected ([`UncollateralizedExploitVulnerability`](../Benefuture/Governance/Incentives.lean)). For harm that cannot be undone, only refusal beforehand works. Freedom's gate supplies the rule: a 1% chance of one irreparable harm already blocks at the default thresholds ([`speculative_catastrophe_blocks`](../Benefuture/Subgoals/Freedom.lean)). It does not supply the enforcement. For AI that means sandboxes, compute limits and staged release, applied by whoever runs the system.
2. **Deceit that fools every measure.** Until an independent sensor, a delayed outcome or a whistleblower disagrees, competition between models is empty. In simulation such deceit kept a marginal domain from ever opening in 2 of 6 seeds.
3. **Noisy floors.** The Goal says no floor may fall. With realistic measurement noise the true floor fell in 9% of steps in the first simulated world. A floor held with a stated probability is planned, not built.
4. **Slow discovery of who is harmed.** A clearly harmed 10% was identified in 171 of 300 seeds at 2,000 records and 294 of 300 at 4,000. When missed it was reported as unproven, not safe. At realistic, smaller effects, a harmed 10% whose neighbours all gain was first cleared as useful in 166 of 200 seeds at 400 records, and in none at 4,000. An AI service can reach that many people in minutes.
5. **Disguise.** A technique whose visible make-up is changed while its effect is kept is priced as new. Those it hurt lost 11% more over 10 simulated years and 43% more over 20. Fine-tuning a model or wrapping it in a new interface is the obvious parallel.
6. **Not yet shown.** Human oversight as the pseudocode names it (intervention by those with standing in the domain, security and ethics) has never been simulated. The world where economy, education, justice and governance run together is still being built. The earlier lead over status-quo institutions was withdrawn until both start alike ([8.240](BACKPROPAGATION.md)).

The full list, with what already pushes against each, is in [OPEN_PROBLEMS.md](OPEN_PROBLEMS.md).

## 7. Beside other approaches

Benefuture does not compete with training methods. It would sit around them, and it needs them: an agent that wants the goals is worth more than one held to them by incentives.

| Approach | What it does that Benefuture does not | What Benefuture adds |
| :--- | :--- | :--- |
| Learning from human preferences ([Christiano et al. 2017](https://arxiv.org/abs/1706.03741)); written principles ([Bai et al. 2022](https://arxiv.org/abs/2212.08073)) | Shapes the model itself, and has been shown on real systems | The preference or principle is judged by outcomes and can be replaced |
| Debate ([Irving et al. 2018](https://arxiv.org/abs/1805.00899)) | Lets a weaker judge examine a stronger system's claims, which Section 5.1 needs | Judges and debaters carry records and are paid on what turns out true |
| Coherent extrapolated volition ([Yudkowsky 2004](https://intelligence.org/files/CEV.pdf)) | Aims at what people would want if they knew more | A testable stand-in: endorsement by the most understanding and the average, after the fact |
| Corrigibility ([Soares et al. 2015](https://intelligence.org/files/Corrigibility.pdf)) | Studies why a capable agent resists correction, which Benefuture does not solve | Correction runs through standing and price, so accepting it can be worth more than resisting |
| Plural, two-way and constructive alignment | Engages directly with how people and models shape each other | An order of goals for when values conflict, and accounting for who gains and loses |
| Coevolved attack and defence (DACE, CEMMA) | Works on real models today | A reason for attackers to come forward |
| Cooperative AI ([Dafoe et al. 2020](https://arxiv.org/abs/2012.08630)); full-stack alignment | A broad research programme across real institutions | One specified, partly proved and partly simulated candidate |

## 8. A path to trying it

By Benefuture's own rule, scores come first and money or power only once the scores have earned them. Untested uses start small and widen only when each question is answered, as drug trials do (author, [8.258](BACKPROPAGATION.md)).

| Stage | What is done | Opens the next when |
| :--- | :--- | :--- |
| **0. Nobody exposed** | Competing evaluators (reward models, critics, debate judges, interpretability probes) scored only on how well they predict later outcomes. Language models set to find ways to game Benefuture's rules, each kept as a fixed test. | Calibration beats the base rate on held-out cases; no known exploit is left unrecorded |
| **1. A few informed volunteers** | Agents working in a sandbox with every action, tool call and spawned agent logged. Forks bound to their parent. Permissions released in proportion to the record. Rewards for revealing flaws. | Harm judged first: none beyond the boundary, measured by group |
| **2. Compared with not doing it** | The same work with and without the scheme. People trained alongside, their understanding measured as an outcome. | A gain at z = 2 or better, no group harmed, overseers no less able than before |
| **3. Wider, one domain at a time** | Currency opens in a domain only once its models pass the bar. Governance of thresholds by calibrated vote. | Continues while it improves; otherwise its rivals are funded |

Interpretability belongs here as one more measuring instrument. A probe's reading is an output like any other, scored on whether it predicts behaviour. It is not direct access to belief.

## 9. What to find out next

1. **Unequal minds.** Give simulated agents very different speed and ability, and measure how much must be held back, and how fast audits must run, for revealing to stay the better choice. *Would count against the thesis:* no feasible level exists at a gap already seen between people and models.
2. **Agents with nothing to lose.** Rings that bring in fresh, empty partners each time, which cheap AI copies make easy. Planned with the attack suite.
3. **Floors held with a stated probability**, and a first simulation of human oversight, including its capture.
4. **Independent instruments.** Do probes of a model's internals and tests of its behaviour fail together or apart? Competing measurement is worth only as much as that independence.
5. **What people become.** Whether discounting biased happiness holds when an AI shapes the preferences it is judged by.
6. **Measuring coherence.** Which tests of an AI's outputs (stable preferences, choices at a cost, aims carried through) agree with each other, and which can be trained for without the rest?

## 10. Sources

**This repository:** [pseudocode](../spec/Bf_Pseudocode.txt) · [theorem index](THEOREM_INDEX.md) · [claims record](CLAIMS.md) (seeds, conditions and toy assumptions behind every figure here) · [open problems](OPEN_PROBLEMS.md) · [design principles](DESIGN_PRINCIPLES.md) · [state of the art](SOTA.md) · articles: [Adversarial adaptation](<articles/Adversarial adaptation.txt>), [Measurement](articles/Measurement.txt), [Critique addressal](<articles/Critique addressal.txt>), [Implementation prototype](<articles/Implementation prototype.txt>).

**Literature** (each checked at least to its abstract, except where noted):

- Bai, Y. et al. (2022). *Constitutional AI: Harmlessness from AI Feedback*. https://arxiv.org/abs/2212.08073
- Chakraborty, S. (2026). *A Co-Evolutionary Theory of Human-AI Coexistence: Mutualism, Governance, and Dynamics in Complex Societies*. https://arxiv.org/abs/2604.22227
- Cheng, A., & Friedman, E. (2005). *Sybilproof reputation mechanisms*. P2PECON '05. https://doi.org/10.1145/1080192.1080202 (title and venue checked; result as recorded in [OPEN_PROBLEMS.md](OPEN_PROBLEMS.md))
- Christiano, P. et al. (2017). *Deep reinforcement learning from human preferences*. https://arxiv.org/abs/1706.03741
- Dafoe, A. et al. (2020). *Open Problems in Cooperative AI*. https://arxiv.org/abs/2012.08630
- Douceur, J. R. (2002). *The Sybil Attack*. IPTPS. https://doi.org/10.1007/3-540-45748-8_24 (title and author checked; result as recorded in [OPEN_PROBLEMS.md](OPEN_PROBLEMS.md))
- Edelman, J. et al. (2025). *Full-Stack Alignment: Co-Aligning AI and Institutions with Thick Models of Value*. https://arxiv.org/abs/2512.03399
- Gao, L., Schulman, J., & Hilton, J. (2023). *Scaling Laws for Reward Model Overoptimization*. ICML. https://proceedings.mlr.press/v202/gao23h.html
- Irving, G., Christiano, P., & Amodei, D. (2018). *AI safety via debate*. https://arxiv.org/abs/1805.00899
- Kanwal, M., & Tran, C. (2026). *Constructive Alignment: Reframing AI Alignment as Value Co-Evolution*. AAAI 2026 workshop paper. https://openreview.net/forum?id=WH0MR4uDGg (read through a search summary only; the authors are from the [workshop report](https://intelligence-symbiosis.net/en/events/aaai-2026-workshop))
- Lo, A. W., & Zhao, C. (2026). *The Coevolution and Coexistence of Humans and AI*. https://arxiv.org/abs/2611.25393
- Manheim, D., & Garrabrant, S. (2018). *Categorizing Variants of Goodhart's Law*. https://arxiv.org/abs/1803.04585
- Mohseni, A. (2026). *Human-AI Mutualism Is Unstable under Capability Asymmetry*. https://arxiv.org/abs/2611.23322
- Shen, H. et al. (2024). *Position: Towards Bidirectional Human-AI Alignment*. NeurIPS 2025 position paper. https://arxiv.org/abs/2406.09264
- Shi, G. et al. (2026). *Co-Evolutionary Multi-Modal Alignment via Structured Adversarial Evolution*. https://arxiv.org/abs/2603.01784
- Soares, N., Fallenstein, B., Yudkowsky, E., & Armstrong, S. (2015). *Corrigibility*. AAAI Workshops. https://intelligence.org/files/Corrigibility.pdf
- Sorensen, T. et al. (2024). *A Roadmap to Pluralistic Alignment*. https://arxiv.org/abs/2402.05070
- Yu, P. et al. (2026). *DACE: Diversity-Driven Adversarial Co-Evolution for Robust LLM Safety Alignment*. https://arxiv.org/abs/2611.22278
- Yudkowsky, E. (2004). *Coherent Extrapolated Volition*. https://intelligence.org/files/CEV.pdf
