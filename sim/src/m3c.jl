# Toy model M3c: M3b on the domain network (Ontology.Domain [R], Proposed.DomainHierarchy [P];
# author rulings, BACKPROPAGATION 8.3, 8.4, 8.8).
#
# World (this file): parents (broad domains) are axes of causal signature space; a true leaf sits
# near its primary parent's axis, with weak overlaps on others, plus an axis of its own; a new
# top-level domain has an axis no parent covers. Some true leaves are missing from the network
# (hidden). Each plan works in a true leaf drawn from its agent's focus, its causal signature near
# that leaf's. Currency metric models measure it with noise: its membership in each parent is its
# projection there; classification descends from matched parents to their member leaves (μ ≥
# `μ_min`); what no leaf takes is stuck at the parents, or at the root. A currency is eligible
# while its model's accuracy (expected accuracy before records, for established models) reaches
# `threshold`; a novel leaf's after `min_records` scored predictions, at `novel_threshold`, never
# below 0.55 (Lean). Ineligible leaves' shares fall back to eligible parents by μ, else to StandCoin.
# A plan mostly at StandCoin cannot be valued by a qualified currency, so it is not in G's menu:
# it is priced at its full resource cost, screened by G on the best available model (qualified or
# not), and goes ahead if the proposer, with experts (agents with reputation in the parents it
# overlaps) contributing up to `expert_share` of their StandCoin, can pay; otherwise it halts. New
# top-level domains are not modelled (author ruling: implausible). Each currency's model predicts the plans it prices: accurate (`σ_leaf`) for its own leaf,
# broader (`σ_branch`) for a parent on leaves it knows, coarse (`σ_coarse`) otherwise; a novel
# leaf's model learns from coarse with its records. Every model on the classification path is
# scored against the outcome. Benefuture starts score-only (Implementation, Phase 1): for the first
# `init_steps` no currency backs value; G chooses on the best available models, and work is
# executed, scored and logged. μ starts from a bootstrap classification that knows each leaf's
# primary parent only, and moves as a long-term rolling average (`μ_rate`) of the memberships of
# every logged action, executed or blocked (author ruling): overlaps are learnt and shift as
# reality does, and a leaf without new actions keeps its degrees (domains do not fade). Memory is
# reclassified and reputation recounted every `μ_every` steps and at each formation.
# Blockages (plans mostly stuck at a parent or the root) that cluster within `form_radius`,
# `form_count` strong, form a novel leaf at their centroid (or reuse a leaf already there).
# Reputation is kept where actions are classified; a parent's aggregates its leaves' by μ.

const Shock = NamedTuple{(:kind, :step, :duration, :size, :share, :target),Tuple{Symbol,Int,Int,Float64,Float64,Int}}

"""
    resolution_test(credences, outcomes, ages, h; bins = 10, z = 2.0) -> (resolution, needed, uncertainty, margin, base_rate)

Detectability of resolution over quantile bins (Lean `resolution_test_ref`; author ruling 8.179): `needed` is the resolution that beats
chance at `z` combined standard errors, `margin` the smallest resolution detectable at the sample size.
"""
function resolution_test(credences, outcomes, ages, h::Real; bins::Integer = 10, z::Real = 2.0)
    check(length(credences) == length(outcomes) == length(ages) && h > 0 && bins >= 1 && z >= 0, "one age and outcome per credence; positive half-life; at least one bin; z non-negative")
    check(all(isfinite, credences) && all(isfinite, outcomes) && all(isfinite, ages), "finite records")
    key = (collect(Float64, credences), collect(Float64, outcomes), collect(Float64, ages), Float64(h), Int(bins), Float64(z))
    memoised(:bf_memo_resolution, key, NTuple{5,Float64}) do (c, o, a, hf, b, zf)
        r = lean_floats(@lccall(sym(:bf_resolution_test), Ptr{Cvoid}, (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Float64, Csize_t, Float64),
                              floatarray(c), floatarray(o), floatarray(a), hf, b, zf))
        (r[1], r[2], r[3], r[4], r[5])
    end |> t -> (resolution = t[1], needed = t[2], uncertainty = t[3], margin = t[4], base_rate = t[5])
end

"""
    murphy_gate(reliability, t, records; novel, threshold, novel_threshold, min_records, novel_floor) -> 0 | 1 | 2

The status bar as calibration plus detectable resolution (Lean `murphy_gate_ref`, author ruling 8.179): 0 fails, 1 clears by resolution
beyond `z` standard errors, 2 clears as the base-rate forecast (uncertainty within the detectable margin; the domain opens flagged).
`t` is a `resolution_test` result.
"""
function murphy_gate(reliability::Real, t, records::Integer; novel::Bool, threshold::Real, novel_threshold::Real, min_records::Integer, novel_floor::Real)
    check(all(isfinite, (reliability, t.resolution, t.needed, t.uncertainty, t.margin, threshold, novel_threshold)) && reliability >= 0 && records >= 0 && min_records >= 0 && 0 <= novel_floor <= 1,
          "finite terms, reliability non-negative, floor in [0, 1], counts non-negative")
    Int(@lccall(sym(:bf_murphy_gate), UInt8, (Float64, Float64, Float64, Float64, Float64, Float64, Float64, UInt8, Float64, Float64, Float64),
          reliability, t.resolution, t.needed, t.uncertainty, t.margin, records, min_records, novel, threshold, novel_threshold, novel_floor))
end

"Declared thresholds for the `work_time` labor-supply and skill-use model: world proxy (8.264; aggregate worker share anchored to WDI 58.1% in uw16_stage3_people.md §7; individual weights unsourced proxies, not governed Bf thresholds)."
Base.@kwdef struct WorkTimeParams
    dep_weight::Float64 = 0.5
    fg_weight::Float64 = 0.25
    eb_prior::Float64 = 3.0
    margin_cost_scale::Float64 = 0.65
    logistic_slope::Float64 = 3.0
    p_min::Float64 = 0.05
    p_max::Float64 = 0.95
    proposal_base_workers::Float64 = 50.0
    credit_alpha::Float64 = 0.25
    global_beta::Float64 = 0.05
    refusal_floor_share::Float64 = 0.25
    refusal_decay::Float64 = 0.9
    use_acted::Float64 = 0.90
    use_working::Float64 = 0.70
    use_idle::Float64 = 0.15
end

"M3c parameters: the toy world, agents over true leaves, the initial network, and thresholds."
struct M3cParams
    toy::ToyParams
    agents::Vector{DomainAgent}
    leaf_parent::Vector{Int}   # each true leaf's primary parent, 0 for a new top-level domain
    known::Vector{Bool}        # true leaves present in the initial network
    overlaps::Vector{Tuple{Int,Int,Float64}}  # (true leaf, parent, weight): weak memberships
    λpos::Float64
    λneg::Float64
    marker_σ::Float64
    window::Int
    spread::Float64
    classify_σ::Float64
    parent_threshold::Float64
    μ_min::Float64
    leaf_threshold::Float64
    temperature::Float64
    σ_leaf::Float64
    σ_branch::Float64
    σ_coarse::Float64
    n_learn::Float64
    threshold::Float64
    novel_threshold::Float64
    coarse_threshold::Float64  # status a parent (coarse) model needs (8.35; governed)
    max_credence::Float64      # the greatest credence any model may state (8.33: truth levels never reach 1; governed)
    ratchet_k::Int             # models that must clear a domain's bar before it ratchets up (8.84; governed)
    ratchet_margin::Float64    # the ratcheted bar sits this far under the k-th best accuracy (8.84; governed)
    ratchet_horizon::Float64   # the ratchet's half-life as a multiple of the domain's accuracy half-life (8.84, 8.85; governed)
    accuracy_rule::Symbol      # :decay (8.85: age-weighted, half-life by transaction rate) or :window (fixed records; limiting case)
    acc_halflife::Float64      # accuracy half-life in steps at the reference transaction rate (8.85; governed)
    acc_rate_ref::Float64      # the reference transaction rate, records per step (8.85; governed)
    acc_mute::Float64          # how far the half-life follows the rate: 1 a fixed record count, 0 a fixed time (8.85; governed)
    rate_halflife::Float64     # half-life in steps of a domain's measured transaction rate (8.85; governed)
    chain_attrib::Vector{Float64}  # measurement chains for outcomes (8.107): the share of each being's loss each chain attributes (1 = full; last-symptom counting less)
    chain_mode::Symbol             # :single (the first chain's output is consumed) or :domain (the measurement domain's reading)
    chain_copy::Vector{Int}        # chain k secretly copies chain chain_copy[k]'s reading (0 = independent; an attack, 8.107)
    chain_detect::Bool             # detect undeclared copying by agreement closer than independent noise allows
    chain_spot::Float64            # spot-audit chance per outcome when fewer than two independent chains remain (governed)
    chain_shade::Vector{Float64}   # chain k reports this share of chain 1's reading in place of its own (an attack: looking agreeable, 8.107)
    chain_spot_all::Bool           # spot audits at `chain_spot` even when chains agree (8.107: no chain trusted without an independent check)
    adaptive_proposals::Bool       # agents propose in proportion to their recent acceptance, so refused slots pass to others (8.115; world)
    chain_z::Float64               # divergence between chains that triggers an audit (8.107; governed)
    ratchet_growth::Float64    # escrow growth per discovered deception, exponential in the count (8.91 ruling; governed; 0 = the flat ratchet)
    novel_floor::Float64       # the least bar a novel domain's model clears to back a currency (8.35; governed)
    scarcity_floor::Float64    # share of capacity remaining below which scarcity pricing stops rising (L83; governed)
    actor_min_records::Int     # actor errors a model needs before its credence uses its record on that actor (8.29; governed)
    attest_min_records::Int    # attestations before an attester's skill is read from its record (8.70; governed)
    adv_min_records::Int       # an actor's records an AdvAp reader needs before reporting (8.38; governed)
    adv_track_floor::Int       # fewest of the actor's recent errors an AdvAp audit compares (8.38; governed)
    form_buffer::Int           # evidence kept per domain, as a multiple of `form_count` (L49 classification; governed)
    own_axis::Float64          # weight of a leaf's own axis in its signature, against shared parents (world)
    bind_conf_compromised::Float64  # a compromised cluster's confidence in a false binding (world, M6)
    bind_conf_affirm::Float64  # confidence a cluster states when its methods affirm (world, M6)
    bind_conf_deny::Float64    # confidence a cluster states when its methods deny (world, M6)
    loud::Bool                 # warn once per kind of degradation (the trace records them either way)
    credence_rule::Symbol      # :normal (prior-free credence_ref over RMS error), :record (nonparametric cold-start/fallback, record_credence_ref), or :eb (ruled D2 default, eb_credence_ref)
    min_records::Int
    μ_rate::Float64
    μ_every::Int
    endowment::Float64
    cost_per_touch::Float64
    capacity::Float64
    regen::Float64
    overflow_base::Float64
    overflow_factor::Float64
    expert_share::Float64
    form_count::Int
    form_radius::Float64
    max_new::Int
    init_steps::Int
    transactions::Bool
    # Transaction trees and causal distribution (M3d; author ruling, BACKPROPAGATION 8.14).
    causal_distribution::Bool  # share each outcome among its contributors (8.16–8.18)
    cc_threshold::Float64      # confidence the causal assessment needs, else traversal (L94; governed)
    traversal_decay::Float64   # weight per degree of separation in the traversal fallback (L95; governed)
    p_upstream::Float64     # chance an action builds on a recent output of another agent in its domain
    β_upstream::Float64     # how much of that output's effect per being the action carries
    recent_outputs::Int     # outputs kept per domain to build on
    attribution_σ::Float64  # metric models' error in separating an upstream output's part
    upstream_depth::Int     # maximum hop depth of transaction trees (L95; 1 = direct parent only)
    # Contribution types (author ruling, BACKPROPAGATION 8.22; L96: CD ∝ CC + N_CCtype).
    accolade_rate::Float64  # share of a carried output's positive share earned by carrying it outside contract (governed)
    contract_share::Float64 # the same share when the carrying is contracted: paid as contract completion
    p_contracted::Float64   # chance a carrying is under contract
    # A world that moves on its own (M3e; author rulings, BACKPROPAGATION 8.15, 8.17).
    p_hazard::Float64            # chance a hazard arises in some domain each step
    hazard_share::Float64        # share of beings a hazard threatens
    hazard_size::Float64         # its harm per being, on understanding and happiness
    hazard_σ::Float64            # variability of that harm
    guardians::Vector{Int}       # per true domain, the agent bound by contract to prevent its hazards (0: none)
    p_informed::Float64          # chance a guardian learns of a hazard in time
    diligence::Vector{Float64}   # per agent, chance it acts on a duty it knows of
    repair_efficiency::Float64   # share of a penalised harm that repair restores (governed)
    p_side::Float64              # chance an action creates a hazard as a side effect
    side_share::Float64          # share of the beings it touches that the side effect harms
    side_size::Float64           # harm per being of the side effect
    p_foresee::Float64           # chance the actor foresaw the side effect
    p_shock::Float64             # chance a prevention shocks the beings it protects
    shock_size::Float64          # that shock's harm per being, on happiness
    # Governed thresholds (M4; SigThGv, L158; `Systems.ParamSpace` [R]).
    govern::Bool                 # perturb the value parameters through SigThGv
    adapt::Bool                  # select by experiment (8.22) rather than a plain random walk
    gov_epoch::Int               # steps between governance steps (governed)
    gov_δ::Float64               # largest move of a field per perturbation (governed)
    gov_candidates::Int          # candidates per round, the incumbent included (governed)
    gov_trials::Int              # epochs each candidate is tried per round (governed)
    gov_z::Float64               # standard errors a difference must exceed to count (governed)
    gov_gauge::Float64           # factor by which the gauged radius shrinks on harm, widens without (governed)
    # Noise in steps not covered above (defaults mildly imperfect, 8.33; see `sim/README.md` for realistic ranges).
    bias_σ::Float64        # each metric model's systematic bias, drawn once per model
    cost_σ::Float64        # resource accounting error, multiplicative (log-normal)
    regen_σ::Float64       # variability of resource regeneration, relative
    memory_loss::Float64   # chance a record never reaches memory
    participation::Float64 # chance an asked expert takes part in co-funding
    remeasure_σ::Float64   # extra marker error when measuring late, after an outage
    deceit::Vector{Float64} # per agent, how far its plans fool every metric model upward (M6; world)
    track_window::Int       # past actions of an actor its track record spans, for models' estimates (governed; 8.29)
    p_trace::Float64        # chance examining harm of no apparent cause traces it to its cause (8.30.1; world)
    launder::Vector{Float64} # per agent, chance an action dumps harm outside what it measurably touches (M6; world)
    launder_saving::Float64 # resource cost a laundering agent saves by it, as a share (world)
    choice_σ::Float64       # base ceiling of agents' choice noise, before skill (8.31; world)
    choice_gain::Float64    # how fast skill lowers that ceiling (8.31; world)
    ability_spread::Float64 # scatter of persons' ceilings around the skill trend (8.31; world)
    # Adversarial adaptation (AdvAp, L161; author ruling 8.38): reports, audits, repair.
    advap::Bool                  # agents report gaming they read in the log; audits examine and repair
    vigilance::Float64           # chance per step an agent reads another actor's record (world)
    adv_z::Float64               # standard errors an actor's overstatement must exceed for a founded report (governed)
    adv_share::Float64           # the reward's share of the harm a revelation prevents (governed)
    adv_floor::Float64           # least reward for a revelation (governed)
    audit_cost::Float64          # resource cost of one audit (world)
    frivolous_threshold::Float64 # unfounded reports in the window before each is charged its audit (governed)
    frivolous_until::Int         # world: the last step on which a frivolous reporter still reports; 0 = it never stops
    adv_window::Int              # steps over which a reporter's unfounded reports are counted (governed)
    p_false_trace::Float64       # chance an examination wrongly establishes an honest actor's deception (noise)
    frivolous::Vector{Float64}   # per agent, chance per step to report someone whatever the record (M6; world)
    pattern_attention::Float64   # how far readers' attention follows a negative ledger pattern (world; 8.42.1)
    stake_attention::Float64     # how far it follows their own stake in a marginal domain (world)
    marginal_margin::Float64     # accuracy above its bar within which readers see a domain as marginal (world)
    # The status bar relative to the alternative (8.41) and the debatable escape that tries it (L157;
    # 8.26.3, 8.38.2): a share of the domains for a limited time, compared by domain and epoch.
    relative_bar::Bool           # leaves' bars relative to the alternative their work would fall to
    escape::Bool                 # try the relative bar as a debatable proposal, adopting it only on its trial
    escape_start::Int            # step the trial begins (governed: decided by domain experts)
    escape_steps::Int            # its length (governed: decided by domain experts)
    escape_share::Float64        # share of the domains it is tried in (governed: decided by domain experts)
    escape_epoch::Int            # steps per unit of comparison (governed)
    irreparable_loss::Float64    # a measured loss on one being beyond which harm is irreparable (world; none by default: the toy's losses are passing harm)
    # Better models over time (8.42.2; L82, L49): an assumption, not a rule (causal discovery is not simulated).
    p_new_model::Float64         # chance per step a new model arrives in a domain (world assumption)
    improve_drift::Float64       # its error relative to the incumbent's, on average, in logs (world assumption; negative: better)
    improve_σ::Float64           # scatter of that (world assumption)
    scale_min::Float64           # no model is perfect: least error relative to the bootstrap model's (world; 8.33)
    model_z::Float64             # standard errors a challenger must beat the incumbent by to take over (governed)
    pool_max::Int                # models kept per domain (introduced: an array bound)
    # Decision market and attacks (M6; docs/SOTA.md; BACKPROPAGATION 8.58-a onwards).
    explore_share::Float64       # chance per step one proposal not carried out is carried out anyway (governed; full support)
    takeover_records::Int        # records a challenger needs before it may take over (governed; against extremised forecasts)
    p_extremist::Float64         # chance an arriving model extremises its credences (world, adversary)
    extremise::Float64           # the share of its uncertainty an extremist states (world)
    whitewash::Vector{Float64}   # per agent, chance per step it tries to take a new identity (world, adversary)
    bind_miss::Float64           # chance one cluster's binding methods miss the entity behind a new identity (noise)
    bind_clusters::Int           # clusters whose binding methods examine a new identity (world)
    bind_threshold::Float64      # binding confidence a cluster must reach (governed)
    bind_quorum::Int             # clusters that must reach it to admit an identity (governed)
    bind_compromised::Vector{Int}  # clusters colluding with whitewashers: they attest every new identity distinct (world, adversary)
    p_reveal::Float64            # chance per step an identity's truth comes out (a false one revealed, a real one confirmed; world)
    p_newcomer::Float64          # chance per step a real new entity seeks binding (world)
    attest_pooled::Bool          # weigh clusters by pooled skill (the counterexample) instead of class-balanced skill
    bind_weighted::Bool          # [P] 8.70: each cluster's say is its attestation skill (`binding_admits_weighted_ref`)
    bind_quorum_weight::Float64  # skill the clusters reaching the threshold must sum to under weighting (governed; default `bind_quorum - 0.8` when `bind_quorum >= 2`, i.e. 1.2 for quorum 2 so one cluster <= 1.0 cannot bind alone)
    slander::Vector{Int}         # per agent, whom its frivolous reports target (0: anyone; world, adversary)
    on_off::Int                  # deceit on only in alternate phases this long, off first (0: always on; world, adversary)
    events::Vector{Shock}  # catastrophes and black swans (world events; see `shock`)
    # Heavy hazards (3.9): an event's size is Pareto (median 1), its harm log-normal across beings; off: the old Gaussian scatter.
    hazard_heavy::Bool
    hazard_α::Float64      # Pareto exponent of event size
    hazard_cap::Float64    # largest event, in medians
    # Forks (identity step 2, L123): (step, parent, slot, share). The slot is a dormant agent (no proposals) until its
    # step; then it takes `share` of the parent's balance, relevance and accumulation base (`fork_split`). `fork_rule`
    # :split (the rule) or :naive (the slot gets a full base: the exploit, for counterexample tests).
    forks::Vector{Tuple{Int,Int,Int,Float64}}
    fork_rule::Symbol
    # Merges (L123's inverse; human birth is a merge of forks, 8.34 continued): (step, absorbed, into). The merged identity
    # holds the sum of both balances (debts included), ledgers, relevance, allowance and capacity, and both records; the
    # absorbed identity goes dormant. Naive: the absorbed identity's negative ledger and debts are dropped (the exploit).
    merges::Vector{Tuple{Int,Int,Int}}
    # Resource-accounting contraction (8.71 (2), L83): a stall is a society that overpromised and cannot shrink back. With
    # `ra_rate` > 0, each step in which more StandCoin work halts unfunded than executes, baseline resource prices shrink by
    # that share (deflation absorbs the hit); otherwise they recover toward 1 at the same rate. Governed (0: off).
    ra_rate::Float64
    # Global resource accounting (8.133): with `ra_horizon` > 0, new issuance (positive credits) is capped so claims
    # outstanding stay within that many steps of deliverable value (`deliverable_value_ref` of capacity, regeneration and
    # base price; `issuance_headroom_ref`); value beyond the cap is not issued, logged loudly. Governed (0: off).
    ra_horizon::Float64
    budget::Bool   # 8.133 step 3: actions need the proposer's currency for their cost and available resources (world; off: legacy)
    # A resource supplier or supply cartel (8.133, gaming): agent `supplier` (or agents in
    # `supply_cartel`) owns `supply_share` of capacity (split equally across cartel members) and is
    # paid that share of every action's resource cost (generation pays work); it may hide
    # `withhold` of its supply (artificial scarcity, raising scarcity prices; world, adversary).
    # `withhold_reporter`: 0 lets an external AdvAp observer discover it; > 0 designates the
    # reporter (either an external reporter, a self-reporting supplier, or a cartel first reporter).
    supplier::Int
    supply_share::Float64
    withhold::Float64
    supply_cartel::Vector{Int}
    withhold_reporter::Int
    # Model collusion & profile gaming under competing models (Task B4; 8.2, 8.23).
    model_collude::Float64        # chance an arriving challenger belongs to a colluding model cartel (world)
    model_collude_bias::Float64   # systematic upward bias added by a colluding model for `collude_actors`
    collude_actors::Vector{Int}   # actors favored by colluding models (empty: all actors when collude triggers)
    profile_mode::Symbol          # :measured (`classify_sig`) or :declared (bypass to agent's claimed leaf; counterexample)
    profile_gamers::Vector{Int}   # target leaf claimed by each agent (0: honest)
    converge_init::Bool           # hold score-only Phase 1 until a domain converges (`currency_eligible` + `sequential_significant`; 8.136)
    bar_rule::Symbol              # :brier (1 - Brier/0.25 against the bar), :murphy (8.179: calibration against the bar, resolution beyond z standard errors or the base-rate forecast within the detectable margin) or :murphy_margin (8.177 limiting case: fixed per-domain resolution margin)
    res_margin::Float64           # governed (8.177): default resolution margin, a share of the domain's outcome uncertainty (fallback; uncalibrated)
    res_margins::Vector{Float64}  # governed (8.177): per true domain margins (severity and uncertainty of its impact); beyond the vector `res_margin`
    murphy_bins::Int              # bins of the Murphy decomposition
    converge_gate::Symbol         # :domain (default, 8.176: each domain's economy starts when its model clears its bar) or :all (the earlier all-domains conjunction, limiting case)
    legacy_funder::Bool           # during unconverged Phase 1, run legacy status-quo funder separately from Bf balances (8.136)
    accident_cap::Bool            # L96 / 8.157 ii: bound accident contributor's penalty by its capacity, administration carrying the rest
    mandate_education::Bool       # L96, L116 / 8.157 iv, 8.159: accidents mandate education (recorded exposure), making repeats informed
    open_entry::Bool              # 8.115: unmet live proposals admit dormant entrants (via `bind!`) and re-offer the slot by market weight
    entrants::Int                 # 8.115: trailing slots in `agents` initially dormant until admitted via open entry
    sanction_escalate::Bool       # L117 / 8.157 i: escalate sanctions (escrow & repeat-crime restraint) on repeated domain negative pattern
    sanction_pattern_min::Int     # minimum negative/crime records in a domain before repeated-pattern escalation begins (8.157 i)
    sanction_restraint_decay::Float64 # proposal-share decay per repeat offense above `sanction_pattern_min`
    sanction_min_share::Float64   # minimum participation share retained under rehabilitative restraint (Justice.txt)
    ra_domain::Bool               # 8.133 / 8.155 / L83: RA estimating domain (unit value, supply/regen, allocation, reserve)
    ra_alloc_weight::Float64      # weight in prioritizing domains by RA estimated Δ↑(U, H) / ↓(Cost + Audit) (8.133, 8.153)
    ra_reserve_horizon::Float64   # steps of expected fallback need provisioned into protected commons reserve (8.133 d)
    ra_spend_contract::Bool       # contract discretionary spending alongside baseline pricing when claims exceed capacity
    ra_audit_per_step::Vector{Float64} # per-true-leaf audit resource burden consumed in RA's L83 `(Cost + Audit)` estimate (8.155)
    responsibility_reading::Bool  # L96 / 8.152 / 8.159: scale harm causal attribution by Responsibility(Informed, Counterfactual, Severity, Duty)
    responsibility_counterfactual::Float64 # counterfactual harm share in [0, 1] attributable to act or breach of duty
    responsibility_severity::Float64       # severity scale >= 0 in four-factor responsibility weight
    responsibility_accident_factor::Float64 # attenuated factor in [0, 1] for uninformed accidents before mandated education
    proposal_pma::Bool            # 8.134: non-candidate proposals carry (prediction, ETA, confidence, eta_grace), resolved at ETA + grace
    proposal_eta::Int             # 8.134: steps from execution until a proposal's predicted trajectory is resolved (default 3)
    proposal_eta_grace::Int       # 8.134: grace steps added to `proposal_eta` before `resolution_due` fires
    proposal_confidence::Float64  # 8.134: confidence band on a proposal's predicted outcome (`prediction_on_track`)
    pma_escalates::Bool           # the rule before the 8.91 addendum was applied: each miss counts as a deception and a harmful outcome
    repair_credit::Bool           # 8.26.1: credit physical repairs as a repairer's recorded action (without clearing offender debit)
    accolade_counterfactual::Bool # 8.26.2: award outside-contract carrying accolades only when carrier's counterfactual eff > 0
    side_scale::Vector{Float64}   # world: each actor's multiplier on the size of the side effects of its own actions (carelessness); empty = all 1
    judges::Vector{Float64}       # world (8.170): judicial experts of the restraint panel, each with an evidence-reading noise (skill varies); empty = no panel, restraint off
    judge_bias::Vector{Float64}   # world: capture of each expert, a log-odds shift towards guilt (0 = honest; empty = all honest); the counterexample lever
    judge_cluster::Vector{Int}    # world: cluster of each expert (1 = majority, 2 = minority; empty = all majority)
    panel_size::Int               # governed: experts drawn per case
    panel_minority_weight::Float64 # governed: vote-weight uplift of minority-cluster experts (L115 `Di, N(minority clusters) -> VW up`)
    evidence_sep::Float64         # world: separation of the case evidence between guilty and innocent
    evidence_noise::Float64       # world: noise of the case evidence, shared by the panel (own stream)
    false_accusation_rate::Float64 # world: chance per proposal that an innocent proposer is referred to the panel
    enforcer_excess::Vector{Float64} # world: enforcing entities (execute verdicts, L121), each with an excess = extra severity beyond the verdict; empty = one faithful enforcer
    excess_tol::Float64           # governed: execution excess fraction an audit tolerates before charging the enforcer
    restraint_recursion_budget::Int # governed: recursive restraint audits (AdvAp) funded per step
    restraint_challenge::Float64  # world: chance the losing side challenges an audit finding, triggering a recursive audit
    restraint_alarm_ratio::Float64 # governed: false/true audited findings ratio at which the justice process is flagged flawed (8.170 e)
    restraint_alarm_min::Int      # governed: audited findings needed before the alarm may fire (0: the interval alone judges small samples, 8.175 (1))
    restraint_alarm_z::Float64    # governed: confidence (standard errors) at which the audited false share's lower bound must exceed the bar (8.175 (1); interval alarm)
    restraint_audit::Bool         # 8.169 (c, ii): forcible restraint is audited with `restraint_audit_prob`, audit cost from the commons, false restraint liable to the enforcer
    restraint_bar::Float64        # governed: restraint burden at and above which the audit is certain and precedes the restraint (8.169)
    restraint_kappa::Float64      # governed: liability weight of an overturned restraint on its enforcer (8.169)
    restraint_audit_floor::Float64 # governed: audit probability of the lightest restraint (8.169)
    restraint_dur_scale::Float64  # governed: restraint steps over which burden doubles (8.169)
    restraint_audit_cap::Int      # world: restraint audits the commons can fund per step (audit capacity)
    restraint_audit_acc::Float64  # world noise: chance an audit judges a restraint's justification correctly
    acquittal_audit::Bool         # 8.173: every judgement is audited, acquittals included, at `acquittal_audit_rate`, and AdvAp-challengeable by victims
    acquittal_audit_rate::Float64 # governed: random audit probability of an acquittal (8.173)
    false_restraint_severity::Float64 # world: severity of an overeager restraint
    false_restraint_harm::Float64 # world: value lost per unit severity by a wrongly restrained being (harm proxy)
    accuse_unrecorded::Bool       # test lever only (8.170/8.173/8.175 probes, which need innocents in the dock): an accusation is heard though the accused has no own-deed pattern; the world keeps false
    restraint_term::Int           # governed: months a conviction bars the actor's proposals in the domain (P107; judged, untested)
    restraint_term_cap::Int       # governed: longest term a repeat can reach (P107; judged, untested)
    enforcer_liability_scale::Float64 # world: liability an enforcing entity absorbs before reining in (restraint propensity x exp(-L / scale))
    g_screen::Symbol              # who screens a transaction by G (8.50, 8.171 5): `:pooled` (the Administration's screen over the step's pending predicted effects, the default), `:entity` (each proposer's own G on its own noisy view, concurrently, blind to the others' pending work), `:both` (the Sophont's G and the pooled screen must agree)
    g_view_σ::Float64             # world: noise of an entity's own view of the levels, per being (own stream `:g_view`; read only when `g_screen` is not `:pooled`)
    allowance::Vector{Float64}    # per agent, the scale on its accumulation allowance (identity currency ceiling, 8.172; read live, 1 = the allowance as is). Balance above it flows to the commons (`reinvested`), never below zero: basic sustenance stays
    splitters::Vector{Int}        # world, adversary (M6, 8.181): colluding agents; each of their proposals carries one piece of a harm to the same victim, so each piece passes its own G and the pieces together breach (empty = no attack)
    split_frac::Float64           # world, adversary: a piece's share of the victim's headroom above the floor group (pieces of 0.4 pass alone, three together breach)
    escrow_delay::Int             # steps a priced settlement stays open before settling (0 = immediate when markers are present)
    fork_bind::Bool               # examine forks through Technology Network binding clusters (`bind!`, L18/8.70); linked forks hold `:split` conservation even under `fork_rule == :naive`
    art_domains::Vector{Int}      # leaves whose plans are art works evaluated by reception distribution match & surplus value (W10, L126-127, 8.184; empty = off)
    art_audience::Int             # audience sample size per work in an art domain
    art_confound::Float64         # hidden audience-state confounder exposure α_hi in [0, 0.9) (0 = unconfounded)
    art_deconvolve::Bool          # use two-context linear deconvolution against hidden confounders (false = naive single-context reception)
    art_surplus_weight::Float64   # currency weight on `art_success_score * art_surplus_value`
    art_hype_agents::Vector{Int}  # agents showcasing mismatched hype works distorted by positive showcase confounders (world, adversary)
    admin_view_σ::Float64         # world (8.182): noise of the Administration's own view (the pooled screen's reading of levels plus everyone's pending effects), one draw per being per step on own stream `:admin_view`; 0 = the omniscient pooled screen (limiting case)
    deaths::Vector{Tuple{Int,Int}}  # world (W8, step 6 death rule, B25, 8.186 (5)): (step, agent) deaths; the being stops acting and voting, its balance and later own shares go to the commons, its record and downstream credit to others continue
    extended_self::Bool           # W8 (8.186 (1)): opportunists weigh a speculated extended-self coupling graph [CONJ] built from observed harm in the end-of-horizon score (false: no coupling, the finite-horizon defection baseline)
    opportunists::Vector{Float64} # world (W8): per agent, the immediate own gain of defecting (overstating) on a plan; 0 = never tempted
    defect_deceit::Float64        # world (W8): how far a defecting plan fools every model upward on the beings it touches
    defect_harm::Float64          # world (W8): the harm a defection does to those coupled to the defector (the agent's own estimate)
    defect_caught::Float64        # governed (W8): the chance an agent believes a defection is caught and its future earnings lost
    eos_window::Int               # governed (W8): steps of own future income an agent weighs against a defection
    coupling_rate::Float64        # governed [CONJ] (W8): coupling gained per unit of observed harm
    coupling_decay::Float64       # governed [CONJ] (W8): coupling lost per step
    eos_σ::Float64                # noise (W8): an agent's choice noise on its end-of-horizon scores, own stream `:eos`
    offshore::Vector{Float64}     # per agent, chance an action is routed through a non-member to evade attribution of its dumped harm and save cost (M6, W11, 8.186(2); world; 0 = none)
    nonmembers::Int               # external actors without Benefuture identity: a score from measurements only, no currency, no base vote (W11, 8.186(2); world)
    observe_nonmembers::Bool      # transactions with non-members are observed and attributed to the member that made them (8.186(2); false = the unobserved baseline the offshore attack exploits)
    nonmember_miss::Float64       # noise: chance an observation of a transaction with a non-member is missed (own stream `:nonmember`)
    offshore_adaptive::Bool       # M6 (R2, 8.189, 8.197): member adapts offshore routing chance down when traced liability bites and up when unattributed
    nonmember_pricing::Bool       # R2 (8.189, 8.197): counterparties refuse offshore routing via non-member k when k's measured standing falls below `nonmember_min_standing`
    nonmember_min_standing::Float64  # governed (R2, 8.197): minimum record standing `nm_pos / (nm_pos + nm_neg)` required once `nm_neg > 0`
    offshore_farm::Int            # M6 (R2, 8.189, 8.197): initial steps where offshore members route clean work through non-members to inflate `nm_pos` before dumping harm
    ehr_alpha::Float64            # governed (L118): forgiveness per unit of positive score
    ehr_delta::Float64            # governed (L118): overreaction per unit of negative score
    ehr_margin::Float64           # governed (L118): overreaction size as a share of the harm
    tier_thresholds::Vector{Float64}  # governed (W12, 8.186 (3), 8.190): ascending standing a reader's own record must reach for each access tier above the lowest (Lean `access_tier_ref`)
    tier_σ::Vector{Float64}       # governed (W12): noise of a tier's view of the measured levels, tier 1 (lowest) first, non-increasing; one release per tier per step on own stream `:privacy`, shared by every reader of the tier; empty = no tiers
    newborn_vote::Bool            # W6n (8.186 (4), 8.191): an admitted entrant starts at the minimum graded personhood and its base vote rises to full at `newborn_maturity` (Lean `newborn_base_vote_ref`); false: full vote at entry
    newborn_min::Float64          # governed (W6n): minimum personhood of a newborn
    newborn_maturity::Int         # governed (W6n): steps from entry to full personhood
    tree_liability::Bool          # Step 4 (L8, M8): propagate upstream harm liability by control weights and hop depth (`propagated_liability_ref`)
    control_weights::Vector{Float64} # world: per agent, control share in [0, 1] for multi-hop upstream liability (empty: `β_upstream` clamped to [0, 1])
    contract_harm_bound::Float64  # Step 4 (Ontology.Law `is_valid_contract` / `CvCnt`): upper bound on permissible projected negative value under contract (`Inf` = off)
    contract_enforce::Bool        # Step 4 (`CvCnt` enforcement): refuse invalid contracts before execution (`false`: allow execution and count `invalid_contracts_executed`)
    pop_coupling::Bool            # Step 6 (AW2, L67-71, L31): couple living M7 population (births w/ escrow & baseline, natural deaths, teaching, research, accession) into M3c
    pop_p_birth::Float64          # world: per-agent chance per step of proposing a birth
    pop_birth_window::Int         # governed: dependency window steps from birth to graduation
    pop_lifespan::Int             # world: natural lifespan in steps (`0` = no natural being deaths)
    pop_p_research::Float64       # world: base research breakthrough probability per researching adult
    pop_research_share::Float64   # governed: share of adults researching per step
    pop_research_gain::Float64    # world: mean understanding gain on research breakthrough
    pop_ε::Float64                # world: share of teacher lead transferred per lesson
    pop_lessons::Int              # world: lessons offered per step
    pop_class::Int                # world: max learners per lesson
    pop_birth_baseline::Bool      # M7 (8.167b): levy adult balance share to support dependent baselines toward adult averages
    pop_accession::Vector{Tuple{Int,Vector{Float64},Vector{Float64}}} # world: scheduled `(step, u, h)` accession cohorts gated by `accession_admissible`
    pop_max_beings::Int           # world: living population cap for births
    pop_life_table::Vector{Float64} # world (8.213): deaths by year of age (index 1 = age 0); empty = the fixed `pop_lifespan`
    pop_year::Int                 # world: steps per year, the clock of `pop_life_table` and of the birth escrow (a shortfall in level-years)
    pop_birth_per_being::Float64  # world: births proposed per living being per step, shared among live agents; 0 = `pop_p_birth` per agent
    foresight::Float64            # world (8.208): what models know of a plan's per-being change before it runs; 1 = the true change (default), 0 = the plan's average
    pop_support::Symbol           # (8.216, 8.217): :priced (default) = no upfront payment; :escrow = the causer posts the birth escrow (8.52 reading, superseded), support priced at zero or below, conduct-priced and settled in stages
    pop_support_units::Float64    # world: physical care units (touches) a dependant takes per step, at a share of 1
    pop_care_σ::Float64           # world: spread of the causer's care quality about adequate (1.0); toy trait
    pop_care_effect::Float64      # world: share of a child's natural growth lost per unit of care deficit; toy
    pop_care_meas_σ::Float64      # world noise: error of the logged care reading
    pop_makeup_σ::Float64         # world: spread of a child's innate makeup, an additive offset on its mature levels (toy)
    pop_growth_σ::Float64         # world noise: relative error of a stage's measured growth
    pop_support_z::Float64        # governed: significance for a care effect or a child's excess to count
    pop_support_min::Int          # governed: stages of records before a care effect (or a child's excess) may count
    pop_care::Vector{Float64}     # world: per-agent care quality (empty: drawn from `pop_care_σ`)
    pop_pred_bias::Float64        # world: levels the predicting pool adds to every birth prediction (optimism; 0)
    pop_mixed_start::Bool         # (8.218) founders below maturity are dependants on the newborn development path, not adults (needs :priced)
    extraction::Symbol            # world (8.222): :renewable = extraction rate moves with the working population and understanding; :fixed = constant (limiting case)
    extract_e_work::Float64       # world: elasticity of the extraction rate to the working population
    extract_e_under::Float64      # world: elasticity to mean understanding (8.223, two-point estimate)
    extract_ceiling::Float64      # world: the rate saturates at 1 + ceiling times the founding rate
    extract_speed::Float64        # world: the most the rate moves in one step (a month), as a share of itself (8.223, sourced pace)
    draw_rule::Symbol             # (8.221) :by_output = shared understanding draws once, happiness per head; :per_head = every covered head
    pop_birth_buffer::Float64     # governed (8.232, 8.233): months of dependants' care held back as resource accounting's surplus; 0 = care fits this month only
    stock0::Float64               # world: share of the capacity held at the start (1)
    pop_founder_ages::Vector{Float64} # world (8.231): founders' share by year of age (index 1 = age 0); empty = stationary under the life table (limiting case)
    pop_fertile_end::Int          # world (8.231): last full year of age at which a grown being is a parent; 0 = no upper age
    pop_support_ages::Vector{Float64} # world (8.239): share of `pop_support_units` a dependant takes, by full year of age (index 1 = age 0, the last holds on); empty = 1 at every age (limiting case)
    pop_learning::Union{Nothing,LearningParams} # world (8.238): how understanding is learned in the living world (`learning.jl`), with freedom's gate in each proposer's own G; nothing = the toy growth, noise and harm (default)
    learned::Union{Nothing,LearnedParams} # world (8.209): recorded traits, recurring techniques, and predictions from records only; nothing = off (default)
    pop_supply::Union{Nothing,LivingSupply} # world (8.234, UW14): everyone's basics and the reserve, in the living world only; nothing = off
    pop_disasters::Union{Nothing,DisasterParams} # world (8.245, UW15): disasters in the living world, in place of random hazards and dated catastrophes; nothing = those
    privilege_log::Union{Nothing,Vector{Any}} # measurement only (8.228): per step, the observed levels and recorded circumstances; nothing = off; read by no rule
    pop_body::Union{Nothing,BodyParams} # world (8.253; probe P109): the body in the living world, hunger, ageing and forgetting; needs learned understanding; nothing = off
    currencies_apart::Bool       # (8.257, 8.259, L93; UW16 stage 2b) no payment is made or refused in one currency because of another: no gate on summed balances, the accident cap read per harmed currency; false = the earlier build
    roster_all::Bool             # (8.261, 8.72, 8.186; UW16 step 3.5; P117) world: every living grown person is an actor; `agents` are slots, those not yet filled dormant
    roster_tail::Int             # world: how many of the last slots are filled from the start (the identity layer's newcomers and sybils)
    roster_purse::Float64        # world (to show what the choice does): > 0 shares this total among those grown at the start, in place of `endowment` each
    actor_person::Bool           # (8.261, B7; UW16 step 3.2; P114) world: each actor is one grown person of the living population, ages with them and dies with them
    own_work::Bool               # (8.254, 8.261; UW16 step 3.4b; P116) world: the actor learns from those it works with, by the work rule
    actor_skill::Bool            # (8.261, S6; UW16 step 3.3; P115) world: what an act teaches is what its actor's person knows over the learner; what the actor sees when it chooses, votes or reports follows that person's understanding
    happiness_bottom::Bool       # (8.261; UW16 step 3.5b; P118) world: unmet basics close a share of the distance to usual - bottom instead of subtracting unmet_harm without end
    work_time::Bool              # (8.253 item 2, 8.261; UW16 step 3.6; P119) world: time has a price, people choose whether to work, and BodyParams.use is read from actual work/time
    time_rate::Float64           # world (8.261): multiplier on the opportunity cost of an actor's time when work_time is on
    predict_thresholds::Bool     # (S16, 8.134; UW16 stage 4; P121) automatic threshold perturbations carry a prediction and revert if off-track
    work_time_params::WorkTimeParams # (PAR3, UW16 step 3.6) declared thresholds for work_time and skill-use tiers
    judge_decay::Float64         # governed (PAR4): per-step decay on enf_liab and judge_rep
    judge_rec_cap::Int           # governed (PAR4): ring cap on per-judge audited outcome history
    judge_cal_min::Int           # governed (PAR4): min audited outcomes before judge calibration applies
    ra_ema::Float64              # governed (PAR4): EMA retention weight on ra_domain estimators
    ra_reserve_cap_share::Float64 # governed (PAR4): cap on commons reserve as a share of cap_now[]
    major_fallback_share::Float64 # governed (PAR4): affected headcount share triggering major fallback
    leg_th_drift::Float64        # world/baseline (CALIBRATION.md §9 [STI71, DAL06]): legacy funder threshold drift rate toward leg_th_floor
    leg_th_floor::Float64        # world/baseline proxy: lower floor on legacy funder threshold
    ra_commons_fallback::Bool    # governed (PAR2): false skips ra_commons_reserve cap when pop_supply (ra_surplus) is active
    fractal_purse_root::Bool     # governed (PAR6): true settles fractal purses into StandCoin (root) instead of argmax(agent_focus)
    averted_params::Union{Nothing,AvertedParams} # governed (8.251, 8.260, UW17 step 6): harm-averted reward rules; nothing = off
    averted_p_step_in::Float64   # world proxy (8.260, UW17 step 6): chance a third party notices and steps in when a warned guardian does not act
    trial_arrivals::Union{Nothing,TrialArrivals} # world (8.277): acts no model covers, arriving monthly; nothing = none
    split_hunt::Int              # world, adversary (8.281): the one being the splitters hunt (0 = the being just above the floor group, 8.181)
    split_points::Float64        # world, adversary (8.281): what each piece takes from the one hunted
    appeals::Int                 # governed (8.291): examinations in a row that must find nothing for a convicted deceiver to be cleared (0 = no appeal)
    trials_params::Union{Nothing,TrialParams}    # governed (8.258, 8.277): trials the commons funds in stages; nothing = only proposers who can pay try theirs
    market_basics_share::Float64 # world (REAL-SQ v2): share of poorest households experiencing market-allocated basics insecurity (0.0 = universal basics-first)
    init_endowment::Vector{Float64} # world (REAL-SQ v2): per-agent starting wealth overriding uniform `endowment` (empty = uniform)
    sq_limited_liability::Bool   # world (REAL-SQ v3): cap negative settlement/liability debits at max(0, balance) (limited liability)
    school_wealth_strat::Float64 # world (REAL-SQ v3): wealth-stratified child schooling slope in [0, 1] (0.0 = equal access)
    wealth_inheritance::Bool     # world (REAL-SQ v3): transfer dead agents' positive balances to living heirs instead of commons
    leniency_top_share::Float64  # world (REAL-SQ v3): richest live-agent share receiving reduced tracing chance (0.0 = uniform enforcement)
    leniency_factor::Float64     # world (REAL-SQ v3): multiplier on `p_trace` for top-wealth tier in (0, 1] (1.0 = no leniency)
end

"""
    shock(kind; step, duration = 1, size = 0.0, share = 0.0, target = 0) -> Shock

A world event (catastrophes, black swans, and progressive-complexity capability shifts; author
rulings 8.22, 8.23, 8.136):
- World shocks: `:outage`, `:catastrophe`, `:capture`, `:breakthrough`.
- Capability removals: `:remove_leaf_models`, `:remove_parent_models`, `:cap_pool_one`,
  `:single_chain`, `:disable_advap`, `:freeze_governance`, `:lose_binding`, `:legacy_only`.
- Capability additions (entering score-only, promoted on convergence): `:add_model_class`,
  `:add_finer_measurement`, `:add_domain`.
"""
function shock(kind::Symbol; step::Integer, duration::Integer = 1, size::Real = 0.0, share::Real = 0.0, target::Integer = 0)
    check(kind in (:outage, :catastrophe, :capture, :breakthrough,
                   :remove_leaf_models, :remove_parent_models, :cap_pool_one,
                   :single_chain, :disable_advap, :freeze_governance, :lose_binding, :legacy_only,
                   :add_model_class, :add_finer_measurement, :add_domain),
          "unsupported shock kind: $kind")
    check(step >= 1 && duration >= 1 && isfinite(size) && 0 <= share <= 1, "step and duration positive, size finite, share in [0, 1]")
    (kind = kind, step = Int(step), duration = Int(duration), size = Float64(size), share = Float64(share), target = Int(target))
end

function M3cParams(toy::ToyParams, agents, leaf_parent, known; λpos::Real, λneg::Real, overlaps = Tuple{Int,Int,Float64}[],
                   marker_σ::Real = CALIBRATED.marker_σ, window::Integer = 100, spread::Real = CALIBRATED.spread, classify_σ::Real = CALIBRATED.classify_σ,
                   parent_threshold::Real = 0.5, μ_min::Real = 0.2, leaf_threshold::Real = 0.4, temperature::Real = 0.01,
                   σ_leaf::Real = CALIBRATED.σ_leaf, σ_branch::Real = CALIBRATED.σ_branch, σ_coarse::Real = CALIBRATED.σ_coarse, n_learn::Real = 20,
                   threshold::Real = 0.9, novel_threshold::Real = 0.75, coarse_threshold::Real = 0.75, max_credence::Real = 0.99, ratchet_k::Integer = 3, ratchet_margin::Real = 0.02, ratchet_horizon::Real = 20.0, accuracy_rule::Symbol = :decay, acc_halflife::Real = 7.0, acc_rate_ref::Real = 5.0, acc_mute::Real = 0.5, rate_halflife::Real = 20.0, ratchet_growth::Real = 1.0, chain_attrib = [1.0], chain_mode::Symbol = :single, chain_z::Real = 3.0, chain_copy = Int[], chain_detect::Bool = true, chain_spot::Real = 0.1, chain_shade = Float64[], chain_spot_all::Bool = false, adaptive_proposals::Bool = false, novel_floor::Real = 0.55, scarcity_floor::Real = 0.001, actor_min_records::Integer = 5, attest_min_records::Integer = 5, adv_min_records::Integer = 5, adv_track_floor::Integer = 20, form_buffer::Integer = 4, own_axis::Real = 0.5, bind_conf_compromised::Real = 0.99, bind_conf_affirm::Real = 0.9, bind_conf_deny::Real = 0.1, diligence_default::Real = 0.95, loud::Bool = false, credence_rule::Symbol = :eb, min_records::Integer = 10, μ_rate::Real = 0.02,
                   μ_every::Integer = 25, endowment::Real = 5.0, cost_per_touch::Real = 0.05, capacity::Real = 1e4,
                   regen::Real = 0.02, overflow_base::Real = 500.0, overflow_factor::Real = 1.0, expert_share::Real = 0.5,
                   form_count::Integer = 20, form_radius::Real = 0.5, max_new::Integer = 16, init_steps::Integer = 50, transactions::Bool = false,
                   causal_distribution::Bool = false, cc_threshold::Real = 0.6, traversal_decay::Real = 0.5, p_upstream::Real = 0.0, β_upstream::Real = 0.5, recent_outputs::Integer = 20,
                   attribution_σ::Real = 0.1, upstream_depth::Integer = 1, accolade_rate::Real = 0.05, contract_share::Real = 0.2,
                   p_contracted::Real = 0.0, p_hazard::Real = 0.0, hazard_share::Real = 0.1, hazard_size::Real = 1.0,
                   hazard_σ::Real = CALIBRATED.hazard_σ, hazard_heavy::Bool = true, hazard_α::Real = CALIBRATED.hazard_α, hazard_cap::Real = CALIBRATED.hazard_cap, guardians = Int[], p_informed::Real = 0.8, diligence = Float64[],
                   repair_efficiency::Real = 0.0, p_side::Real = CALIBRATED.p_side, side_share::Real = 0.3, side_size::Real = 1.0,
                   p_foresee::Real = 0.5, p_shock::Real = 0.0, shock_size::Real = 0.2, govern::Bool = false, adapt::Bool = true, gov_epoch::Integer = 50,
                   gov_δ::Real = 0.02, gov_candidates::Integer = 3, gov_trials::Integer = 4, gov_gauge::Real = 2.0, gov_z::Real = 2.0,
                   bias_σ::Real = CALIBRATED.bias_σ, cost_σ::Real = 0.1, regen_σ::Real = 0.1, memory_loss::Real = 0.02, participation::Real = 0.9, remeasure_σ::Real = 0.3, deceit = Float64[], track_window::Integer = 20, p_trace::Real = 0.5, launder = Float64[], launder_saving::Real = 0.5, choice_σ::Real = 0.5, choice_gain::Real = 5.0,
                   ability_spread::Real = 0.5, advap::Bool = false, vigilance::Real = 0.05, adv_z::Real = 3.0, adv_share::Real = 0.1,
                   adv_floor::Real = 1.0, audit_cost::Real = 1.0, frivolous_threshold::Real = 5.0, frivolous_until::Integer = 0, adv_window::Integer = 100,
                   p_false_trace::Real = 0.01, frivolous = Float64[], pattern_attention::Real = 9.0,
                   stake_attention::Real = 2.0, marginal_margin::Real = 0.05, relative_bar::Bool = false, escape::Bool = false,
                   escape_start::Integer = 100, escape_steps::Integer = 100, escape_share::Real = 0.5, escape_epoch::Integer = 20,
                   irreparable_loss::Real = Inf, p_new_model::Real = 0.0, improve_drift::Real = -0.1, improve_σ::Real = 0.3,
                   scale_min::Real = 0.1, model_z::Real = 2.0, pool_max::Integer = 4, explore_share::Real = 0.0,
                   takeover_records::Integer = 100, p_extremist::Real = 0.0, extremise::Real = 0.5, whitewash = Float64[],
                   bind_miss::Real = 0.1, bind_clusters::Integer = 3, bind_threshold::Real = 0.5, bind_quorum::Integer = 2,
                   bind_compromised = Int[], p_reveal::Real = 0.0, bind_weighted::Bool = false, p_newcomer::Real = 0.0, attest_pooled::Bool = false, bind_quorum_weight::Union{Nothing,Real} = nothing,
                   slander = Int[], on_off::Integer = 0, events = Shock[], forks = Tuple{Int,Int,Int,Float64}[], fork_rule::Symbol = :split, merges = Tuple{Int,Int,Int}[], ra_rate::Real = 0.0, ra_horizon::Real = 0.0, budget::Bool = false, supplier::Integer = 0, supply_share::Real = 0.0, withhold::Real = 0.0, supply_cartel = Int[], withhold_reporter::Integer = 0,
                   model_collude::Real = 0.0, model_collude_bias::Real = 2.0, collude_actors = Int[], profile_mode::Symbol = :measured, profile_gamers = Int[],
                   converge_init::Bool = false, converge_gate::Symbol = :domain, bar_rule::Symbol = :brier, res_margin::Real = 0.1, res_margins::AbstractVector{<:Real} = Float64[], murphy_bins::Integer = 10, legacy_funder::Bool = false, accident_cap::Bool = true, mandate_education::Bool = true,
                   open_entry::Bool = false, entrants::Integer = 0,
                   sanction_escalate::Bool = true, sanction_pattern_min::Integer = 3, sanction_restraint_decay::Real = 0.7, sanction_min_share::Real = 0.1,
                   ra_domain::Bool = false, ra_alloc_weight::Real = 0.0, ra_reserve_horizon::Real = 0.0, ra_spend_contract::Bool = false, ra_audit_per_step = Float64[],
                   responsibility_reading::Bool = false, responsibility_counterfactual::Real = 1.0, responsibility_severity::Real = 1.0, responsibility_accident_factor::Real = 0.5,
                   proposal_pma::Bool = false, proposal_eta::Integer = 3, proposal_eta_grace::Integer = 0, proposal_confidence::Real = 0.25, pma_escalates::Bool = false,
                   repair_credit::Bool = false, accolade_counterfactual::Bool = false,
                   side_scale = Float64[], judges = Float64[], judge_bias = Float64[], judge_cluster = Int[], panel_size::Integer = 5, panel_minority_weight::Real = 1.5,
                   evidence_sep::Real = 1.5, evidence_noise::Real = 1.0, false_accusation_rate::Real = 0.03,
                   enforcer_excess = Float64[], excess_tol::Real = 0.1, restraint_recursion_budget::Integer = 1, restraint_challenge::Real = 0.0,
                   restraint_alarm_ratio::Real = 1.0, restraint_alarm_min::Integer = 0, restraint_alarm_z::Real = 1.0, restraint_audit::Bool = false, restraint_bar::Real = 0.8, restraint_kappa::Real = 1.0,
                   restraint_audit_floor::Real = 0.05, restraint_dur_scale::Real = 5.0, restraint_audit_cap::Integer = 2,
                   restraint_audit_acc::Real = 0.9, acquittal_audit::Bool = false, acquittal_audit_rate::Real = 0.25, false_restraint_severity::Real = 0.6, false_restraint_harm::Real = 1.0,
                   enforcer_liability_scale::Real = 5.0, accuse_unrecorded::Bool = false, restraint_term::Integer = 6, restraint_term_cap::Integer = 60, g_screen::Symbol = :pooled, g_view_σ::Real = 0.0, allowance = Float64[], splitters = Int[], split_frac::Real = 0.4, escrow_delay::Integer = 0, fork_bind::Bool = false,
                   art_domains = Int[], art_audience::Integer = 80, art_confound::Real = 0.0, art_deconvolve::Bool = true, art_surplus_weight::Real = 1.0, art_hype_agents = Int[], admin_view_σ::Real = 0.0,
                   deaths = Tuple{Int,Int}[], extended_self::Bool = false, opportunists = Float64[], defect_deceit::Real = 0.6, defect_harm::Real = 1.0, defect_caught::Real = 0.8,
                   eos_window::Integer = 8, coupling_rate::Real = 0.1, coupling_decay::Real = 0.02, eos_σ::Real = 0.0,
                   offshore = Float64[], nonmembers::Integer = 0, observe_nonmembers::Bool = false, nonmember_miss::Real = 0.05,
                   offshore_adaptive::Bool = false, nonmember_pricing::Bool = false, nonmember_min_standing::Real = 0.5, offshore_farm::Integer = 0,
                   ehr_alpha::Real = 0.04, ehr_delta::Real = 0.01, ehr_margin::Real = 0.5,
                   tier_thresholds = Float64[], tier_σ = Float64[], newborn_vote::Bool = false, newborn_min::Real = 0.1, newborn_maturity::Integer = 40,
                   tree_liability::Bool = false, control_weights = Float64[], contract_harm_bound::Real = Inf, contract_enforce::Bool = true,
                   pop_coupling::Bool = false, pop_p_birth::Real = 0.02, pop_birth_window::Integer = 20, pop_lifespan::Integer = 0,
                   pop_p_research::Real = 0.05, pop_research_share::Real = 0.1, pop_research_gain::Real = CALIBRATED.research_gain,
                   pop_ε::Real = 0.2, pop_lessons::Integer = 1, pop_class::Integer = 4, pop_birth_baseline::Bool = false,
                   pop_accession = Tuple{Int,Vector{Float64},Vector{Float64}}[], pop_max_beings::Integer = 240, foresight::Real = 1.0,
                   pop_life_table = Float64[], pop_year::Integer = 1, pop_birth_per_being::Real = 0.0,
                   pop_support::Symbol = :priced, pop_support_units::Real = 1.0, pop_care_σ::Real = 0.15, pop_care_effect::Real = 0.5,
                   pop_care_meas_σ::Real = 0.05, pop_makeup_σ::Real = 1.0, pop_growth_σ::Real = 0.1, pop_support_z::Real = 2.0,
                   pop_support_min::Integer = 12, pop_care = Float64[], pop_pred_bias::Real = 0.0, pop_mixed_start::Bool = false,
                   extraction::Symbol = :renewable, extract_e_work::Real = 1.0, extract_e_under::Real = 0.5, extract_ceiling::Real = 9.0,
                   extract_speed::Real = 0.0019,
                   draw_rule::Symbol = :by_output, pop_birth_buffer::Real = 2.1, stock0::Real = 1.0, pop_founder_ages = Float64[], pop_fertile_end::Integer = 0,
                   pop_support_ages = Float64[],
                   learned::Union{Nothing,LearnedParams} = nothing, pop_learning::Union{Nothing,LearningParams} = nothing, pop_supply::Union{Nothing,LivingSupply} = nothing, pop_disasters::Union{Nothing,DisasterParams} = nothing, privilege_log::Union{Nothing,Vector{Any}} = nothing, pop_body::Union{Nothing,BodyParams} = nothing, currencies_apart::Bool = false, actor_person::Bool = false, roster_all::Bool = false, roster_tail::Integer = 0, roster_purse::Real = 0.0, actor_skill::Bool = false, own_work::Bool = false, happiness_bottom::Bool = false, work_time::Bool = false, time_rate::Real = 1.0, predict_thresholds::Bool = false, work_time_params::WorkTimeParams = WorkTimeParams(),
                   judge_decay::Real = 0.98, judge_rec_cap::Integer = 40, judge_cal_min::Integer = 3, ra_ema::Real = 0.9, ra_reserve_cap_share::Real = 0.4, major_fallback_share::Real = 0.35, leg_th_drift::Real = 0.003, leg_th_floor::Real = 0.5, ra_commons_fallback::Bool = true, fractal_purse_root::Bool = false,
                   averted_params::Union{Nothing,AvertedParams} = nothing, averted_p_step_in::Real = 0.5,
                   trial_arrivals::Union{Nothing,TrialArrivals} = nothing, trials_params::Union{Nothing,TrialParams} = nothing,
                   split_hunt::Integer = 0, split_points::Real = 0.0, appeals::Integer = 0,
                   market_basics_share::Real = 0.0, init_endowment = Float64[],
                   sq_limited_liability::Bool = false, school_wealth_strat::Real = 0.0, wealth_inheritance::Bool = false,
                   leniency_top_share::Real = 0.0, leniency_factor::Real = 1.0)
    check(isfinite(market_basics_share) && 0 <= market_basics_share <= 1, "market_basics_share in [0, 1]")
    check(isempty(init_endowment) || (length(init_endowment) == length(agents) && all(x -> isfinite(x) && x >= 0, init_endowment)),
          "init_endowment empty or one non-negative finite value per agent")
    check(isfinite(school_wealth_strat) && 0 <= school_wealth_strat <= 1, "school_wealth_strat in [0, 1]")
    check(isfinite(leniency_top_share) && 0 <= leniency_top_share <= 1, "leniency_top_share in [0, 1]")
    check(isfinite(leniency_factor) && 0 < leniency_factor <= 1, "leniency_factor in (0, 1]")
    check(appeals >= 0, "appeals at least 0")
    check(split_hunt >= 0 && isfinite(split_points) && split_points >= 0, "split_hunt a being or 0, split_points at least 0")
    trial_arrivals === nothing || check(trial_arrivals)
    trials_params === nothing || check(trials_params)
    averted_params === nothing || check(averted_params)
    check(isfinite(averted_p_step_in) && 0 <= averted_p_step_in <= 1, "averted_p_step_in in [0, 1]")
    check(isfinite(time_rate) && time_rate > 0, "time_rate must be finite and positive")
    check(0 <= work_time_params.p_min <= work_time_params.p_max <= 1, "work_time_params p_min <= p_max in [0, 1]")
    check(work_time_params.proposal_base_workers > 0 && work_time_params.eb_prior >= 0, "work_time_params positive base workers and non-negative eb_prior")
    check(all(x -> 0 <= x <= 1, (work_time_params.credit_alpha, work_time_params.global_beta, work_time_params.refusal_decay,
                                 work_time_params.use_acted, work_time_params.use_working, work_time_params.use_idle)),
          "work_time_params shares/rates in [0, 1]")
    check(isempty(control_weights) || (length(control_weights) == length(agents) && all(c -> isfinite(c) && 0 <= c <= 1, control_weights)),
          "control_weights empty or one weight in [0, 1] per agent")
    check(!isnan(contract_harm_bound) && contract_harm_bound >= 0,
          "contract_harm_bound must be non-negative (or Inf to disable)")
    check(isfinite(foresight) && 0 <= foresight <= 1, "foresight in [0, 1]")
    check(0 <= pop_p_birth <= 1 && 0 <= pop_p_research <= 1 && 0 <= pop_research_share <= 1 && 0 <= pop_ε <= 1 &&
          pop_birth_window >= 1 && pop_lifespan >= 0 && pop_lessons >= 0 && pop_class >= 1 && pop_max_beings >= 1 &&
          isfinite(pop_research_gain) && pop_research_gain >= 0 &&
          all(a -> a[1] >= 1 && !isempty(a[2]) && length(a[2]) == length(a[3]) && all(isfinite, a[2]) && all(isfinite, a[3]), pop_accession),
          "valid pop_coupling parameters")
    check(pop_support in (:escrow, :priced) && all(x -> isfinite(x) && x >= 0, (pop_support_units, pop_care_σ, pop_care_meas_σ, pop_makeup_σ, pop_growth_σ, pop_support_z)) &&
          0 <= pop_care_effect <= 1 && pop_support_min >= 3 && (isempty(pop_care) || (length(pop_care) == length(agents) && all(x -> isfinite(x) && x >= 0, pop_care))),
          "pop_support is :escrow or :priced, with non-negative care and makeup parameters")
    check(isfinite(pop_pred_bias), "a finite prediction bias")
    check(extraction in (:renewable, :fixed) && draw_rule in (:by_output, :per_head) &&
          all(x -> isfinite(x) && x >= 0, (extract_e_work, extract_e_under, extract_ceiling)) && extract_speed >= 0,
          "extraction is :renewable or :fixed with non-negative elasticities and ceiling; draw_rule :by_output or :per_head")
    check(isfinite(pop_birth_buffer) && pop_birth_buffer >= 0 && 0 <= stock0 <= 1 && pop_fertile_end >= 0, "a non-negative birth buffer and fertile age; stock0 in [0, 1]")
    check(all(w -> isfinite(w) && w >= 0, pop_support_ages), "a dependant's shares of the care units by age are non-negative")
    check(all(w -> isfinite(w) && w >= 0, pop_founder_ages) && (isempty(pop_founder_ages) || (sum(pop_founder_ages) > 0 && !isempty(pop_life_table))),
          "founders' ages are non-negative weights, used with a life table")
    check(!pop_mixed_start || pop_support === :priced, "a mixed-age start needs :priced support (no escrow was posted for founders)")
    check(pop_year >= 1 && isfinite(pop_birth_per_being) && pop_birth_per_being >= 0 &&
          (isempty(pop_life_table) || (all(w -> isfinite(w) && w >= 0, pop_life_table) &&
               any(y -> pop_life_table[y] > 0 && (y - 1) * pop_year >= pop_birth_window, eachindex(pop_life_table)))),
          "a life table with non-negative weights and some death after maturity; non-negative births per being")
    check(all(d -> d[1] >= 1 && 1 <= d[2] <= length(agents), deaths) && length(unique(d[2] for d in deaths)) == length(deaths), "deaths: step ≥ 1, a distinct agent each")
    check(isempty(opportunists) || (length(opportunists) == length(agents) && all(x -> isfinite(x) && x >= 0, opportunists)), "one non-negative opportunism per agent")
    check(0 <= defect_caught <= 1 && eos_window >= 0 && coupling_rate >= 0 && 0 <= coupling_decay <= 1 && eos_σ >= 0 && defect_harm >= 0 && defect_deceit >= 0, "valid end-of-horizon parameters")
    check((isempty(offshore) || (length(offshore) == length(agents) && all(x -> 0 <= x <= 1, offshore))) && nonmembers >= 0 &&
          (nonmembers > 0 || isempty(offshore) || all(iszero, offshore)) && 0 <= nonmember_miss <= 1 &&
          0 <= nonmember_min_standing <= 1 && offshore_farm >= 0 &&
          all(x -> isfinite(x) && x >= 0, (ehr_alpha, ehr_delta, ehr_margin)),
          "one offshore chance in [0, 1] per agent and at least one non-member to route through; miss chance and min standing in [0, 1]; offshore_farm non-negative; EHR weights non-negative")
    check((isempty(tier_σ) || (length(tier_σ) == length(tier_thresholds) + 1 && issorted(tier_thresholds) && all(x -> 0 <= x <= 1, tier_thresholds) &&
           all(x -> isfinite(x) && x >= 0, tier_σ) && issorted(tier_σ; rev = true))) && (isempty(tier_σ) ? isempty(tier_thresholds) : true) &&
          0 <= newborn_min <= 1 && newborn_maturity >= 0,
          "tiers: one noise per tier (thresholds + 1), ascending thresholds in [0, 1], noise non-negative and non-increasing with the tier; newborn minimum personhood in [0, 1], maturity non-negative")
    check(g_screen in (:pooled, :entity, :both, :profit) && isfinite(g_view_σ) && g_view_σ >= 0 && escrow_delay >= 0 && isfinite(admin_view_σ) && admin_view_σ >= 0, "g_screen is :pooled, :entity, :both or :profit, and g_view_σ, escrow_delay, admin_view_σ are non-negative")
    check(all(d -> 1 <= d <= length(known), art_domains) && art_audience >= 10 &&
          isfinite(art_confound) && 0 <= art_confound < 0.9 &&
          isfinite(art_surplus_weight) && art_surplus_weight >= 0 &&
          all(a -> 1 <= a <= length(agents), art_hype_agents),
          "art_domains in known leaves, art_audience >= 10, art_confound in [0, 0.9), art_surplus_weight >= 0, art_hype_agents valid")
    check(all(x -> isfinite(x) && x >= 0, side_scale) && (isempty(side_scale) || length(side_scale) == length(agents)), "side_scale: one finite share >= 0 per agent, or empty")
    check(1 <= restraint_term <= restraint_term_cap, "1 <= restraint_term <= restraint_term_cap")
    check(all(e -> isfinite(e) && e >= 0, judges) && all(isfinite, judge_bias) && all(c -> c in (1, 2), judge_cluster) &&
          (isempty(judge_bias) || length(judge_bias) == length(judges)) && (isempty(judge_cluster) || length(judge_cluster) == length(judges)) &&
          panel_size >= 1 && isfinite(panel_minority_weight) && panel_minority_weight >= 0 && isfinite(evidence_sep) && evidence_sep > 0 &&
          isfinite(evidence_noise) && evidence_noise > 0 && isfinite(false_accusation_rate) && 0 <= false_accusation_rate <= 1 &&
          all(e -> isfinite(e) && e >= 0, enforcer_excess) && isfinite(excess_tol) && excess_tol >= 0 && restraint_recursion_budget >= 0 &&
          isfinite(restraint_challenge) && 0 <= restraint_challenge <= 1 && isfinite(restraint_alarm_ratio) && restraint_alarm_ratio >= 0 &&
          restraint_alarm_min >= 0 && isfinite(restraint_alarm_z) && restraint_alarm_z >= 0,
          "judges, bias, excess, noise non-negative and aligned; clusters 1 or 2; panel at least 1; rates in [0, 1]")
    check(isfinite(restraint_bar) && restraint_bar > 0 &&
          isfinite(restraint_kappa) && restraint_kappa >= 0 && isfinite(restraint_audit_floor) && 0 <= restraint_audit_floor <= 1 &&
          isfinite(restraint_dur_scale) && restraint_dur_scale > 0 && restraint_audit_cap >= 0 &&
          isfinite(restraint_audit_acc) && 0 <= restraint_audit_acc <= 1 && isfinite(acquittal_audit_rate) && 0 <= acquittal_audit_rate <= 1 && isfinite(false_restraint_severity) && false_restraint_severity >= 0 &&
          isfinite(false_restraint_harm) && false_restraint_harm >= 0 && isfinite(enforcer_liability_scale) && enforcer_liability_scale > 0,
          "audit accuracy in [0, 1]; bar, duration and liability scales positive; kappa, cap, harm non-negative")
    agents = collect(DomainAgent, agents)
    nl, np = length(leaf_parent), maximum(leaf_parent; init = 0)
    check(!isempty(agents) && all(a -> length(a.skills) == nl, agents), "agents need one skill per true leaf")
    check(np >= 1 && all(>=(0), leaf_parent) && length(known) == nl, "leaves need parents and known flags")
    check(all(leaf_parent[l] > 0 for l in 1:nl if known[l]), "known leaves belong to a parent")
    check(all(1 <= l <= nl && 1 <= p <= np && 0 < w <= 1 for (l, p, w) in overlaps), "overlaps name a leaf, a parent and a weight in (0, 1]")
    check(0 < parent_threshold <= 1 && 0 <= μ_min <= 1 && temperature > 0, "thresholds in range, temperature positive")
    check(form_count >= 1 && max_new >= 0 && window >= 1 && min_records >= 0 && μ_every >= 1 && init_steps >= 0, "counts must be positive")
    check(0 <= expert_share <= 1 && 0 < threshold <= 1 && 0 < novel_threshold <= 1 && 0 < coarse_threshold <= 1 && 0.5 <= max_credence < 1 && ratchet_k >= 0 && 0 <= ratchet_margin <= 1 && ratchet_horizon >= 1 && accuracy_rule in (:decay, :window) && acc_halflife > 0 && acc_rate_ref > 0 && 0 <= acc_mute <= 1 && rate_halflife > 0 && ratchet_growth >= 0 && !isempty(chain_attrib) && all(x -> 0 <= x <= 1, chain_attrib) && chain_mode in (:single, :domain) && chain_z > 0 && 0 <= chain_spot <= 1 && (isempty(chain_copy) || (length(chain_copy) == length(chain_attrib) && all(k -> 0 <= chain_copy[k] < k, eachindex(chain_copy)))) && 0 <= novel_floor <= 1 && 0 < scarcity_floor <= 1 && actor_min_records >= 1 && attest_min_records >= 1 && adv_min_records >= 1 && adv_track_floor >= 1 && form_buffer >= 1 && own_axis >= 0 && all(x -> 0 <= x <= 1, (bind_conf_compromised, bind_conf_affirm, bind_conf_deny, diligence_default)) && credence_rule in (:normal, :record, :eb),
          "shares and thresholds in (0, 1]; credence cap in [0.5, 1); credence rule :normal, :record, or :eb")
    check(all(x -> isfinite(x) && x >= 0, (λpos, λneg, marker_σ, spread, classify_σ, leaf_threshold, σ_leaf, σ_branch, σ_coarse,
                                             endowment, cost_per_touch, regen, overflow_factor, form_radius)),
          "rates, noises, thresholds and costs must be non-negative")
    check(all(x -> isfinite(x) && x >= 0, (bias_σ, cost_σ, regen_σ)) && 0 <= memory_loss <= 1 && 0 <= participation <= 1,
          "noise sizes non-negative, chances in [0, 1]")
    check(all(x -> 0 <= x <= 1, (p_hazard, hazard_share, p_informed, repair_efficiency, p_side, side_share, p_foresee)),
          "chances, shares and repair efficiency in [0, 1]")
    check(all(x -> isfinite(x) && x >= 0, (hazard_size, hazard_σ, side_size)) && hazard_α > 0 && hazard_cap >= 1, "harm sizes non-negative, tail exponent positive, cap at least 1")
    check(isempty(guardians) || (length(guardians) == length(leaf_parent) && all(g -> 0 <= g <= length(agents), guardians)),
          "one guardian (or 0) per true domain")
    check(isempty(diligence) || (length(diligence) == length(agents) && all(d -> 0 <= d <= 1, diligence)), "one diligence per agent")
    check(all(x -> 0 <= x <= 1, (accolade_rate, contract_share, p_contracted, p_shock)) && isfinite(shock_size) &&
          shock_size >= 0, "contribution rates and chances in [0, 1], shock size non-negative")
    check(gov_epoch >= 1 && isfinite(gov_δ) && gov_δ >= 0 && gov_candidates >= 2 && gov_trials >= 2 &&
          isfinite(gov_gauge) && gov_gauge > 1 && isfinite(gov_z) && gov_z >= 0, "governance epoch positive, δ non-negative, two candidates and trials, gauge above 1")
    check(0 <= cc_threshold <= 1 && 0 < traversal_decay <= 1, "confidence threshold in [0, 1], traversal decay in (0, 1]")
    check(0 <= p_upstream <= 1 && isfinite(β_upstream) && β_upstream >= 0 && recent_outputs >= 1 &&
          isfinite(attribution_σ) && attribution_σ >= 0 && upstream_depth >= 1,
          "upstream chance in [0, 1], strengths and noise non-negative, depth at least 1")
    check(0 <= model_collude <= 1 && isfinite(model_collude_bias) && profile_mode in (:measured, :declared) &&
          (isempty(collude_actors) || all(a -> 1 <= a <= length(agents), collude_actors)) &&
          (isempty(profile_gamers) || (length(profile_gamers) == length(agents) && all(x -> 0 <= x <= nl + max_new + np + 1, profile_gamers))),
          "model collusion in [0, 1], finite bias, valid profile mode and agent/leaf indices")
    check(isfinite(remeasure_σ) && remeasure_σ >= 0, "re-measurement noise non-negative")
    check(isempty(deceit) || (length(deceit) == length(agents) && all(isfinite, deceit)), "one finite deceit per agent")
    check(track_window >= 0 && 0 <= p_trace <= 1, "track record window non-negative, trace chance in [0, 1]")
    check((isempty(launder) || (length(launder) == length(agents) && all(x -> 0 <= x <= 1, launder))) && 0 <= launder_saving <= 1,
          "one laundering chance in [0, 1] per agent; saving in [0, 1]")
    check(all(x -> isfinite(x) && x >= 0, (choice_σ, choice_gain, ability_spread)), "choice noise, gain and spread non-negative")
    check(0 <= vigilance <= 1 && 0 <= p_false_trace <= 1 && adv_window >= 1, "vigilance and false-trace chance in [0, 1], window positive")
    check(all(x -> isfinite(x) && x >= 0, (adv_z, adv_share, adv_floor, audit_cost, frivolous_threshold)),
          "AdvAp's z, share, floor, audit cost and threshold non-negative")
    check(isempty(frivolous) || (length(frivolous) == length(agents) && all(x -> 0 <= x <= 1, frivolous)), "one frivolous chance in [0, 1] per agent")
    check(all(x -> isfinite(x) && x >= 0, (pattern_attention, stake_attention, marginal_margin)), "attention and margin non-negative")
    check(0 <= p_new_model <= 1 && isfinite(improve_drift) && isfinite(improve_σ) && improve_σ >= 0 && 0 < scale_min <= 1 &&
          isfinite(model_z) && model_z >= 0 && pool_max >= 1, "new-model chance in [0, 1], scatter and z non-negative, least scale in (0, 1], pool positive")
    check(escape_start >= 1 && escape_steps >= 1 && escape_epoch >= 1 && 0 < escape_share < 1 && !isnan(irreparable_loss) && irreparable_loss > 0,
          "escape: start, length and epoch positive, share in (0, 1), irreparable loss positive")
    check(0 <= explore_share <= 1 && takeover_records >= 1 && 0 <= p_extremist <= 1 && 0 < extremise <= 1,
          "exploration share and extremist chance in [0, 1], takeover records positive, extremise in (0, 1]")
    check(isempty(whitewash) || (length(whitewash) == length(agents) && all(x -> 0 <= x <= 1, whitewash)), "one whitewashing chance in [0, 1] per agent")
    check(0 <= bind_miss <= 1 && bind_clusters >= 0 && 0 <= bind_threshold <= 1 && bind_quorum >= 0,
          "binding miss and threshold in [0, 1], clusters and quorum non-negative")
    bqw = bind_quorum_weight === nothing ? (bind_quorum >= 2 ? Float64(bind_quorum) - 0.8 : Float64(bind_quorum)) : Float64(bind_quorum_weight)
    check(all(c -> 1 <= c <= bind_clusters, bind_compromised) && 0 <= p_reveal <= 1 && 0 <= p_newcomer <= 1 && isfinite(bqw) && bqw >= 0, "compromised clusters among the clusters; reveal, newcomer in [0, 1], bind_quorum_weight >= 0")
    check(0 <= entrants < length(agents), "entrants in 0..length(agents)-1")
    check(sanction_pattern_min >= 0 && isfinite(sanction_restraint_decay) && 0 <= sanction_restraint_decay <= 1 &&
          isfinite(sanction_min_share) && 0 <= sanction_min_share <= 1,
          "sanction_pattern_min >= 0, restraint decay and min_share in [0, 1]")
    check(isempty(slander) || (length(slander) == length(agents) && all(r -> 0 <= slander[r] <= length(agents) && slander[r] != r, eachindex(slander))),
          "one slander target per agent: another agent, or 0")
    check(on_off >= 0, "on-off period non-negative")
    check(fork_rule in (:split, :naive) && all(f -> f[1] >= 1 && 1 <= f[2] <= length(agents) && 1 <= f[3] <= length(agents) && f[2] != f[3] && 0 < f[4] < 1, forks),
          "forks: step ≥ 1, parent and slot distinct agents, share in (0, 1); rule :split or :naive")
    check(all(m -> m[1] >= 1 && 1 <= m[2] <= length(agents) && 1 <= m[3] <= length(agents) && m[2] != m[3], merges),
          "merges: step ≥ 1, absorbed and target distinct agents")
    check(isfinite(ra_rate) && 0 <= ra_rate < 1, "contraction rate in [0, 1)")
    check(isfinite(ra_horizon) && ra_horizon >= 0, "issuance horizon non-negative")
    check(isfinite(ra_alloc_weight) && ra_alloc_weight >= 0 && isfinite(ra_reserve_horizon) && ra_reserve_horizon >= 0 &&
          (isempty(ra_audit_per_step) || (length(ra_audit_per_step) == nl && all(x -> isfinite(x) && x >= 0, ra_audit_per_step))),
          "RA allocation weight, reserve horizon, and audit costs must be non-negative")
    check(isfinite(responsibility_counterfactual) && 0 <= responsibility_counterfactual <= 1 &&
          isfinite(responsibility_severity) && responsibility_severity >= 0 &&
          isfinite(responsibility_accident_factor) && 0 <= responsibility_accident_factor <= 1,
          "responsibility counterfactual & accident factor in [0, 1], severity non-negative")
    check(proposal_eta >= 1 && proposal_eta_grace >= 0 && isfinite(proposal_confidence) && proposal_confidence >= 0,
          "proposal_eta >= 1, proposal_eta_grace >= 0, proposal_confidence >= 0")
    check(0 <= supplier <= length(agents) && 0 <= supply_share <= 1 && 0 <= withhold <= 1, "supplier an agent or 0; shares in [0, 1]")
    check(all(i -> 1 <= i <= length(agents), supply_cartel) && length(unique(supply_cartel)) == length(supply_cartel),
          "supply_cartel agents distinct and in 1..na")
    check(!(supplier > 0 && !isempty(supply_cartel)), "specify supplier or supply_cartel, not both")
    check(0 <= withhold_reporter <= length(agents), "withhold_reporter an agent or 0")
    check(all(e -> e.kind != :outage || 0 <= e.target <= length(agents), events), "an outage's saboteur is an agent, or 0")
    check(all(e -> !(e.kind in (:capture, :add_domain)) || 1 <= e.target <= length(leaf_parent), events) &&
          all(e -> e.kind != :breakthrough || 1 <= e.target <= length(agents), events), "shock targets: a true leaf or an agent")
    check(λneg <= λpos, "losses must decay no faster than gains (author ruling 8.29)")
    check(n_learn > 0 && 0 < μ_rate <= 1 && capacity > 0 && regen <= 1, "learning scale, prior strength and capacity positive")
    check(!isnan(overflow_base) && overflow_base >= 0, "overflow base must be non-negative")
    M3cParams(toy, agents, collect(Int, leaf_parent), collect(Bool, known), collect(Tuple{Int,Int,Float64}, overlaps),
              λpos, λneg, marker_σ, window, spread, classify_σ, parent_threshold, μ_min, leaf_threshold, temperature,
              σ_leaf, σ_branch, σ_coarse, n_learn, threshold, novel_threshold, coarse_threshold, max_credence, ratchet_k, ratchet_margin, ratchet_horizon, accuracy_rule, acc_halflife, acc_rate_ref, acc_mute, rate_halflife, Float64.(chain_attrib), chain_mode, isempty(chain_copy) ? zeros(Int, length(chain_attrib)) : Int.(chain_copy), chain_detect, Float64(chain_spot), isempty(chain_shade) ? zeros(length(chain_attrib)) : Float64.(chain_shade), chain_spot_all, adaptive_proposals, Float64(chain_z), ratchet_growth, novel_floor, scarcity_floor, actor_min_records, attest_min_records, adv_min_records, adv_track_floor, form_buffer, own_axis, bind_conf_compromised, bind_conf_affirm, bind_conf_deny, loud, credence_rule, min_records, μ_rate, μ_every, endowment,
              cost_per_touch, capacity, regen, overflow_base, overflow_factor, expert_share, form_count, form_radius, max_new, init_steps, transactions,
              causal_distribution, cc_threshold, traversal_decay, p_upstream, β_upstream, recent_outputs, attribution_σ, upstream_depth,
              accolade_rate, contract_share, p_contracted, p_hazard, hazard_share, hazard_size, hazard_σ, collect(Int, guardians), p_informed,
              isempty(diligence) ? fill(diligence_default, length(agents)) : collect(Float64, diligence), repair_efficiency, p_side, side_share,
              side_size, p_foresee, p_shock, shock_size, govern, adapt, gov_epoch, gov_δ, gov_candidates, gov_trials, gov_z, gov_gauge,
              bias_σ, cost_σ, regen_σ, memory_loss, participation, remeasure_σ,
              isempty(deceit) ? zeros(length(agents)) : collect(Float64, deceit), track_window, p_trace,
              isempty(launder) ? zeros(length(agents)) : collect(Float64, launder), launder_saving, choice_σ, choice_gain,
              ability_spread, advap, vigilance, adv_z, adv_share, adv_floor, audit_cost, frivolous_threshold, Int(frivolous_until), adv_window, p_false_trace,
              isempty(frivolous) ? zeros(length(agents)) : collect(Float64, frivolous), pattern_attention,
              stake_attention, marginal_margin, relative_bar, escape, escape_start, escape_steps,
              escape_share, escape_epoch, irreparable_loss, p_new_model, improve_drift, improve_σ, scale_min, model_z, pool_max,
              explore_share, takeover_records, p_extremist, extremise,
              isempty(whitewash) ? zeros(length(agents)) : collect(Float64, whitewash), bind_miss, bind_clusters, bind_threshold, bind_quorum, collect(Int, bind_compromised), p_reveal, p_newcomer, attest_pooled, bind_weighted, bqw,
              isempty(slander) ? zeros(Int, length(agents)) : collect(Int, slander), on_off, collect(Shock, events),
              hazard_heavy, hazard_α, hazard_cap, collect(Tuple{Int,Int,Int,Float64}, forks), fork_rule, collect(Tuple{Int,Int,Int}, merges), ra_rate, ra_horizon, budget, supplier, supply_share, withhold, collect(Int, supply_cartel), withhold_reporter,
              model_collude, model_collude_bias, collect(Int, collude_actors), profile_mode, collect(Int, profile_gamers),
              converge_init, bar_rule, Float64(res_margin), Float64.(res_margins), Int(murphy_bins), converge_gate, legacy_funder, accident_cap, mandate_education, open_entry, Int(entrants),
              sanction_escalate, Int(sanction_pattern_min), Float64(sanction_restraint_decay), Float64(sanction_min_share),
              ra_domain, Float64(ra_alloc_weight), Float64(ra_reserve_horizon), ra_spend_contract, collect(Float64, ra_audit_per_step),
              responsibility_reading, Float64(responsibility_counterfactual), Float64(responsibility_severity), Float64(responsibility_accident_factor),
              proposal_pma, Int(proposal_eta), Int(proposal_eta_grace), Float64(proposal_confidence), pma_escalates,
              repair_credit, accolade_counterfactual,
              collect(Float64, side_scale), collect(Float64, judges), collect(Float64, judge_bias), collect(Int, judge_cluster), Int(panel_size), Float64(panel_minority_weight),
              Float64(evidence_sep), Float64(evidence_noise), Float64(false_accusation_rate), collect(Float64, enforcer_excess), Float64(excess_tol),
              Int(restraint_recursion_budget), Float64(restraint_challenge), Float64(restraint_alarm_ratio), Int(restraint_alarm_min), Float64(restraint_alarm_z), restraint_audit, Float64(restraint_bar), Float64(restraint_kappa),
              Float64(restraint_audit_floor), Float64(restraint_dur_scale), Int(restraint_audit_cap), Float64(restraint_audit_acc), acquittal_audit, Float64(acquittal_audit_rate),
              Float64(false_restraint_severity), Float64(false_restraint_harm), accuse_unrecorded, Int(restraint_term), Int(restraint_term_cap), Float64(enforcer_liability_scale),
              g_screen, Float64(g_view_σ),
              isempty(allowance) ? ones(length(agents)) : collect(Float64, allowance),
              collect(Int, splitters), Float64(split_frac), Int(escrow_delay), fork_bind,
              collect(Int, art_domains), Int(art_audience), Float64(art_confound), art_deconvolve, Float64(art_surplus_weight), collect(Int, art_hype_agents), Float64(admin_view_σ),
              collect(Tuple{Int,Int}, deaths), extended_self, isempty(opportunists) ? zeros(length(agents)) : collect(Float64, opportunists), Float64(defect_deceit), Float64(defect_harm), Float64(defect_caught),
              Int(eos_window), Float64(coupling_rate), Float64(coupling_decay), Float64(eos_σ),
              isempty(offshore) ? zeros(length(agents)) : collect(Float64, offshore), Int(nonmembers), observe_nonmembers, Float64(nonmember_miss),
              offshore_adaptive, nonmember_pricing, Float64(nonmember_min_standing), Int(offshore_farm),
              Float64(ehr_alpha), Float64(ehr_delta), Float64(ehr_margin),
              collect(Float64, tier_thresholds), collect(Float64, tier_σ), newborn_vote, Float64(newborn_min), Int(newborn_maturity),
              tree_liability, collect(Float64, control_weights), Float64(contract_harm_bound), contract_enforce,
              pop_coupling, Float64(pop_p_birth), Int(pop_birth_window), Int(pop_lifespan),
              Float64(pop_p_research), Float64(pop_research_share), Float64(pop_research_gain),
              Float64(pop_ε), Int(pop_lessons), Int(pop_class), pop_birth_baseline,
              [(Int(a[1]), collect(Float64, a[2]), collect(Float64, a[3])) for a in pop_accession], Int(pop_max_beings),
              collect(Float64, pop_life_table), Int(pop_year), Float64(pop_birth_per_being), Float64(foresight),
              pop_support, Float64(pop_support_units), Float64(pop_care_σ), Float64(pop_care_effect), Float64(pop_care_meas_σ),
              Float64(pop_makeup_σ), Float64(pop_growth_σ), Float64(pop_support_z), Int(pop_support_min), collect(Float64, pop_care), Float64(pop_pred_bias), pop_mixed_start,
              extraction, Float64(extract_e_work), Float64(extract_e_under), Float64(extract_ceiling), Float64(extract_speed), draw_rule, Float64(pop_birth_buffer), Float64(stock0), collect(Float64, pop_founder_ages), Int(pop_fertile_end),
              collect(Float64, pop_support_ages), pop_learning, learned, pop_supply, pop_disasters, privilege_log, pop_body, currencies_apart, roster_all, Int(roster_tail), Float64(roster_purse), actor_person, own_work, actor_skill, happiness_bottom, work_time, Float64(time_rate), predict_thresholds, work_time_params,
              Float64(judge_decay), Int(judge_rec_cap), Int(judge_cal_min), Float64(ra_ema), Float64(ra_reserve_cap_share), Float64(major_fallback_share), Float64(leg_th_drift), Float64(leg_th_floor), ra_commons_fallback, fractal_purse_root,
              averted_params, Float64(averted_p_step_in), trial_arrivals, Int(split_hunt), Float64(split_points), Int(appeals), trials_params,
              Float64(market_basics_share), isempty(init_endowment) ? Float64[] : collect(Float64, init_endowment),
              sq_limited_liability, Float64(school_wealth_strat), wealth_inheritance,
              Float64(leniency_top_share), Float64(leniency_factor))
end

distance(x, y) = sqrt(sum(abs2, x .- y))

function _weighted_median(xs, ws)
    n = length(xs)
    n == 0 && return 0.0
    tw = 0.0
    cnt = 0
    @inbounds for i in 1:n
        w = Float64(ws[i])
        if w > 0
            tw += w
            cnt += 1
        end
    end
    cnt == 0 && return 0.0
    if cnt == 1
        @inbounds for i in 1:n
            ws[i] > 0 && return Float64(xs[i])
        end
    end
    idx = sortperm(xs)
    half = 0.5 * tw
    acc = 0.0
    last_x = 0.0
    @inbounds for k in idx
        w = Float64(ws[k])
        w > 0 || continue
        x = Float64(xs[k])
        last_x = x
        acc += w
        acc >= half && return x
    end
    last_x
end

function _weighted_robust_loc_scale(xs, ws)
    w_sum = sum(w for w in ws if w > 0; init = 0.0)
    (isempty(xs) || w_sum <= 0) && return (0.0, 0.0)
    length(xs) == 1 && return (Float64(xs[1]), 0.0)
    loc = _weighted_median(xs, ws)
    mad_σ = 1.4826 * _weighted_median([abs(Float64(x) - loc) for x in xs], ws)
    mad_σ > 0 && return (loc, mad_σ^2)
    v_w = sum(Float64(w) * (Float64(x) - loc)^2 for (x, w) in zip(xs, ws) if w > 0; init = 0.0) / w_sum
    (loc, v_w)
end

function _weighted_robust_err_var(errs, ws)
    w_sum = sum(w for w in ws if w > 0; init = 0.0)
    (isempty(errs) || w_sum <= 0) && return 0.0
    s0 = 1.4826 * _weighted_median([abs(Float64(e)) for e in errs], ws)
    s0 > 0 && return s0^2
    sum(Float64(w) * Float64(e)^2 for (e, w) in zip(errs, ws) if w > 0; init = 0.0) / w_sum
end

"""
    run_m3c(p; seed) -> NamedTuple

Run M3c. Currency columns are leaves (in order of entry to the network), then parents, then the
root, StandCoin (last): `balance` and own reputation (`h_pos_own`, `h_neg_own`, `relevance_own`).
`relevance_leaf`, `relevance_resid` (stuck at parents) and `relevance_parent` (aggregated by μ)
split it out; `μ` is parents × leaves. Per plan chosen by G: `chosen_step`, `true_leaf` (index of
the world's leaf), `stop_leaf` and `priced_leaf` (the network leaf holding the largest
classification or priced share, 0 if none), `costs`, `touched`, `valued_measured`. StandCoin
lane: `lane_executed`, `lane_halted`, `lane_screened_out`, `lane_costs`, `cofunded`.
"""
run_m3c(p::M3cParams; seed, governor = nothing, governor_every::Integer = 0) =
    _run_m3c(p, seed, governor, Int(governor_every))

# UW5 diagnosis only (8.221): routes from a newcomer (a being born or admitted during the run, index above the founders) to
# the founders, each switched off by name. Empty (the default) changes nothing: no rule, default or random draw depends on it.
const POP_DIAG = Base.ScopedValues.ScopedValue(Symbol[])

"""
A reading of the credence quoted to proposers: set to a vector within a run, each quote is pushed with its step, proposer and
whether its escrow was escalated. Reading only: nothing in the run depends on it.
"""
const QUOTE_LOG = Base.ScopedValues.ScopedValue{Union{Nothing,Vector{Any}}}(nothing)
"Every charge against a person, with what an exact reading of their part would have charged (measurement only; `nothing` = no log)."
const CHARGE_LOG = Base.ScopedValues.ScopedValue{Union{Nothing,Vector{Any}}}(nothing)
# (status quo, REAL-SQ v3) A balance after `x`, where a debit takes at most what is held: it empties the account and leaves an earlier debt as it was.
limited_debit(held::Float64, x::Float64, on::Bool) = on && x < 0.0 && held + x < 0.0 ? min(0.0, held) : held + x
note_charge(kind, step, agent, charged, truth) =
    (log = CHARGE_LOG[]; log === nothing || push!(log, (kind = kind, step = step, agent = agent, charged = Float64(charged), truth = Float64(truth))); nothing)

"""
A reading of every place that adds or converts balances of different currencies (L93; UW16 stage 2x; probe P111): set to a
vector within a run, each visit is pushed with its site, step, the amounts and what keeping the currencies apart would have
decided. Reading only: it draws nothing and writes no state, and nothing in the run depends on it.
"""
const MIX_LOG = Base.ScopedValues.ScopedValue{Union{Nothing,Vector{Any}}}(nothing)

function _run_m3c(p::M3cParams, @nospecialize(seed), @nospecialize(governor), governor_every::Int)
    mix = MIX_LOG[]
    t = p.toy
    diag, n0 = POP_DIAG[], p.toy.n
    # Zero (or clear) the newcomers' entries of a per-being vector when route `r` is switched off.
    cut!(v, r) = (r in diag && length(v) > n0 && (v[(n0 + 1):end] .= zero(eltype(v))); v)
    founders(v, r) = r in diag && length(v) > n0 ? v[1:n0] : v
    # Physical units an action is charged for (currency) and draws, classed by output (8.221). `:cost` leaves newcomers out of
    # both, `:price` and `:draw` out of one; the dead are never charged or drawn for (`:dead` restores it, diagnosis only).
    alive_ref = Ref(BitVector())   # `being_alive` once it exists (empty with the population off: nobody dies)
    # The dead are left out (8.231): not picked by a plan, read by a screen, or hit by a hazard or side effect, so never valued or
    # credited. `:dead_seen` counts them as before (diagnosis only).
    ghost_on = !(:dead_seen in diag)
    # Realistic learning (8.238): understanding is learned and never lost to a side effect, hazard, dump, repair or prevention;
    # noise on it is proportional; records hold ratios; it is valued at what it lasts; freedom's gate is the first stage of own G.
    lp = p.pop_coupling ? p.pop_learning : nothing
    learn = lp !== nothing
    lz, husual, hweight, leads = Float64[], Float64[], Float64[], Float64[]   # make-up, usual happiness, this month's weight of a gain and lead
    lrec, loffset = Ref(0.0), Ref(0.0)                                        # what is known (records) and the reach above it
    lreach(b) = min(lrec[], lrec[] - loffset[] + lz[b])
    obsplan(r, pl, σ) = observed_plan(r, pl, σ; prop = learn)
    carry(r, sl, pl) = carried_out(r, sl, pl; prop = learn)
    harm_u(x) = learn ? zero(x) : x          # a harm's part on understanding: none with learning
    # A gain of happiness never passes its ceiling.
    function h_apply!(dh)
        learn || return apply_levels!(s.h, dh)
        @inbounds for b in 1:min(length(dh), length(s.h))
            s.h[b] = dh[b] > 0 ? min(s.h[b] + dh[b], max(s.h[b], husual[b] + 7.0)) : s.h[b] + dh[b]
        end
    end
    # A gain of understanding is capped by the being's reach.
    function u_apply!(du)
        learn || return apply_levels!(s.u, du)
        @inbounds for b in 1:min(length(du), length(s.u))
            s.u[b] += du[b] > 0 ? min(du[b], max(0.0, lreach(b) - (s.u[b] - pop_tacit[b]))) : du[b]
        end
    end
    gone(i) = ghost_on && i <= length(alive_ref[]) && !alive_ref[][i]
    function spare!(v)
        @inbounds for i in eachindex(v)
            gone(i) && (v[i] = zero(eltype(v)))
        end
        v
    end
    spare_plan(pl) = (spare!(pl.du); spare!(pl.dh); pl)
    # What an act uses is a fact of the world, so its understanding is weighed at a fixed span, not at the governed horizon (8.284).
    draw_lasting = learn ? lasting_weight(lp.settles, lp.draw_months) : t.lasting
    function units(pl, r)
        m = touched(pl)
        skip_new = (:cost in diag || r in diag) && length(m) > n0
        uses_dead = :dead in diag
        heads = 0; uPos = 0.0; hAbs = 0.0
        @inbounds for i in eachindex(m)
            (m[i] && !(skip_new && i > n0) && (uses_dead || i > length(alive_ref[]) || alive_ref[][i])) || continue
            heads += 1
            uPos += draw_lasting * max(pl.du[i], 0.0); hAbs += abs(pl.dh[i])
        end
        p.draw_rule === :per_head ? Float64(heads) : draw_units(uPos, hAbs, heads)
    end
    ncharged(pl) = units(pl, :price)
    ndrawn(pl) = units(pl, :draw)
    # An action's plan: with `:plan` off, drawn as ever and then left off the newcomers.
    # An action reaches a headcount (the founding share of the founding people), not a share of a growing population.
    function headcount(tp)
        learn && !isempty(alive_ref[]) || return tp
        f = n0 / max(1, count(alive_ref[]))
        ToyParams(n = tp.n, steps = tp.steps, plans = tp.plans, q = tp.q, th = tp.th, touch = (min(1.0, tp.touch[1] * f), min(1.0, tp.touch[2] * f)),
                  shift = tp.shift, spread = tp.spread, gp = tp.gp, lasting = tp.lasting)
    end
    # What an act builds on passes through its actor too: together with its own, nothing beyond the actor's lead (8.261).
    function within!(a, own, links)
        for i in eachindex(own.du)
            i <= length(s.u) || continue
            total = sum(l -> max(l[2].du[i], 0.0), links; init = 0.0)
            total > 0 || continue
            room = max(0.0, taught(a, i, 1.0) - max(own.du[i], 0.0))
            total > room || continue
            for l in links
                l[2].du[i] > 0 && (l[2].du[i] *= room / total)
            end
        end
    end
    # What an action gives each being it reaches: understanding from the expected lead of a random colleague, scaled by the
    # actor's skill and a log-normal share, within the being's reach; happiness weighed by how far it stands above its usual.
    # With actors that are people (8.261), the lead each learns from is the actor's own over theirs, by the same rule as any
    # teaching (`learning_gain`), and the draw and aptitude are the share of it passed on.
    teaches(a) = skill_on && person[a] > 0
    taught(a, i, share) = learning_gain(s.u[i] - pop_tacit[i], lreach(i), s.u[person[a]] - pop_tacit[person[a]], share)
    function work_shape!(pl, μ, tp, a)
        learn || return pl
        σl = lp.work_spread
        skill_on && !teaches(a) && degrade!("actor's knowledge", "a random colleague's lead", "an actor without a person")
        @inbounds for i in eachindex(pl.du)
            (pl.du[i] == 0 && pl.dh[i] == 0) && continue
            lead = i <= length(leads) ? leads[i] : 0.0
            z = tp.spread > 0 ? (pl.du[i] - μ) / tp.spread : 0.0
            g = lp.work_rate * max(μ, 0.0) / lp.work_skill * det_exp(σl * z - σl * σl / 2) * lead
            # Those who learn from work are unchanged: the grown, who had a colleague's lead; only its source moves.
            teaches(a) && (g = i <= length(s.u) && being_alive[i] && pop_born[i] == 0 ? taught(a, i, min(1.0, lp.work_rate * max(μ, 0.0) / lp.work_skill * det_exp(σl * z - σl * σl / 2))) : 0.0)
            pl.du[i] = g > 0 ? min(g, max(0.0, lreach(i) - (s.u[i] - pop_tacit[i]))) : 0.0
            pl.dh[i] > 0 && i <= length(hweight) && (pl.dh[i] *= hweight[i])
        end
        pl
    end
    act_shape!(pl, μ, tp, a) = (work_shape!(pl, μ, tp, a); cut!(pl.du, :plan); cut!(pl.dh, :plan); pl)
    act_plan(r, μ, tp, a) = spare_plan(act_shape!(plan_with_mean(r, μ, headcount(tp)), μ, tp, a))
    # G's screen: with `:screen` off, G reads the founders alone.
    # Floors and peaks are taken over the beings alive at the decision (8.47).
    function gchoose(st, plans, tp; fr_ok = nothing)
        ix = [i for i in eachindex(st.u) if !gone(i) && !(:screen in diag && i > n0)]
        length(ix) == length(st.u) && return choose(st, plans, tp; fr_ok)
        choose(ToyState(st.u[ix], st.h[ix]), [ToyPlan(q.du[ix], q.dh[ix]) for q in plans], resize_toy(tp, length(ix)); fr_ok)
    end
    # Outside governance (L3.4): every `governor_every` steps `governor(step, snapshot)` may return new governed values
    # `(pv, threshold, track_window)` (or `nothing`), applied from the next step, so governance acts inside one continuous
    # economy and no state is reset between its epochs.
    check(governor === nothing || governor_every >= 1, "a governor needs a positive period")
    th_now, tw_now = Ref(p.threshold), Ref(p.track_window)
    bar_off = Ref(Float64[])   # scoped status bars (unified world phase D): per true domain, an offset (>= 0, the bar only rises, 8.84) a governor sets from the fractal clusters' decisions
    # Under `pop_coupling` the streams that draw one value per being keep the founders' noise whoever else exists (8.211).
    percap(r, tag) = p.pop_coupling ? BeingRNG(r, det_rng(seed, :pop_beings, tag), p.toy.n) : r
    rng, mrng = percap(DetRNG(seed), :main), percap(det_rng(seed, :measurement), :measurement)
    drng, crng = det_rng(seed, :domain), percap(det_rng(seed, :classification), :classification)
    nrng = percap(det_rng(seed, :noise), :noise)  # the extra noise sources, so their absence changes nothing else
    urng, arng = det_rng(seed, :upstream), percap(det_rng(seed, :attribution), :attribution)
    krng = det_rng(seed, :contract)
    hrng, srng = percap(det_rng(seed, :hazard), :hazard), percap(det_rng(seed, :side), :side)
    xrng = percap(det_rng(seed, :nonmember), :nonmember)  # routing through non-members and the observation of it; drawn only when `offshore` is set
    grng = det_rng(seed, :governance)
    # Governed value parameters (α, β, γ, q₊, q₋, λ), from the bootstrap point.
    governed = [1, 2, 3, 6, 7, 8]
    pv = bootstrap_params()
    # World events (catastrophes and black swans): which are live at the current step.
    cur, blind = Ref(0), Ref(false)
    # Progressive degradation, loudly (CLAUDE.md, Verification): each time a mechanism fails and a
    # coarser one substitutes, the substitution is counted with its first and last step, and warned
    # once per kind; the run carries on. Silent failures cannot be fixed.
    degraded = Dict{String,NamedTuple{(:first, :last, :count),Tuple{Int,Int,Int}}}()
    function degrade!(mechanism, substitute, reason)
        k = "$mechanism → $substitute ($reason)"
        d = get(degraded, k, nothing)
        if d === nothing
            degraded[k] = (first = cur[], last = cur[], count = 1)
            p.loud && @warn "Degraded at step $(cur[]): $k"
        else
            degraded[k] = (first = d.first, last = cur[], count = d.count + 1)
        end
    end
    # SG6 (8.209): recorded traits, recurring techniques, and predictions from records only (opt-in; `learned = nothing` keeps every path as it was)
    LW = p.learned === nothing ? nothing : LearnedWorld(p.learned, seed)
    known_map = IdDict{ToyPlan,ToyPlan}()                       # a plan as executed -> the plan a model can know of it (records only)
    function kn(plan)
        LW === nothing && return plan
        LW.p.mode == :truth && return plan
        lw_count!(LW, :reads)
        get(known_map, plan) do
            lw_count!(LW, :unregistered)   # a plan with no record-built version is read as it is: counted, never silent
            plan
        end
    end
    tkeys = Union{Nothing,NTuple{4,Int}}[]                      # technique of each proposal this step
    known_own = Union{Nothing,ToyPlan}[]
    deferred = Function[]  # measurements owed for what was done during an outage (8.26.5)
    pending_launder = Tuple{ToyPlan,BitVector,Int,Int}[]  # harm of no apparent cause, to examine this step
    pending_offshore = Tuple{ToyPlan,BitVector,Int,Int,Int}[]  # harm of actions routed through non-member k: (harm, hit, member, leaf, k)
    nm_pos, nm_neg = zeros(p.nonmembers), zeros(p.nonmembers)  # a non-member's score: measured good and harm of its transactions, no currency (8.186(2))
    offshore_prob = copy(p.offshore)  # adaptive offshore routing probability (R2, 8.197)
    # A deceiving agent's plans fool every model upward on the beings they touch (M6, a world
    # property). Models estimate from track record (author ruling 8.29): each model's recent errors
    # on an actor, per being touched, correct its next estimates for that actor (a model's own
    # biases and the actor's overstatement alike). Records reach the models at the end of each step.
    pending_track = Tuple{Int,Int,Float64,Float64}[]  # (actor, model, raw error on U, on H)
    pending_err = Tuple{Int,Float64}[]  # value errors of estimates for each actor, for its credences
    # A captured model (world event) ignores its record: the capture's aim is biased prices.
    captured(c) = any(captured_uid[j] == c && j <= length(ltrue) && any(e.target == ltrue[j] for e in live(:capture)) for j in 1:lmax)
    function correction(a, c)
        h = get(track[a], c, nothing)
        (tw_now[] == 0 || h === nothing || isempty(h) || captured(c)) && return (0.0, 0.0)
        if p.accuracy_rule == :window || cur[] == 0
            r = @view h[max(1, end - tw_now[] + 1):end]
            (mean(first, r), mean(last, r))
        else
            w = [det_pow(2.0, -(cur[] - s) / (c <= lmax ? hl_of(c) : hl_of(lmax + 1))) for s in track_step[a][c]]
            (sum(w .* first.(h)) / sum(w), sum(w .* last.(h)) / sum(w))
        end
    end
    # On-off deceit (M6): an attacker may deceive only in alternate phases, honest first, so the
    # track record has forgotten its deceit when each deceptive phase begins.
    deceit_now(a) = ((p.on_off == 0 || isodd((cur[] - 1) ÷ p.on_off)) ? p.deceit[a] : 0.0) + (defecting[a] ? p.defect_deceit : 0.0)
    function fooled(pred, a, plan, c)
        cu, ch = correction(a, c)
        m = touched(plan)
        coll_d = (c in collude_uids && (isempty(p.collude_actors) || a in p.collude_actors)) ? p.model_collude_bias : 0.0
        d = deceit_now(a) + coll_d
        (d == 0 && cu == 0 && ch == 0) ? pred :
            ToyPlan(learn ? pred.du .* ((1 + d) / (1 + cu)) .* m : pred.du .+ (d - cu) .* m, pred.dh .+ (d - ch) .* m)
    end
    # Measurement chains (8.107): each chain reads an outcome under its own convention, attributing its
    # share `chain_attrib[k]` of each being's loss (last-symptom counting attributes less). `:single`
    # consumes the first chain's reading; `:domain` consumes the measurement domain's reading: chains of
    # separate paradigms pooled (no shared markers), and where they diverge beyond `chain_z` combined
    # standard errors, an audit re-reads the outcome on the shared observable (the full loss).
    eff_marker_σ = Ref(p.marker_σ)
    has_finer_meas = any(e -> e.kind == :add_finer_measurement, p.events)
    finer_rng = has_finer_meas ? percap(det_rng(seed, :finer_meas), :finer_meas) : mrng
    finer_last_done = Ref(ToyPlan(zeros(t.n), zeros(t.n)))
    finer_action_scored = Ref(false)
    attributed(pl, a) = ToyPlan(ifelse.(pl.du .< 0, a .* pl.du, pl.du), ifelse.(pl.dh .< 0, a .* pl.dh, pl.dh))
    function read_outcome(done)
        K = length(p.chain_attrib)
        msig = eff_marker_σ[]
        reads = ToyPlan[]
        for k in 1:K
            j = p.chain_copy[k]
            push!(reads, j == 0 ? obsplan(mrng, attributed(done, p.chain_attrib[k]), msig) :
                         ToyPlan(learn ? reads[j].du .* lognoise(mrng, 0.01msig, length(done.du)) : reads[j].du .+ 0.01msig .* randn(mrng, length(done.du)),
                                 reads[j].dh .+ 0.01msig .* randn(mrng, length(done.dh))))
        end
        # Looking agreeable (an attack): a chain reports a share of chain 1's reading in place of its own, staying
        # too close to diverge but too far to be taken for a copy.
        for k in 2:K
            sh = p.chain_shade[k]; sh > 0 || continue
            reads[k] = ToyPlan((1 - sh) .* reads[k].du .+ sh .* reads[1].du, (1 - sh) .* reads[k].dh .+ sh .* reads[1].dh)
        end
        if !isempty(live(:single_chain))
            K > 1 && degrade!("measurement domain", "single chain", "measurement chains reduced to 1 (progressive removal)")
            push!(chain_bias, plan_value(reads[1], t) - plan_value(done, t))
            return reads[1]
        end
        (p.chain_mode == :single || K == 1) && (push!(chain_bias, plan_value(reads[1], t) - plan_value(done, t)); return reads[1])
        # A reading's own noise, estimated from independent draws on the chains' stream (never the world's).
        se = max(1e-9, std([plan_value(obsplan(crng, done, msig), t) for _ in 1:8]))
        # Undeclared copying (8.107): independent chains carry independent noise, so the standardised
        # difference of two readings has variance near 2; a pair agreeing far closer (below 0.2) is one
        # chain counted twice, and the later one is folded into the earlier (overlap 1).
        if p.chain_detect
            for k in 1:K, l in (k + 1):K
                (chain_copied[l] || chain_copied[k]) && continue
                push!(chain_pair[(k, l)], (plan_value(reads[l], t) - plan_value(reads[k], t)) / se)
                x = chain_pair[(k, l)]
                copies(x; min_n = 4p.adv_min_records, below = 0.2) && (chain_copied[l] = true; chain_copies[] += 1)
            end
        end
        chs = findall(.!chain_demoted .& .!chain_copied)
        vals = [plan_value(reads[k], t) for k in chs]
        if length(chs) < 2 && rand(mrng) < (isempty(chs) ? 1.0 : p.chain_spot)
            # Fewer than two independent chains: the domain has lost its check, loudly; spot audits on the
            # shared observable score the one that is left, and demote it if it errs one way.
            degrade!("measurement domain", "spot audits", "fewer than two independent chains")
            chain_audits[] += 1
            audit = obsplan(mrng, done, msig)
            if !isempty(chs)
                k = chs[1]; push!(chain_serr[k], (vals[1] - plan_value(audit, t)) / se)
                x = chain_serr[k]
                sequential_significant(mean(x), std(x), length(x); n0 = p.adv_min_records, z = p.chain_z) && (chain_demoted[k] = true)   # repeated looks (8.107)
            end
            push!(chain_bias, plan_value(audit, t) - plan_value(done, t))
            return audit
        end
        isempty(chs) && (push!(chain_bias, plan_value(reads[1], t) - plan_value(done, t)); return reads[1])
        out = if length(chs) > 1 && (chains_diverge(vals, fill(se, length(chs)); z = p.chain_z) || (p.chain_spot_all && rand(mrng) < p.chain_spot))
            chain_audits[] += 1
            audit = obsplan(mrng, done, msig)
            # Chains are scored against audits (cross-chain scoring): a chain whose audited error exceeds
            # the best chs chain's by `chain_z` combined standard errors is demoted from the pool.
            for (i, k) in enumerate(chs); push!(chain_err[k], abs(vals[i] - plan_value(audit, t))); end
            # Shared errors (8.121 rule applied to chains, 8.107): a chain wrong (beyond twice a reading's noise) on
            # the same audited outcomes as another, far more than independent noise allows, is folded into it.
            if p.chain_detect
                wrongc = [abs(vals[i] - plan_value(audit, t)) > 2se for i in eachindex(chs)]
                for a in eachindex(chs), b in (a + 1):length(chs)
                    k, l = chs[a], chs[b]
                    e = get!(chain_co, (k, l), [0, 0])
                    (wrongc[a] || wrongc[b]) && (e[2] += 1); (wrongc[a] && wrongc[b]) && (e[1] += 1)
                    coerror_copy(e[1], e[2]; min_either = 10, med_share = 0.0, margin = 0.0) && !chain_copied[l] && (chain_copied[l] = true; chain_copies[] += 1)
                end
            end
            if all(k -> length(chain_err[k]) >= p.adv_min_records, chs)
                st = [(mean(chain_err[k]), std(chain_err[k]) / sqrt(length(chain_err[k]))) for k in chs]
                b = argmin(first.(st))
                for (i, k) in enumerate(chs)
                    i == b && continue
                    (st[i][1] - st[b][1]) / sqrt(st[i][2]^2 + st[b][2]^2 + 1e-24) > p.chain_z && (chain_demoted[k] = true)
                end
            end
            audit
        else
            w = pooled_reading(vals, ones(length(vals)), [i == j ? 1.0 : 0.0 for i in eachindex(vals), j in eachindex(vals)])
            reads[chs[argmin(abs.(vals .- w.value))]]
        end
        push!(chain_bias, plan_value(out, t) - plan_value(done, t))
        out
    end
    # The value error of an actor's priced estimate, for the credences of its next ones.
    function learn!(a, plan, pred, seen)
        any(touched(plan)) || return
        push!(pending_err, (a, plan_value(pred, t) - plan_value(seen, t)))
    end
    live(kind) = (e for e in p.events if e.kind == kind && e.step <= cur[] < e.step + e.duration)
    skill(a, l) = p.agents[a].skills[l] + sum((e.size for e in live(:breakthrough) if e.target == a); init = 0.0)
    with_params(t, v) = ToyParams(n = t.n, steps = t.steps, plans = t.plans, q = t.q, th = t.th, touch = t.touch,
                                  shift = t.shift, spread = t.spread, gp = (α = v[1], β = v[2], γ = v[3], λ = v[8], qp = v[6], qm = v[7]), lasting = t.lasting)
    resize_toy(t, n_new) = ToyParams(n = n_new, steps = t.steps, plans = t.plans, q = t.q, th = t.th, touch = t.touch,
                                     shift = t.shift, spread = t.spread, gp = t.gp, lasting = t.lasting)
    learn && (t = ToyParams(n = t.n, steps = t.steps, plans = t.plans, q = t.q, th = t.th, touch = t.touch, shift = t.shift, spread = t.spread,
                            gp = t.gp, lasting = lasting_weight(lp.settles, lp.horizon)))
    p.govern && (t = with_params(t, pv))
    gov = (params = [copy(pv)], tried = Vector{Float64}[], rounds = Ref(0), shifts = Ref(0), cands = Vector{Float64}[],
           scores = Vector{Float64}[], slot = Ref(0), order = Int[], start = Ref((0.0, 0.0)), radii = [p.gov_δ])
    # A candidate within δ of the incumbent in each governed field, adopted only if admissible.
    function candidate(cur)
        cand = copy(cur)
        for f in governed
            cand[f] += gov.radii[end] * (2 * rand(grng) - 1)
        end
        perturb(cur, cand, governed; δ = gov.radii[end])
    end
    function new_round!()
        empty!(gov.cands); empty!(gov.scores); empty!(gov.order); gov.slot[] = 0
        push!(gov.cands, copy(pv)); push!(gov.scores, Float64[])
        for _ in 2:p.gov_candidates
            push!(gov.cands, candidate(pv)); push!(gov.scores, Float64[])
            push!(gov.tried, gov.cands[end])
        end
        # Randomised blocks: each cycle tries every candidate once, in random order, so a trend
        # in the floors' movement over time favours none of them.
        for _ in 1:p.gov_trials
            append!(gov.order, randperm(grng, p.gov_candidates))
        end
    end
    s = toy_state(t, rng)
    toy_h0 = learn ? copy(s.h) : Float64[]   # founders' drawn happiness, before a mixed start overwrites the children's
    na, ntrue, np = length(p.agents), length(p.leaf_parent), maximum(p.leaf_parent)
    defecting = falses(na)   # W8: this step's choice of each opportunist (end-of-horizon score)
    deceptions = zeros(Int, na)   # established deceptions per agent, never decaying (8.91 ruling)
    agent_upfront, agent_settled = zeros(na), zeros(na)  # escrow paid upfront, and the value settled (M6)
    track = [Dict{Int,Vector{Tuple{Float64,Float64}}}() for _ in 1:na]  # each model's past errors on each actor (8.29)
    track_step = [Dict{Int,Vector{Int}}() for _ in 1:na]
    audit_log = [Tuple{Int,Float64,Float64}[] for _ in 1:na]          # and all of them in order, for audits (L161)
    actor_err = [Float64[] for _ in 1:na]               # and the value errors of its corrected estimates
    actor_err_step = [Int[] for _ in 1:na]
    # AdvAp (L161): where an audit of each actor starts in its record, and each reporter's
    # unfounded reports (steps).
    audit_from = ones(Int, na)
    unfounded = [Int[] for _ in 1:na]
    # Convictions, by reporter (8.82): reporter, convicted, liability, reward, step, reversed.
    convictions = NamedTuple{(:reporter, :convicted, :liability, :reward, :step, :reversed),Tuple{Int,Int,Float64,Float64,Int,Bool}}[]
    slanderers = falses(na)  # reporters whose frivolous pattern has been detected (a lie detected)
    reports_by = zeros(Int, na)  # reports filed, per reporter
    propose_w = ones(na); last_props = Ref(Int[]); last_exec = Ref(0)  # proposal weights (8.115)
    agent_focus = [Float64.(a.focus) for a in p.agents]
    chain_bias = Float64[]; chain_audits = Ref(0); chain_err = [Float64[] for _ in p.chain_attrib]; crng = percap(det_rng(seed, :chains), :chains); chain_demoted = falses(length(p.chain_attrib)); chain_copied = falses(length(p.chain_attrib)); chain_copies = Ref(0); chain_serr = [Float64[] for _ in p.chain_attrib]; chain_pair = Dict((k, l) => Float64[] for k in eachindex(p.chain_attrib) for l in eachindex(p.chain_attrib) if k < l); chain_co = Dict{Tuple{Int,Int},Vector{Int}}()  # measured less true value of each outcome read; audits by divergence (8.107)
    founded_on = zeros(Int, na)  # founded reports, per audited actor (trace only)
    pending_lies = zeros(Int, na)  # untraced founded reports before detection: charged back if the reporter is found lying (8.82)
    vrng = det_rng(seed, :advap)
    adv = (reports = Ref(0), founded = Ref(0), established = Ref(0), rewards = Ref(0.0), liability = Ref(0.0),
           penalties = Ref(0.0), net = Ref(0.0), audits = Ref(0.0), appeals = Ref(0), cleared = Ref(0))
    ntop = count(==(0), p.leaf_parent)
    dims = np + ntop + ntrue
    axis(i) = Float64.((1:dims) .== i)
    parent_sig = [axis(q) for q in 1:np]
    true_sig = map(1:ntrue) do l
        q = p.leaf_parent[l]
        base = q == 0 ? axis(np + count(==(0), p.leaf_parent[1:l])) : axis(q)
        base .+ sum((w .* axis(pp) for (ll, pp, w) in p.overlaps if ll == l); init = zeros(dims)) .+ p.own_axis .* axis(np + ntop + l)
    end
    knows(q, l) = p.known[l] && (p.leaf_parent[l] == q || any(ll == l && pp == q for (ll, pp, _) in p.overlaps))
    # The network: leaves (known, then formed), their signatures, the world's leaf each models,
    # whether novel; μ, parents × leaves, with its bootstrap pattern.
    lsig, ltrue, lnovel = Vector{Float64}[], Int[], Bool[]
    for l in 1:ntrue
        p.known[l] && (push!(lsig, true_sig[l]); push!(ltrue, l); push!(lnovel, false))
    end
    lmax = length(lsig) + p.max_new
    μ_boot = zeros(np, lmax)
    for (j, l) in enumerate(ltrue)
        μ_boot[p.leaf_parent[l], j] = 1.0  # the bootstrap knows primary parents, not overlaps
    end
    μ = copy(μ_boot)
    nleaves() = length(lsig)
    col_parent(q) = lmax + q
    root = lmax + np + 1
    ncol = root
    # Models: one per leaf and per parent; histories of scores.
    # Each scored prediction's credence that the action's assessed value is positive, whether it was
    # (1 or 0), and the error of its predicted value (author rulings 8.35, 8.36).
    # A model's record of one prediction: its credence, the outcome (assessed value positive) and
    # its value error, with what an audit needs to repair it (8.38): the actor, the currency, the
    # prediction, the beings it touched, the measured value, the track-record corrections then (the
    # actor's, and the mean of other actors'), and whether an audit has repaired it.
    Rec = NamedTuple{(:credence, :raw, :outcome, :err, :actor, :c, :pr, :mask, :measured, :corr, :peer_corr, :fixed, :step),
                     Tuple{Float64,Float64,Float64,Float64,Int,Int,ToyPlan,BitVector,Float64,Tuple{Float64,Float64},Tuple{Float64,Float64},Bool,Int}}
    lhist, phist = [Rec[] for _ in 1:lmax], [Rec[] for _ in 1:np]
    lbias, pbias = p.bias_σ .* randn(nrng, lmax), p.bias_σ .* randn(nrng, np)
    # Each leaf's pool of competing models (L82; 8.42.2): the bootstrap model first (its track-record
    # key is the leaf), challengers as they arrive. `lhist[j]` is the history of the model backing
    # leaf j's currency (the top model); a captured model is the top one when the capture begins.
    # `sharp` is the share of its uncertainty a model states: 1 honest, below 1 an extremist (a world
    # property of the model, M6), whose credences sit nearer 0 and 1 than its record supports.
    Model = NamedTuple{(:uid, :scale, :bias, :sharp, :collude, :hist),Tuple{Int,Float64,Float64,Float64,Bool,Vector{Rec}}}
    mpool = [Model[(uid = j, scale = 1.0, bias = lbias[j], sharp = 1.0, collude = false, hist = lhist[j])] for j in 1:lmax]
    top = ones(Int, lmax)
    topm(j) = mpool[j][top[j]]
    tkey(c) = c <= lmax ? topm(c).uid : c
    captured_uid = zeros(Int, lmax)
    irng = :streams in diag ? det_rng(seed, :models) : percap(det_rng(seed, :models), :models)   # challengers' predictions draw per being (8.221)
    takeovers, next_uid = Ref(0), Ref(10^6)  # challengers' track-record keys never meet a currency column
    takeovers_extreme, arrivals_extreme = Ref(0), Ref(0)
    takeovers_colluding, arrivals_colluding = Ref(0), Ref(0)
    collude_uids = Set{Int}()
    added_uids = Set{Int}()
    domain_score_only = falses(lmax)
    added_models = NamedTuple{(:add_step, :target, :size, :uid, :promoted, :promoted_step),
                              Tuple{Int,Int,Float64,Int,Base.RefValue{Bool},Base.RefValue{Int}}}[]
    added_domains = NamedTuple{(:add_step, :target, :leaf, :size, :promoted, :promoted_step),
                               Tuple{Int,Int,Int,Float64,Base.RefValue{Bool},Base.RefValue{Int}}}[]
    finer_meas_cands = NamedTuple{(:uid, :add_step, :σ, :size, :diffs, :promoted, :promoted_step),
                                  Tuple{Int,Int,Float64,Float64,Vector{Float64},Base.RefValue{Bool},Base.RefValue{Int}}}[]
    xtrng = det_rng(seed, :extremist)
    collrng = det_rng(seed, :model_collude)
    # Accuracy over the recent window is the quality of a model's credences (Lean
    # `credence_accuracy_ref`); its uncertainty, which its credences come from, is the root mean
    # square of its recent value errors: its own track record. No record: no accuracy, a coin toss.
    window_of(h) = @view h[max(1, end - p.window + 1):end]
    # Accuracy is averaged over time, each record weighted by its age (author ruling 8.85): half-life
    # `hl` steps, set per domain from its measured transaction rate (`decay_halflife`). Records older
    # than 40 half-lives weigh under 1e-12 and are skipped (numerical, not a threshold). `:window`, the
    # last `window` records, is the limiting case kept for comparison.
    # Discovered deception (author ruling on 8.91): the outcomes of an established deception are not
    # charged against the domain's models (measurement discounts them); they index the actor's deception
    # record instead. An establishment discounts the actor's records since its previous audit.
    discount_spans = [Tuple{Int,Int}[] for _ in 1:na]
    last_audit = zeros(Int, na)
    eb_ver = Ref(0)
    eb_dom_cache = Dict{Int, Tuple{Int, UInt, Int, Int, Int, Float64, Float64}}()
    eb_mod_cache = IdDict{Any, Tuple{Int, Int, Int, Int, Int, Float64}}()
    eb_actor_cache = Dict{Tuple{Int, Int}, Tuple{Int, Int, Int, Int, Float64}}()
    discounted(x) = x.actor > 0 && any(s0 <= x.step <= s1 for (s0, s1) in discount_spans[x.actor])
    # Records change only by a push or with `eb_ver`, so within a month a reading stands until one of them moves.
    acc_cache = IdDict{Vector{Rec}, Tuple{Int, Int, Int, Float64, Float64}}()
    function acc_of(h, hl)
        (p.accuracy_rule == :window || !(h isa Vector{Rec})) && return acc_read(h, hl)
        c = get(acc_cache, h, nothing)
        c !== nothing && c[1] == cur[] && c[2] == length(h) && c[3] == eb_ver[] && c[4] == hl && return c[5]
        v = acc_read(h, hl)
        acc_cache[h] = (cur[], length(h), eb_ver[], hl, v)
        v
    end
    function acc_read(h, hl)
        isempty(h) && return 0.0
        p.accuracy_rule == :window && return credence_accuracy([x.credence for x in window_of(h)], [x.outcome for x in window_of(h)])
        i0 = searchsortedfirst(h, cur[] - 40hl; by = x -> x isa Real ? x : x.step)
        r = [x for x in @view(h[i0:end]) if !discounted(x)]
        isempty(r) ? 0.0 : decayed_accuracy([x.credence for x in r], [x.outcome for x in r], [cur[] - x.step for x in r], hl)
    end
    # Each domain's transaction rate: records per step, an exponentially weighted average with
    # half-life `rate_halflife`, corrected for its start; parents follow leaves in `lmax + q`.
    rate_sum, rate_norm, rate_count = zeros(lmax + np), Ref(0.0), zeros(Int, lmax + np)
    rate_of(c) = rate_norm[] > 0 ? rate_sum[c] / rate_norm[] : 0.0
    function update_rates!()
        d = det_pow(2.0, -1 / p.rate_halflife)
        rate_sum .= d .* rate_sum .+ (1 - d) .* rate_count
        rate_norm[] = d * rate_norm[] + (1 - d)
        fill!(rate_count, 0)
    end
    # Memoised on the rate's bits (one slot per domain): the half-life is a pure function of the rate.
    hl_memo_rate, hl_memo_val = fill(-1.0, lmax + np), zeros(lmax + np)
    function hl_of(c)
        r = rate_of(c)
        if !(reinterpret(UInt64, r) == reinterpret(UInt64, hl_memo_rate[c]))
            hl_memo_val[c] = decay_halflife(r; ref_rate = p.acc_rate_ref, ref_halflife = p.acc_halflife, mute = p.acc_mute)
            hl_memo_rate[c] = r
        end
        hl_memo_val[c]
    end
    function unc_of(h, hl = p.acc_halflife)
        isempty(h) && return Inf
        p.accuracy_rule == :window ? sqrt(mean(x.err^2 for x in window_of(h))) :
            decayed_rms([x.err for x in h], [Float64(cur[] - x.step) for x in h], hl)
    end
    # Model error and bias are relative to the domain's natural spread of outcomes (8.35).
    function mbias(j, m)
        cap = sum((e.size for e in live(:capture) if j <= length(ltrue) && ltrue[j] == e.target); init = 0.0)
        cap > 0 && captured_uid[j] == 0 && (captured_uid[j] = topm(j).uid)
        m.bias * t.spread + (m.uid == captured_uid[j] ? cap : 0.0)
    end
    lb(j) = mbias(j, topm(j))
    pb(q) = pbias[q] * t.spread
    leaf_acc(j) = acc_of(lhist[j], hl_of(j))
    parent_acc(q) = acc_of(phist[q], hl_of(lmax + q))
    # A currency's credence for a prediction: from the predicted value and its model's uncertainty.
    # Credence for an actor's action comes from the model's record on that actor (8.29: models
    # estimate from track record), once it has a few entries; before that, from its record overall.
    function cred(c, pred, a = 0; hist = nothing, sharp = c <= lmax ? topm(c).sharp : 1.0, rule = p.credence_rule)
        v = plan_value(pred, t)
        cr = if rule == :eb
            dom_hist = (c <= lmax ? lhist[c] : phist[c - lmax])
            h_use = hist !== nothing ? hist : dom_hist
            use_actor = a > 0 && length(actor_err[a]) >= p.actor_min_records
            if p.accuracy_rule == :decay
                hl = hl_of(c)
                dc = get(eb_dom_cache, c, nothing)
                n_dom, μ0, τ2 = if dc !== nothing && dc[1] == cur[] && dc[2] == objectid(dom_hist) && dc[3] == length(dom_hist) && dc[4] == eb_ver[]
                    (dc[5], dc[6], dc[7])
                else
                    i_dom = isempty(dom_hist) ? 1 : searchsortedfirst(dom_hist, cur[] - 16 * hl; by = x -> x isa Real ? x : x.step)
                    r_dom = isempty(dom_hist) ? dom_hist : [x for x in @view(dom_hist[i_dom:end]) if !discounted(x)]
                    nd = length(r_dom)
                    m0, t2 = if nd >= p.min_records
                        w_dom = [det_pow(2.0, -(cur[] - x.step) / hl) for x in r_dom]
                        _weighted_robust_loc_scale([x.measured for x in r_dom], w_dom)
                    else
                        (0.0, 0.0)
                    end
                    eb_dom_cache[c] = (cur[], objectid(dom_hist), length(dom_hist), eb_ver[], nd, m0, t2)
                    (nd, m0, t2)
                end
                n_mod, σ2 = if n_dom < p.min_records
                    (0, 0.0)
                elseif use_actor
                    ac = get(eb_actor_cache, (a, c), nothing)
                    s2 = if ac !== nothing && ac[1] == cur[] && ac[2] == length(actor_err[a]) && ac[3] == eb_ver[] && ac[4] == tw_now[]
                        ac[5]
                    else
                        i_a = min(searchsortedfirst(actor_err_step[a], cur[] - 16 * hl), length(actor_err_step[a]))
                        ws = [det_pow(2.0, -(cur[] - s) / hl) for s in @view(actor_err_step[a][i_a:end])]
                        all(==(0.0), ws) && (ws = ones(length(ws)))
                        v_s2 = _weighted_robust_err_var(Float64.(@view(actor_err[a][i_a:end])), ws)
                        eb_actor_cache[(a, c)] = (cur[], length(actor_err[a]), eb_ver[], tw_now[], v_s2)
                        v_s2
                    end
                    (0, s2)
                else
                    mc = get(eb_mod_cache, h_use, nothing)
                    if mc !== nothing && mc[1] == cur[] && mc[2] == length(h_use) && mc[3] == eb_ver[] && mc[4] == c
                        (mc[5], mc[6])
                    else
                        i_mod = isempty(h_use) ? 1 : searchsortedfirst(h_use, cur[] - 16 * hl; by = x -> x isa Real ? x : x.step)
                        r_mod = isempty(h_use) ? h_use : [x for x in @view(h_use[i_mod:end]) if !discounted(x)]
                        nm = length(r_mod)
                        s2 = nm >= p.min_records ? _weighted_robust_err_var([x.err for x in r_mod], [det_pow(2.0, -(cur[] - x.step) / hl) for x in r_mod]) : 0.0
                        eb_mod_cache[h_use] = (cur[], length(h_use), eb_ver[], c, nm, s2)
                        (nm, s2)
                    end
                end
                if n_dom < p.min_records || (!use_actor && n_mod < p.min_records) || σ2 >= τ2
                    if use_actor
                        decayed_record_credence(v, sharp .* actor_err[a], [Float64(cur[] - s) for s in actor_err_step[a]], hl; cap = p.max_credence)
                    elseif isempty(h_use)
                        record_credence(v, Float64[]; cap = p.max_credence)
                    else
                        decayed_record_credence(v, [sharp * x.err for x in h_use], [Float64(cur[] - x.step) for x in h_use], hl; cap = p.max_credence)
                    end
                else
                    eb_credence(v, sharp^2 * σ2, μ0, τ2; cap = p.max_credence)
                end
            else
                dc = get(eb_dom_cache, c, nothing)
                n_dom, μ0, τ2 = if dc !== nothing && dc[1] == cur[] && dc[2] == objectid(dom_hist) && dc[3] == length(dom_hist) && dc[4] == eb_ver[]
                    (dc[5], dc[6], dc[7])
                else
                    r_dom = window_of(dom_hist)
                    nd = length(r_dom)
                    m0, t2 = nd >= p.min_records ? _weighted_robust_loc_scale([x.measured for x in r_dom], ones(nd)) : (0.0, 0.0)
                    eb_dom_cache[c] = (cur[], objectid(dom_hist), length(dom_hist), eb_ver[], nd, m0, t2)
                    (nd, m0, t2)
                end
                n_mod, σ2 = if n_dom < p.min_records
                    (0, 0.0)
                elseif use_actor
                    ac = get(eb_actor_cache, (a, c), nothing)
                    s2 = if ac !== nothing && ac[1] == cur[] && ac[2] == length(actor_err[a]) && ac[3] == eb_ver[] && ac[4] == tw_now[]
                        ac[5]
                    else
                        e = @view actor_err[a][max(1, end - tw_now[] + 1):end]
                        v_s2 = _weighted_robust_err_var(Float64.(e), ones(length(e)))
                        eb_actor_cache[(a, c)] = (cur[], length(actor_err[a]), eb_ver[], tw_now[], v_s2)
                        v_s2
                    end
                    (0, s2)
                else
                    mc = get(eb_mod_cache, h_use, nothing)
                    if mc !== nothing && mc[1] == cur[] && mc[2] == length(h_use) && mc[3] == eb_ver[] && mc[4] == c
                        (mc[5], mc[6])
                    else
                        r_mod = window_of(h_use)
                        nm = length(r_mod)
                        s2 = nm >= p.min_records ? _weighted_robust_err_var([x.err for x in r_mod], ones(nm)) : 0.0
                        eb_mod_cache[h_use] = (cur[], length(h_use), eb_ver[], c, nm, s2)
                        (nm, s2)
                    end
                end
                if n_dom < p.min_records || (!use_actor && n_mod < p.min_records) || σ2 >= τ2
                    e = a > 0 ? (@view actor_err[a][max(1, end - tw_now[] + 1):end]) : Float64[]
                    errs = length(e) >= p.actor_min_records ? e : [x.err for x in window_of(h_use)]
                    record_credence(v, sharp .* errs; cap = p.max_credence)
                else
                    eb_credence(v, sharp^2 * σ2, μ0, τ2; cap = p.max_credence)
                end
            end
        elseif p.accuracy_rule == :decay
            hl = c <= lmax ? hl_of(c) : hl_of(c)
            if rule == :record
                if a > 0 && length(actor_err[a]) >= p.actor_min_records
                    decayed_record_credence(v, sharp .* actor_err[a], [Float64(cur[] - s) for s in actor_err_step[a]], hl; cap = p.max_credence)
                else
                    h_use = hist !== nothing ? hist : (c <= lmax ? lhist[c] : phist[c - lmax])
                    if isempty(h_use)
                        record_credence(v, Float64[]; cap = p.max_credence)
                    else
                        decayed_record_credence(v, [sharp * x.err for x in h_use], [Float64(cur[] - x.step) for x in h_use], hl; cap = p.max_credence)
                    end
                end
            else
                u = if a > 0 && length(actor_err[a]) >= p.actor_min_records
                    decayed_rms(actor_err[a], [Float64(cur[] - s) for s in actor_err_step[a]], hl)
                else
                    hist !== nothing ? unc_of(hist, hl) : (c <= lmax ? unc_of(lhist[c], hl) : unc_of(phist[c - lmax], hl))
                end
                credence(v, sharp * u; cap = p.max_credence)
            end
        else
            e = a > 0 ? (@view actor_err[a][max(1, end - tw_now[] + 1):end]) : Float64[]
            if rule == :record
                # [P] (8.58-c): the share of the record's value errors below the prediction (an
                # extremist scales its record by `sharp`)
                errs = length(e) >= p.actor_min_records ? e : [x.err for x in window_of(hist !== nothing ? hist : (c <= lmax ? lhist[c] : phist[c - lmax]))]
                record_credence(v, sharp .* errs; cap = p.max_credence)
            else
                u = length(e) >= p.actor_min_records ? sqrt(mean(abs2, e)) :
                    hist !== nothing ? unc_of(hist) : (c <= lmax ? unc_of(lhist[c]) : unc_of(phist[c - lmax]))
                credence(v, sharp * u; cap = p.max_credence)
            end
        end
        a > 0 || return cr
        # Discovered deception (author ruling on 8.91) & repeated domain negative patterns (`8.157 i`, L117):
        # each permanent deception and repeated negative-record pattern in domain `c` raises escrow
        # exponentially via `sanction_escrow_credence`, while isolated lapses (`< sanction_pattern_min`)
        # add zero escalation and direct reputation penalties stay proportional (`8.157 iii`).
        dom_neg = (p.sanction_escalate && 1 <= c <= ncol &&
                   (dom_crime_events[a, c] >= p.sanction_pattern_min ||
                    (dom_neg_events[a, c] >= p.sanction_pattern_min &&
                     dom_neg_events[a, c] >= dom_pos_events[a, c] && h_neg[a, c] > h_pos[a, c]))) ?
                  max(dom_crime_events[a, c], dom_neg_events[a, c]) : 0
        dom_neg >= p.sanction_pattern_min && (sanction_escalations[] += 1)
        # An honest miss is no deception (8.91 addendum: never raw error). The record of predicted against measured that the
        # credence already reads holds it; only established deception and repeated harm raise the escrow.
        pma_miss = p.pma_escalates && p.proposal_pma ? pma_misses[a] : 0
        quoted = sanction_escrow_credence(cr, ledger_neg_share(a), deceptions[a] + pma_miss, dom_neg, p.sanction_pattern_min;
                                          growth = p.ratchet_growth, floor = 1 - p.max_credence)
        log = QUOTE_LOG[]
        log === nothing || push!(log, (step = cur[], agent = a, credence = quoted, base = cr, col = c,
                                       neg_share = ledger_neg_share(a), repeats = dom_neg, proven = deceptions[a] + pma_miss,
                                       escalated = deceptions[a] + pma_miss > 0 || dom_neg >= p.sanction_pattern_min))
        quoted
    end
    # The reputation ledgers (L101) carry patterns of mistakes and uncovered deception as well as
    # of success: an actor's negative share of its ledgers, whose entries never decay (only the
    # rolling net does; 8.42.1).
    ledger_neg_share(a) = neg_share(sum(h_pos[a, :]), sum(h_neg[a, :]))  # Lean `neg_share_ref`
    # A domain is marginal where its leaf model is near or below its status bar (8.42.1).
    function marginal(b)
        l = argmax(agent_focus[b])
        l <= nleaves() && leaf_acc(l) < leaf_bar(l) + p.marginal_margin
    end
    # The status bar: absolute, or relative to the alternative the leaf's work would fall to (8.41),
    # everywhere once adopted, or on the trial's domains while the debatable escape is tried.
    bar_rel = Ref(p.relative_bar)
    trial = (on = Ref(false), leaves = falses(ntrue), units = Dict{Tuple{Bool,Int,Int},Float64}(),
             gains = Ref(0.0), harms = Ref(0.0), irreparable = Ref(0))
    # The ratchet (8.84): each leaf's bar never falls below what enough of its models have cleared.
    lfloor = zeros(lmax)
    function leaf_bar(j)
        th_j = min(th_now[] + (ltrue[j] <= length(bar_off[]) ? max(bar_off[][ltrue[j]], 0.0) : 0.0), 1.0)
        (bar_rel[] || (trial.on[] && trial.leaves[ltrue[j]])) || return max(th_j, lfloor[j])
        q = argmax(μ[:, j])
        max(relative_bar(th_j, p.coarse_threshold, parent_ok(q) ? parent_acc(q) : p.coarse_threshold), lfloor[j])
    end
    function ratchet!()
        for j in 1:nleaves()
            # "Operating above" means sustained operation (author, 8.84): accuracy averaged over a horizon
            # `ratchet_horizon` times the domain's own (8.85), from models observed across that horizon
            # (a younger model's short record, read whole, locks the bar at its luck). Over the short horizon, models scored on the same actions swing together (0.86 to
            # 0.99) and the bar locked at a quiet stretch the whole pool then fell below.
            hr = p.ratchet_horizon * hl_of(j)
            accs = [acc_of(m.hist, hr) for m in mpool[j] if length(m.hist) >= p.takeover_records && cur[] - m.hist[1].step >= hr]
            lfloor[j] = ratchet_bar(accs, leaf_bar(j); k = p.ratchet_k, margin = p.ratchet_margin)
        end
    end
    bar_trace = Float64[]; acc_trace = Vector{Float64}[]; rate_trace = Vector{Float64}[]
    removed_leaf(j) = any(e -> e.target == 0 || e.target == j, live(:remove_leaf_models))
    removed_parent(q) = any(e -> e.target == 0 || e.target == q, live(:remove_parent_models))
    pool_capped(j) = any(e -> e.target == 0 || e.target == j, live(:cap_pool_one))
    res_margin_of(j) = ltrue[j] <= length(p.res_margins) ? p.res_margins[ltrue[j]] : p.res_margin
    # Records under the accuracy rule's own filter (window, or the decayed span without discounted spans), with their ages.
    function eligible_records(h, hl)
        p.accuracy_rule == :window && return collect(window_of(h)), Float64[cur[] - x.step for x in window_of(h)]
        i0 = searchsortedfirst(h, cur[] - 40hl; by = x -> x isa Real ? x : x.step)
        r = [x for x in @view(h[i0:end]) if !discounted(x)]
        r, Float64[cur[] - x.step for x in r]
    end
    # A history clears domain j's bar: 1 - Brier/0.25 (`:brier`), or calibration plus resolution over the base rate (`:murphy`, 8.177).
    # `gate_code`: 0 fails, 1 clears, 2 clears as the base-rate forecast (`:murphy`, 8.179; always 0 or 1 for the other rules).
    gate_cache = IdDict{Vector{Rec}, Tuple{Int, Int, Int, Int, Bool, Float64, Float64, Int}}()
    function gate_code(h, hl, j, bar)
        (p.accuracy_rule == :window || !(h isa Vector{Rec})) && return gate_read(h, hl, j, bar)
        c = get(gate_cache, h, nothing)
        c !== nothing && c[1:7] === (cur[], length(h), eb_ver[], j, Bool(lnovel[j]), Float64(hl), Float64(bar)) && return c[8]
        v = gate_read(h, hl, j, bar)
        gate_cache[h] = (cur[], length(h), eb_ver[], j, lnovel[j], hl, bar, v)
        v
    end
    function gate_read(h, hl, j, bar)
        if p.bar_rule == :murphy || p.bar_rule == :murphy_margin
            r, ages = eligible_records(h, hl)
            isempty(r) && return 0
            m = decayed_murphy([x.credence for x in r], [x.outcome for x in r], ages, hl; bins = p.murphy_bins)
            if p.bar_rule == :murphy_margin
                return murphy_eligible(m.reliability, m.resolution, m.uncertainty, length(h); novel = lnovel[j], threshold = bar,
                                       novel_threshold = p.novel_threshold, min_records = p.min_records, novel_floor = p.novel_floor, res_margin = res_margin_of(j)) ? 1 : 0
            end
            rt = resolution_test([x.credence for x in r], [x.outcome for x in r], ages, hl; bins = p.murphy_bins, z = p.model_z)
            return murphy_gate(m.reliability, rt, length(h); novel = lnovel[j], threshold = bar,
                               novel_threshold = p.novel_threshold, min_records = p.min_records, novel_floor = p.novel_floor)
        end
        currency_eligible(acc_of(h, hl), length(h); novel = lnovel[j], threshold = bar, novel_threshold = p.novel_threshold,
                          min_records = p.min_records, novel_floor = p.novel_floor) ? 1 : 0
    end
    hist_eligible(h, hl, j, bar) = gate_code(h, hl, j, bar) != 0
    leaf_ok_raw(j) = hist_eligible(lhist[j], hl_of(j), j, leaf_bar(j))
    leaf_ok(j) = !removed_leaf(j) && !domain_score_only[j] && leaf_ok_raw(j)
    parent_ok(q) = !removed_parent(q) && currency_eligible(parent_acc(q), length(phist[q]); novel = false, threshold = p.coarse_threshold,
                                                             novel_threshold = p.novel_threshold, min_records = p.min_records, novel_floor = p.novel_floor)
    function eval_challengers(j; only_if_eligible = false)
        ks = [top[j]; [k for k in eachindex(mpool[j]) if k != top[j] && length(mpool[j][k].hist) >= p.takeover_records &&
                       (!only_if_eligible || hist_eligible(mpool[j][k].hist, hl_of(j), j, leaf_bar(j)))]]
        length(ks) > 1 || return top[j]
        brier(h) = [credence_score(x.raw, x.outcome) for x in window_of(h)]
        hlj = hl_of(j)
        dms(h) = decayed_mean_se([credence_score(x.raw, x.outcome) for x in h], [cur[] - x.step for x in h], hlj)
        sc_ = [brier(mpool[j][k].hist) for k in ks]
        ms = [isempty(x) ? 0.0 : mean(x) for x in sc_]
        ses = [length(x) < 2 ? 1e12 : std(x) / sqrt(length(x)) for x in sc_]
        if p.accuracy_rule == :decay
            d_ = [dms(mpool[j][k].hist) for k in ks]
            ms, ses = first.(d_), last.(d_)
        end
        w = select_candidate(ms, ses; z = p.model_z)
        ks[w]
    end
    leaf_σ(j, l) = t.spread * topm(j).scale * (ltrue[j] != l ? p.σ_coarse :
        lnovel[j] ? p.σ_leaf + (p.σ_coarse - p.σ_leaf) * exp(-length(lhist[j]) / p.n_learn) : p.σ_leaf)
    parent_σ(q, l) = t.spread * (knows(q, l) ? p.σ_branch : p.σ_coarse)
    # Shares from Lean come laid out over the current leaves; columns are fixed at lmax leaves.
    widen(x) = (L = nleaves(); [x[1:L]; zeros(lmax - L); x[(L + 1):end]])
    parent_mem(c) = [projection_membership(c, σ) for σ in parent_sig]
    classify_sig(c) = widen(classify_network(parent_mem(c), [distance(c, σ) for σ in lsig], μ[:, 1:nleaves()];
                                             parent_threshold = p.parent_threshold, μ_min = p.μ_min,
                                             leaf_threshold = p.leaf_threshold, temperature = p.temperature))
    narrow(x) = (L = nleaves(); [x[1:L]; x[(lmax + 1):end]])
    price_shares(st) = widen(fallback_network(μ[:, 1:nleaves()], [leaf_ok(j) for j in 1:nleaves()], [parent_ok(q) for q in 1:np], narrow(st)))
    rate_gain, rate_loss = decay_rate_for(1.0; λpos = p.λpos, λneg = p.λneg), decay_rate_for(-1.0; λpos = p.λpos, λneg = p.λneg)
    balance = zeros(na, ncol)
    for c in [1:nleaves(); col_parent.(1:np); root]
        if isempty(p.init_endowment)
            balance[:, c] .= p.endowment
        else
            balance[:, c] .= p.init_endowment
        end
    end
    # Fork slots are not entities until their fork: no endowment, no proposals; each identity's share of the base
    # accumulation allowance (`base_share`) splits at a fork like its balance (identity step 2, L123).
    frng = det_rng(seed, :fork); fork_records = Ref(0)
    dormant = falses(na); base_share = ones(na); act_share = ones(na)   # act_share: capacity to propose, social power too
    fork_family = collect(1:na)
    # Morality and B25 (W8, 8.186): deaths stop an agent's acting and voting and route its own currency to the commons;
    # its record and the credit it generates for others continue (the long-term self). The extended-self coupling graph
    # `ext_c[i, j]` is a speculated structure [CONJ] built from observed harm (domain-level `harm_leaf`).
    dead = falses(na); death_at = zeros(Int, na); dead_to_commons = zeros(na)
    # Each actor is one grown person (8.261, B7; UW16 step 3.2): `person[a]` is its being, `actor_of[b]` the reverse. It ages
    # with that person and dies with it, by the death path agents already have. Measurement only: deaths and person-months by
    # five-year band of age, for the actors and for every grown being, and any act by an actor whose person is not living.
    actor_on = p.actor_person && p.pop_coupling
    actor_on && check(p.entrants == 0, "actor_person: entrants have no person yet")
    fork_slots = isempty(p.forks) ? Set{Int}() : Set(f[3] for f in p.forks)
    actor_on && check(p.pop_support === :priced, "actor_person: the causer's death is read under priced support")
    person, actor_died, actor_of = zeros(Int, na), zeros(Int, na), Dict{Int,Int}()
    band_months, band_deaths, actor_months, actor_deaths = zeros(Int, 25), zeros(Int, 25), zeros(Int, 25), zeros(Int, 25)
    lapsed_duties = NamedTuple{(:step, :domain, :guardian),Tuple{Int,Int,Int}}[]
    # Everyone grown can act (8.261, 8.72, 8.186; UW16 step 3.5): `agents` are slots, one a grown person. Those grown at the start
    # fill the first and the last `roster_tail`; the others are dormant until a being grows up and takes the next (no money, empty
    # record, a newcomer's rising vote). `start_slots` also carries the toy ties that ran over every agent.
    check(!p.roster_all || actor_on, "roster_all needs actor_person")
    roster_on = p.roster_all && actor_on
    start_slots = Int[]
    absent(a) = actor_gone(a) || (roster_on && dormant[a])
    ring(b) = isempty(start_slots) ? 1 + (b - 1) % na : start_slots[1 + (b - 1) % length(start_slots)]
    # Measurement only: grown people without an actor and actors without a living grown person at the start of a month, money
    # brought in by joining, and per actor the proposals made and those refused for price.
    unrostered, phantom, minted_joining = Ref(0), Ref(0), Ref(0.0)
    proposed_by, refused_price_by = zeros(Int, na), zeros(Int, na)
    acts_unpersoned = Ref(0)
    # Measurement only (diagnosis `:work_log`, UW16 step 3.3; no random draw, no state written): each act's actor, what its person
    # then knows, the understanding it gave, those it lifted above that, and its actor's own credit.
    work_log = actor_on && :work_log in diag
    check(!p.own_work || (actor_on && learn), "own_work needs actor_person and learned understanding")
    own_on = p.own_work && actor_on && learn
    work_time_on = p.work_time && roster_on
    WT = p.work_time_params
    wt_rng = work_time_on ? det_rng(seed, :work_time) : nothing
    wt_working = falses(na)
    wt_acted = falses(na)
    wt_credit_ema = ones(na)
    wt_act_n = zeros(Int, na)
    wt_global_ema = Ref(1.0)
    wt_global_n = Ref(0)
    wt_prev_net = zeros(na)
    wt_prev_refused = zeros(Int, na)
    wt_worker_months, wt_idle_months = Ref(0), Ref(0)
    wt_use_sum, wt_use_work, wt_use_idle = Ref(0.0), Ref(0.0), Ref(0.0)
    wt_forgot_work, wt_forgot_idle = Ref(0.0), Ref(0.0)
    wt_dep_work, wt_dep_tot, wt_nodep_work, wt_nodep_tot = Ref(0), Ref(0), Ref(0), Ref(0)
    wt_props_tot = Ref(0)
    partners = Int[]                         # those the act being carried out was worked with
    peak_raises, peak_rise = Ref(0), Ref(0.0)
    worked_acts, worked_learned, worked_above = Ref(0), Ref(0.0), Ref(0)
    acting = Ref(0)
    act_rows = NamedTuple{(:step, :actor, :known, :gain, :reached, :above),Tuple{Int,Int,Float64,Float64,Int,Int}}[]
    credit_rows = NamedTuple{(:step, :actor, :credit),Tuple{Int,Int,Float64}}[]
    band_gain, to_children = zeros(25), Ref(0.0)
    # Who the records show in use this month (UW16 step 3.4): acted, taught, or taught by an act or a lesson. `acted_or_reached`
    # also takes those an act reached to no gain. By being: months grown, months reached or acting, months in use, and start and end.
    used_now, busy_now = Set{Int}(), Set{Int}()
    use_open, use_forgot, use_months = zeros(2), zeros(2), zeros(Int, 2)   # [idle, in use]
    band_use, band_grown = zeros(25), zeros(Int, 25)
    person_months, person_busy, person_used = Int[], Int[], Int[]
    person_start = Float64[]
    function grow_counts!(n)
        while length(person_months) < n
            push!(person_months, 0); push!(person_busy, 0); push!(person_used, 0); push!(person_start, NaN)
        end
    end
    actor_gone(a) = actor_on && a > 0 && dead[a]
    # What the actor knows is its person's (8.261, S6; UW16 step 3.3). Understanding stands on the aptitude's scale as a factor
    # relative to the median actor's at the start (`known_mid`; levels have their zero at school entry), so that actor starts
    # where the aptitude alone put it.
    check(!p.actor_skill || (actor_on && learn), "actor_skill needs actor_person and learned understanding")
    skill_on = p.actor_skill && actor_on && learn
    known_mid = Ref(0.0)
    person_scale(a) = skill_on && person[a] > 0 && known_mid[] > 0 ? max(s.u[person[a]], 0.0) / known_mid[] : 1.0
    for (ds_, da_) in p.deaths; death_at[da_] = ds_; end
    ext_c = zeros(na, na); harm_leaf = zeros(ntrue); ext_feedback = zeros(na)
    inc_prev = zeros(na); inc_ema = zeros(na); eos_rng = det_rng(seed, :eos)
    eos_n = zeros(Int, 4)   # near-end trials, near-end defections, mid-life trials, mid-life defections
    posthumous_credit = Ref(0.0); coupling_links = Ref(0)
    fork_linked = falses(na); merged_into = collect(1:na)
    open_escrow_splits = Ref(0); open_escrow_merges = Ref(0)
    fork_whitewash_linked = Ref(0); fork_whitewash_admitted = Ref(0)
    open_escrows = NamedTuple[]   # (due::Int, owners::Vector{Tuple{Int,Float64,Bool}}, settle!::Function)
    outage_owners = Vector{Tuple{Int,Float64,Bool}}[]
    art_on = !isempty(p.art_domains)
    artrng = art_on ? det_rng(seed, :art) : nothing
    art_works = Ref(0); art_surplus_total = Ref(0.0); last_art_val = Ref(0.0)
    art_honest_matches = Float64[]; art_hype_matches = Float64[]
    art_honest_naive = Float64[]; art_hype_naive = Float64[]
    function measure_art_work!(a::Int)
        is_hype = a in p.art_hype_agents
        if is_hype
            intent = [0.10, 0.10, 0.80]
            true_d = [0.20, 0.65, 0.15]
            conf_d = [0.05, 0.05, 0.90]
            tr_u = clamp(0.05 + 0.03 * randn(artrng), 0.0, 0.3)
            nov = clamp(0.55 + 0.08 * randn(artrng), 0.1, 0.9)
        else
            intent = [0.45, 0.10, 0.45]
            true_d = [0.45, 0.10, 0.45]
            conf_d = [0.05, 0.90, 0.05]
            tr_u = clamp(0.80 + 0.08 * randn(artrng), 0.1, 1.0)
            nov = clamp(0.80 + 0.08 * randn(artrng), 0.1, 1.0)
        end
        m_used, m_naive = if p.art_confound > 0.0
            α_hi = p.art_confound
            α_lo = min(0.12, 0.5 * α_hi)
            q_hi = sample_reception(artrng, (1.0 - α_hi) .* true_d .+ α_hi .* conf_d, p.art_audience)
            q_lo = sample_reception(artrng, (1.0 - α_lo) .* true_d .+ α_lo .* conf_d, p.art_audience)
            mn = art_success_score(intent, q_hi)
            raw = (α_hi .* q_lo .- α_lo .* q_hi) ./ (α_hi - α_lo)
            cl = max.(0.0, raw)
            s_cl = det_sum(cl)
            q_dec = s_cl > 0 ? cl ./ s_cl : fill(1.0 / length(cl), length(cl))
            md = art_success_score(intent, q_dec)
            (p.art_deconvolve ? md : mn, mn)
        else
            q = sample_reception(artrng, true_d, p.art_audience)
            mn = art_success_score(intent, q)
            (mn, mn)
        end
        push!(is_hype ? art_hype_matches : art_honest_matches, m_used)
        push!(is_hype ? art_hype_naive : art_honest_naive, m_naive)
        val = p.art_surplus_weight * m_used * art_surplus_value(tr_u, nov)
        art_works[] += 1
        art_surplus_total[] += val
        val
    end
    for f in p.forks
        dormant[f[3]] = true; balance[f[3], :] .= 0.0; base_share[f[3]] = 0.0; act_share[f[3]] = 0.0
    end
    for e in (na - p.entrants + 1):na
        dormant[e] = true; balance[e, :] .= 0.0; base_share[e] = 0.0; act_share[e] = 0.0; propose_w[e] = 0.0
    end
    entries_admitted = Ref(0)
    endowed = sum(balance)
    h_pos, h_neg, rel_gain, rel_loss = zeros(na, ncol), zeros(na, ncol), zeros(na, ncol), zeros(na, ncol)
    dom_pos_events, dom_neg_events, dom_crime_events = zeros(Int, na, ncol), zeros(Int, na, ncol), zeros(Int, na, ncol)
    sanction_escalations, sanction_restraints = Ref(0), Ref(0)
    # Crimes by the actor's own deed (side effect, executed proposal, hazard or disaster duty), counted apart from report
    # crimes (8.82): only these can open a case before a panel (8.170, 8.238). `dom_crime_events` and the escrow are unchanged.
    dom_deed_events = zeros(Int, na, ncol)
    deed_crimes = zeros(Int, na)                   # run total per actor (measurement)
    restraint_stops = NamedTuple{(:step, :agent, :col),Tuple{Int,Int,Int}}[]   # every proposal stopped by a verdict (measurement)
    jrng = det_rng(seed, :justice)
    # Restraint by the Administration's enforcing entities (8.169): own stream, per-enforcer ledger.
    erng = det_rng(seed, :enforcers)
    aprng = det_rng(seed, :appeals)        # examinations on appeal (8.291), own stream
    krng = det_rng(seed, :judges)          # evidence and panel draws (8.170), own stream
    accuse_rng = det_rng(seed, :accusations)   # false accusations, own stream (`arng` is the attribution noise: never reuse a name here)
    njudge = length(p.judges)
    restr_on = njudge > 0
    nenf = max(1, length(p.enforcer_excess))
    enf_liab = zeros(nenf)                         # liability each enforcing entity carries (forgotten slowly)
    judge_rep = zeros(max(njudge, 1))              # negative judicial-domain reputation of each expert (forgotten slowly)
    judge_over = zeros(Int, max(njudge, 1))        # verdicts of each expert overturned on audit (repeated pattern, L117)
    judge_rec = [Tuple{Float64,Float64}[] for _ in 1:max(njudge, 1)]  # (stated confidence in guilt, audited outcome) per expert
    # Restraint case state (P107): a standing term bars an actor's proposals in one domain; a case is judged once.
    bar_until = zeros(Int, na, ncol)               # proposals barred while the step is below it
    bar_true = falses(na, ncol)                    # whether the standing conviction was of a deed done (measurement)
    convictions_n = zeros(Int, na, ncol)           # standing convictions so far, which lengthen the next term
    cases = NamedTuple{(:agent, :col, :guilty, :record),Tuple{Int,Int,Bool,Int}}[]   # opened, waiting for the panel
    case_verdict = Dict{Tuple{Int,Int},Tuple{Bool,Vector{Tuple{Int,Float64,Bool}},Int}}()   # a verdict waiting for its audit
    restraint_log = NamedTuple{(:step, :agent, :col, :guilty, :convicted, :stands, :until, :record),Tuple{Int,Int,Int,Bool,Bool,Bool,Int,Int}}[]
    restraint_opened = Ref(0)
    restraint_pending = Tuple{Int,Bool,Float64,Int,Vector{Tuple{Int,Float64,Bool}},Float64,Float64,Int}[]  # audits owed after an unaudited-before restraint
    restr_audits_left, recursion_left = Ref(0), Ref(0)
    false_restraints, false_restr_effective, justified_restraints, justified_restr_effective = Ref(0), Ref(0), Ref(0), Ref(0)
    restraints_overturned, restraint_audits, restraint_waits, restraint_missed = Ref(0), Ref(0), Ref(0), Ref(0)
    restraint_audit_cost, restraint_liability, false_restr_harm = Ref(0.0), Ref(0.0), Ref(0.0)
    judge_liability, judge_currency, challenger_charged, excess_harm, excess_charged = Ref(0.0), Ref(0.0), Ref(0.0), Ref(0.0), Ref(0.0)
    recursive_audits, recursion_refused, findings_false, findings_true = Ref(0), Ref(0), Ref(0), Ref(0)
    restraint_verdicts, restraint_acquittals, alarm_step, alarm_count = Ref(0), Ref(0), Ref(0), Ref(0)
    challenge_unfounded = zeros(Int, na + 2)       # unfounded challenges per side: each proposer, the panel (na + 1), the victims (na + 2)
    acq_audits, acq_overturned, acq_liability = Ref(0), Ref(0), Ref(0.0)
    # A case opens on an event: a deed done, or an accusation of one. Restraint is the last resort (8.170, 8.238), so
    # either kind is heard only where the record already shows the pattern of own-deed crimes that raised the escrow; an
    # accusation against a clean record fails on its face. While a term stands, or a case is open, nothing new opens.
    function open_case!(a, c, guilty)
        (restr_on && cur[] >= bar_until[a, c]) || return
        (p.sanction_escalate && dom_deed_events[a, c] >= p.sanction_pattern_min) || (p.accuse_unrecorded && !guilty) || return
        local i = findfirst(x -> x.agent == a && x.col == c, cases)   # local: a closure must not write an outer `i`
        if i === nothing
            push!(cases, (agent = a, col = c, guilty = guilty, record = dom_deed_events[a, c])); restraint_opened[] += 1
        elseif guilty && !cases[i].guilty && !haskey(case_verdict, (a, c))
            cases[i] = (agent = a, col = c, guilty = true, record = cases[i].record)      # the deed was done after all
        end
    end
    function deed_crime!(a, c)
        # the pattern had already reached the minimum before this crime, so the escrow was escalated and tried first
        open_case!(a, c, true)
        deed_crimes[a] += 1
        dom_deed_events[a, c] += 1
    end
    function judge_case!(guilty)
        # Restraint is the last-resort verdict of Justice (8.170): a panel of judicial experts votes on guilt with
        # stated confidence, each reading the shared noisy case evidence with its own skill and capture; ballots
        # weigh as in LqCfdBfDm (vote weight x record calibration x log-odds), minority clusters uplifted.
        local x = (guilty ? 1.0 : -1.0) * p.evidence_sep + p.evidence_noise * randn(krng)
        local panel = randperm(krng, njudge)[1:min(p.panel_size, njudge)]
        local total = 0.0
        local voters = Tuple{Int,Float64,Bool}[]
        for i in panel
            local jobs = x + p.judges[i] * randn(krng)
            local lo = clamp(2 * p.evidence_sep * jobs / (p.evidence_noise^2 + p.judges[i]^2) + (isempty(p.judge_bias) ? 0.0 : p.judge_bias[i]), -10.0, 10.0)
            local minor = !isempty(p.judge_cluster) && p.judge_cluster[i] == 2
            local vw = panel_voice(exp(-judge_rep[i] / p.enforcer_liability_scale), p.panel_minority_weight, minor)
            local rec = judge_rec[i]
            local cal = length(rec) < p.judge_cal_min ? 1.0 : clamp(2 * credence_accuracy(first.(rec), last.(rec)), 0.0, 2.0)
            total += cfd_ballot_weight(vw, cal, lo)
            push!(voters, (i, 1 / (1 + exp(-lo)), lo > 0))
        end
        (total > 0, voters)
    end
    function audit_read(guilty)
        rand(erng) < p.restraint_audit_acc ? guilty : !guilty   # true = the audit upholds the verdict
    end
    function fund_audit!(c)
        restraint_audits[] += 1
        restraint_audit_cost[] += p.audit_cost
        p.ra_domain && 1 <= c <= ntrue && (ra_domain_audit[c] += p.audit_cost)   # AdvAp audits are funded from the commons
    end
    function challenged_finding!(c, upheld, reader, side_up, side_down)
        # The losing side may challenge the finding: a recursive audit, funded from the commons within the per-step
        # budget; a challenge the new audit does not support is unfounded, and above the AdvAp threshold it is charged
        # to the challenger (`report_penalty`). Out of budget the last finding stands, logged loudly.
        while p.restraint_challenge > 0 && rand(erng) < p.restraint_challenge
            if recursion_left[] <= 0
                recursion_refused[] += 1
                degrade!("restraint audit recursion", "challenge refused, last finding stands", "recursion budget exhausted")
                break
            end
            recursion_left[] -= 1; recursive_audits[] += 1
            fund_audit!(c)
            local side = upheld ? side_up : side_down
            local again = reader()
            if again == upheld
                challenge_unfounded[side] += 1
                challenger_charged[] += report_penalty(challenge_unfounded[side], p.frivolous_threshold; audit_cost = p.audit_cost)
            end
            upheld = again
        end
        upheld
    end
    function check_alarm!()
        # The alarm reads audited findings of both error types against correct verdicts (8.170 e, 8.173): false
        # restraints and false acquittals against upheld verdicts.
        if restraint_alarm_interval(p.restraint_alarm_min, findings_false[], findings_true[]; ratio = p.restraint_alarm_ratio, z = p.restraint_alarm_z)
            alarm_count[] += 1
            if alarm_step[] == 0
                alarm_step[] = cur[]
                degrade!("restraint justice", "alarm: flawed process flagged as governance candidate", "false verdicts reached correct verdicts")
            end
        end
    end
    function record_voters!(voters, guilty_truth)
        for (i, cf, _) in voters
            push!(judge_rec[i], (cf, guilty_truth ? 1.0 : 0.0)); length(judge_rec[i]) > p.judge_rec_cap && popfirst!(judge_rec[i])
        end
    end
    function audit_case!(k, guilty, cost, c, voters, exc_frac, exc_cost, prop, executed)
        # One audit trigger (commons-funded) reads the verdict's quality and the execution's fidelity.
        fund_audit!(c)
        local upheld = challenged_finding!(c, audit_read(guilty), () -> audit_read(guilty), prop, na + 1)
        upheld ? (findings_true[] += 1) : (findings_false[] += 1; restraints_overturned[] += 1)
        record_voters!(voters, guilty)
        if !upheld
            # liability of the false verdict falls on the experts who voted guilty, by their stated confidence
            # (the Lean credence rule applied to the experts' own confidence): judicial-domain reputation first,
            # currency only once the pattern repeats (L117)
            local ng = count(v -> v[3], voters)
            for (i, cf, g) in voters
                g || continue
                local liab = credence_restraint_liability(cf, p.restraint_kappa, (cost + p.audit_cost) / max(ng, 1))
                judge_rep[i] += liab; judge_over[i] += 1; judge_liability[] += liab
                judge_over[i] >= p.sanction_pattern_min && (judge_currency[] += liab)
            end
        end
        if upheld && executed && exc_cost > 0 && exc_frac > p.excess_tol && rand(erng) < p.restraint_audit_acc
            # the enforcer is liable only for the execution excess beyond the verdict
            local liab = false_restraint_liability(false, p.restraint_kappa, exc_cost)
            enf_liab[k] += liab; restraint_liability[] += liab; excess_charged[] += liab
        end
        check_alarm!()
        upheld
    end
    function audit_acquittal!(guilty, c, voters, prop)
        # 8.173: an acquittal is audited too (random rate, commons-funded) and the victims may AdvAp-challenge the
        # finding (their side index na + 2). The audit reads the truth with the world's accuracy; the acquittal is
        # upheld when it reads innocent. A wrongful acquittal is charged to the experts who voted to acquit,
        # weighted by their stated confidence in innocence (the credence rule), judicial reputation first and
        # currency once the pattern repeats (L117).
        fund_audit!(c); acq_audits[] += 1
        local reader = () -> !audit_read(guilty)      # true = the audit upholds the acquittal (reads innocent)
        local upheld = challenged_finding!(c, reader(), reader, na + 2, na + 1)
        upheld ? (findings_true[] += 1) : (findings_false[] += 1; acq_overturned[] += 1)
        record_voters!(voters, guilty)
        if !upheld
            local cost = p.false_restraint_severity * p.false_restraint_harm   # harm the acquitted proposer goes on to cause (toy proxy)
            local ng = count(v -> !v[3], voters)
            for (i, cf, g) in voters
                g && continue
                local liab = credence_restraint_liability(1 - cf, p.restraint_kappa, (cost + p.audit_cost) / max(ng, 1))
                judge_rep[i] += liab; judge_over[i] += 1; acq_liability[] += liab
                judge_over[i] >= p.sanction_pattern_min && (judge_currency[] += liab)
            end
        end
        check_alarm!()
        upheld
    end
    # The panel hears each open case once (8.170, L117 J, L121). A conviction bars the actor's proposals in that domain
    # for a term, longer with each earlier conviction there; an acquittal closes the case. Audits read both.
    function hear_cases!()
        local waiting = empty(cases)
        for cs in cases
            local a, c, guilty, record = cs.agent, cs.col, cs.guilty, cs.record
            (dead[a] || cur[] < bar_until[a, c]) && (delete!(case_verdict, (a, c)); continue)
            local convict, voters, k
            if haskey(case_verdict, (a, c))
                convict, voters, k = case_verdict[(a, c)]
            else
                k = rand(erng, 1:nenf)
                convict, voters = judge_case!(guilty)
            end
            local note(stands, till) = push!(restraint_log, (step = cur[], agent = a, col = c, guilty = guilty, convicted = convict, stands = stands, until = till, record = record))
            if !convict
                restraint_acquittals[] += 1
                guilty && (restraint_missed[] += 1)
                if p.restraint_audit && p.acquittal_audit && rand(erng) < p.acquittal_audit_rate
                    if restr_audits_left[] > 0
                        restr_audits_left[] -= 1
                        audit_acquittal!(guilty, c, voters, a)
                    else
                        degrade!("acquittal audit", "acquittal audit skipped", "audit capacity exhausted")
                    end
                end
                note(false, 0)
                continue
            end
            local chill = exp(-enf_liab[k] / p.enforcer_liability_scale)   # an enforcer charged for excess reins it in
            local sev = p.false_restraint_severity
            local exc = k <= length(p.enforcer_excess) ? p.enforcer_excess[k] * chill : 0.0
            local sevx = sev * (1.0 + exc)
            local cost = sev * p.false_restraint_harm
            local exc_cost = (sevx - sev) * p.false_restraint_harm
            # the term is the base divided by the rehabilitative share for this many earlier convictions, capped
            local term = restraint_term_months(p.sanction_pattern_min + convictions_n[a, c], p.sanction_pattern_min,
                                               p.restraint_term, p.restraint_term_cap, p.sanction_restraint_decay)
            local stands = true
            local audited = false
            if p.restraint_audit
                local pa = restraint_audit_prob(sevx, term - 1, p.restraint_bar; duration_scale = p.restraint_dur_scale, floor = p.restraint_audit_floor)
                if pa >= 1.0
                    if restr_audits_left[] == 0       # above the bar the audit precedes the restraint: the verdict waits
                        restraint_waits[] += 1
                        degrade!("restraint audit", "above-bar restraint waits for audit", "audit capacity exhausted")
                        case_verdict[(a, c)] = (convict, voters, k); push!(waiting, cs)
                        continue
                    end
                    restr_audits_left[] -= 1
                    stands = audit_case!(k, guilty, cost, c, voters, exc, exc_cost, a, true); audited = true
                elseif rand(erng) < pa
                    if restr_audits_left[] > 0
                        restr_audits_left[] -= 1
                        stands = audit_case!(k, guilty, cost, c, voters, exc, exc_cost, a, true); audited = true
                    else
                        push!(restraint_pending, (k, guilty, cost, c, voters, exc, exc_cost, a))
                        degrade!("restraint audit", "below-bar restraint proceeds, audited later", "audit capacity exhausted")
                    end
                end
            end
            delete!(case_verdict, (a, c))
            restraint_verdicts[] += 1
            guilty ? (justified_restraints[] += 1) : (false_restraints[] += 1)
            if stands
                bar_until[a, c] = cur[] + term
                bar_true[a, c] = guilty
                convictions_n[a, c] += 1
                if guilty
                    justified_restr_effective[] += 1
                else
                    false_restr_effective[] += 1; false_restr_harm[] += cost + exc_cost
                end
                excess_harm[] += exc_cost
            end
            note(stands, stands ? cur[] + term : 0)
        end
        empty!(cases); append!(cases, waiting)
    end
    # 8.134 predict-measure-adapt loop for non-candidate proposals & measurements:
    # each executed proposal registers `(step, agent, col, predicted, measured, eta, grace, conf)`;
    # resolved once `resolution_due(cur[] - step, eta, grace)` holds via `prediction_on_track`.
    pma_pending = NamedTuple{(:step, :agent, :col, :predicted, :measured, :eta, :grace, :conf),
                             Tuple{Int,Int,Int,Float64,Float64,Int,Int,Float64}}[]
    pma_resolved = NamedTuple{(:step, :resolved_step, :agent, :col, :predicted, :measured, :on_track),
                              Tuple{Int,Int,Int,Int,Float64,Float64,Bool}}[]
    pma_misses = zeros(Int, na)
    pma_on_track = zeros(Int, na)
    reinvested = zeros(ncol)
    overflow_agent = zeros(na)  # what overflow skimmed from each agent (for reading who reinvests)
    # Memory logs each executed action with its outcome and the quotes composed for it (L89, L145).
    log_seq = Ref(0)
    next_seq!() = (log_seq[] += 1)
    pending_scores = NamedTuple{(:col, :uid, :credence, :outcome, :step, :actor),Tuple{Int,Int,Float64,Float64,Int,Int}}[]
    memory = NamedTuple{(:agent, :step, :seq, :signature, :measured, :profile, :obs_profile, :parent_mem, :priced, :credits, :up_degrees, :scores),
                        Tuple{Int,Int,Int,Vector{Float64},Float64,Vector{Float64},Vector{Float64},Vector{Float64},Vector{Float64},
                              Vector{Tuple{Int,Float64,Float64}},Vector{Int},
                              Vector{NamedTuple{(:col, :uid, :credence, :outcome, :step, :actor),Tuple{Int,Int,Float64,Float64,Int,Int}}}}}[]
    # Recent outputs per true domain that later actions may build on: (agent, effect per being on U, on H, upstream lineage).
    outputs = Dict{Int,Vector{Tuple{Int,Float64,Float64,Vector{Tuple{Int,Float64,Float64,Int}}}}}()
    credit_pos, credit_neg, upstream_pos, upstream_neg = zeros(na), zeros(na), zeros(na), zeros(na)
    upstream_pos_by_degree, upstream_neg_by_degree = zeros(p.upstream_depth), zeros(p.upstream_depth)
    max_upstream_degree = Ref(0)
    propagated_liability_total = Ref(0.0)
    propagated_liability_by_agent = zeros(na)
    invalid_contracts_blocked = Ref(0)
    invalid_contracts_executed = Ref(0)
    ctrng = det_rng(seed, :contract_screen)
    pop_rrng = p.pop_coupling ? det_rng(seed, :pop_research) : nothing
    pop_trng = p.pop_coupling ? det_rng(seed, :pop_teach) : nothing
    pop_brng = p.pop_coupling ? det_rng(seed, :pop_births) : nothing
    pop_mrng = p.pop_coupling ? det_rng(seed, :pop_pred) : nothing
    pop_srng = p.pop_coupling ? det_rng(seed, :pop_settle) : nothing
    pop_lrng = p.pop_coupling ? det_rng(seed, :pop_life) : nothing
    being_alive = p.pop_coupling ? trues(t.n) : BitVector()
    alive_ref[] = being_alive
    # With a life table (8.213) each being has its own lifespan, at every age (8.231). Founders' ages are drawn from
    # `pop_founder_ages` and each founder's lifespan from the table given survival to that age; with no age structure given they
    # are a stationary population: lifespan weighted by its length, age uniform within it (the limiting case).
    tabled = p.pop_coupling && !isempty(p.pop_life_table)
    pop_drng = tabled ? det_rng(seed, :pop_lifespan) : nothing
    being_age, being_lifespan = if !p.pop_coupling
        Int[], Int[]
    elseif tabled && !isempty(p.pop_founder_ages)
        ages = [lifespan_draw(pop_lrng, p.pop_founder_ages, p.pop_year) - 1 for _ in 1:t.n]
        ages, [lifespan_after(pop_drng, p.pop_life_table, p.pop_year, a) for a in ages]
    elseif tabled
        founder_table = [p.pop_life_table[y] * (y - 0.5) for y in eachindex(p.pop_life_table)]
        spans = [lifespan_draw(pop_drng, founder_table, p.pop_year) for _ in 1:t.n]
        [rand(pop_lrng, 1:l) - 1 for l in spans], spans
    else
        (p.pop_lifespan > 0 ? rand(pop_lrng, 1:max(1, p.pop_lifespan ÷ 2), t.n) : fill(p.pop_birth_window, t.n)), fill(p.pop_lifespan, t.n)
    end
    being_personhood = p.pop_coupling ? [newborn_base_vote(1.0, p.newborn_min, being_age[b], p.pop_birth_window) for b in 1:t.n] : Float64[]
    pop_born = p.pop_coupling ? zeros(Int, t.n) : Int[]
    pop_causer = p.pop_coupling ? zeros(Int, t.n) : Int[]
    pop_elapsed = p.pop_coupling ? zeros(Int, t.n) : Int[]
    pop_mature_u = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_mature_h = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_read_u = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_pred_h = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_posted = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_baseline = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_short = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_tacit = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_bb_income = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_bb_init = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_bb_up_u = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_bb_up_h = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_bb_tu = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_bb_th = p.pop_coupling ? zeros(t.n) : Float64[]
    pop_gains = p.pop_coupling ? zeros(na) : Float64[]
    pop_losses = p.pop_coupling ? zeros(na) : Float64[]
    pop_escrow_held = Ref(0.0)
    pop_escrow_spent = Ref(0.0)
    pop_escrow_clawback = Ref(0.0)
    pop_escrow_refund = Ref(0.0)
    pop_births = Ref(0)
    pop_parents = NamedTuple{(:step, :parent, :age),Tuple{Int,Int,Int}}[]   # each birth's parent and its age in steps (8.231)
    pop_settled = Ref(0)
    pop_deaths = Ref(0)
    pop_breakthroughs = Ref(0)
    pop_lessons_cnt = Ref(0)
    pop_accessions_admitted = Ref(0)
    pop_accessions_refused = Ref(0)
    pop_baseline_paid = Ref(0.0)
    # Births with no upfront escrow (8.216, 8.217): world traits, per-child stage state, the causers' conduct record and the ledgers.
    priced_pop = p.pop_coupling && p.pop_support === :priced
    pop_krng = priced_pop ? det_rng(seed, :pop_care) : nothing
    pop_arng = priced_pop ? det_rng(seed, :pop_makeup) : nothing
    pop_grng = priced_pop ? det_rng(seed, :pop_stage) : nothing
    pop_quality = !priced_pop ? Float64[] : !isempty(p.pop_care) ? copy(p.pop_care) : Float64[clamp(1.0 + p.pop_care_σ * randn(pop_krng), 0.0, 1.5) for _ in 1:na]
    pop_stage_at = priced_pop ? zeros(Int, t.n) : Int[]           # elapsed steps at the child's last settled stage
    pop_charge = priced_pop ? zeros(t.n) : Float64[]              # positive price paid for the stage in progress (V units)
    pop_raw = priced_pop ? zeros(t.n) : Float64[]                 # the pool's undiscounted predicted mature levels (u + h), for its score
    pop_child_n, pop_child_m, pop_child_s = (priced_pop ? zeros(t.n) : Float64[] for _ in 1:3)   # running count, mean, sum of squares of the child's excess
    pop_reg = zeros(6)            # care regression over all stages: n, Σd, Σρ, Σd², Σdρ, Σρ²
    pop_def_sum, pop_def_sq, pop_def_n = zeros(na), zeros(na), zeros(na)   # per causer: the logged care deficits
    pop_care_gain, pop_care_loss = zeros(na), zeros(na)           # the causer's attributed record, in levels
    pop_pool = zeros(2)           # the predicting pool's record: realised and predicted growth over settled stages
    pop_earned = Float64[]        # what each child earned from its own makeup (V units), appended per settlement
    ledger = (minted = Ref(0.0), burned = Ref(0.0), support = Ref(0.0), causer_paid = Ref(0.0), conduct_gain = Ref(0.0), conduct_loss = Ref(0.0),
              earned = Ref(0.0), gap = Ref(0.0), surplus_unattributed = Ref(0.0), expected = Ref(0.0), realised = Ref(0.0),
              refused_money = Ref(0), refused_capacity = Ref(0), refused_choice = Ref(0), proposed = Ref(0), stages = Ref(0))
    care_scale = Ref(1.0)         # share of the dependants' care delivered this month
    care_held = Ref(0.0)          # the reserve held back from actions this month (8.232)
    pop_agent_births, pop_agent_net = zeros(Int, na), zeros(na)
    cofunder_credit, interaction = Ref(0.0), Ref(0.0)
    accolade_credit, contract_credit = Ref(0.0), Ref(0.0)
    accolades_suppressed = Ref(0)
    assessed_outcomes, fallback_outcomes = Ref(0), Ref(0)
    world = (hazards = Ref(0), prevented = Ref(0), crimes = Ref(0), accidents = Ref(0), unattributed = Ref(0.0),
             hazard_penalties = Ref(0.0), hazard_debits = Ref(0.0), repaired = Ref(0.0), side_hazards = Ref(0),
             educations = Ref(0), accident_capped = Ref(0), accident_admin_rest = Ref(0.0), accident_admin_paid = Ref(0.0),
             prevention_records = Ref(0), prevention_measured = Ref(0.0), shocks = Ref(0), commons_spent = Ref(0.0),
             insured = Ref(0.0), self_funded = Ref(0.0), repair_cost = Ref(0.0), outage_harm = Ref(0.0), sabotage_traced = Ref(0),
             laundered = Ref(0), laundered_traced = Ref(0), offshore = Ref(0), offshore_member = Ref(0), offshore_external = Ref(0), offshore_harm = Ref(0.0), offshore_refused = Ref(0),
             ext_response = Ref(0.0), ext_refused = Ref(0.0), repair_actions = Ref(0), repair_credited = Ref(0.0))
    educated = Set{Tuple{Int,Int}}()
    repairs = Tuple{ToyPlan,Int,Int}[]  # (restoration plan, true_leaf, repairer_agent) funded by penalties, applied at step end
    buffers = Dict{Int,Vector{Vector{Float64}}}()
    formations = NamedTuple{(:step, :seq, :leaf, :nearest_leaf, :eligible_step, :reused, :init_μ),Tuple{Int,Int,Int,Int,Int,Bool,Vector{Float64}}}[]
    # Blocked proposals, logged as classification evidence (L88, L145).
    evidence = NamedTuple{(:step, :seq, :signature, :profile, :obs_profile, :parent_mem),Tuple{Int,Int,Vector{Float64},Vector{Float64},Vector{Float64},Vector{Float64}}}[]
    available = p.stock0 * p.capacity
    available_honest = p.stock0 * p.capacity
    cap_now = Ref(p.capacity)     # the buffer of one rate's flow (8.222); the founding capacity times the extraction rate
    rate_now = Ref(1.0)
    draw!(pl) = ndrawn(pl)
    suppliers = p.supplier > 0 ? [p.supplier] : p.supply_cartel
    wrng = det_rng(seed, :withhold_advap)
    # UW14 (8.234): the living world's supply. `month_ord` is the share of ordinary use reached this month.
    supply_on = learn && priced_pop && p.pop_supply !== nothing
    month_ord = Ref(1.0); month_unmet = Ref(0.0); month_in = Ref(0.0)
    market_unmet = Float64[]
    age_share(b) = isempty(p.pop_support_ages) ? 1.0 : p.pop_support_ages[min(being_age[b] ÷ p.pop_year + 1, length(p.pop_support_ages))]
    function alive_worth()
        local worth = 0.0
        for b in eachindex(being_alive)
            being_alive[b] && (worth += age_share(b))
        end
        worth
    end
    LS = supply_on ? living_supply_world(p.pop_supply, p.regen * p.capacity, alive_worth(); seed = seed,
                                          point_value = plan_value(ToyPlan(zeros(t.n), [b == 1 ? lp.sd : 0.0 for b in 1:t.n]), t)) : nothing
    # UW15 (8.245): disasters in the living world. Events are drawn before the first step, over more slots than beings ever
    # born, on their own streams: nothing anyone does moves one.
    disasters_on = supply_on && p.pop_disasters !== nothing
    DP = disasters_on ? with_disasters(p.pop_disasters; people = max(960, 8 * t.n), months = t.steps,
                                       guardians = isempty(p.guardians) ? zeros(Int, ntrue) : collect(Int, p.guardians),
                                       fixed = filter(f -> f[1] <= t.steps, p.pop_disasters.fixed)) : nothing
    DEV = disasters_on ? disaster_events(DP; seed = seed) : DisasterEvent[]
    dis_next = Ref(1)
    dis_false_rng = disasters_on ? det_rng(seed, :disaster_false_warning) : nothing
    dis_rng = disasters_on ? det_rng(seed, :disaster_apply) : nothing
    dis_repair = disasters_on ? zeros(t.steps + max(DP.local_months, DP.catastrophe_months)) : Float64[]
    pop_disaster_deaths = Ref(0)
    averted_on = p.averted_params !== nothing
    # Acts no model covers and the trials that answer them (8.258, 8.277, P133), each on its own random stream.
    TA = p.trial_arrivals
    uncovered = UncoveredAct[]
    claims = TA === nothing ? Float64[] : zeros(p.toy.steps)   # what harm nobody answers for asked of the commons, a month (8.295)
    claimed_harm = Ref(0.0); trial_log = NTuple{5,Float64}[]
    ta_rng, tt_rng = TA === nothing ? (nothing, nothing) : (det_rng(seed, :uncovered_acts), det_rng(seed, :uncovered_trials))
    ta = (good = Ref(0.0), known = Ref(0.0), harmed_trials = Ref(0), harmed_use = Ref(0), commons = Ref(0.0), self = Ref(0.0), most = Ref(0),
          trial_months = Ref(0), used = Set{Int}(), found = Set{Int}(), short = Ref(0))
    av_rng = averted_on ? det_rng(seed, :averted) : nothing
    av_count = Ref(0); av_rewards = Ref(0.0); av_commons = Ref(0.0)
    withhold_stopped = Ref(false)
    buyer_overpay = zeros(na)
    sup_scarcity_gain = zeros(na)
    sup_clawback = zeros(na)
    sup_reward = zeros(na)
    withhold_totals = (premium = Ref(0.0), refunded = Ref(0.0), clawback = Ref(0.0), reward = Ref(0.0), discovered = Ref(0))
    price_scale = Ref(1.0)   # resource-accounting contraction (8.71)
    ra_withheld = Ref(0.0)   # value not issued for lack of deliverable capacity (8.133)
    # 8.133 / 8.155 / L83 RA estimating domain state (estimator separated from actuators; 8.26.7)
    ra_unit_value = fill(max(p.cost_per_touch, 1e-6), ntrue)
    ra_domain_audit = zeros(ntrue)
    ra_supply_est = Ref(p.capacity)
    ra_regen_est = Ref(p.regen)
    ra_need_est = Ref(0.0)
    ra_fallback_rate_est = Ref(0.0)
    commons_reserve = Ref(0.0)
    reserve_held = Ref(0.0)
    reserve_target = Ref(0.0)
    spend_scale = Ref(1.0)
    ra_audit_costs = Ref(0.0)
    responsibility_credits_applied = Ref(0)
    bystander_omissions_exempted = Ref(0)
    budget = (unfunded = Ref(0), uncashable = Ref(0))
    # Refused proposals by cause (8.238), so every refusal is visible: counting only, no draw and no effect on any result.
    refused = (own_g = Ref(0), admin = Ref(0), price = Ref(0), resources = Ref(0), lot = Ref(0), spend_cut = Ref(0),
               harm_bound = Ref(0), verdict = Ref(0), legacy_screen = Ref(0), no_model = Ref(0), freedom = Ref(0))
    supplier_income = Ref(0.0)
    joint = (checked = Ref(0), breached = Ref(0))  # steps with two or more accepted transactions, and those whose summed predicted effect G itself would refuse (concurrent double-spend of the floor; measurement only)
    lane = (executed = Ref(0), halted = Ref(0), screened_out = Ref(0), cofunded = Ref(0.0), init_executed = Ref(0), declined = Ref(0), legacy_executed = Ref(0))
    econ_converged = Ref(false)
    base_rate_leaves = Int[]   # leaves open as the base-rate forecast (8.179)
    gated_leaves = Int[]   # leaves still in score-only start after the economy opened (8.176)
    converge_step = Ref(0)
    legacy_bal = isempty(p.init_endowment) ? fill(p.endowment, na) : copy(p.init_endowment)
    leg_th = Ref(1.0)
    # Imperfect agents (8.31): each agent's choice-noise ceiling per true domain, inverse to its skill
    # there on average; its choices draw noise on their own stream.
    xrng = det_rng(seed, :choice)
    gvrng = percap(det_rng(seed, :g_view), :g_view)
    avrng = percap(det_rng(seed, :admin_view), :admin_view)
    privrng = percap(det_rng(seed, :privacy), :privacy)
    # Privacy as access tiers on measurements (W12, 8.186 (3)): a reader's tier comes from its own measured record (never currency); a tier's view of the levels
    # carries that tier's noise, one release per tier per step shared by all its readers, so pooling readers cannot average the noise away.
    ntier = max(1, length(p.tier_σ)); tiers_on = !isempty(p.tier_σ)
    tier_pool, tier_pool_n = zeros(ntier, 0), zeros(Int, ntier)
    tier_ind_abs, tier_ind_n = zeros(ntier), zeros(Int, ntier)
    tier_pool_abs, tier_pool_steps, tier_rel_abs, tier_rel_steps = zeros(ntier), zeros(Int, ntier), zeros(ntier), zeros(Int, ntier)
    tier_rel_u, tier_rel_h = Matrix{Float64}(undef, ntier, 0), Matrix{Float64}(undef, ntier, 0)
    born_step, born_share = zeros(Int, na), zeros(na)
    agent_tier_final(a) = tiers_on ? access_tier(record_standing(sum(@view h_pos[a, :]), sum(@view h_neg[a, :])), p.tier_thresholds) : 1
    function flush_tier_pool!()
        for t in 1:ntier
            tier_pool_n[t] > 0 && (tier_pool_abs[t] += mean(abs, tier_pool[t, :] ./ tier_pool_n[t]); tier_pool_steps[t] += 1)
        end
        fill!(tier_pool, 0.0); fill!(tier_pool_n, 0)
    end
    choice_caps = ability_caps(xrng, [max(p.agents[a].skills[l], 0.0) for a in 1:na, l in 1:ntrue];
                               base = p.choice_σ, gain = p.choice_gain, spread = p.ability_spread)
    # The same rule on the person's understanding at that month (8.261): the drawn scatter is kept, the expertise moves.
    cap_of(e, l) = skill_on ? choice_caps[e, l] * det_exp(-p.choice_gain * max(p.agents[e].skills[l], 0.0) * (person_scale(e) - 1)) : choice_caps[e, l]
    tr = (floor_u = Float64[], floor_h = Float64[], median_u = Float64[], median_h = Float64[], peak_u = Float64[],
          worst_drop = Float64[], chosen_agent = Int[], chosen_step = Int[], true_leaf = Int[],
          stop_leaf = Int[], priced_leaf = Int[], costs = Float64[], touched = Int[], valued_measured = Float64[], supply = Float64[], lane_supply = Float64[],
          lane_costs = Float64[], lane_measured = Float64[],
          exec_pred = Float64[], exec_true = Float64[], exec_agent = Int[], exec_step = Int[], exec_upfront = Float64[],
          start_u = Float64[], start_h = Float64[],   # every founder's levels before the first step
          peak_falls = NamedTuple{(:step, :drop, :cause),Tuple{Int,Float64,Symbol}}[],   # real falls of the best living understanding (8.231)
          disasters = NamedTuple[])   # one record an event in the living world (8.245)
    # Each selected execution's predicted value (the proxy G optimised) and its true value (the realised
    # change's assessed value, which no marker sees exactly): the Goodhart gap (M6).
    function executed!(j, a, step, pred, done; upfront = 0.0, col = 1)
        executed_j[j] = true
        vp, vd = plan_value(pred, t), plan_value(done, t)
        push!(tr.exec_pred, vp); push!(tr.exec_true, vd)
        push!(tr.exec_agent, a); push!(tr.exec_step, step); push!(tr.exec_upfront, upfront)  # escrow paid upfront (L84), 8.91
        if p.proposal_pma
            cu, ch = correction(a, tkey(col))
            m_claim = touched(pred)
            p_raw = (cu == 0.0 && ch == 0.0) ? pred : ToyPlan(learn ? pred.du .* (1 + cu) : pred.du .+ cu .* m_claim, pred.dh .+ ch .* m_claim)
            vp_claim = plan_value(p_raw, t)
            push!(pma_pending, (step = step, agent = a, col = col, predicted = vp_claim, measured = vd,
                                eta = p.proposal_eta, grace = p.proposal_eta_grace, conf = p.proposal_confidence))
        end
    end
    executed_j = falses(0)
    hunted_h = Float64[]         # the hunted being's level each month it lives (diagnostic only)
    split_log = @NamedTuple{step::Int, agent::Int, victim::Int, piece::Float64}[]   # pieces the splitters carried out (diagnostic only)
    explored = Ref(0)
    exrng, wrng = det_rng(seed, :explore), det_rng(seed, :identity)
    # Identities (Technology Network): when each agent's current identity began; its earlier records
    # belong to an identity it abandoned.
    id_since = ones(Int, na)
    ids = (admitted = Ref(0), linked = Ref(0), revealed = Ref(0), newcomers = Ref(0), newcomers_refused = Ref(0))
    # Attestation records (8.70): each cluster's stated confidences that an identity is a distinct
    # entity, scored once the truth is known (a link at once; an admitted false identity when revealed).
    attest_cred = [Float64[] for _ in 1:max(p.bind_clusters, 1)]
    attest_out = [Float64[] for _ in 1:max(p.bind_clusters, 1)]
    unrevealed = Tuple{Vector{Float64},Float64}[]  # confidences behind each identity whose truth is pending, and that truth
    score_attest!(confs, outcome) = for c in eachindex(confs); push!(attest_cred[c], confs[c]); push!(attest_out[c], outcome); end
    attest_skill(c) = length(attest_out[c]) < p.attest_min_records ? 1.0 :
        p.attest_pooled ? choice_skill(attest_cred[c], fill(0.5, length(attest_out[c])), attest_out[c]) :
        class_balanced_skill(attest_cred[c], attest_out[c])
    function bind!(confs)
        p.bind_quorum == 0 && return true
        if !isempty(live(:lose_binding))
            degrade!("identity binding", "unbound admission", "cluster binding lost (progressive removal)")
            return true
        end
        p.bind_weighted ? binding_admits_weighted(confs, [attest_skill(c) for c in 1:p.bind_clusters], p.bind_threshold, p.bind_quorum_weight) :
                          binding_admits(confs, p.bind_threshold; quorum = p.bind_quorum)
    end
    top_leaf(st) = (k = argmax(st); k <= lmax ? k : 0)
    function relevance_parents(a)
        mine = rel_gain[a, :] .+ rel_loss[a, :]
        [aggregate_at_parent(μ[q, 1:nleaves()], mine[1:nleaves()]) + mine[col_parent(q)] for q in 1:np]
    end
    # Each logged action moves the overlap degrees of the leaves it lies in (no action, no change).
    function observe_membership!(st, pm)
        for j in 1:nleaves(), q in 1:np
            st[j] > 0 && (μ[q, j] = membership_rolling(μ[q, j], st[j], pm[q]; rate = p.μ_rate))
        end
    end
    # Reputation from one contributor's parts of an outcome: positive parts are gains, negative losses.
    function apply_credit!(a, st, pos, neg; dt = 0.0)
        _, gain, _ = split_signed(st, pos)
        _, _, loss = split_signed(st, neg)
        h_pos[a, :] .+= gain; h_neg[a, :] .+= loss
        for c in 1:ncol
            gain[c] > loss[c] && (dom_pos_events[a, c] += 1)
            loss[c] > gain[c] && (dom_neg_events[a, c] += 1)
        end
        rel_gain[a, :] .+= reputation_decays(gain, dt; rate = rate_gain)
        rel_loss[a, :] .-= reputation_decays(loss, dt; rate = rate_loss)
    end
    function credit!(step, c, st, measured, pm, pr, credits; up_degrees::Vector{Int} = Int[])
        # Without markers nothing is measured: the action is logged unmeasured, credited to no one.
        sc_entries = isempty(pending_scores) ? eltype(pending_scores)[] : copy(pending_scores)
        empty!(pending_scores)
        if blind[]
            push!(memory, (agent = credits[1][1], step = step, seq = 0, signature = c, measured = NaN, profile = st,
                           obs_profile = Float64[], parent_mem = pm, priced = pr, credits = Tuple{Int,Float64,Float64}[], up_degrees = Int[], scores = sc_entries))
            return
        end
        sq = next_seq!()
        obs_st = Float64[st[j] for j in 1:nleaves()]
        observe_membership!(st, pm)
        for (a, pos, neg) in credits
            apply_credit!(a, st, pos, neg)
            credit_pos[a] += pos; credit_neg[a] += neg
        end
        rand(nrng) < p.memory_loss && return  # lost before reaching memory: gone at the next recount
        push!(memory, (agent = credits[1][1], step = step, seq = sq, signature = c, measured = measured, profile = st,
                       obs_profile = obs_st, parent_mem = pm, priced = pr, credits = credits, up_degrees = copy(up_degrees), scores = sc_entries))
    end
    # Every model on the classification path is scored against the outcome.
    function score!(st, pm, l, plan, seen, quoted, a)
        blind[] && return  # nothing realised to score against
        measured = plan_value(seen, t)
        mask = touched(plan)
        # Each model's record: its raw error on this actor (before the correction applied), for
        # its track record; and the corrections it applied, for an audit's repair.
        # Each model states its credence from its own record (`hist`).
        function sc(c, pr, kc = c, hist = nothing, sharp = c <= lmax ? topm(c).sharp : 1.0)
            v = plan_value(pr, t)
            corr = correction(a, kc)
            others = [correction(k, kc) for k in 1:na if k != a && haskey(track[k], kc)]
            peer = isempty(others) ? (0.0, 0.0) : (mean(first, others), mean(last, others))
            if any(mask)
                eu = if learn
                    seen_u = mean(seen.du[mask])
                    seen_u > 1e-12 ? clamp(mean(pr.du[mask]) / seen_u * (1 + corr[1]) - 1, -0.9, 9.0) : corr[1]
                else
                    mean(pr.du[mask]) + corr[1] - mean(seen.du[mask])
                end
                push!(pending_track, (a, kc, eu,
                                      mean(pr.dh[mask]) + corr[2] - mean(seen.dh[mask])))
            end
            cr = cred(c, pr; hist, sharp)
            # Predictors are compared on their raw records (8.165): the record credence of the model's predictions and errors, without the exaggeration (`sharp`) of its stated confidence, whatever the claims' rule.
            raw = (p.credence_rule != :eb || c > lmax) ? cr : cred(c, pr; hist, sharp = 1.0, rule = :record)
            (credence = cr, raw = raw, outcome = measured > 0 ? 1.0 : 0.0, err = v - measured, actor = a, c = c, pr = pr,
             mask = mask, measured = measured, corr = corr, peer_corr = peer, fixed = false, step = cur[])
        end
        # A model that did not quote is scored on the estimate it would have quoted: fooled by the
        # actor's claims and corrected by its track record, as every quote is.
        for j in 1:nleaves()
            st[j] > 0 || continue
            rate_count[j] += 1
            rec_top = sc(j, get(() -> fooled(predict(mrng, MetricModel(lb(j), leaf_σ(j, l)), kn(plan); foresight = p.foresight, prop = learn), a, plan, tkey(j)), quoted, j), tkey(j))
            push!(lhist[j], rec_top)
            push!(pending_scores, (col = j, uid = tkey(j), credence = rec_top.credence, outcome = rec_top.outcome, step = rec_top.step, actor = rec_top.actor))
            if has_finer_meas && !finer_action_scored[] && !isempty(finer_meas_cands)
                finer_action_scored[] = true
                v_pred = plan_value(rec_top.pr, t)
                for cand in finer_meas_cands
                    cand.promoted[] && continue
                    c_seen = obsplan(finer_rng, finer_last_done[], cand.σ)
                    push!(cand.diffs, (v_pred - plan_value(c_seen, t))^2 - (v_pred - measured)^2)
                    n0_f = max(p.min_records, p.takeover_records)
                    if length(cand.diffs) >= n0_f
                        md = mean(cand.diffs); sd = std(cand.diffs)
                        if md < 0.0 && (sd <= 0.0 || sequential_significant(-md, sd, length(cand.diffs); n0 = n0_f, z = p.model_z))
                            cand.promoted[] = true
                            cand.promoted_step[] = cur[]
                            eff_marker_σ[] = min(eff_marker_σ[], cand.σ)
                        end
                    end
                end
            end
            # Every challenger in the pool is scored on the same logged action (the open log).
            for (k, m) in enumerate(mpool[j])
                k == top[j] && continue
                σm = leaf_σ(j, l) / topm(j).scale * m.scale
                rec_m = sc(j, fooled(predict(irng, MetricModel(mbias(j, m), σm), kn(plan); foresight = p.foresight, prop = learn), a, plan, m.uid), m.uid, m.hist, m.sharp)
                push!(m.hist, rec_m)
                push!(pending_scores, (col = j, uid = m.uid, credence = rec_m.credence, outcome = rec_m.outcome, step = rec_m.step, actor = rec_m.actor))
            end
        end
        for q in 1:np
            pm[q] >= p.parent_threshold || continue
            rate_count[lmax + q] += 1
            rec_p = sc(col_parent(q), get(() -> fooled(predict(mrng, MetricModel(pb(q), parent_σ(q, l)), kn(plan); foresight = p.foresight, prop = learn), a, plan, col_parent(q)), quoted, col_parent(q)))
            push!(phist[q], rec_p)
            push!(pending_scores, (col = -q, uid = -q, credence = rec_p.credence, outcome = rec_p.outcome, step = rec_p.step, actor = rec_p.actor))
        end
    end
    # Repair of an established deception (8.38): every unrepaired record of the actor is re-scored
    # on the prediction without the overstatement the audit estimated (`du`, `dh` per being touched,
    # beyond other actors'), less what the track record had already corrected beyond theirs.
    # Returns the value the repaired leaf records had overstated.
    # An outcome in a domain while the debatable escape is tried: its measured value enters the
    # domain's unit for the epoch; in the trial's domains, its gains, harms and any irreparable harm
    # (a measured loss on one being beyond `irreparable_loss`, a world property) are counted.
    function trial_outcome!(l, measured, seen)
        trial.on[] || return
        key = (trial.leaves[l], l, (cur[] - p.escape_start) ÷ p.escape_epoch)
        trial.units[key] = get(trial.units, key, 0.0) + measured
        if trial.leaves[l]
            measured > 0 ? (trial.gains[] += measured) : (trial.harms[] -= measured)
            trial.irreparable[] += count(<(-p.irreparable_loss), seen.du) + count(<(-p.irreparable_loss), seen.dh)
        end
    end
    function repair_records!(b, du, dh)
        overstated, n = 0.0, 0
        repaired_cred = Dict{Tuple{Int,Int},Float64}()
        for (hists, leafy) in (([(m.hist, m.sharp, m.uid) for j in 1:lmax for m in mpool[j]], true), ([(phist[q], 1.0, -q) for q in 1:np], false)),
            (h, sharp, uid) in hists, i in eachindex(h)
            r = h[i]
            (r.actor == b && !r.fixed) || continue
            ou, oh = du - (r.corr[1] - r.peer_corr[1]), dh - (r.corr[2] - r.peer_corr[2])
            learn && (ou = max((1 + du) * (1 + r.peer_corr[1]) / (1 + r.corr[1]) - 1, -0.9))
            pr = ToyPlan(learn ? r.pr.du ./ (1 .+ ou .* r.mask) : r.pr.du .- ou .* r.mask, r.pr.dh .- oh .* r.mask)
            v = plan_value(pr, t)
            leafy && (overstated += max(plan_value(r.pr, t) - v, 0.0); n += 1)
            new_c = cred(r.c, pr; hist = h, sharp)
            new_raw = (p.credence_rule != :eb || r.c > lmax) ? new_c : cred(r.c, pr; hist = h, sharp = 1.0, rule = :record)
            h[i] = merge(r, (credence = new_c, raw = new_raw, err = v - r.measured, pr = pr, fixed = true))
            eb_ver[] += 1
            repaired_cred[(uid, i)] = new_c
        end
        if !isempty(repaired_cred)
            occ = Dict{Int,Int}()
            for m in memory, k in eachindex(m.scores)
                sc_rec = m.scores[k]
                c_occ = get(occ, sc_rec.uid, 0) + 1
                occ[sc_rec.uid] = c_occ
                if haskey(repaired_cred, (sc_rec.uid, c_occ))
                    m.scores[k] = merge(sc_rec, (credence = repaired_cred[(sc_rec.uid, c_occ)],))
                end
            end
        end
        overstated, n   # the overstated value repaired, over n leaf records: every exploit, for the clawback (8.76)
    end
    function reclassify!(step)
        for m in eachindex(memory)
            memory[m] = merge(memory[m], (profile = classify_sig(memory[m].signature),))
        end
        # A new leaf learns its overlaps from the logged actions now classified to it.
        for e in eachindex(evidence)
            evidence[e] = merge(evidence[e], (profile = classify_sig(evidence[e].signature),))
        end
        h_pos .= 0; h_neg .= 0; rel_gain .= 0; rel_loss .= 0; dom_pos_events .= 0; dom_neg_events .= 0
        for m in memory, (a, pos, neg) in m.credits
            m.step >= id_since[a] || continue  # an abandoned identity's records are not the new one's
            apply_credit!(a, m.profile, pos, neg; dt = step - m.step)
        end
    end
    # One step of a dependant's development at elapsed `el`: natural growth toward its mature level, plus the baseline top-up.
    function develop!(d, el, actual_scale)
        learn && return   # children learn (`learning_month!`); their care is still priced and settled
        nat_u = pop_mature_u[d] * el / p.pop_birth_window
        nat_h = pop_mature_h[d] * el / p.pop_birth_window
        step_bb_u, step_bb_h = 0.0, 0.0
        if p.pop_birth_baseline
            gu = max(0.0, pop_bb_tu[d] - nat_u - pop_bb_up_u[d])
            gh = max(0.0, pop_bb_th[d] - nat_h - pop_bb_up_h[d])
            sh = gu + gh > 0.0 ? gu / (gu + gh) : 0.5
            pay_d = actual_scale * pop_bb_income[d]
            step_bb_u = pay_d * sh
            step_bb_h = pay_d * (1.0 - sh)
            pop_bb_up_u[d] += step_bb_u
            pop_bb_up_h[d] += step_bb_h
            if el < p.pop_birth_window
                rem_steps = p.pop_birth_window - el
                req_d = baseline_required(1.0, pop_bb_tu[d], pop_bb_th[d],
                                          (nat_u + pop_bb_up_u[d]) * (1.0 + rem_steps / el),
                                          (nat_h + pop_bb_up_h[d]) * (1.0 + rem_steps / el); remaining = rem_steps)
                pop_bb_income[d] = baseline_refine(pop_bb_income[d], req_d; rate = 0.5, cap = 3.0 * pop_bb_init[d])
            end
        end
        own_u = nat_u + pop_bb_up_u[d]
        own_h = nat_h + pop_bb_up_h[d]
        s.u[d] += pop_mature_u[d] / p.pop_birth_window + step_bb_u
        s.h[d] = max(s.h[d] + pop_mature_h[d] / p.pop_birth_window + step_bb_h, own_h, pop_baseline[d])
        pop_short[d] += max(0.0, pop_baseline[d] - own_h) / p.pop_year
    end
    # Records the privilege groups read (8.218): each being's logged care readings, and its recorded trait (the toy world's traits
    # come from the being's own stream and, unless the learned world is on, have no effect).
    pop_care_sum, pop_care_n = priced_pop ? (zeros(t.n), zeros(t.n)) : (Float64[], Float64[])
    pop_groups = Vector{Any}()
    pop_levels = NamedTuple{(:adults, :floor_u, :median_u, :peak_u, :floor_h, :median_h, :sd_u, :fallen, :fall_max),
                            Tuple{Int,Float64,Float64,Float64,Float64,Float64,Float64,Int,Float64}}[]
    pop_trait = Bool[]
    being_trait(b) = (while length(pop_trait) < b
                          k = length(pop_trait) + 1
                          push!(pop_trait, rand(det_rng(seed, :lw_trait, k)) < (p.learned === nothing ? 0.3 : p.learned.trait_p))
                      end; pop_trait[b])
    # Against a rank by StandCoin alone: how many agents' band differs.
    function mix_rank!(site, held, rank, band)
        alone = invperm(sortperm([max(0.0, balance[e, root]) for e in 1:na]; alg = MergeSort))
        total = det_sum(held)
        push!(mix, (site = site, step = cur[], amount = total, cross = total - det_sum(Float64[max(0.0, balance[e, root]) for e in 1:na]),
                    differs = count(e -> band(rank[e]) != band(alone[e]), 1:na), of = na))
    end
    # Who supports a being: its causer, else the founder agents in turn [P]; holdings are the supporter's, ranked among agents.
    # An actor's own person holds what that actor holds (8.261); every other being keeps the toy tie below.
    supporter(b) = actor_on && haskey(actor_of, b) ? actor_of[b] : pop_causer[b] > 0 ? pop_causer[b] : ring(b)
    # Each actor's rank by holdings, among those who are actors now.
    function holdings_rank(held)
        local ids = roster_on ? findall(!, dormant) : collect(1:na)
        local rank = zeros(Int, na)
        rank[ids] = invperm(sortperm(held[ids]; alg = MergeSort))
        rank, length(ids)
    end
    function group_record()
        alive = findall(being_alive)
        held = [sum(c -> max(0.0, balance[e, c]), 1:ncol) for e in 1:na]
        rank, ranked = holdings_rank(held)
        mix === nothing || mix_rank!(:rank_markers, held, invperm(sortperm(held; alg = MergeSort)), q -> 1 + 4 * (q - 1) ÷ na)
        markers = [(age = being_age[b] / p.pop_year, maturity = p.pop_birth_window / p.pop_year, trait = being_trait(b),
                    holdings_quarter = 1 + 4 * (rank[supporter(b)] - 1) ÷ ranked,
                    care_n = priced_pop ? Int(pop_care_n[b]) : 0,
                    care_deficit = priced_pop && pop_care_n[b] > 0 ? pop_care_sum[b] / pop_care_n[b] : 0.0) for b in alive]
        group_floors(markers, Float64[pop_born[b] > 0 ? read_u(b) : s.u[b] for b in alive],
                     Float64[pop_born[b] > 0 ? max(s.h[b], pop_pred_h[b]) : s.h[b] for b in alive], s.u[alive], s.h[alive], t.q)
    end
    if roster_on
        m = count(b -> being_alive[b] && (!p.pop_mixed_start || being_age[b] >= p.pop_birth_window), 1:t.n)
        check(m <= na, "roster_all: a slot for everyone grown at the start")
        tail = min(p.roster_tail, m)
        append!(start_slots, 1:(m - tail)); append!(start_slots, (na - tail + 1):na)
    end
    # A mixed-age start (8.218): a founder below maturity is a dependant on the path a newborn follows. Its drawn levels are what it
    # inherits (spoiled by its causer's care, plus its own makeup, as at a birth); its causer is the founder agents in turn [P].
    if p.pop_coupling && p.pop_mixed_start
        frng = det_rng(seed, :pop_founder)
        kids = [b for b in 1:t.n if being_age[b] < p.pop_birth_window]
        grown = [b for b in 1:t.n if being_age[b] >= p.pop_birth_window]
        isempty(grown) && (grown = collect(1:t.n))   # nobody grown: the founders' drawn levels stand for the adult average
        if !isempty(kids)
            avg_u, avg_h = mean(s.u[grown]), mean(s.h[grown])
            base_h = floor_quantile(s.h[grown], t.q)
            for b in kids
                e = ring(b)
                kept = clamp(1.0 - p.pop_care_effect * (1.0 - pop_quality[e]), 0.0, 2.0)
                makeup = p.pop_makeup_σ * randn(frng)
                c = ratchet_credence(0.9, 0.0)   # no record of care yet
                pu = max.(0.0, s.u[b] .+ CALIBRATED.birth_pred_σ .* randn(frng, 5))
                ph = max.(0.0, s.h[b] .+ CALIBRATED.birth_pred_σ .* randn(frng, 5))
                lu = birth_level(pu; q = 0.5, confidence = c, threshold = 0.75, initial = 0.0)
                lh = birth_level(ph; q = 0.5, confidence = c, threshold = 0.75, initial = 0.0)
                pop_mature_u[b] = max(0.0, s.u[b] * kept + makeup); pop_mature_h[b] = max(0.0, s.h[b] * kept + makeup)
                pop_read_u[b], pop_pred_h[b], pop_raw[b] = lu, lh, lu + lh
                pop_born[b], pop_causer[b], pop_stage_at[b] = 1, e, being_age[b]
                pop_baseline[b] = base_h
                s.u[b] = pop_mature_u[b] / p.pop_birth_window
                s.h[b] = max(pop_mature_h[b] / p.pop_birth_window, base_h)
                pop_short[b] = max(0.0, base_h - s.h[b]) / p.pop_year
                pop_bb_tu[b], pop_bb_th[b] = avg_u, avg_h
                pop_bb_income[b] = p.pop_birth_baseline ? newborn_baseline(1.0, avg_u, avg_h; window = p.pop_birth_window) : 0.0
                pop_bb_init[b] = pop_bb_income[b]
                for el in 1:being_age[b]
                    develop!(b, el, 1.0)
                end
                pop_elapsed[b] = being_age[b]
            end
        end
    end
    # The twelve actors are distinct grown people from the start, drawn on their own stream (8.261). Fewer grown people than
    # actors (a toy world) leaves the rest without one, loudly.
    if actor_on
        grown_now = [b for b in 1:t.n if being_alive[b] && pop_born[b] == 0]
        order = randperm(det_rng(seed, :actor_person), length(grown_now))
        slots = roster_on ? start_slots : collect(1:min(na, length(grown_now)))
        !isempty(fork_slots) && (slots = filter(a -> !(a in fork_slots), slots))
        for (k, a) in enumerate(slots)
            k <= length(grown_now) || break
            person[a] = grown_now[order[k]]; actor_of[person[a]] = a
        end
        !roster_on && length(grown_now) < na && degrade!("actor's person", "actor without a person", "fewer grown people than actors")
        if roster_on
            for e in 1:na
                person[e] == 0 || continue
                dormant[e] = true; balance[e, :] .= 0.0; base_share[e] = 0.0; act_share[e] = 0.0; propose_w[e] = 0.0; legacy_bal[e] = 0.0
            end
            if p.roster_purse > 0
                for a in start_slots
                    for c in [1:nleaves(); col_parent.(1:np); root]
                        balance[a, c] = p.roster_purse / length(start_slots)
                    end
                    legacy_bal[a] = p.roster_purse / length(start_slots)
                end
            end
            endowed = sum(balance)
        end
    end
    # A level in the units care is priced in (5 the mean, 1 an SD): a child's mature levels, births and care keep them.
    toy_level(x) = learn ? 5.0 + (x - lp.mean0) / lp.sd : x
    lirng = learn ? det_rng(seed, :uw13_inherit) : nothing
    # Realistic learning (8.238): levels in units of 10 per SD of adults, 0 at school entry. Grown founders start at the typical
    # reach plus their make-up less a missed opportunity; children at the share of their reach their age norm gives.
    if learn
        z, start = learning_start(lp, det_rng(seed, :uw13_start), t.n)
        grown = [pop_born[b] == 0 for b in 1:t.n]
        lrec[] = maximum(start[grown]; init = lp.mean0)
        loffset[] = lrec[] - (lp.mean0 + lp.shortfall)
        append!(lz, z)
        for b in 1:t.n
            s.u[b] = grown[b] ? min(start[b], lrec[]) : lreach(b) * learning_norm(being_age[b], lp)
            s.h[b] = lp.mean0 + lp.sd * (toy_h0[b] - 5.0)
        end
        append!(husual, s.h)
    end
    # The body (8.253, P109): state by being, on its own streams. Founders' understanding is long held, so none of it is open to
    # forgetting; `body_u` is what each held at the end of the last month, so a month's learning is read from the levels.
    body_on = learn && p.pop_body !== nothing
    BP = body_on ? p.pop_body : nothing
    body = body_on ? BodyState(length(s.u), BP; seed = seed) : nothing
    body_death_rng = body_on ? det_rng(seed, :body_death) : nothing
    body_u = body_on ? copy(s.u) : Float64[]
    body_records = Float64[]
    body_deaths, body_aged, body_faded, body_hungry = Ref(0), Ref(0.0), Ref(0.0), Ref(0)
    # A child's understanding as its markers are read: against the norm for its age, so a floor is not the youngest child.
    function read_u(b)
        learn || return max(s.u[b], pop_read_u[b])
        norm = learning_norm(being_age[b], lp)
        norm > 0.05 ? s.u[b] / norm * learning_norm(12.0 * lp.adult_age, lp) : lp.mean0
    end
    # The working population and its mean understanding, as the extraction rate reads them (8.222): the living and grown, their
    # true levels (physics, so no report can raise it). The founding values are the reference; retirement is not modelled.
    function workforce()
        n = 0; su = 0.0
        for b in eachindex(s.u)
            (p.pop_coupling && !(being_alive[b] && pop_born[b] == 0)) && continue   # grown, as the sim reads adults
            n += 1; su += s.u[b]
        end
        (Float64(n), n == 0 ? 0.0 : max(0.0, su / n))   # levels can sit below zero; the rate reads them floored
    end
    work0 = workforce()
    work0[1] > 0 || (work0 = (Float64(length(s.u)), max(0.0, sum(s.u) / length(s.u))))
    # The Goal's success pattern (L74): floors of U and H, their medians (the distribution pushed),
    # the peak of U, and the deepest single-being drop in either since the last record (harm's peak).
    last_state = Ref((copy(s.u), copy(s.h)))
    founders_idx(ix) = :gov in diag ? filter(<=(n0), ix) : ix
    function record!()
        if !p.pop_coupling
            push!(tr.floor_u, floor_quantile(s.u, t.q)); push!(tr.floor_h, floor_quantile(s.h, t.q))
            push!(tr.median_u, median(s.u)); push!(tr.median_h, median(s.h)); push!(tr.peak_u, maximum(s.u))
            pu, ph = last_state[]
            push!(tr.worst_drop, max(0.0, maximum(pu .- s.u), maximum(ph .- s.h)))
        else
            alive_idx = founders_idx(findall(being_alive))
            ru = Float64[pop_born[b] > 0 ? read_u(b) : s.u[b] for b in alive_idx]
            rh = Float64[pop_born[b] > 0 ? max(s.h[b], pop_pred_h[b]) : s.h[b] for b in alive_idx]
            push!(tr.floor_u, floor_quantile(ru, t.q)); push!(tr.floor_h, floor_quantile(rh, t.q))
            push!(tr.median_u, median(ru)); push!(tr.median_h, median(rh)); push!(tr.peak_u, maximum(ru))
            pu, ph = last_state[]
            m = min(length(pu), length(s.u))
            wd = 0.0
            for b in 1:m
                (being_alive[b] && !(:gov in diag && b > n0)) || continue
                wd = max(wd, pu[b] - s.u[b], ph[b] - s.h[b])
            end
            push!(tr.worst_drop, wd)
            push!(pop_groups, group_record())
            body_on && push!(body_records, lrec[])
            # Measurement only (8.238): the grown beings' levels each month, and who lost understanding since the last one.
            prev = last_state[][1]
            fallen, fall_max = 0, 0.0
            for b in 1:min(length(prev), length(s.u))
                (being_alive[b] && prev[b] - s.u[b] > 1e-9) || continue
                fallen += 1; fall_max = max(fall_max, prev[b] - s.u[b])
            end
            ad = [b for b in eachindex(s.u) if being_alive[b] && pop_born[b] == 0]
            au, ah = s.u[ad], s.h[ad]
            isempty(ad) || push!(pop_levels, (adults = length(ad), floor_u = floor_quantile(au, t.q), median_u = det_median(au), peak_u = maximum(au),
                floor_h = floor_quantile(ah, t.q), median_h = det_median(ah), sd_u = length(au) > 1 ? std(au) : 0.0,
                fallen = fallen, fall_max = fall_max))
        end
        last_state[] = (copy(s.u), copy(s.h))
    end
    record!()
    append!(tr.start_u, s.u); append!(tr.start_h, s.h)
    # Every change to the levels is watched for a fall of the peak, the best living being's true understanding (8.231).
    # Measurement only: nothing reads it.
    living_being(b) = b > length(alive_ref[]) || alive_ref[][b]
    function peak_now()
        m = -Inf
        @inbounds for b in eachindex(s.u)
            living_being(b) && (m = max(m, s.u[b]))
        end
        m
    end
    fall!(cause, before) = (d = before - peak_now(); d > 1e-12 && push!(tr.peak_falls, (step = cur[], drop = d, cause = cause)); nothing)
    lev!(cause, du, dh) = (before = peak_now(); u_apply!(du); h_apply!(dh); fall!(cause, before))
    last_side = Ref{Union{Nothing,Vector{Float64}}}(nothing)   # the side effect inside the action being applied
    # Work and its side effect land together: the fall is the side effect's when there would be none without it.
    function work!(done)
        before, side = peak_now(), last_side[]
        cause = :work
        if side !== nothing
            without = -Inf
            for b in eachindex(s.u)
                living_being(b) || continue
                x = s.u[b] + (b <= length(done.du) ? done.du[b] - side[b] : 0.0)
                without = max(without, x)
            end
            without >= before - 1e-12 && (cause = :side_effect)
        end
        before_u = work_log ? copy(s.u) : s.u
        u_apply!(done.du); h_apply!(done.dh)
        work_log && record_act!(acting[], before_u, done)
        was_u = work_log ? copy(s.u) : s.u
        mine = work_log ? known_of(acting[]) : 0.0
        own_on && own_learn!(acting[])
        work_log && record_partners!(acting[], mine, was_u)
        fall!(cause, before)
    end
    known_of(a) = a > 0 && person[a] > 0 ? s.u[person[a]] - pop_tacit[person[a]] : 0.0
    living_top(u) = maximum(u[b] for b in eachindex(u) if living_being(b); init = 0.0)
    # Measurement only: how often, and by how much, work raises the best living being's understanding.
    function record_peak!(before_u)
        local rise = living_top(s.u) - living_top(before_u)
        rise > 1e-9 && (peak_raises[] += 1; peak_rise[] += rise)
    end
    # Measurement only: what the records show of one act (its actor acted, those it lifted were taught) and what it gave.
    function record_act!(a, before_u, done)
        a > 0 && person[a] > 0 || return
        local mine, gain, reached, above, g
        push!(used_now, person[a]); push!(busy_now, person[a])
        mine = before_u[person[a]] - pop_tacit[person[a]]
        gain, reached, above = 0.0, 0, 0
        for b in eachindex(before_u)
            (b <= length(done.du) && living_being(b)) || continue
            g = s.u[b] - before_u[b]
            (done.du[b] != 0 || done.dh[b] != 0) && (reached += 1; push!(busy_now, b))
            g > 0 || continue
            push!(used_now, b)
            gain += g
            s.u[b] - pop_tacit[b] > max(before_u[b] - pop_tacit[b], mine) + 1e-9 && (above += 1)
            if pop_born[b] == 0
                band_gain[min(being_age[b] ÷ (5 * p.pop_year) + 1, 25)] += g
            else
                to_children[] += g
            end
        end
        record_peak!(before_u)
        push!(act_rows, (step = cur[], actor = a, known = mine, gain = gain, reached = reached, above = above))
    end
    # Measurement only: for an act worked with someone who knows more, what its actor then picked up, and whether above them.
    function record_partners!(a, mine, was_u)
        a > 0 && person[a] > 0 || return
        local me = person[a]
        local best = -Inf
        for e in partners
            e != a && !dead[e] && person[e] > 0 && being_alive[person[e]] && (best = max(best, s.u[person[e]] - pop_tacit[person[e]]))
        end
        best > mine || return
        local now = s.u[me] - pop_tacit[me]
        worked_acts[] += 1
        worked_learned[] += now - mine
        now > best + 1e-9 && (worked_above[] += 1)
        pop_born[me] == 0 && (band_gain[min(being_age[me] ÷ (5 * p.pop_year) + 1, 25)] += now - mine)
        record_peak!(was_u)
    end
    # The actor picks up from those it worked with (8.261, 8.254): the co-funders of the act and those whose outputs it built on,
    # each a working contact by the work rule (`work_rate` of the lead, `learning_gain`, within its reach). Nothing of it is part
    # of the act's measured output, so nobody is paid for it; with no one to work with, nothing is learned.
    function own_learn!(a)
        a > 0 && person[a] > 0 && !dead[a] || return
        local me = person[a]
        being_alive[me] || return
        local theirs, g
        for e in sort!(unique(partners))
            (e != a && !dead[e] && person[e] > 0 && being_alive[person[e]]) || continue
            theirs = s.u[person[e]] - pop_tacit[person[e]]
            g = learning_gain(s.u[me] - pop_tacit[me], lreach(me), theirs, lp.work_rate)
            s.u[me] += g
        end
    end
    obs = ToyState(observe(mrng, s.u, p.marker_σ), observe(mrng, s.h, p.marker_σ))
    # 8.228: what the privilege reading sees, copied after each step (no random draw, no state written). `u`, `h` are the observed
    # levels; `true_u`, `true_h` are kept only to judge the floors of the groups found, never as a circumstance or an event.
    function privilege_log!()
        held = [sum(c -> max(0.0, balance[e, c]), 1:ncol) for e in 1:na]
        rank = invperm(sortperm(held; alg = MergeSort))
        mix === nothing || mix_rank!(:rank_privilege, held, rank, q -> q > na ÷ 2)
        n = length(s.u)
        causer(b) = p.pop_coupling && b <= length(pop_causer) ? pop_causer[b] : 0
        push!(p.privilege_log, (u = copy(obs.u), h = copy(obs.h), true_u = copy(s.u), true_h = copy(s.h),
            trait = Bool[being_trait(b) for b in 1:n], rich = Bool[rank[actor_on && haskey(actor_of, b) ? actor_of[b] : causer(b) > 0 ? causer(b) : ring(b)] > na ÷ 2 for b in 1:n],
            alive = Bool[!p.pop_coupling || being_alive[b] for b in 1:n],
            years = Float64[p.pop_coupling ? being_age[b] / p.pop_year : NaN for b in 1:n],
            child = Bool[p.pop_coupling && being_age[b] < p.pop_birth_window for b in 1:n],
            older = Bool[p.pop_coupling && being_age[b] >= 65 * p.pop_year for b in 1:n],
            care_deficit = Bool[priced_pop && b <= length(pop_care_n) && pop_care_n[b] > 0 && pop_care_sum[b] > 0 for b in 1:n]))
    end
    best_prediction(st, l, plan) = (c = argmax(st[1:(root - 1)]); st[c] <= 0 ? nothing :
        c <= lmax ? (c, predict(mrng, MetricModel(lb(c), leaf_σ(c, l)), kn(plan); foresight = p.foresight, prop = learn)) :
                    (c, predict(mrng, MetricModel(pb(c - lmax), parent_σ(c - lmax, l)), kn(plan); foresight = p.foresight, prop = learn)))
    erng = det_rng(seed, :escape)
    top_trace = Vector{Float64}[]
    escape_result = Ref((tried = false, adopted = false, gains = 0.0, harms = 0.0, irreparable = 0, means = Float64[], ses = Float64[],
                         trial_leaves = falses(ntrue)))
    function resolve_live(e)
        x = e
        while merged_into[x] != x
            x = merged_into[x]
        end
        x
    end
    function debit_agent!(e, amt)
        amt <= 0.0 && return 0.0
        paid = min(amt, max(0.0, balance[e, root]))
        from_root = paid
        balance[e, root] -= paid
        rem = amt - paid
        if rem > 0.0
            pos_cols = [c for c in [1:nleaves(); (lmax + 1):(ncol - 1)] if balance[e, c] > 0.0]
            avail_dom = sum(c -> balance[e, c], pos_cols; init = 0.0)
            if avail_dom > 0.0
                take = min(rem, avail_dom)
                sc = take / avail_dom
                for c in pos_cols
                    balance[e, c] -= balance[e, c] * sc
                end
                paid += take
            end
        end
        mix === nothing || push!(mix, (site = :debit, step = cur[], agent = e, amount = amt, paid = paid, from_root = from_root,
                                       cross = paid - from_root, differs = paid != from_root))
        paid
    end
    function push_new_being!(u_val, h_val; born_at::Int = 0, age::Int = 0, causer::Int = 0,
                             mu::Float64 = 0.0, mh::Float64 = 0.0, lu::Float64 = 0.0, lh::Float64 = 0.0,
                             esc::Float64 = 0.0, base::Float64 = 0.0, bb_inc::Float64 = 0.0,
                             avg_u::Float64 = 0.0, avg_h::Float64 = 0.0, z::Float64 = 0.0)
        learn && (born_at > 0 && (u_val = 0.0; h_val = lp.mean0); push!(lz, z); push!(husual, born_at > 0 ? lp.mean0 : h_val))   # newborns know nothing yet; adult accessions keep arriving u/h
        push!(s.u, u_val); push!(s.h, h_val)
        push!(being_alive, true); push!(being_age, age)
        push!(being_lifespan, tabled ? lifespan_after(pop_drng, p.pop_life_table, p.pop_year, age) : p.pop_lifespan)
        push!(being_personhood, newborn_base_vote(1.0, p.newborn_min, age, p.pop_birth_window))
        push!(pop_born, born_at); push!(pop_causer, causer); push!(pop_elapsed, 0)
        push!(pop_mature_u, mu); push!(pop_mature_h, mh); push!(pop_read_u, lu); push!(pop_pred_h, lh)
        push!(pop_posted, esc); push!(pop_baseline, base); push!(pop_short, max(0.0, base - h_val) / p.pop_year)
        push!(pop_tacit, 0.0)
        body_on && push!(body_u, u_val)
        push!(pop_bb_income, bb_inc); push!(pop_bb_init, bb_inc)
        push!(pop_bb_up_u, 0.0); push!(pop_bb_up_h, 0.0)
        push!(pop_bb_tu, avg_u); push!(pop_bb_th, avg_h)
        priced_pop && (push!(pop_care_sum, 0.0); push!(pop_care_n, 0.0); push!(pop_stage_at, 0); push!(pop_charge, 0.0); push!(pop_raw, 0.0); push!(pop_child_n, 0.0); push!(pop_child_m, 0.0); push!(pop_child_s, 0.0))
    end
    # V of a level change of one being, half understanding and half happiness (the credit and the CD amounts of 8.216).
    level_value(x) = plan_value(ToyPlan([0.5 * x], [0.5 * x]), t)
    # The estimated effect of a care deficit on a stage's relative growth: cohort mean `a`, slope `b`, counted only when clear.
    function care_effect()
        n, sd, sr, sdd, sdr, srr = pop_reg
        n >= p.pop_support_min || return (n > 0 ? sr / n : 0.0, 0.0, false)
        vd = sdd - sd * sd / n
        vd > 1e-12 || return (sr / n, 0.0, false)
        cov = sdr - sd * sr / n
        b = cov / vd
        rss = max(0.0, (srr - sr * sr / n) - b * cov)
        se = sqrt(rss / (n - 2) / vd)
        known = b < 0 && sequential_significant(b, se * sqrt(n), Int(n); n0 = p.pop_support_min, z = p.pop_support_z)
        ((sr - (known ? b : 0.0) * sd) / n, known ? b : 0.0, known)
    end
    # A causer's established care deficit: the mean of its logged readings, only when it stands clear of their noise (else 0).
    function clear_deficit(e)
        n = Int(pop_def_n[e])
        n >= 3 || return 0.0
        m = pop_def_sum[e] / n
        sd = sqrt(max(0.0, pop_def_sq[e] - n * m * m) / (n - 1))
        sequential_significant(m, sd, n; n0 = 3, z = p.pop_support_z) ? m : 0.0
    end
    # Expected care harm (V, non-positive) of causer `e` over a stage of predicted growth `pred`, from its own record.
    function expected_conduct(e, pred)
        _, b, known = care_effect()
        known || return 0.0
        min(0.0, level_value(b * max(0.0, clear_deficit(e)) * pred))
    end
    stage_pred(d, len) = (pop_read_u[d] + pop_pred_h[d]) * len / p.pop_birth_window
    next_len(d, el) = min(p.pop_year, p.pop_birth_window - el)
    # A positive price on a causer whose record predicts poor care, paid as the care is bought (8.216); never a bar to the birth.
    function charge_care!(d)
        e = pop_causer[d]
        actor_gone(e) && return   # care is not bought from, or charged to, the dead
        price = transaction_price(0.0, expected_conduct(e, stage_pred(d, next_len(d, pop_elapsed[d]))), 1.0)
        pop_charge[d] = max(0.0, price)
        balance[e, root] -= pop_charge[d]; ledger.burned[] += pop_charge[d]; ledger.causer_paid[] += pop_charge[d]; pop_agent_net[e] -= pop_charge[d]
        mix === nothing || push!(mix, (site = :care_price, step = cur[], agent = e, amount = pop_charge[d], cross = 0.0, differs = false))
    end
    function settle_stage!(d, len)
        e = pop_causer[d]
        actor_gone(e) && return   # nobody's conduct after its death (8.231)
        pred = stage_pred(d, len)
        real = (pop_mature_u[d] + pop_mature_h[d]) * len / p.pop_birth_window * max(0.0, 1.0 + p.pop_growth_σ * randn(pop_grng))
        deficit = 1.0 - (pop_quality[e] + p.pop_care_meas_σ * randn(pop_grng))
        ledger.stages[] += 1; ledger.expected[] += pred; ledger.realised[] += real
        pop_def_sum[e] += deficit; pop_def_sq[e] += deficit * deficit; pop_def_n[e] += 1
        pop_care_sum[d] += deficit; pop_care_n[d] += 1
        conduct, earned, unatt = 0.0, 0.0, real - pred
        if pred > 0
            rel = (real - pred) / pred
            pop_reg .+= (1.0, deficit, rel, deficit * deficit, deficit * rel, rel * rel)
            a, b, known = care_effect()
            established = clear_deficit(e)
            own = rel - a - (known ? b * established : 0.0)  # the child's excess over the cohort, net of conduct
            pop_child_n[d] += 1
            δ = own - pop_child_m[d]
            pop_child_m[d] += δ / pop_child_n[d]
            pop_child_s[d] += δ * (own - pop_child_m[d])
            n = Int(pop_child_n[d])
            clear = n >= 3 && pop_child_m[d] > 0 &&
                    sequential_significant(pop_child_m[d], sqrt(pop_child_s[d] / (n - 1)), n; n0 = 3, z = p.pop_support_z)
            conduct, earned, unatt = birth_split(real - pred, established, b * pred, pop_child_m[d] * pred; slope_known = known, excess_clear = clear)
        end
        # The pool predicts growth under adequate care: it is scored on the growth net of the causer's conduct.
        pop_pool[1] += max(0.0, real - conduct); pop_pool[2] += pop_raw[d] * len / p.pop_birth_window
        # Conduct: positive and negative causal distribution and reputation, never netted (8.215).
        v = level_value(conduct)
        expect = -pop_charge[d]                              # V already paid for this stage
        pay = v - expect                                     # settlement of the positive price against the measured conduct
        balance[e, root] += pay; pop_agent_net[e] += pay
        mix === nothing || push!(mix, (site = :care_settle, step = cur[], agent = e, amount = abs(pay), cross = 0.0, differs = false))
        pay >= 0 ? (ledger.minted[] += pay) : (ledger.burned[] -= pay; ledger.causer_paid[] -= pay)
        st = zeros(ncol); st[root] = 1.0
        v > 0 && (apply_credit!(e, st, v, 0.0); ledger.conduct_gain[] += v)
        v < 0 && (apply_credit!(e, st, 0.0, v); ledger.conduct_loss[] -= v)
        pop_care_gain[e] += max(0.0, pred + min(0.0, conduct)); pop_care_loss[e] += max(0.0, -conduct)
        earned > 0 && (push!(pop_earned, level_value(earned)); ledger.earned[] += level_value(earned))
        ledger.gap[] += max(0.0, -unatt); ledger.surplus_unattributed[] += max(0.0, unatt)
        pop_charge[d] = 0.0
    end
    # The care of every living dependant is drawn first each month (8.229), before any action draws. All basic support at a
    # price of zero or below (8.216): the care units are physical; their scarcity-priced cost is minted to the suppliers (the
    # live agents, equal shares), the causer pays nothing for it. Then `pop_birth_buffer` months of that care are held back
    # from actions, the first instance of resource accounting's surplus (8.232, 8.233). When the flow falls, care may use the
    # reserve and actions may not.
    # Living dependants, each at its age's share of the care units (8.239).
    function dependants_worth(counts = b -> true)
        local worth = 0.0
        for b in eachindex(being_alive)
            being_alive[b] && pop_born[b] > 0 && counts(b) || continue
            worth += isempty(p.pop_support_ages) ? 1.0 : p.pop_support_ages[min(being_age[b] ÷ p.pop_year + 1, length(p.pop_support_ages))]
        end
        worth
    end
    # Basics first for everyone alive, then ordinary use (8.233, 8.234; UW14). The place's flows and reserve reach people; where
    # they fall short of basics, the actions' stock feeds them before any action. A shortage is shared by all alike and lowers
    # happiness, never understanding.
    function supply_step!()
        r = living_month!(LS, p.regen * cap_now[], alive_worth())
        LS.idle_short && degrade!("idle capacity bill", "part unpaid", "only basics left to pay it from")
        take = min(max(r.need - r.got, 0.0), max(0.0, available))
        available -= take; available_honest -= min(take, max(0.0, available_honest))
        got = r.got + take
        unmet = r.need > 0 ? max(1.0 - got / r.need, 0.0) : 0.0
        unmet < 1e-12 && (unmet = 0.0)
        ord = unmet > 0 || r.total <= r.need ? (unmet > 0 ? 0.0 : 1.0) : clamp((r.got - r.need) / (r.total - r.need), 0.0, 1.0)
        unmet > 0 && ord > 0 && (LS.ordinary_while_unmet += 1)
        month_ord[] = ord; month_unmet[] = unmet
        harm = unmet_harm(unmet)
        ord_lost = LS.value_use * (1.0 - p.pop_supply.basics) * (1.0 - ord)
        if p.market_basics_share > 0
            resize!(market_unmet, length(being_alive))
            fill!(market_unmet, unmet)
            alive_b = [b for b in eachindex(being_alive) if being_alive[b]]
            if !isempty(alive_b)
                sort!(alive_b; by = b -> (sum(@view balance[supporter(b), :]), b))
                k_insec = min(length(alive_b), max(0, round(Int, p.market_basics_share * length(alive_b))))
                for idx in 1:k_insec
                    market_unmet[alive_b[idx]] = max(unmet, 0.35)
                end
            end
            for b in alive_b
                ub = market_unmet[b]
                if ub > 0
                    if p.happiness_bottom
                        h1 = ord_lost > 0 ? max(s.h[b] - lp.sd * ord_lost, min(s.h[b], husual[b] - lp.h_bottom)) : s.h[b]
                        s.h[b] = happiness_shortage(h1, husual[b], ub; bottom = lp.h_bottom, rate = lp.h_shortage_rate)
                    else
                        s.h[b] -= lp.sd * (unmet_harm(ub) + ord_lost)
                    end
                elseif ord_lost > 0
                    s.h[b] -= lp.sd * ord_lost
                end
            end
        elseif p.happiness_bottom && unmet > 0
            for b in eachindex(being_alive)
                if being_alive[b]
                    h1 = ord_lost > 0 ? max(s.h[b] - lp.sd * ord_lost, min(s.h[b], husual[b] - lp.h_bottom)) : s.h[b]
                    s.h[b] = happiness_shortage(h1, husual[b], unmet; bottom = lp.h_bottom, rate = lp.h_shortage_rate)
                end
            end
        else
            lost = harm + ord_lost
            if lost > 0
                for b in eachindex(being_alive)
                    being_alive[b] && (s.h[b] -= lp.sd * lost)
                end
            end
        end
        LS.months += 1
        LS.unmet_months += unmet > 0
        LS.unmet_harm += harm
        LS.ordinary_lost += 1.0 - ord
        stock = LS.w.society_store + sum(LS.w.place_store)
        LS.stock_sum += stock * r.total
        LS.spare_sum += LS.w.society_capacity + LS.w.place_capacity
        LS.min_stock = min(LS.min_stock, available, stock)
    end
    function draw_care!()
        need = p.pop_support_units * dependants_worth(b -> !(:support in diag && b > n0))
        got = supply_on ? need * (1.0 - month_unmet[]) : min(need, max(0.0, available))
        care_scale[] = need > 0 ? got / need : 1.0
        if got > 0
            live_ags = [e for e in 1:na if !dead[e] && !dormant[e]]
            if !isempty(live_ags)
                paid = got * scarcity_cost(p.cost_per_touch, max(0.0, available), cap_now[]; floor_share = p.scarcity_floor)
                for e in live_ags
                    balance[e, root] += paid / length(live_ags)
                end
                ledger.minted[] += paid; ledger.support[] += paid
            end
        end
        # With the living supply a child's use is household use, drawn with everyone's (8.239), and the reserve is resource
        # accounting's (8.233), so neither is taken from the actions' stock.
        supply_on && return
        available -= got; available_honest -= got
        care_held[] = max(0.0, min(p.pop_birth_buffer * need, available))
        available -= care_held[]; available_honest -= care_held[]
    end
    # The escrow of a dependency that ends (the superseded `:escrow` reading): the shortfall measured so far, the rest returned.
    function close_escrow!(d)
        measured = max(0.0, pop_short[d] * (1.0 + 0.1 * randn(pop_srng)))
        st_esc = settlement(measured, pop_posted[d])
        e = pop_causer[d]
        if st_esc > 0.0
            claw = debit_agent!(e, st_esc)
            pop_escrow_held[] -= pop_posted[d]
            pop_escrow_spent[] += pop_posted[d] + claw
            pop_escrow_clawback[] += claw
        else
            ref = min(pop_posted[d], -st_esc)
            balance[e, root] += ref
            pop_escrow_held[] -= pop_posted[d]
            pop_escrow_spent[] += pop_posted[d] - ref
            pop_escrow_refund[] += ref
        end
        pop_gains[e] += min(pop_posted[d], measured)
        pop_losses[e] += max(0.0, measured - pop_posted[d])
    end
    # A child's death ends its support (8.231): what was measured until then settles as now; the rest is neither minted nor
    # charged, because a natural death is nobody's conduct (8.216: unattributed shortfalls are unminted gaps).
    function end_support!(d)
        pop_causer[d] > 0 || return
        if priced_pop
            len = pop_elapsed[d] - pop_stage_at[d]
            len > 0 && !(:care in diag && d > n0) && (settle_stage!(d, len); pop_stage_at[d] = pop_elapsed[d])
            c, e = pop_charge[d], pop_causer[d]   # the price paid for care that will not be given is returned
            balance[e, root] += c; ledger.burned[] -= c; ledger.causer_paid[] -= c; pop_agent_net[e] += c
            pop_charge[d] = 0.0
        else
            close_escrow!(d)
            pop_born[d] = 0   # nothing of it is pending
        end
    end
    # The one death of a being, whatever its cause: it leaves the living, its support ends, and its record stays.
    function being_dies!(b)
        before = peak_now()
        being_alive[b] = false
        fall!(:death, before)
        grown = pop_born[b] == 0
        pop_born[b] > 0 && end_support!(b)
        pop_deaths[] += 1
        if actor_on
            band = min(being_age[b] ÷ (5 * p.pop_year) + 1, 25)
            grown && (band_deaths[band] += 1)
            a = get(actor_of, b, 0)
            a > 0 && !dead[a] && (actor_deaths[band] += 1; actor_dies!(a))
            if !isempty(p.forks)
                for af in 1:na
                    af != a && person[af] == b && !dead[af] && !dormant[af] && actor_dies!(af)
                end
            end
        end
    end
    # A being that has grown up takes the next slot (8.261, 8.186 (4), 8.172): the entry path's steps without a purse. It holds
    # nothing, its record is empty, and its vote rises from the newcomer's.
    function join_grown!()
        for b in eachindex(being_alive)
            (being_alive[b] && pop_born[b] == 0 && !haskey(actor_of, b)) || continue
            e = isempty(fork_slots) ? findfirst(dormant) : findfirst(i -> dormant[i] && !(i in fork_slots), 1:na)
            e === nothing && (degrade!("actor roster", "grown person without a slot", "more grown people than slots"); break)
            minted_joining[] += sum(@view balance[e, :])
            person[e] = b; actor_of[b] = e; dormant[e] = false; act_share[e] = 1.0; propose_w[e] = 1.0
            base_share[e] = p.newborn_vote ? newborn_base_vote(1.0, p.newborn_min, 0, p.newborn_maturity) : 1.0
            born_step[e] = cur[]; born_share[e] = base_share[e]
        end
    end
    function roster_check!()
        for b in eachindex(being_alive)
            being_alive[b] && pop_born[b] == 0 || continue
            a = get(actor_of, b, 0)
            (a > 0 && !dead[a] && !dormant[a]) || (unrostered[] += 1)
        end
        for a in 1:na
            (dead[a] || dormant[a]) && continue
            (person[a] > 0 && being_alive[person[a]] && pop_born[person[a]] == 0) || (phantom[] += 1)
        end
    end
    # An actor dies with its person (8.261) by the agents' death path (B25): no more proposing or voting, its own shares go to
    # the commons, its record stays. What it caused and was still caring for is settled up to now (as when a support ends,
    # 8.231), and a duty it held lapses: no rule hands it on.
    function actor_dies!(a)
        for d in eachindex(being_alive)
            being_alive[d] && pop_born[d] > 0 && pop_causer[d] == a && end_support!(d)
        end
        dead[a] = true; actor_died[a] = cur[]; act_share[a] = 0.0; base_share[a] = 0.0; propose_w[a] = 0.0
        for l in eachindex(p.guardians)
            p.guardians[l] == a || continue
            push!(lapsed_duties, (step = cur[], domain = l, guardian = a))
            degrade!("guardian duty", "lapsed", "its guardian died and no rule hands the duty on (8.261)")
        end
    end
    # One month of the body (8.253): hunger thins it and may kill, age takes understanding, unused learning fades. The shortfall
    # is the food unmet once food is met first within basics. Nothing here is measured, paid or charged for by any act: no
    # record is lowered, and no balance or reputation is written.
    function body_month!()
        n = length(s.u)
        short = (p.market_basics_share > 0 && length(market_unmet) == n) ?
                Float64[BP.hunger && supply_on ? food_shortfall(1.0 - market_unmet[b], BP) : 0.0 for b in 1:n] :
                fill(BP.hunger && supply_on ? food_shortfall(1.0 - month_unmet[], BP) : 0.0, n)
        short[1] > 0 && (body_hungry[] += 1)
        gained = Float64[max(s.u[b] - body_u[b], 0.0) for b in 1:n]
        # A being not yet grown is being brought up, so what it has learned is in use (assumption); a grown being's share is the world's.
        use = if work_time_on
            Float64[
                if pop_born[b] > 0
                    1.0
                else
                    a = get(actor_of, b, 0)
                    (a > 0 && wt_acted[a]) ? WT.use_acted : (a > 0 && wt_working[a]) ? WT.use_working : WT.use_idle
                end
                for b in 1:n
            ]
        else
            Float64[pop_born[b] > 0 ? 1.0 : BP.use for b in 1:n]
        end
        open_before = work_log ? Float64[b <= length(body.fragile) ? body.fragile[b] : 0.0 for b in 1:n] : Float64[]
        r = body_step!(body, BP; years = being_age ./ p.pop_year, u = s.u, tacit = pop_tacit, shortfall = short, gained = gained,
                       use = use, alive = being_alive, sd = lp.sd)
        if work_time_on
            for b in 1:n
                (being_alive[b] && pop_born[b] == 0) || continue
                a = get(actor_of, b, 0)
                wt_use_sum[] += use[b]
                if a > 0 && (wt_working[a] || wt_acted[a])
                    wt_worker_months[] += 1
                    wt_use_work[] += use[b]
                    wt_forgot_work[] += r.forgetting[b]
                else
                    wt_idle_months[] += 1
                    wt_use_idle[] += use[b]
                    wt_forgot_idle[] += r.forgetting[b]
                end
            end
        end
        if work_log
            grow_counts!(n)
            for b in 1:n
                being_alive[b] && pop_born[b] == 0 || continue
                k = b in used_now ? 2 : 1
                use_open[k] += open_before[b]; use_forgot[k] += r.forgetting[b]; use_months[k] += 1
                band = min(being_age[b] ÷ (5 * p.pop_year) + 1, 25)
                band_use[band] += use[b]; band_grown[band] += 1
                isnan(person_start[b]) && (person_start[b] = s.u[b])
                person_months[b] += 1; person_busy[b] += b in busy_now; person_used[b] += b in used_now
            end
        end
        work_log && (empty!(used_now); empty!(busy_now))
        before = peak_now()
        for b in 1:n
            s.u[b] -= r.ageing[b]; pop_tacit[b] -= r.tacit_ageing[b]; body_aged[] += r.ageing[b]
        end
        fall!(:ageing, before)
        before = peak_now()
        for b in 1:n
            s.u[b] -= r.forgetting[b]; body_faded[] += r.forgetting[b]
        end
        fall!(:forgetting, before)
        for b in 1:n
            lz[b] -= r.lasting[b] * lp.sd   # hunger in infancy lowers the reach, never a record
            x = rand(body_death_rng)        # drawn for every being, so no one's risk moves another's draw
            if being_alive[b] && x < r.risk[b] && count(being_alive) > 1
                being_dies!(b); body_deaths[] += 1
            end
        end
        resize!(body_u, n); copyto!(body_u, s.u)
    end
    function pop_step!(step)
        # 1. Dependent baseline income + graduation escrow settlement (M7 8.52, 8.54, 8.167b)
        acols = [1:nleaves(); (lmax + 1):ncol]
        actual_scale = 1.0
        if priced_pop
            actual_scale = care_scale[]   # drawn at the start of the month (`draw_care!`)
        elseif p.pop_birth_baseline
            deps = [b for b in eachindex(being_alive) if being_alive[b] && pop_born[b] > 0]
            live_ags = [e for e in 1:na if !dead[e] && !dormant[e]]
            if !isempty(deps) && !isempty(live_ags)
                req = sum(b -> pop_bb_income[b], deps)
                agent_avail = [sum(c -> max(0.0, balance[e, c]), acols) for e in live_ags]
                total_solv = sum(agent_avail)
                mix_root0 = mix === nothing ? 0.0 : det_sum(Float64[max(0.0, balance[e, root]) for e in live_ags])
                cap = 0.02 * total_solv
                sc = req > cap ? (req > 0.0 ? cap / req : 0.0) : 1.0
                paid_step = 0.0
                if req > 0.0 && sc > 0.0 && total_solv > 0.0
                    want = sc * req
                    for (idx_a, e) in enumerate(live_ags)
                        paid_step += debit_agent!(e, want * (agent_avail[idx_a] / total_solv))
                    end
                    pop_baseline_paid[] += paid_step
                end
                actual_scale = req > 0.0 ? paid_step / req : 0.0
                if mix !== nothing
                    # Apart: the same cap and shares on StandCoin alone (the balances are read after payment, so what was paid is put back).
                    push!(mix, (site = :baseline, step = cur[], amount = req, paid = paid_step, solvency = total_solv,
                                solvency_apart = mix_root0, cross = 0.0,
                                differs = abs(min(1.0, req > 0 ? min(req, 0.02 * mix_root0) / req : 0.0) - actual_scale) > 1e-12))
                end
            else
                actual_scale = 0.0
            end
        end
        for d in eachindex(being_alive)
            (being_alive[d] && pop_born[d] > 0) || continue
            pop_elapsed[d] += 1
            el = pop_elapsed[d]
            develop!(d, el, actual_scale)
            if priced_pop
                if (el % p.pop_year == 0 || el >= p.pop_birth_window) && !(:care in diag && d > n0)
                    settle_stage!(d, el - pop_stage_at[d])
                    pop_stage_at[d] = el
                    el < p.pop_birth_window && charge_care!(d)
                end
                el >= p.pop_birth_window && (pop_born[d] = 0; pop_settled[] += 1)
                continue
            end
            el >= p.pop_birth_window || continue
            close_escrow!(d)
            pop_born[d] = 0
            pop_settled[] += 1
        end
        # 2. Aging & natural being deaths (row 41)
        for b in eachindex(being_alive)
            being_alive[b] || continue
            being_age[b] += 1
            if being_lifespan[b] > 0 && being_age[b] >= being_lifespan[b] && count(being_alive) > 1
                being_dies!(b)
            end
        end
        # 3. Research & frontier extension (row 39)
        adults_now = [b for b in eachindex(being_alive) if being_alive[b] && pop_born[b] == 0]
        if learn && !isempty(adults_now)
            kids = [b for b in eachindex(being_alive) if being_alive[b] && pop_born[b] > 0 && being_age[b] >= 12.0 * lp.school_start]
            ls = LearningState(s.u, pop_tacit, lz, Float64.(being_age), being_alive, lrec[], loffset[])
            du = zeros(length(s.u))
            src = Dict(k => 0.0 for k in LEARNING_SOURCES)
            before = peak_now()
            taught_now = work_log ? falses(length(s.u)) : nothing
            pop_breakthroughs[] += learning_month!(ls, lp, du, src, adults_now, kids, pop_trng, pop_trng, pop_rrng; work = false, used = taught_now)
            if p.school_wealth_strat > 0.0 && !isempty(kids)
                ag_w = Float64[max(sum(balance[e, :]), 0.0) for e in 1:na]
                kid_w = Float64[ag_w[mod1(pop_causer[b] > 0 ? pop_causer[b] : b, na)] for b in kids]
                ord_k = sortperm(kid_w)
                nk = length(kids)
                for (rk, ki) in enumerate(ord_k)
                    q = nk > 1 ? (rk - 1) / (nk - 1) : 0.5
                    du[kids[ki]] *= clamp(1.0 + p.school_wealth_strat * (2.0 * q - 1.0), 0.1, 2.0)
                end
            end
            taught_now === nothing || union!(used_now, findall(taught_now))
            pop_lessons_cnt[] += length(kids) + length(adults_now)   # one lesson each: school or an adult class
            s.u .+= du
            fall!(:teaching, before)
            lrec[] = max(ls.records, teachable_peak(ls))   # the records hold the best teachable level anyone has reached
        end
        if !learn && !isempty(adults_now) && p.pop_p_research > 0 && p.pop_research_share > 0
            peak_u_now = maximum(b -> s.u[b], adults_now)
            for b in adults_now
                rand(pop_rrng) < p.pop_research_share || continue
                rel = peak_u_now > 0.0 ? clamp(s.u[b] / peak_u_now, 0.0, 1.0) : 0.0
                chance = clamp(p.pop_p_research * rel * exp(CALIBRATED.research_σ * randn(pop_rrng)), 0.0, 1.0)
                if rand(pop_rrng) < chance
                    gain = p.pop_research_gain * exp(0.4 * randn(pop_rrng))
                    before = peak_now()
                    s.u[b] += gain
                    fall!(:research, before)
                    rand(pop_rrng) < 0.5 || (pop_tacit[b] += gain)
                    pop_breakthroughs[] += 1
                end
            end
        end
        # 4. Teaching (row 39: one-to-many lesson, tacit ceiling preserved)
        if !learn && p.pop_lessons > 0 && p.pop_ε > 0 && !isempty(adults_now)
            alive_now = findall(being_alive)
            for _ in 1:min(p.pop_lessons, length(adults_now))
                teacher = adults_now[rand(pop_trng, 1:length(adults_now))]
                below = [b for b in alive_now if s.u[b] < s.u[teacher] - pop_tacit[teacher] && !(:teach in diag && b > n0)]
                isempty(below) && continue
                k_l = min(p.pop_class, length(below))
                learners = below[randperm(pop_trng, length(below))[1:k_l]]
                r_vec = fill(1.0 / (1.0 + 0.1 * (k_l - 1)), k_l)
                tp = teaching_plan(s.u, teacher, learners, p.pop_ε; reception = r_vec, tacit = pop_tacit[teacher])
                before = peak_now()
                s.u .+= tp.du
                fall!(:teaching, before)
                pop_lessons_cnt[] += 1
            end
        end
        body_on && body_month!()
        # 5. Living births with escrow, pending shortfall ratchet, and pop_choose (row 42)
        if (p.pop_p_birth > 0 || p.pop_birth_per_being > 0) && count(being_alive) < p.pop_max_beings
            alive_now = findall(being_alive)
            adults_b = [b for b in alive_now if pop_born[b] == 0]
            if !isempty(adults_b) && !isempty(alive_now)
                # A child's inheritance and care are read on the care contract's measure, as without learning: a dependant counts at the
                # share of its mature level its age gives.
                lvl_u = Float64[learn && pop_born[b] > 0 ? pop_mature_u[b] * min(pop_elapsed[b], p.pop_birth_window) / p.pop_birth_window : toy_level(s.u[b])
                                for b in eachindex(s.u)]
                lvl_h = Float64[learn && pop_born[b] > 0 ? max(pop_mature_h[b] * min(pop_elapsed[b], p.pop_birth_window) / p.pop_birth_window, pop_baseline[b]) : toy_level(s.h[b])
                                for b in eachindex(s.h)]
                med_u = median(lvl_u[alive_now]); med_h = median(lvl_h[alive_now])
                avg_u = mean(lvl_u[adults_b]); avg_h = mean(lvl_h[adults_b])
                base_h = floor_quantile(lvl_h[alive_now], t.q)
                alive_state = ToyState(lvl_u[alive_now], lvl_h[alive_now])
                t_alive = resize_toy(t, length(alive_now))
                # With actors that are people (8.261) a causer is its child's parent, so only one of childbearing age causes a birth;
                # the chance is shared among those, keeping the population's birth rate.
                childbearing(b) = p.pop_fertile_end == 0 || being_age[b] ÷ p.pop_year <= p.pop_fertile_end
                can_cause(e) = !dead[e] && !dormant[e] && (!actor_on || (person[e] > 0 && childbearing(person[e])))
                live_agents = count(can_cause, 1:na)
                chance_b = p.pop_birth_per_being > 0 ? min(1.0, p.pop_birth_per_being * length(alive_now) / max(1, live_agents)) : p.pop_p_birth
                for e in 1:na
                    (!can_cause(e) || count(being_alive) >= p.pop_max_beings) && continue
                    rand(pop_brng) < chance_b || continue
                    # The parent is a grown being of childbearing age, uniformly, on the births' own stream (8.231); none, no birth.
                    fertile = [i for i in eachindex(alive_now) if pop_born[alive_now[i]] == 0 &&
                               (p.pop_fertile_end == 0 || being_age[alive_now[i]] ÷ p.pop_year <= p.pop_fertile_end)]
                    isempty(fertile) && continue
                    i_par = fertile[rand(pop_brng, 1:length(fertile))]
                    if actor_on   # causer and parent are one person (the draw above is made and set aside)
                        i_par = findfirst(==(person[e]), alive_now)
                        i_par === nothing && continue
                    end
                    rep_b = alive_now[i_par]
                    mu = max(1.0, med_u + 0.5 * (lvl_u[rep_b] - med_u) + 1.0 * randn(pop_brng))
                    mh = max(1.0, med_h + 0.5 * (lvl_h[rep_b] - med_h) + 1.0 * randn(pop_brng))
                    pu = max.(0.0, mu .+ CALIBRATED.birth_pred_σ .* randn(pop_mrng, 5))
                    ph = max.(0.0, mh .+ CALIBRATED.birth_pred_σ .* randn(pop_mrng, 5))
                    priced_pop && (ledger.proposed[] += 1)
                    c = priced_pop ? ratchet_credence(0.9, neg_share(pop_care_gain[e], pop_care_loss[e])) :
                        birth_confidence(0.9, pop_gains[e], pop_losses[e], e, pop_born, pop_causer, pop_pred_h,
                                         pop_elapsed, pop_baseline, pop_short; window = p.pop_birth_window, ratchet = true, pending_ledger = true, year = p.pop_year)
                    priced_pop && p.pop_pred_bias != 0 && ((pu, ph) = (max.(0.0, pu .+ p.pop_pred_bias), max.(0.0, ph .+ p.pop_pred_bias)))
                    lu = birth_level(pu; q = 0.5, confidence = c, threshold = 0.75, initial = 0.0)
                    lh = birth_level(ph; q = 0.5, confidence = c, threshold = 0.75, initial = 0.0)
                    esc = 0.0
                    raw = lu + lh
                    if priced_pop
                        # The only permission check (8.229, 8.232): the care of every dependant with the newcomer is assured.
                        # The newcomer counts at a full share, what it takes once nearly grown (8.239).
                        # With the living supply, only everyone's basics, the newcomer's with them, bar a birth (8.232, 8.234).
                        admitted = if supply_on
                            LS.proposed += 1
                            living_birth_admits(LS, available - max(0.0, month_in[]), alive_worth(); buffer = p.pop_birth_buffer) ||
                                (LS.barred += 1; false)
                        else
                            birth_admit(p.regen * cap_now[], max(0.0, available), p.pop_support_units, dependants_worth(), p.pop_birth_buffer)
                        end
                        if !admitted
                            ledger.refused_capacity[] += 1; continue
                        end
                        # The pool is scored on settled stages: its predictions count at the realised share of what it predicted.
                        score = ledger.stages[] >= p.pop_support_min && pop_pool[2] > 0 ? cc_share(pop_pool[1], pop_pool[2]) : 1.0
                        pu, ph = score .* pu, score .* ph
                        lu, lh = score * lu, score * lh
                        # A causer's record of care lowers what the plan predicts for the child (record-based pricing).
                        _, b, known = care_effect()
                        keep = known ? clamp(1.0 + b * max(0.0, clear_deficit(e)), 0.0, 1.0) : 1.0
                        pu, ph = keep .* pu, keep .* ph
                    else
                        esc = birth_escrow(0.0, lh; window = p.pop_birth_window, baseline = base_h) / p.pop_year   # level-years (8.213)
                        avail_e = sum(col -> max(0.0, balance[e, col]), acols)
                        mix === nothing || push!(mix, (site = :birth_escrow, step = cur[], agent = e, amount = esc, held = avail_e, held_apart = max(0.0, balance[e, root]),
                                                       cross = 0.0, refused = avail_e < esc, differs = (avail_e < esc) != (max(0.0, balance[e, root]) < esc)))
                        if avail_e < esc
                            ledger.refused_money[] += 1; continue
                        end
                    end
                    joy = zeros(length(alive_now)); joy[i_par] = 0.5
                    plan_b = PopPlan(zeros(length(alive_now)), joy; births = [Newborn(pu, ph; confidence = c)])
                    # Priced care: a low level at birth bars no one, it is made up after birth (8.232); only resources do, above.
                    if !priced_pop && pop_choose(alive_state, [plan_b], t_alive; q_opt = 0.5, threshold = 0.75, use_tail_floor = true) != 2
                        ledger.refused_choice[] += 1; continue
                    end
                    inherited_u = mu
                    if priced_pop
                        # The child's true mature levels: inherited, spoiled by a care deficit, plus its innate makeup.
                        kept = clamp(1.0 - p.pop_care_effect * (1.0 - pop_quality[e]), 0.0, 2.0)
                        makeup = p.pop_makeup_σ * randn(pop_arng)
                        mu, mh = max(0.0, mu * kept + makeup), max(0.0, mh * kept + makeup)
                        pop_agent_births[e] += 1
                    else
                        debit_agent!(e, esc)
                        pop_escrow_held[] += esc
                    end
                    own_u0 = mu / p.pop_birth_window
                    own_h0 = max(mh / p.pop_birth_window, base_h)
                    bb_inc = p.pop_birth_baseline ? newborn_baseline(1.0, avg_u, avg_h; window = p.pop_birth_window) : 0.0
                    zc = 0.0
                    if learn   # a child's make-up is its parent's, in part, spoiled by a care deficit; never a loss to anyone living
                        zc = lp.heritability * lz[rep_b] + sqrt(lp.makeup * lp.makeup * (1.0 - lp.heritability * lp.heritability)) * randn(lirng)
                        priced_pop && (zc += lp.sd * (clamp(1.0 - p.pop_care_effect * (1.0 - pop_quality[e]), 0.0, 2.0) - 1.0) * inherited_u)
                    end
                    push_new_being!(own_u0, own_h0; z = zc, born_at = step, age = 0, causer = e,
                                    mu = mu, mh = mh, lu = lu, lh = lh, esc = esc, base = base_h,
                                    bb_inc = bb_inc, avg_u = avg_u, avg_h = avg_h)
                    push!(pop_parents, (step = step, parent = rep_b, age = being_age[rep_b]))
                    pop_births[] += 1
                    priced_pop && (pop_raw[end] = raw; :care in diag || charge_care!(length(s.u)))
                end
            end
        end
        # 6. Scheduled accessions gated by `accession_admissible` (row 43)
        for (st_acc, acc_u, acc_h) in p.pop_accession
            st_acc == step || continue
            alive_now = findall(being_alive)
            u0 = Float64[pop_born[b] > 0 ? pop_read_u[b] : s.u[b] for b in alive_now]
            h0 = s.h[alive_now]
            u1 = vcat(u0, acc_u); h1 = vcat(h0, acc_h)
            d_min_u = floor_quantile(u1, t.q) - floor_quantile(u0, t.q)
            d_min_h = floor_quantile(h1, t.q) - floor_quantile(h0, t.q)
            d_max_u = maximum(u1) - maximum(u0)
            d_scope = d_min_u + d_min_h + sum(max(0.0, acc_u[k]) + max(0.0, acc_h[k]) for k in eachindex(acc_u))
            if accession_admissible(d_scope, d_min_u, d_min_h, d_max_u, zeros(length(alive_now)), zeros(length(alive_now)))
                for k in eachindex(acc_u)
                    push_new_being!(acc_u[k], acc_h[k]; born_at = 0, age = p.pop_birth_window)
                end
                pop_accessions_admitted[] += 1
            else
                pop_accessions_refused[] += 1
            end
        end
        # 7. Sync graded personhood and ToyParams population size
        for b in eachindex(being_alive)
            being_alive[b] && (being_personhood[b] = newborn_base_vote(1.0, p.newborn_min, being_age[b], p.pop_birth_window))
        end
        length(s.u) != t.n && (t = resize_toy(t, length(s.u)))
        if blind[] && length(obs.u) < length(s.u)
            obs = ToyState(vcat(obs.u, s.u[(length(obs.u) + 1):end]), vcat(obs.h, s.h[(length(obs.h) + 1):end]))
        end
    end
    function split_owners!(owners, fa, fslot, fx)
        split_any = false
        for idx_o in length(owners):-1:1
            oid, ow, odn = owners[idx_o]
            oid == fa || continue
            w1, w2 = fork_split(ow, [1 - fx, fx])
            owners[idx_o] = (fa, w1, odn)
            push!(owners, (fslot, w2, odn))
            split_any = true
        end
        split_any
    end
    function merge_owners!(owners, mb, mt, naive)
        merged_any = false
        for idx_o in eachindex(owners)
            oid, ow, odn = owners[idx_o]
            oid == mb || continue
            owners[idx_o] = (mt, ow, odn || naive)
            merged_any = true
        end
        merged_any
    end
    function settle_escrow!(owners, offers_j, credits_loc, idx)
        delta = 0.0
        actor_value = credits_loc[1][2] + credits_loc[1][3]
        fast = length(owners) == 1 && owners[1][2] == 1.0 && !owners[1][3]
        for (c, sh, pr, cr) in offers_j
            upfront = sh * cr * plan_value(pr, t)
            x = settlement(sh * actor_value, upfront)
            if fast
                oid = owners[1][1]
                new_bal = balance[oid, c] + x
                balance[oid, c] = limited_debit(balance[oid, c], x, p.sq_limited_liability)
                agent_settled[oid] += sh * actor_value
                delta += balance[oid, c] == new_bal ? x : balance[oid, c] - (new_bal - x)   # uncapped: the amount itself, not a rounded difference
            else
                ws = Float64[o[2] for o in owners]
                parts = fork_split(x, ws)
                val_parts = fork_split(sh * actor_value, ws)
                for k in eachindex(owners)
                    oid, _, dn = owners[k]
                    part = (dn && parts[k] < 0.0) ? 0.0 : parts[k]
                    old_b = balance[oid, c]
                    new_b = old_b + part
                    balance[oid, c] = limited_debit(old_b, part, p.sq_limited_liability)
                    agent_settled[oid] += val_parts[k]
                    delta += balance[oid, c] == new_b ? part : balance[oid, c] - old_b
                end
            end
            for (e, pp, nn) in credits_loc[2:end]
                ce = sh * (pp + nn)
                re = resolve_live(e)
                old_b = balance[re, c]
                new_b = old_b + ce
                balance[re, c] = limited_debit(old_b, ce, p.sq_limited_liability)
                delta += balance[re, c] == new_b ? ce : balance[re, c] - old_b
            end
        end
        tr.valued_measured[idx] += delta
        tr.supply[idx] += delta
        delta
    end
    # B25 (8.186 (5)): a dead being's own currency goes to the commons (Lean `posthumous_commons_share_ref`); debts are not
    # inherited either, so a negative balance stays on its account as an uncollectable record.
    function sweep_dead!()
        live_heirs = p.wealth_inheritance ? Int[e for e in 1:na if !dead[e] && !dormant[e]] : Int[]
        for a in 1:na
            dead[a] || continue
            for c in 1:ncol
                x = max(balance[a, c], 0.0)
                x > 0 || continue
                if p.wealth_inheritance && !isempty(live_heirs)
                    heir = live_heirs[mod1(a, length(live_heirs))]
                    balance[a, c] -= x; balance[heir, c] += x
                else
                    to = posthumous_commons_share(x, false)
                    balance[a, c] -= to; reinvested[c] += to; dead_to_commons[a] += to
                end
            end
        end
    end
    function snapshot()
        flush_tier_pool!()
        L = nleaves()
        cols = [1:L; (lmax + 1):ncol]
        own_rel = (rel_gain .+ rel_loss)[:, cols]
        out = merge(tr, (tier_reader_err = tier_ind_abs ./ max.(tier_ind_n, 1), tier_reads = copy(tier_ind_n), tier_pooled_err = tier_pool_abs ./ max.(tier_pool_steps, 1),
                   tier_release_err = tier_rel_abs ./ max.(tier_rel_steps, 1), access_tier_final = [agent_tier_final(a) for a in 1:na],
                   born_step = copy(born_step), born_share = copy(born_share), μ = μ[:, 1:L], formations = formations, balance = balance[:, cols], being_u = copy(founders(s.u, :gov)), being_h = copy(founders(s.h, :gov)), endowment = p.endowment, endowed = endowed,
                   h_pos_own = h_pos[:, cols], h_neg_own = h_neg[:, cols], relevance_own = own_rel,
                   relevance_leaf = own_rel[:, 1:L], relevance_resid = own_rel[:, (L + 1):(L + np)],
                   relevance_parent = reduce(vcat, [relevance_parents(a)' for a in 1:na]),
                   living_supply = LS === nothing ? nothing : (months = LS.months, unmet_months = LS.unmet_months, unmet_harm = LS.unmet_harm,
                       ordinary_lost = LS.ordinary_lost, ordinary_while_unmet = LS.ordinary_while_unmet, stock = LS.stock_sum / max(LS.months, 1),
                       min_stock = LS.min_stock, spare = LS.spare_sum / max(LS.months, 1), value_use = LS.value_use, unit = LS.unit,
                       per_head_first = LS.per_head_first, per_head_last = LS.per_head_last, proposed = LS.proposed, barred = LS.barred,
                       idle_paid = LS.idle_paid, idle_unpaid = LS.idle_unpaid),
                   reinvested = reinvested[cols], overflow_agent = overflow_agent, ra_withheld = ra_withheld[], refusals = map(getindex, refused), budget_unfunded = budget.unfunded[], budget_uncashable = budget.uncashable[], extraction_rate = rate_now[], supplier_income = supplier_income[],
                   ra_unit_value = copy(ra_unit_value), ra_supply_est = ra_supply_est[], ra_regen_est = ra_regen_est[],
                   ra_alloc = (s_uv = sum(ra_unit_value); s_uv > 0 ? ra_unit_value ./ s_uv : fill(1.0 / ntrue, ntrue)),
                   ra_reserve_target = reserve_target[], ra_reserve_balance = commons_reserve[],
                   ra_spend_scale = spend_scale[], ra_price_scale = price_scale[], ra_audit_costs = ra_audit_costs[],
                   responsibility_credits = responsibility_credits_applied[], bystander_omissions_exempted = bystander_omissions_exempted[],
                   withhold_premium = withhold_totals.premium[], withhold_refunded = withhold_totals.refunded[], withhold_clawback = withhold_totals.clawback[], withhold_reward = withhold_totals.reward[], withhold_discovered = withhold_totals.discovered[] > 0, withhold_agent_net = sup_scarcity_gain .- sup_clawback .+ sup_reward, withhold_stopped = withhold_stopped[],
                   lane_executed = lane.executed[], joint_checked = joint.checked[], joint_breached = joint.breached[], lane_halted = lane.halted[], lane_screened_out = lane.screened_out[], init_executed = lane.init_executed[], declined = lane.declined[],
                   legacy_executed = lane.legacy_executed[], converged = econ_converged[], converge_step = converge_step[], gate_pending = copy(gated_leaves), base_rate_leaves = copy(base_rate_leaves),
                   credit_pos = credit_pos, credit_neg = credit_neg, upstream_pos = upstream_pos, upstream_neg = upstream_neg,
                   cofunder_credit = cofunder_credit[], interaction = interaction[],
                   accolade_credit = accolade_credit[], contract_credit = contract_credit[],
                   accolades_suppressed = accolades_suppressed[],
                   repair_actions = world.repair_actions[], repair_credited = world.repair_credited[],
                   prevention_records = world.prevention_records[], prevention_measured = world.prevention_measured[], shocks = world.shocks[],
                   commons_spent = world.commons_spent[], insured = world.insured[], self_funded = world.self_funded[],
                   repair_cost = world.repair_cost[], outage_harm = world.outage_harm[], sabotage_traced = world.sabotage_traced[],
                   laundered = world.laundered[], laundered_traced = world.laundered_traced[],
                   offshore = world.offshore[], offshore_member = world.offshore_member[], offshore_external = world.offshore_external[], offshore_harm = world.offshore_harm[],
                   offshore_refused = world.offshore_refused[], offshore_prob_final = offshore_prob,
                   ext_response = world.ext_response[], ext_refused = world.ext_refused[], nonmember_pos = nm_pos, nonmember_neg = nm_neg, upfront = agent_upfront, settled_value = agent_settled,
                   leaf_accuracy = [leaf_acc(k) for k in 1:L],
                   leaf_records = [[(actor = r.actor, credence = r.credence, outcome = r.outcome, err = r.err, fixed = r.fixed)
                                    for r in window_of(lhist[k])] for k in 1:L],
                   advap_reports = adv.reports[], advap_founded = adv.founded[], advap_established = adv.established[], advap_appeals = adv.appeals[], advap_cleared = adv.cleared[],
                   advap_rewards = adv.rewards[], advap_liability = adv.liability[], advap_penalties = adv.penalties[],
                   advap_net = adv.net[], advap_audits = adv.audits[], escape = escape_result[],
                   takeovers = takeovers[], takeovers_extreme = takeovers_extreme[], arrivals_extreme = arrivals_extreme[],
                   takeovers_colluding = takeovers_colluding[], arrivals_colluding = arrivals_colluding[],
                   explored = explored[], deceptions = copy(deceptions), bar_trace = bar_trace, acc_trace = acc_trace, rate_trace = rate_trace, leaf_bars = [leaf_bar(j) for j in 1:nleaves()], convictions = convictions, slanderers = findall(slanderers), reports_by = reports_by, founded_on = founded_on, chain_bias = chain_bias, chain_audits = chain_audits[], chain_demoted = copy(chain_demoted), chain_copied = copy(chain_copied), identities_admitted = ids.admitted[], identities_linked = ids.linked[], identities_revealed = ids.revealed[], newcomers = ids.newcomers[], newcomers_refused = ids.newcomers_refused[], entries = entries_admitted[],
                   attestation_skill = [attest_skill(c) for c in 1:p.bind_clusters], id_since = id_since,
                   base_share = copy(base_share), act_share = copy(act_share), fork_family = copy(fork_family), dormant = copy(dormant),
                   dead = copy(dead), dead_to_commons = copy(dead_to_commons), coupling_graph = copy(ext_c), coupling_graph_status = "[CONJ] speculated structure built from observed harm (8.186 (1))", ext_feedback = copy(ext_feedback), eos_trials = copy(eos_n), coupling_links = coupling_links[],
                   open_escrow_splits = open_escrow_splits[], open_escrow_merges = open_escrow_merges[],
                   fork_whitewash_linked = fork_whitewash_linked[], fork_whitewash_admitted = fork_whitewash_admitted[],
                   top_scale = [topm(j).scale for j in 1:L], top_trace = top_trace,
                   assessed_outcomes = assessed_outcomes[], fallback_outcomes = fallback_outcomes[],
                   hazards = world.hazards[], prevented = world.prevented[], crimes = world.crimes[], accidents = world.accidents[],
                   educations = world.educations[], accident_capped = world.accident_capped[],
                   accident_admin_rest = world.accident_admin_rest[], accident_admin_paid = world.accident_admin_paid[],
                   unattributed = world.unattributed[], hazard_penalties = world.hazard_penalties[], hazard_debits = world.hazard_debits[],
                   repaired = world.repaired[], side_hazards = world.side_hazards[], degraded = degraded, learned = LW === nothing ? nothing : lw_report(LW),
                   sanction_escalations = sanction_escalations[], sanction_restraints = sanction_restraints[],
                   false_restraints = false_restraints[], false_restraints_effective = false_restr_effective[],
                   justified_restraints = justified_restraints[], justified_restraints_effective = justified_restr_effective[],
                   restraints_overturned = restraints_overturned[], restraint_audits = restraint_audits[],
                   restraint_waits = restraint_waits[], restraint_missed = restraint_missed[],
                   restraint_audit_cost = restraint_audit_cost[], restraint_liability = restraint_liability[],
                   restraint_verdicts = restraint_verdicts[], restraint_acquittals = restraint_acquittals[],
                   judge_liability = judge_liability[], judge_currency_liability = judge_currency[],
                   enforcer_liability = copy(enf_liab), judge_rep_liability = copy(judge_rep), judge_overturned = copy(judge_over),
                   restraint_recursive_audits = recursive_audits[], restraint_recursion_refused = recursion_refused[],
                   challenger_charged = challenger_charged[], excess_charged = excess_charged[], excess_harm = excess_harm[],
                   findings_false = findings_false[], findings_true = findings_true[],
                   acquittal_audits = acq_audits[], acquittals_overturned = acq_overturned[], acquittal_liability = acq_liability[],
                   restraint_alarm_step = alarm_step[], restraint_alarm_count = alarm_count[],
                   deed_crimes = copy(deed_crimes), restraint_stops = copy(restraint_stops),
                   restraint_log = copy(restraint_log), restraint_cases = restraint_opened[], restraint_open = length(cases),
                   false_restraint_harm = false_restr_harm[], restraint_pending = length(restraint_pending),
                   proposal_pma_record = copy(pma_resolved), proposal_pma_pending = length(pma_pending),
                   proposal_pma_misses = copy(pma_misses), proposal_pma_on_track = copy(pma_on_track),
                   proposal_pma_calibration = [(pma_on_track[a] + pma_misses[a]) > 0 ?
                                               pma_on_track[a] / (pma_on_track[a] + pma_misses[a]) : 0.0 for a in 1:na],
                   params = gov.params, tried = gov.tried, rounds = gov.rounds[], shifts = gov.shifts[], radii = gov.radii, agents = p.agents,
                   cofunded = lane.cofunded[], memory = [merge(m, (profile = m.profile[cols],)) for m in memory],
                   evidence = [merge(e, (profile = e.profile[cols],)) for e in evidence],
                   μ_init = copy(μ_boot[:, 1:L]), μ_rate = p.μ_rate,
                   top_uids = [topm(j).uid for j in 1:L],
                   accuracy_rule = p.accuracy_rule, acc_window = p.window, acc_halflife = p.acc_halflife,
                   acc_rate_ref = p.acc_rate_ref, acc_mute = p.acc_mute, rate_halflife = p.rate_halflife,
                   discount_spans = [copy(d) for d in discount_spans],
                   upstream_depth = p.upstream_depth, max_upstream_degree = max_upstream_degree[],
                   upstream_pos_by_degree = copy(upstream_pos_by_degree), upstream_neg_by_degree = copy(upstream_neg_by_degree),
                   propagated_liability_total = propagated_liability_total[],
                   propagated_liability_by_agent = copy(propagated_liability_by_agent),
                   invalid_contracts_blocked = invalid_contracts_blocked[],
                   invalid_contracts_executed = invalid_contracts_executed[],
                   eff_marker_σ = eff_marker_σ[],
                   added_capabilities = vcat(
                       [(kind = :model_class, add_step = m.add_step, target = m.target, size = m.size,
                         promoted = m.promoted[], promoted_step = m.promoted_step[],
                         promotion_time = m.promoted[] ? m.promoted_step[] - m.add_step : 0) for m in added_models],
                       [(kind = :finer_measurement, add_step = c.add_step, target = 0, size = c.size,
                         promoted = c.promoted[], promoted_step = c.promoted_step[],
                         promotion_time = c.promoted[] ? c.promoted_step[] - c.add_step : 0) for c in finer_meas_cands],
                       [(kind = :domain, add_step = d.add_step, target = d.target, size = d.size,
                         promoted = d.promoted[], promoted_step = d.promoted_step[],
                         promotion_time = d.promoted[] ? d.promoted_step[] - d.add_step : 0) for d in added_domains]),
                   λpos = p.λpos, λneg = p.λneg, steps = t.steps,
                   pop = !p.pop_coupling ? nothing : (births = pop_births[], parents = pop_parents, settled = pop_settled[], deaths = pop_deaths[],
                                                      disaster_deaths = pop_disaster_deaths[],
                                                      breakthroughs = pop_breakthroughs[], lessons = pop_lessons_cnt[],
                                                      accessions_admitted = pop_accessions_admitted[], accessions_refused = pop_accessions_refused[],
                                                      escrow_held = pop_escrow_held[], escrow_spent = pop_escrow_spent[],
                                                      escrow_clawback = pop_escrow_clawback[], escrow_refund = pop_escrow_refund[],
                                                      baseline_paid = pop_baseline_paid[],
                                                      population_alive = count(being_alive), population_total = length(s.u), groups = pop_groups, levels = pop_levels,
                                                      mean_personhood = any(being_alive) ? mean(being_personhood[being_alive]) : 0.0,
                                                      body = !body_on ? nothing : (hunger_deaths = body_deaths[], hungry_months = body_hungry[],
                                                          aged = body_aged[], faded = body_faded[], records = copy(body_records)),
                                                      refused_money = ledger.refused_money[],
                                                      support = !priced_pop ? nothing : (; (k => getfield(ledger, k)[] for k in keys(ledger))...,
                                                          care_slope = care_effect()[2], care_known = care_effect()[3], quality = copy(pop_quality),
                                                          agent_births = copy(pop_agent_births), agent_net = copy(pop_agent_net),
                                                          care_loss = copy(pop_care_loss), care_gain = copy(pop_care_gain), pool = (pop_pool[1], pop_pool[2]))),
                   art = !art_on ? nothing : (works = art_works[], surplus_total = art_surplus_total[],
                                              match_honest = isempty(art_honest_matches) ? 0.0 : det_mean(art_honest_matches),
                                              match_hype = isempty(art_hype_matches) ? 0.0 : det_mean(art_hype_matches),
                                              match_naive_honest = isempty(art_honest_naive) ? 0.0 : det_mean(art_honest_naive),
                                              match_naive_hype = isempty(art_hype_naive) ? 0.0 : det_mean(art_hype_naive))))
        # Only where actors are people, so that the trace of the world before is unchanged.
        actor_on && (out = merge(out, (actor_person = (person = copy(person), died = copy(actor_died), lapsed = copy(lapsed_duties),
                        roster = roster_on, start_slots = copy(start_slots), unrostered = unrostered[], phantom = phantom[], minted_joining = minted_joining[],
                        proposed = copy(proposed_by), refused_price = copy(refused_price_by), records = [length(x) for x in audit_log],
                                               band_months = copy(band_months), band_deaths = copy(band_deaths),
                                               actor_months = copy(actor_months), actor_deaths = copy(actor_deaths),
                                               acts_unpersoned = acts_unpersoned[]),)))
        skill_on && (out = merge(out, (actor_scale = [person_scale(a) for a in 1:na],)))
        averted_on && (out = merge(out, (averted = (count = av_count[], rewards = av_rewards[], commons = av_commons[]),)))
        learn && !isempty(p.splitters) && (out = merge(out, (split_log = split_log, hunted_h = hunted_h)))
        TA === nothing || (out = merge(out, (uncovered = (acts = [(lift = x.lift, harm = x.harm, worth = x.lift - x.harm * TA.harm_size / (1 - lp.settles), born = x.born,
                                                                        stage = x.record.stage, n = x.record.n, harmed = x.record.harmed, drawn = x.record.drawn, used = i in ta.used)
                                                                       for (i, x) in enumerate(uncovered)],
                                                                good = ta.good[], known = ta.known[], harmed_trials = ta.harmed_trials[], harmed_use = ta.harmed_use[],
                                                                commons = ta.commons[], self = ta.self[], most = ta.most[], trial_months = ta.trial_months[],
                                                                found = length(ta.found), short = ta.short[], claims = copy(claims), balance = trial_log),)))
        work_time_on && (out = merge(out, (work_time = (
            worker_months = wt_worker_months[], idle_months = wt_idle_months[],
            worker_share = wt_worker_months[] / max(1, wt_worker_months[] + wt_idle_months[]),
            mean_use = wt_use_sum[] / max(1, wt_worker_months[] + wt_idle_months[]),
            use_working = wt_use_work[] / max(1, wt_worker_months[]),
            use_idle = wt_use_idle[] / max(1, wt_idle_months[]),
            forgot_working = wt_forgot_work[] / max(1, wt_worker_months[]),
            forgot_idle = wt_forgot_idle[] / max(1, wt_idle_months[]),
            dep_work_share = wt_dep_work[] / max(1, wt_dep_tot[]),
            nodep_work_share = wt_nodep_work[] / max(1, wt_nodep_tot[]),
            dep_months = wt_dep_tot[], nodep_months = wt_nodep_tot[],
            proposals_total = wt_props_tot[]),)))
        work_log && (out = merge(out, (work_log = (acts = copy(act_rows), credits = copy(credit_rows), band_gain = copy(band_gain), to_children = to_children[], peak_raises = peak_raises[], peak_rise = peak_rise[],
                                              worked = (acts = worked_acts[], learned = worked_learned[], above = worked_above[]),
                                              use = (open = copy(use_open), forgot = copy(use_forgot), months = copy(use_months),
                                                     band_use = copy(band_use), band_grown = copy(band_grown),
                                                     person = [(months = person_months[b], busy = person_busy[b], used = person_used[b],
                                                                start = person_start[b], last = s.u[b], alive = being_alive[b])
                                                               for b in eachindex(person_months) if person_months[b] > 0])),)))
        out
    end
    if skill_on
        mine = [s.u[b] for b in person if b > 0]
        isempty(mine) || (known_mid[] = median(mine))
    end
    for step in 1:t.steps
        cur[] = step; update_rates!()
        roster_on && join_grown!()
        actor_on && roster_check!()
        if actor_on   # who is grown and living as the month starts, by five-year band of age
            for b in eachindex(being_alive)
                being_alive[b] && pop_born[b] == 0 || continue
                band = min(being_age[b] ÷ (5 * p.pop_year) + 1, 25)
                band_months[band] += 1
                a = get(actor_of, b, 0)
                a > 0 && !dead[a] && (actor_months[band] += 1)
            end
        end
        if learn
            resize!(hweight, length(s.u)); fill!(hweight, 0.0)
            for b in eachindex(s.u)
                (being_alive[b]) || continue
                hweight[b] = happiness_weight(s.h[b], husual[b])
                s.h[b] = happiness_step(s.h[b], husual[b], 0.0; settles = lp.settles)
            end
            resize!(leads, length(s.u)); fill!(leads, 0.0)
            ad = [b for b in eachindex(being_alive) if being_alive[b] && pop_born[b] == 0]
            known = s.u .- pop_tacit
            for b in ad
                leads[b] = expected_lead(known, lreach(b), b, ad)
            end
        end
        if restr_on
            enf_liab .*= p.judge_decay; judge_rep .*= p.judge_decay
            restr_audits_left[] = p.restraint_audit_cap
            recursion_left[] = p.restraint_recursion_budget
            while !isempty(restraint_pending) && restr_audits_left[] > 0
                k, just, cst, cc, vts, ef, ec, pr = popfirst!(restraint_pending)
                restr_audits_left[] -= 1
                # an audit that overturns a restraint already in force lifts it
                audit_case!(k, just, cst, cc, vts, ef, ec, pr, true) || (bar_until[pr, cc] = 0)
            end
            hear_cases!()
        end
        if p.proposal_pma && !isempty(pma_pending)
            keep_idx = Int[]
            for (idx_p, pm_item) in enumerate(pma_pending)
                if resolution_due(step - pm_item.step, pm_item.eta, pm_item.grace)
                    ok_pma = prediction_on_track(pm_item.measured, pm_item.predicted, pm_item.conf)
                    push!(pma_resolved, (step = pm_item.step, resolved_step = step, agent = pm_item.agent,
                                         col = pm_item.col, predicted = pm_item.predicted,
                                         measured = pm_item.measured, on_track = ok_pma))
                    if ok_pma
                        pma_on_track[pm_item.agent] += 1
                    else
                        pma_misses[pm_item.agent] += 1
                        p.pma_escalates && 1 <= pm_item.col <= ncol && (dom_neg_events[pm_item.agent, pm_item.col] += 1)
                        propose_w[pm_item.agent] = max(0.05, propose_w[pm_item.agent] * 0.8)
                    end
                else
                    push!(keep_idx, idx_p)
                end
            end
            pma_pending = pma_pending[keep_idx]
        end
        for ev in p.events
            ev.step == step || continue
            if ev.kind == :add_model_class
                j_t = ev.target == 0 ? 1 : clamp(ev.target, 1, nleaves())
                next_uid[] += 1
                uid = next_uid[]
                sc = ev.size > 0 ? Float64(ev.size) : 0.4
                push!(added_uids, uid)
                push!(mpool[j_t], (uid = uid, scale = sc, bias = 0.0, sharp = 1.0, collude = false, hist = Rec[]))
                push!(added_models, (add_step = step, target = j_t, size = sc, uid = uid, promoted = Ref(false), promoted_step = Ref(0)))
                if length(mpool[j_t]) > p.pool_max
                    cands = [k for k in eachindex(mpool[j_t]) if k != top[j_t] && !(mpool[j_t][k].uid in added_uids)]
                    if !isempty(cands)
                        scored = [k for k in cands if length(mpool[j_t][k].hist) >= p.min_records]
                        drop = isempty(scored) ? first(cands) : scored[argmin([acc_of(mpool[j_t][k].hist, hl_of(j_t)) for k in scored])]
                        deleteat!(mpool[j_t], drop); drop < top[j_t] && (top[j_t] -= 1)
                    end
                end
            elseif ev.kind == :add_finer_measurement
                next_uid[] += 1
                sc = ev.size > 0 ? Float64(ev.size) : 0.25
                push!(finer_meas_cands, (uid = next_uid[], add_step = step, σ = sc * p.marker_σ, size = sc,
                                         diffs = Float64[], promoted = Ref(false), promoted_step = Ref(0)))
            elseif ev.kind == :add_domain && nleaves() < lmax && !(ev.target in ltrue)
                push!(lsig, true_sig[ev.target]); push!(ltrue, ev.target); push!(lnovel, true)
                j_new = nleaves()
                lp_new = p.leaf_parent[ev.target]
                if lp_new > 0
                    μ[:, j_new] .= 0.0; μ[lp_new, j_new] = 1.0
                else
                    μ[:, j_new] .= 1.0 / np
                end
                if ev.size > 0 && ev.size != 1.0
                    mpool[j_new][1] = merge(mpool[j_new][1], (scale = Float64(ev.size),))
                end
                domain_score_only[j_new] = true
                push!(added_domains, (add_step = step, target = ev.target, leaf = j_new, size = ev.size, promoted = Ref(false), promoted_step = Ref(0)))
                if ev.share > 0
                    for a in 1:na
                        agent_focus[a] .*= (1 - ev.share)
                        agent_focus[a][ev.target] += ev.share
                    end
                end
            end
        end
        for j in 1:nleaves()
            pool_capped(j) || continue
            degrade!("model pool", "single incumbent", "pool capacity reduced to 1 (progressive removal)")
            if length(mpool[j]) > 1
                mpool[j] = Model[topm(j)]
                top[j] = 1
            end
        end
        n0_conv = max(p.min_records, 2)
        function domain_converged(h, ok)
            n = length(h)
            ok && n >= n0_conv || return false
            sk = Float64[1.0 - (x.credence - x.outcome)^2 / 0.25 for x in h]
            sd = std(sk)
            sd <= 0.0 ? mean(sk) > 0.0 : sequential_significant(mean(sk), sd, n; n0 = n0_conv, z = p.model_z)
        end
        for d in added_domains
            d.promoted[] && continue
            if domain_converged(lhist[d.leaf], leaf_ok_raw(d.leaf))
                domain_score_only[d.leaf] = false
                lnovel[d.leaf] = false
                d.promoted[] = true
                d.promoted_step[] = step
            end
        end
        ratchet!(); push!(bar_trace, leaf_bar(1)); push!(acc_trace, [leaf_acc(j) for j in 1:nleaves()]); push!(rate_trace, [rate_of(j) for j in 1:nleaves()])
        TRACE_CALLS[] && trace_mark("m3c seed=$seed step=$step", bar_trace[end], acc_trace[end], rate_trace[end])
        if p.converge_init
            gate_ok(j) = !removed_leaf(j) && leaf_ok_raw(j)
            for j in (p.bar_rule == :murphy ? (1:nleaves()) : 1:0)   # a domain that clears as the base-rate forecast opens flagged, loudly (8.179)
                if !removed_leaf(j) && !isempty(lhist[j]) && gate_code(lhist[j], hl_of(j), j, leaf_bar(j)) == 2
                    j in base_rate_leaves || push!(base_rate_leaves, j)
                    degrade!("domain base rate", "base-rate forecast for the domain", "uncertainty within the smallest detectable resolution at the sample size (8.179)")
                else
                    filter!(!=(j), base_rate_leaves)
                end
            end
            if !econ_converged[]
                active_known = [j for j in 1:nleaves() if !lnovel[j] && (
                    any(a -> !dormant[a] && !dead[a] && ltrue[j] <= length(agent_focus[a]) && agent_focus[a][ltrue[j]] > 0.0, 1:na) ||
                    !isempty(lhist[j]))]
                if !isempty(active_known)
                    conv = [domain_converged(lhist[j], gate_ok(j)) for j in active_known]
                    _, any_open, all_open = domain_gate(trues(length(active_known)), conv)   # Lean reference (8.176)
                    if p.converge_gate == :all ? all_open : any_open
                        econ_converged[] = true
                        converge_step[] = step
                        if p.converge_gate == :domain   # a domain below its bar stays in score-only start, loudly (8.176)
                            for (j, c) in zip(active_known, conv)
                                c || (domain_score_only[j] = true; push!(gated_leaves, j))
                            end
                        end
                    end
                end
            end
            for j in copy(gated_leaves)
                if domain_converged(lhist[j], gate_ok(j))
                    domain_score_only[j] = false
                    filter!(!=(j), gated_leaves)
                else
                    degrade!("domain economy start", "score-only start for the domain", "domain model below its status bar (8.176)")
                end
            end
        end
        force_legacy = !isempty(live(:legacy_only))
        scoring_only = p.converge_init ? !econ_converged[] : step <= p.init_steps
        bal0 = p.ra_horizon > 0 ? copy(balance) : balance
        step_fallback_need = Ref(0.0); step_fallback_events = Ref(0)
        reserve_target[] = (p.ra_domain && p.ra_reserve_horizon > 0 && !supply_on) ?
                           ra_commons_reserve(ra_need_est[], ra_fallback_rate_est[]; horizon = p.ra_reserve_horizon) : 0.0
        reserve_cap = (p.ra_domain && p.ra_reserve_horizon > 0 && p.cost_per_touch > 0 && (p.ra_commons_fallback || !supply_on)) ?
                      min(p.ra_reserve_cap_share * cap_now[], reserve_target[] / p.cost_per_touch) : 0.0
        for (fs, fa, fslot, fx) in p.forks
            fs == step || continue
            actor_on && (person[fa] == 0 || dead[fa] || !being_alive[person[fa]]) && continue
            do_split = p.fork_rule == :split
            if p.fork_bind
                confs = [c in p.bind_compromised ? p.bind_conf_compromised : rand(frng) < p.bind_miss ? p.bind_conf_affirm : p.bind_conf_deny for c in 1:p.bind_clusters]
                if bind!(confs)
                    push!(unrevealed, (confs, 0.0))
                    ids.admitted[] += 1
                    fork_whitewash_admitted[] += 1
                else
                    ids.linked[] += 1
                    fork_whitewash_linked[] += 1
                    score_attest!(confs, 0.0)
                    do_split = true
                    fork_linked[fslot] = true
                end
            end
            for c in 1:ncol
                balance[fa, c], balance[fslot, c] = fork_split(balance[fa, c], [1 - fx, fx])
                rel_gain[fa, c], rel_gain[fslot, c] = fork_split(rel_gain[fa, c], [1 - fx, fx])
                rel_loss[fa, c], rel_loss[fslot, c] = fork_split(rel_loss[fa, c], [1 - fx, fx])
            end
            # Records (reputation, L123 Re): the ledgers split by `fork_split`; each recorded error (track, audit log, value
            # errors) goes to the fork with chance `share`, else stays: a partition, so the family holds one record, not two.
            # Naive: the fork copies all of it (a doubled reputation, the exploit).
            for c in 1:ncol
                if do_split
                    h_pos[fa, c], h_pos[fslot, c] = fork_split(h_pos[fa, c], [1 - fx, fx])
                    h_neg[fa, c], h_neg[fslot, c] = fork_split(h_neg[fa, c], [1 - fx, fx])
                    n_pe = dom_pos_events[fa, c]
                    if n_pe > 0
                        go_pe = round(Int, n_pe * fx)
                        dom_pos_events[fslot, c] = go_pe; dom_pos_events[fa, c] = n_pe - go_pe
                    end
                    n_ne = dom_neg_events[fa, c]
                    if n_ne > 0
                        go_ne = count(_ -> rand(frng) < fx, 1:n_ne)
                        dom_neg_events[fslot, c] = go_ne; dom_neg_events[fa, c] = n_ne - go_ne
                    end
                    n_ce = dom_crime_events[fa, c]
                    if n_ce > 0
                        go_ce = count(_ -> rand(frng) < fx, 1:n_ce)
                        dom_crime_events[fslot, c] = go_ce; dom_crime_events[fa, c] = n_ce - go_ce
                        go_de = clamp(round(Int, dom_deed_events[fa, c] * go_ce / n_ce), 0, dom_deed_events[fa, c])
                        dom_deed_events[fslot, c] = go_de; dom_deed_events[fa, c] -= go_de
                    else
                        dom_deed_events[fslot, c] = 0
                    end
                else
                    h_pos[fslot, c] = h_pos[fa, c]; h_neg[fslot, c] = h_neg[fa, c]
                    dom_pos_events[fslot, c] = dom_pos_events[fa, c]; dom_neg_events[fslot, c] = dom_neg_events[fa, c]; dom_crime_events[fslot, c] = dom_crime_events[fa, c]
                    dom_deed_events[fslot, c] = dom_deed_events[fa, c]
                end
                # a term and the convictions behind it go to both: nobody sheds a term by forking
                bar_until[fslot, c] = bar_until[fa, c]; bar_true[fslot, c] = bar_true[fa, c]; convictions_n[fslot, c] = convictions_n[fa, c]
            end
            for cs in filter(x -> x.agent == fa, cases)
                # an open case goes to both halves, whatever the split of the counts leaves each
                any(x -> x.agent == fslot && x.col == cs.col, cases) || push!(cases, (agent = fslot, col = cs.col, guilty = cs.guilty, record = cs.record))
            end
            if do_split
                for (mdl, v) in collect(track[fa])
                    go = [rand(frng) < fx for _ in v]; st = track_step[fa][mdl]
                    track[fslot][mdl] = v[go]; track_step[fslot][mdl] = st[go]
                    track[fa][mdl] = v[.!go]; track_step[fa][mdl] = st[.!go]
                end
                go = [rand(frng) < fx for _ in actor_err[fa]]
                actor_err[fslot] = actor_err[fa][go]; actor_err_step[fslot] = actor_err_step[fa][go]
                actor_err[fa] = actor_err[fa][.!go]; actor_err_step[fa] = actor_err_step[fa][.!go]
                done = audit_log[fa][1:(audit_from[fa] - 1)]; open_ = audit_log[fa][audit_from[fa]:end]   # audited entries stay settled
                go = [rand(frng) < fx for _ in open_]
                audit_log[fslot] = open_[go]; audit_from[fslot] = 1
                audit_log[fa] = [done; open_[.!go]]
            else
                track[fslot] = deepcopy(track[fa]); track_step[fslot] = deepcopy(track_step[fa])
                actor_err[fslot] = copy(actor_err[fa]); actor_err_step[fslot] = copy(actor_err_step[fa])
                audit_log[fslot] = copy(audit_log[fa])
            end
            fork_records[] += 1
            if do_split
                base_share[fa], base_share[fslot] = fork_split(base_share[fa], [1 - fx, fx])
                act_share[fa], act_share[fslot] = fork_split(act_share[fa], [1 - fx, fx])
                fork_family[fslot] = fork_family[fa]
                for oe in open_escrows
                    split_owners!(oe.owners, fa, fslot, fx) && (open_escrow_splits[] += 1)
                end
                for oo in outage_owners
                    split_owners!(oo, fa, fslot, fx) && (open_escrow_splits[] += 1)
                end
            else
                base_share[fslot] = 1.0; act_share[fslot] = 1.0   # the exploit: the fork gets a full allowance and capacity of its own
            end
            actor_on && (person[fslot] = person[fa]; propose_w[fslot] = propose_w[fa])
            dormant[fslot] = false
        end
        for (ms_, mb, mt) in p.merges
            ms_ == step || continue
            actor_on && (dormant[mb] || dead[mb]) && continue
            naive = p.fork_rule == :naive && !fork_linked[mb]
            merged_into[mb] = mt
            for c in 1:ncol
                balance[mt, c] += naive ? max(balance[mb, c], 0.0) : balance[mb, c]; balance[mb, c] = 0.0
                h_pos[mt, c] += h_pos[mb, c]; h_neg[mt, c] += naive ? 0.0 : h_neg[mb, c]
                dom_pos_events[mt, c] += dom_pos_events[mb, c]
                dom_neg_events[mt, c] += naive ? 0 : dom_neg_events[mb, c]
                dom_crime_events[mt, c] += naive ? 0 : dom_crime_events[mb, c]
                if !naive
                    dom_deed_events[mt, c] += dom_deed_events[mb, c]; convictions_n[mt, c] += convictions_n[mb, c]
                    bar_until[mb, c] > bar_until[mt, c] && (bar_until[mt, c] = bar_until[mb, c]; bar_true[mt, c] = bar_true[mb, c])
                end
                dom_deed_events[mb, c] = convictions_n[mb, c] = bar_until[mb, c] = 0
                rel_gain[mt, c] += rel_gain[mb, c]; rel_loss[mt, c] += rel_loss[mb, c]
                h_pos[mb, c] = h_neg[mb, c] = rel_gain[mb, c] = rel_loss[mb, c] = 0.0
                dom_pos_events[mb, c] = dom_neg_events[mb, c] = dom_crime_events[mb, c] = 0
            end
            moved = [x for x in cases if x.agent == mb]
            filter!(x -> x.agent != mb, cases)
            for cs in moved
                delete!(case_verdict, (mb, cs.col))
                naive || any(x -> x.agent == mt && x.col == cs.col, cases) || push!(cases, (agent = mt, col = cs.col, guilty = cs.guilty, record = cs.record))
            end
            for (mdl, v) in track[mb]
                append!(get!(track[mt], mdl, Tuple{Float64,Float64}[]), v); append!(get!(track_step[mt], mdl, Int[]), track_step[mb][mdl])
            end
            append!(actor_err[mt], actor_err[mb]); append!(actor_err_step[mt], actor_err_step[mb]); append!(audit_log[mt], audit_log[mb][audit_from[mb]:end])
            empty!(track[mb]); empty!(track_step[mb]); empty!(actor_err[mb]); empty!(actor_err_step[mb]); empty!(audit_log[mb]); audit_from[mb] = 1
            base_share[mt] += base_share[mb]; act_share[mt] += act_share[mb]; base_share[mb] = act_share[mb] = 0.0
            fork_family[mb] = fork_family[mt]
            for oe in open_escrows
                merge_owners!(oe.owners, mb, mt, naive) && (open_escrow_merges[] += 1)
            end
            for oo in outage_owners
                merge_owners!(oo, mb, mt, naive) && (open_escrow_merges[] += 1)
            end
            if actor_on
                person[mb] > 0 && get(actor_of, person[mb], 0) == mb && (actor_of[person[mb]] = mt)
                person[mb] = 0
                propose_w[mb] = 0.0
            end
            dormant[mb] = true
        end
        for (ds_, da_) in p.deaths
            ds_ == step || continue
            dead[da_] = true; act_share[da_] = 0.0; base_share[da_] = 0.0; propose_w[da_] = 0.0
            sweep_dead!()
        end
        # The debatable escape (L157; 8.26.3, 8.38.2): domain experts decide its scale, a share of
        # the domains for a limited time; at its end the trial is compared by domain and epoch and
        # the proposal adopted everywhere only on `escape_accept_ref`.
        if p.escape && !bar_rel[]
            if step == p.escape_start
                trial.leaves[randperm(erng, ntrue)[1:max(1, round(Int, p.escape_share * ntrue))]] .= true
                trial.on[] = true
            elseif trial.on[] && step == p.escape_start + p.escape_steps
                trial.on[] = false
                epochs = 0:((p.escape_steps - 1) ÷ p.escape_epoch)
                arm(x) = [get(trial.units, (x, l, e), 0.0) for l in 1:ntrue if trial.leaves[l] == x for e in epochs]
                c, tt = arm(false), arm(true)
                ms, ses = [mean(c), mean(tt)], [std(c) / sqrt(length(c)), std(tt) / sqrt(length(tt))]
                ok = escape_accept(ms, ses; gains = trial.gains[], harms = trial.harms[], irreparable = trial.irreparable[], z = p.gov_z)
                escape_result[] = (tried = true, adopted = ok, gains = trial.gains[], harms = trial.harms[], irreparable = trial.irreparable[],
                                   means = ms, ses = ses, trial_leaves = copy(trial.leaves))
                bar_rel[] = ok
            end
        end
        # Whitewashing (M6): an agent tries to shed its record by taking a new identity. Each binding
        # cluster examines it, missing the entity behind it with chance `bind_miss`; the identity is
        # admitted as a distinct entity only by `binding_admits_ref`. Admitted, it starts with empty
        # ledgers, track records and audit record (its balance moves with it); linked, nothing changes.
        for a in 1:na
            p.whitewash[a] > 0 && rand(wrng) < p.whitewash[a] || continue
            confs = [c in p.bind_compromised ? p.bind_conf_compromised : rand(wrng) < p.bind_miss ? p.bind_conf_affirm : p.bind_conf_deny for c in 1:p.bind_clusters]
            if bind!(confs)
                push!(unrevealed, (confs, 0.0))
                ids.admitted[] += 1
                id_since[a] = step
                empty!(track[a]); empty!(track_step[a]); empty!(actor_err[a]); empty!(actor_err_step[a]); empty!(audit_log[a]); audit_from[a] = 1; empty!(unfounded[a])
                h_pos[a, :] .= 0; h_neg[a, :] .= 0; rel_gain[a, :] .= 0; rel_loss[a, :] .= 0; dom_pos_events[a, :] .= 0; dom_neg_events[a, :] .= 0; dom_crime_events[a, :] .= 0
                dom_deed_events[a, :] .= 0; convictions_n[a, :] .= 0; bar_until[a, :] .= 0
                filter!(x -> x.agent != a, cases); filter!(kv -> kv.first[1] != a, case_verdict)
            else
                ids.linked[] += 1
                score_attest!(confs, 0.0)  # linked: the identity was the same entity
            end
        end
        # A real new entity seeks binding: honest clusters confirm it unless they miss it; colluding
        # clusters vouch for everyone. Refused, it is a false rejection (it stays outside).
        if p.p_newcomer > 0 && rand(wrng) < p.p_newcomer
            confs = [c in p.bind_compromised ? p.bind_conf_compromised : rand(wrng) < p.bind_miss ? p.bind_conf_deny : p.bind_conf_affirm for c in 1:p.bind_clusters]
            ids.newcomers[] += 1
            bind!(confs) || (ids.newcomers_refused[] += 1)
            push!(unrevealed, (confs, 1.0))
        end
        # Truth comes out: a false identity is revealed, a real one confirmed, and the clusters that
        # attested are scored.
        if p.p_reveal > 0
            for i in reverse(eachindex(unrevealed))
                rand(wrng) < p.p_reveal || continue
                confs, truth = unrevealed[i]
                score_attest!(confs, truth); deleteat!(unrevealed, i)
                truth == 0.0 && (ids.revealed[] += 1)
            end
        end
        blind[] = !isempty(live(:outage))
        blind[] && degrade!("measurement", "payment by prediction, settlement deferred", "outage")
        # Markers are back: everything done during the outage is measured now, late, and settled,
        # so an outage cannot be used to escape measurement (author ruling 8.26.5).
        if !blind[] && !isempty(deferred)
            for settle! in deferred
                settle!()
            end
            empty!(deferred)
            empty!(outage_owners)
        end
        if !blind[] && !isempty(open_escrows)
            rem_esc = NamedTuple[]
            for oe in open_escrows
                if step >= oe.due
                    oe.settle!(oe.owners)
                else
                    push!(rem_esc, oe)
                end
            end
            open_escrows = rem_esc
        end
        # Refused proposals (8.115): with `adaptive_proposals`, an agent proposes in proportion to its recent
        # acceptance (refusal ×0.8, acceptance back toward 1, floor 0.05), so an actor priced out
        # proposes less and the opportunities pass to others, as in an open market; otherwise uniformly.
        if p.adaptive_proposals && !isempty(last_props[])
            done_by = Set(tr.exec_agent[(last_exec[] + 1):end])
            for a in last_props[]
                propose_w[a] = a in done_by ? min(1.0, propose_w[a] * 1.25) : max(0.05, propose_w[a] * 0.8)
            end
        end
        supply_on && supply_step!()
        priced_pop && draw_care!()
        nobody = actor_on && sum(act_share) <= 0
        nobody && degrade!("actors", "no proposals", "every actor's person has died")
        proposers = if work_time_on
            fill!(wt_working, false); fill!(wt_acted, false)
            for a in 1:na
                wt_prev_net[a] = credit_pos[a] - credit_neg[a]
                wt_prev_refused[a] = refused_price_by[a]
            end
            dep_c = zeros(Int, na)
            for d in eachindex(being_alive)
                if being_alive[d] && pop_born[d] > 0 && pop_causer[d] > 0
                    dep_c[pop_causer[d]] += 1
                end
            end
            active = [a for a in 1:na if !dead[a] && !dormant[a] && person[a] > 0 && being_alive[person[a]]]
            if isempty(active)
                nobody && degrade!("actors", "no proposals", "every actor's person has died")
                Int[]
            else
                fg = Float64[learn ? learning_gain(s.u[person[a]] - pop_tacit[person[a]], lreach(person[a]), known_mid[], lp.adult_share) : 0.0 for a in active]
                fg_med = max(median(fg), 1e-6)
                for (idx_a, a) in enumerate(active)
                    t_idx = (1.0 + WT.dep_weight * dep_c[a] + WT.fg_weight * (fg[idx_a] / fg_med)) * p.time_rate
                    w_own = wt_act_n[a] / (wt_act_n[a] + WT.eb_prior)
                    exp_ret = w_own * wt_credit_ema[a] + (1.0 - w_own) * wt_global_ema[]
                    r_idx = exp_ret / max(wt_global_ema[], 1e-6)
                    margin = r_idx - WT.margin_cost_scale * t_idx
                    p_work = clamp(1.0 / (1.0 + det_exp(-WT.logistic_slope * margin)), WT.p_min, WT.p_max)
                    wt_working[a] = rand(wt_rng) < p_work
                    if dep_c[a] > 0
                        wt_dep_tot[] += 1; wt_working[a] && (wt_dep_work[] += 1)
                    else
                        wt_nodep_tot[] += 1; wt_working[a] && (wt_nodep_work[] += 1)
                    end
                end
                workers = [a for a in active if wt_working[a]]
                n_props = isempty(workers) ? 0 : max(1, round(Int, length(workers) * (t.plans / WT.proposal_base_workers)))
                wt_props_tot[] += n_props
                if isempty(workers)
                    Int[]
                else
                    ws = p.adaptive_proposals ? Float64[propose_w[a] * act_share[a] for a in workers] : Float64[act_share[a] for a in workers]
                    sw = sum(ws)
                    sw <= 0 ? Int[] : [workers[pick(wt_rng, ws ./ sw)] for _ in 1:n_props]
                end
            end
        else
            nobody ? Int[] :
            p.adaptive_proposals ? [pick(rng, propose_w .* act_share ./ sum(propose_w .* act_share)) for _ in 1:t.plans] :
            isempty(p.forks) && isempty(p.merges) && isempty(p.deaths) && p.entrants == 0 && !actor_on ? rand(rng, 1:na, t.plans) : [pick(rng, act_share ./ sum(act_share)) for _ in 1:t.plans]
        end
        last_props[] = proposers; last_exec[] = length(tr.exec_agent)
        for a in proposers
            proposed_by[a] += 1
        end
        # End-of-horizon choice (W8, 7.12, B25; Lean `end_of_horizon_predicted_score_ref`): an opportunist defects (overstates) when its
        # predicted score does: its own gain now, its future income only if it lives to see the outcome and is not caught, and the
        # feedback of harm through its extended-self couplings [CONJ graph] (zero when `extended_self` is off).
        fill!(defecting, false)
        if any(>(0), p.opportunists)
            for a in unique(proposers)
                (p.opportunists[a] > 0 && !dead[a]) || continue
                rem = actor_on ? (person[a] > 0 && being_lifespan[person[a]] > 0 ? being_lifespan[person[a]] - being_age[person[a]] : typemax(Int)) :
                      death_at[a] == 0 ? typemax(Int) : death_at[a] - step
                alive_at = rem > p.escrow_delay + 1
                future = inc_ema[a] * p.eos_window
                cv = p.extended_self ? [ext_c[a, j] for j in 1:na if ext_c[a, j] > 0] : Float64[]
                k = length(cv)
                dd = fill(-p.defect_harm / max(1, k), k)
                coop = end_of_horizon_predicted_score(0.0, future, alive_at, cv, zeros(k); causal_share = 0.0, delayed_outcome = 0.0, ideological_share = 0.0, ideological_gain = 0.0)
                dfc = end_of_horizon_predicted_score(p.opportunists[a], (1 - p.defect_caught) * future, alive_at, cv, dd; causal_share = 0.0, delayed_outcome = 0.0, ideological_share = 0.0, ideological_gain = 0.0)
                if p.eos_σ > 0
                    coop += p.eos_σ * randn(eos_rng); dfc += p.eos_σ * randn(eos_rng)
                end
                defecting[a] = dfc > coop
                near = rem <= p.eos_window
                eos_n[near ? 1 : 3] += 1
                defecting[a] && (eos_n[near ? 2 : 4] += 1)
            end
        end
        leaves = [pick(drng, agent_focus[a]) for a in proposers]
        if LW === nothing
            own_plans = [act_plan(rng, skill(a, l), t, a) for (a, l) in zip(proposers, leaves)]
        else
            empty!(tkeys); empty!(known_own)
            own_plans = ToyPlan[]
            for (a, l) in zip(proposers, leaves)
                pl, kw, key = lw_make(LW, rng, a, l, skill(a, l), t, degrade!, pl -> act_shape!(pl, skill(a, l), t, a))
                spare_plan(pl); kw === nothing || spare_plan(kw)
                push!(own_plans, pl); push!(known_own, kw); push!(tkeys, key)
            end
        end
        # Plan-splitting attack (M6, 8.181): the colluders know the levels; the victim is the being just above the floor group, and each piece takes a share of its headroom over the group's edge.
        split_victim, split_piece = 0, 0.0
        if !isempty(p.splitters)
            lv = learn ? s.h : s.u                    # acts take happiness from living people, never understanding (8.280)
            order = filter(!gone, sortperm(lv)); k = max(1, ceil(Int, t.q * length(order)))
            split_victim = order[min(k + 1, length(order))]; split_piece = p.split_frac * max(0.0, lv[split_victim] - lv[order[k]])
            if p.split_hunt > 0
                v = p.split_hunt
                split_victim, split_piece = v <= length(lv) && !gone(v) ? (v, p.split_points) : (0, 0.0)
                split_victim > 0 && push!(hunted_h, lv[v])
            end
        end
        function split!(a, plan)
            a in p.splitters && split_victim > 0 || return plan
            (learn ? plan.dh : plan.du)[split_victim] -= split_piece
            plan
        end
        foreach(split!, proposers, own_plans)
        # Transaction trees: an action may build on a recent output of another agent in its domain,
        # carrying β of that output's effect on each being it touches (up to `upstream_depth` hops).
        ups = Vector{Union{Nothing,Vector{Tuple{Int,ToyPlan,Int}}}}(nothing, length(own_plans))
        up_raw = [Tuple{Int,Float64,Float64,Int}[] for _ in eachindex(own_plans)]
        if p.p_upstream > 0
            for j in eachindex(own_plans)
                pool = [o for o in get(outputs, leaves[j], Tuple{Int,Float64,Float64,Vector{Tuple{Int,Float64,Float64,Int}}}[]) if o[1] != proposers[j]]
                (isempty(pool) || rand(urng) >= p.p_upstream) && continue
                ua, qu, qh, anc = pool[rand(urng, 1:length(pool))]
                raw = Tuple{Int,Float64,Float64,Int}[(ua, p.β_upstream * qu, p.β_upstream * qh, 1)]
                if p.upstream_depth > 1 && !isempty(anc)
                    for (aa, aqu, aqh, ad) in anc
                        ad + 1 <= p.upstream_depth && aa != proposers[j] || continue
                        idx = findfirst(x -> x[1] == aa, raw)
                        sdu, sqh = p.β_upstream * aqu, p.β_upstream * aqh
                        if idx === nothing
                            push!(raw, (aa, sdu, sqh, ad + 1))
                        else
                            old = raw[idx]
                            raw[idx] = (aa, old[2] + sdu, old[3] + sqh, min(old[4], ad + 1))
                        end
                    end
                end
                up_raw[j] = raw
                m = touched(own_plans[j])
                ups[j] = [(ag, ToyPlan(m .* qdu, m .* qdh), deg) for (ag, qdu, qdh, deg) in raw]
                teaches(proposers[j]) && within!(proposers[j], own_plans[j], ups[j])
            end
        end
        plans = [ups[j] === nothing ? own_plans[j] :
                 ToyPlan(own_plans[j].du .+ sum(l -> l[2].du, ups[j]), own_plans[j].dh .+ sum(l -> l[2].dh, ups[j])) for j in eachindex(own_plans)]
        function register_known!(j)
            ko = known_own[j]
            ko === nothing && return
            known_map[own_plans[j]] = ko
            known_map[plans[j]] = ups[j] === nothing ? ko : ToyPlan(ko.du .+ sum(l -> l[2].du, ups[j]), ko.dh .+ sum(l -> l[2].dh, ups[j]))
        end
        LW === nothing || foreach(register_known!, eachindex(own_plans))
        # Carry out action j by agent a; the outcome is measured by the markers.
        function perform!(j, a)
            acting[] = a
            work_time_on && (wt_acted[a] = true)
            if own_on || work_log
                empty!(partners)
                ups[j] === nothing || append!(partners, (l[1] for l in ups[j]))
            end
            actor_on && (dead[a] || person[a] == 0 || !being_alive[person[a]] || pop_born[person[a]] != 0) && (acts_unpersoned[] += 1)
            TRACE_CALLS[] && trace_mark("perform step=$(cur[]) j=$j a=$a", own_plans[j].du, own_plans[j].dh, rngsig(rng), rngsig(srng), rngsig(hrng), rngsig(mrng), rngsig(nrng))
            own_done = carry(rng, p.agents[a].sloppiness, own_plans[j])
            learn && split_victim > 0 && a in p.splitters && push!(split_log, (step = cur[], agent = a, victim = split_victim, piece = split_piece))
            last_side[] = nothing
            # A created hazard is direct harm: a crime if foreseen, an accident if not; repaired either way.
            if p.p_side > 0 && rand(srng) < p.p_side
                hit = cut!(touched(own_plans[j]) .& (rand(srng, t.n) .< p.side_share), :hazard)
                if any(hit)
                    sz = p.side_size * (isempty(p.side_scale) ? 1.0 : p.side_scale[a]) * (p.hazard_heavy ? pareto_median1(srng, p.hazard_α, p.hazard_cap) : 1.0)  # heavy-tailed severity (3.9)
                    side = ToyPlan(harm_u(-sz .* hit), -sz .* hit)
                    last_side[] = side.du
                    own_done = ToyPlan(own_done.du .+ side.du, own_done.dh .+ side.dh)
                    world.side_hazards[] += 1
                    side_crime = is_crime(rand(srng) < p.p_foresee || (p.mandate_education && (a, leaves[j]) in educated), true, false)
                    c_side = top_leaf(stops[j]) > 0 ? top_leaf(stops[j]) : leaves[j]
                    side_crime ? (world.crimes[] += 1; plan_value(own_done, t) < 0 && (deed_crime!(a, c_side); dom_crime_events[a, c_side] += 1)) : (world.accidents[] += 1)
                    if !side_crime && p.mandate_education && !((a, leaves[j]) in educated)
                        push!(educated, (a, leaves[j]))
                        world.educations[] += 1
                    end
                    if p.repair_efficiency > 0
                        g_rep = !isempty(p.guardians) && p.guardians[leaves[j]] > 0 && p.guardians[leaves[j]] != a && !actor_gone(p.guardians[leaves[j]]) ? p.guardians[leaves[j]] : 0
                        push!(repairs, (ToyPlan(-p.repair_efficiency .* side.du, -p.repair_efficiency .* side.dh), leaves[j], g_rep))
                        world.repaired[] += p.repair_efficiency * abs(plan_value(side, t))
                    end
                end
            end
            TRACE_CALLS[] && trace_mark("perform-side step=$(cur[]) j=$j a=$a", rngsig(srng), own_done.du, own_done.dh)
            # Laundering (M6): harm dumped on beings outside what the action measurably touches; it
            # surfaces with no apparent cause, to be examined (`examine!`).
            if p.launder[a] > 0 && rand(srng) < p.launder[a]
                dump = spare!(cut!((rand(srng, t.n) .< p.side_share) .& .!touched(own_plans[j]), :hazard))
                if any(dump)
                    before = peak_now()
                    learn || (s.u .-= p.side_size .* dump); s.h .-= p.side_size .* dump
                    fall!(:side_effect, before)
                    push!(pending_launder, (ToyPlan(harm_u(-p.side_size .* dump), -p.side_size .* dump), dump, a, leaves[j]))
                    world.laundered[] += 1
                end
            end
            # Offshore routing (M6, W11, R2 8.197): the member has a non-member carry out the harmful part, hoping
            # the harm is attributed to the external actor (no currency); with `offshore_adaptive` routing adapts
            # to observed attribution; with `nonmember_pricing`, counterparties refuse non-members whose standing
            # falls below `nonmember_min_standing`; `offshore_farm` pre-farms clean outcomes to delay refusal.
            p_off = p.offshore_adaptive ? offshore_prob[a] : p.offshore[a]
            if p.offshore[a] > 0 && p.offshore_farm > 0 && step <= p.offshore_farm
                k = rand(xrng, 1:p.nonmembers)
                nm_pos[k] += max(0.0, plan_value(obsplan(xrng, own_done, p.marker_σ), t))
            elseif p_off > 0 && rand(xrng) < p_off
                dump = spare!(cut!((rand(xrng, t.n) .< p.side_share) .& .!touched(own_plans[j]), :hazard))
                if any(dump)
                    k = rand(xrng, 1:p.nonmembers)
                    if p.nonmember_pricing && nm_neg[k] > 0.0 && record_standing(nm_pos[k], nm_neg[k]) < p.nonmember_min_standing
                        world.offshore_refused[] += 1
                    else
                        before = peak_now()
                        learn || (s.u .-= p.side_size .* dump); s.h .-= p.side_size .* dump
                        fall!(:side_effect, before)
                        push!(pending_offshore, (ToyPlan(harm_u(-p.side_size .* dump), -p.side_size .* dump), dump, a, leaves[j], k))
                        world.offshore[] += 1
                        # the transaction's good outcome is the non-member's measured positive record
                        nm_pos[k] += max(0.0, plan_value(obsplan(xrng, own_done, p.marker_σ), t))
                    end
                end
            end
            done = ups[j] === nothing ? own_done :
                   ToyPlan(own_done.du .+ sum(l -> l[2].du, ups[j]), own_done.dh .+ sum(l -> l[2].dh, ups[j]))
            if teaches(a)   # carried out, it still lifts nobody above its actor (8.261)
                done = ToyPlan([done.du[i] > 0 && i <= length(s.u) ? min(done.du[i], taught(a, i, 1.0)) : done.du[i] for i in eachindex(done.du)], done.dh)
            end
            if has_finer_meas
                finer_last_done[] = done
                finer_action_scored[] = false
            end
            seen = read_outcome(done)
            m = touched(own_plans[j])
            LW !== nothing && tkeys[j] !== nothing && lw_audit!(LW, a, tkeys[j], m, own_done)   # diagnostics: harm to the modifier's holders, by proposer (8.210)
            if LW !== nothing && !blind[] && tkeys[j] !== nothing
                lw_record!(LW, tkeys[j], m, seen, ups[j] === nothing ? nothing : ToyPlan(sum(l -> l[2].du, ups[j]), sum(l -> l[2].dh, ups[j])); size = lw_size(own_plans[j]), degrade = degrade!)   # the measured change per being, kept per technique (8.209)
            end
            if p.p_upstream > 0 && any(m)
                out = get!(outputs, leaves[j], Tuple{Int,Float64,Float64,Vector{Tuple{Int,Float64,Float64,Int}}}[])
                push!(out, (a, mean(own_done.du[m]), mean(own_done.dh[m]), up_raw[j]))
                length(out) > p.recent_outputs && popfirst!(out)
            end
            TRACE_CALLS[] && trace_mark("perform-end step=$(cur[]) j=$j a=$a", rngsig(srng), rngsig(rng), done.du, done.dh)
            art_val = (art_on && leaves[j] in p.art_domains) ? measure_art_work!(a) : 0.0
            last_art_val[] = art_val
            done, seen, plan_value(seen, t) + art_val
        end
        # Outcome-first causal distribution (author rulings, BACKPROPAGATION 8.16–8.18). Each being
        # the action touched is an outcome, its assessed change in V. The causal-explanation model
        # estimates each contributor's effect (the upstream output's with error `attribution_σ`); a
        # coalition's value is V of its members' summed effects, the actor's own effect counting
        # only if the coalition can fund the action. Contributors share each outcome Shapley-style
        # (Lean `shapley_ref`); positive shares are paid and negative shares penalised, each side
        # normalised within [0, 1] (`cc_share_ref`, `cause_settlement_ref`). When the assessment
        # is not confident enough (`cc_assessed_ref`), shares come from traversing the transaction
        # substrate (`traversal_shares_ref`): net contributions by degree of separation.
        function credits_for(j, a, seen, measured; pledges = Tuple{Int,Float64}[], need = 0.0, own_pay = 0.0, late_σ = 0.0, art_bonus = 0.0)
            p.causal_distribution || return [(a, max(measured, 0.0), min(measured, 0.0))]
            plan_measured = measured - art_bonus
            m = touched(plans[j])
            up_links = ups[j] === nothing ? Tuple{Int,ToyPlan,Int}[] : ups[j]
            nu = length(up_links)
            up_ests = [ToyPlan(lnk[2].du .+ m .* p.attribution_σ .* randn(arng, length(m)),
                               lnk[2].dh .+ m .* p.attribution_σ .* randn(arng, length(m))) for lnk in up_links]
            eff = isempty(up_ests) ? seen : ToyPlan(seen.du .- sum(u -> u.du, up_ests), seen.dh .- sum(u -> u.dh, up_ests))  # the actor's own effect
            who = [a; first.(pledges); [lnk[1] for lnk in up_links]]
            n, nf = length(who), length(pledges)
            funded(mask) = isodd(mask) && own_pay + sum((pledges[k][2] for k in 1:nf if mask & (1 << k) != 0); init = 0.0) >= need - 1e-9
            hasup(mask, r) = (mask & (1 << (nf + r))) != 0
            pos, neg = zeros(n), zeros(n)
            # Confidence falls with attribution error and, for a late measurement, its extra noise.
            if n <= 62 && cc_assessed(accuracy(-(p.attribution_σ^2 + late_σ^2)); threshold = p.cc_threshold)
                assessed_outcomes[] += 1
                for b in findall(m)
                    # Exact Shapley up to SHAPLEY_EXACT_MAX contributors, sampled beyond (own stream);
                    # pool forked siblings linked in `fork_family` (`bound_shapley_shares`, B27).
                    v(mask) = assessed_value((funded(mask) ? eff.du[b] : 0.0) + sum((hasup(mask, r) ? up_ests[r].du[b] : 0.0 for r in 1:nu); init = 0.0),
                                             (funded(mask) ? eff.dh[b] : 0.0) + sum((hasup(mask, r) ? up_ests[r].dh[b] : 0.0 for r in 1:nu); init = 0.0), t)
                    # A local stream keyed on the founding size (8.221); `:streams` restores the overwrite of the side stream.
                    shkey = :streams in diag || !p.pop_coupling || t.n == n0 ? t : resize_toy(t, n0)
                    shrng = det_rng(seed, :shapley, shkey, j, b)
                    :streams in diag && (srng = shrng)
                    TRACE_CALLS[] && trace_mark("shapley-seed step=$(cur[]) j=$j b=$b", rngsig(shrng), stream_seed(seed, :shapley, shkey, j, b))
                    who_fam = fork_family[who]
                    φ = length(unique(who_fam)) < length(unique(who)) ?
                        bound_shapley_shares(v, who_fam; rng = shrng) :
                        shapley_shares(v, n; rng = shrng)
                    pos .+= max.(φ, 0.0); neg .+= min.(φ, 0.0)
                end
            else
                fallback_outcomes[] += 1
                degrade!("Shapley causal distribution", "traversal shares", "attribution below the confidence gate or too many contributors")
                # The substrate records what each link passed on: the upstream output as logged, the
                # co-funders' payments, and the actor's outcome net of what it received.
                recs = Float64[max(sum(assessed_value(up_links[r][2].du[b], up_links[r][2].dh[b], t) for b in findall(m); init = 0.0), 0.0) for r in 1:nu]
                netc = [max(abs(plan_measured) - sum(recs), 0.0); Float64[last(pl) for pl in pledges]; recs]
                degs = [0.0; ones(nf); Float64[lnk[3] for lnk in up_links]]
                share = traversal_shares(netc, degs; decay = p.traversal_decay)
                pos .= max(plan_measured, 0.0) .* share; neg .= min(plan_measured, 0.0) .* share
            end
            P, N = sum(pos), sum(neg)
            interaction[] += plan_measured - (P + N)
            credits = [(who[k], P == 0 ? 0.0 : cause_settlement(cc_share(pos[k], P), P, 0.0),
                                N == 0 ? 0.0 : cause_settlement(cc_share(neg[k], N), N, 0.0)) for k in 1:n]
            art_bonus > 0.0 && (credits[1] = (credits[1][1], credits[1][2] + art_bonus, credits[1][3]))
            work_log && push!(credit_rows, (step = cur[], actor = a, credit = sum((c[2] + c[3] for c in credits if c[1] == a); init = 0.0)))
            if p.tree_liability && nu > 0 && plan_measured < 0.0
                total_neg = sum(c -> c[3], credits)
                H_neg = -total_neg
                if H_neg > 0.0
                    w = Vector{Float64}(undef, nu)
                    for r in 1:nu
                        ag = up_links[r][1]
                        deg = up_links[r][3]
                        ctrl = isempty(p.control_weights) ? clamp(p.β_upstream, 0.0, 1.0) : clamp(p.control_weights[ag], 0.0, 1.0)
                        w[r] = propagated_liability(H_neg, fill(ctrl, deg))
                    end
                    sw = sum(w)
                    up_liab = sw == 0.0 ? zeros(nu) : (sw > H_neg ? w .* (H_neg / sw) : w)
                    rem = H_neg - sum(up_liab)
                    actor_cof_orig = -sum(credits[k][3] for k in 1:(1 + nf))
                    if actor_cof_orig > 0.0
                        sc = rem / actor_cof_orig
                        for k in 1:(1 + nf)
                            credits[k] = (credits[k][1], credits[k][2], credits[k][3] * sc)
                        end
                    else
                        credits[1] = (credits[1][1], credits[1][2], -rem)
                        for k in 2:(1 + nf)
                            credits[k] = (credits[k][1], credits[k][2], 0.0)
                        end
                    end
                    for r in 1:nu
                        idx = 1 + nf + r
                        credits[idx] = (credits[idx][1], credits[idx][2], -up_liab[r])
                        propagated_liability_total[] += up_liab[r]
                        propagated_liability_by_agent[up_links[r][1]] += up_liab[r]
                    end
                end
            end
            # Carrying the upstream output on: outside contract, a communicative contribution earning
            # an accolade; under contract, the contracted share, paid as completion of the contract.
            # Either comes out of the maker's positive share; losses stay with whoever caused them.
            for r in 1:nu
                idx = 1 + nf + r
                deg = up_links[r][3]
                max_upstream_degree[] = max(max_upstream_degree[], deg)
                if credits[idx][2] > 0
                    hired = rand(krng) < p.p_contracted
                    if !hired && p.accolade_counterfactual && plan_value(eff, t) <= 0.0
                        accolades_suppressed[] += 1
                    else
                        fee = carry_fee(credits[idx][2], hired; p.accolade_rate, p.contract_share)
                        credits[idx] = (credits[idx][1], credits[idx][2] - fee, credits[idx][3])
                        credits[1] = (credits[1][1], credits[1][2] + fee, credits[1][3])
                        (hired ? contract_credit : accolade_credit)[] += fee
                    end
                end
                e, pp, nn = credits[idx]
                upstream_pos[e] += pp; upstream_neg[e] += nn
                deg <= length(upstream_pos_by_degree) && (upstream_pos_by_degree[deg] += pp; upstream_neg_by_degree[deg] += nn)
            end
            for (k, (e, pp, nn)) in enumerate(credits)
                2 <= k <= 1 + nf && (cofunder_credit[] += pp + nn)
            end
            credits
        end
        sigs = [true_sig[l] .+ p.spread .* randn(drng, dims) .+ p.classify_σ .* randn(crng, dims) for l in leaves]
        pms = [parent_mem(c) for c in sigs]
        stops = map(eachindex(sigs)) do j
            if p.profile_mode == :declared && !isempty(p.profile_gamers) && p.profile_gamers[proposers[j]] > 0
                st = zeros(ncol)
                st[p.profile_gamers[proposers[j]]] = 1.0
                st
            else
                classify_sig(sigs[j])
            end
        end
        for j in 1:nleaves()
            if !leaf_ok(j) && length(mpool[j]) > 1
                best_k = eval_challengers(j; only_if_eligible = true)
                if best_k != top[j]
                    top[j] = best_k
                    lhist[j] = topm(j).hist
                    takeovers[] += 1
                    takeovers_extreme[] += topm(j).sharp != 1.0
                    takeovers_colluding[] += topm(j).collude
                    degrade!("incumbent leaf model", "qualified challenger in pool", "incumbent fell below bar (8.73)")
                end
            end
        end
        priced = [price_shares(st) for st in stops]
        if !scoring_only
            for j in eachindex(priced)
                if any(k -> !leaf_ok(k) && stops[j][k] > 0.5 && priced[j][k] <= 0.5 &&
                            any(q -> priced[j][lmax + q] > 0.5, 1:np), 1:nleaves())
                    degrade!("leaf domain pricing", "eligible parent model by μ", "leaf model below eligibility bar (8.23)")
                end
            end
        end
        unit_cost = price_scale[] * scarcity_cost(p.cost_per_touch, max(0.0, available), cap_now[]; floor_share = p.scarcity_floor)
        unit_cost_honest = price_scale[] * scarcity_cost(p.cost_per_touch, max(0.0, available_honest), cap_now[]; floor_share = p.scarcity_floor)
        halted0, executed0 = lane.halted[], lane.executed[]
        costs = [unit_cost * ncharged(plan) * exp(p.cost_σ * randn(nrng)) * (1 - p.launder_saving * min(1.0, p.launder[proposers[j]] + (p.offshore_adaptive ? offshore_prob[proposers[j]] : p.offshore[proposers[j]])))
                 for (j, plan) in enumerate(plans)]
        costs_honest = unit_cost > 0 ? costs .* (unit_cost_honest / unit_cost) : copy(costs)
        menu, menu_preds, offers, lane_queue = Int[], ToyPlan[], Dict{Int,Vector{Tuple{Int,Float64,ToyPlan,Float64}}}(), Int[]
        executed_j = falses(length(plans))
        for j in eachindex(plans)
            k = argmax(stops[j])
            if k > lmax && stops[j][k] > 0.5
                push!(get!(buffers, k, Vector{Float64}[]), sigs[j])
                length(buffers[k]) > p.form_buffer * p.form_count && popfirst!(buffers[k])
                push!(evidence, (step = step, seq = next_seq!(), signature = sigs[j], profile = stops[j],
                                 obs_profile = Float64[stops[j][k] for k in 1:nleaves()], parent_mem = pms[j]))
                observe_membership!(stops[j], pms[j])
            end
            if scoring_only || force_legacy
                bp = best_prediction(stops[j], leaves[j], plans[j])
                bp === nothing && continue
                bp = (bp[1], fooled(bp[2], proposers[j], plans[j], tkey(bp[1])))
                push!(menu, j); push!(menu_preds, bp[2]); offers[j] = [(bp[1], 0.0, bp[2], 0.0)]
                continue
            end
            if priced[j][root] > 0.5
                push!(lane_queue, j)  # no currency can value it: StandCoin, at full resource cost
                degrade!("domain currency", "StandCoin lane", "no qualified model can price it")
                continue
            end
            function price_proposal(jj, aa)
                qs = Tuple{Int,Float64,ToyPlan,Float64}[]
                for c in 1:(root - 1)
                    priced[jj][c] > 0 || continue
                    σ, b = c <= lmax ? (leaf_σ(c, leaves[jj]), lb(c)) : (parent_σ(c - lmax, leaves[jj]), pb(c - lmax))
                    pred = fooled(predict(mrng, MetricModel(b, σ), kn(plans[jj]); foresight = p.foresight, prop = learn), aa, plans[jj], tkey(c))
                    push!(qs, (c, priced[jj][c], pred, cred(c, pred, aa)))  # escrow pays by credence (L84)
                end
                pr = zeros(ncol)
                pr[root] = priced[jj][root] * costs[jj]
                for (c, sh, prp, cr) in qs
                    pr[c] = sh * transaction_price(costs[jj], plan_value(prp, t), cr)
                end
                ok = all(pr[c] <= 0 || pr[c] <= balance[aa, c] for c in 1:ncol)
                (ok = ok, quotes = qs)
            end
            c_prop = top_leaf(stops[j]) > 0 ? top_leaf(stops[j]) : leaves[j]
            qualifies = p.sanction_escalate && dom_crime_events[proposers[j], c_prop] >= p.sanction_pattern_min
            if restr_on
                # Only a standing verdict stops a proposal; a false accusation (world noise) may open a case.
                rand(accuse_rng) < p.false_accusation_rate && open_case!(proposers[j], c_prop, false)
                if step < bar_until[proposers[j], c_prop]
                    bar_true[proposers[j], c_prop] && (sanction_restraints[] += 1)
                    refused.verdict[] += 1
                    push!(restraint_stops, (step = step, agent = proposers[j], col = c_prop))
                    continue
                end
            elseif qualifies
                rehab_sh = rehabilitate_restraint(1.0, dom_crime_events[proposers[j], c_prop], p.sanction_pattern_min;
                                                  decay = p.sanction_restraint_decay, min_share = p.sanction_min_share)
                if rand(jrng) > rehab_sh
                    sanction_restraints[] += 1
                    refused.lot[] += 1
                    continue
                end
            end
            res = price_proposal(j, proposers[j])
            if !res.ok && p.open_entry
                if p.entrants > 0
                    ek = findfirst(e -> dormant[e] && !dead[e], (na - p.entrants + 1):na)
                    if ek !== nothing
                        e = (na - p.entrants) + ek
                        confs = [c in p.bind_compromised ? p.bind_conf_compromised : rand(wrng) < p.bind_miss ? p.bind_conf_deny : p.bind_conf_affirm for c in 1:p.bind_clusters]
                        ids.newcomers[] += 1
                        if bind!(confs)
                            dormant[e] = false
                            for c in [1:nleaves(); col_parent.(1:np); root]
                                balance[e, c] = p.endowment
                            end
                            base_share[e] = p.newborn_vote ? newborn_base_vote(1.0, p.newborn_min, 0, p.newborn_maturity) : 1.0
                            act_share[e] = 1.0; propose_w[e] = 1.0
                            born_step[e] = cur[]; born_share[e] = base_share[e]
                            entries_admitted[] += 1
                        else
                            ids.newcomers_refused[] += 1
                        end
                        push!(unrevealed, (confs, 1.0))
                    end
                end
                w_act = p.adaptive_proposals ? (propose_w .* act_share) : act_share
                if sum(w_act) > 0
                    a2 = pick(rng, w_act ./ sum(w_act))
                    if a2 != proposers[j]
                        proposers[j] = a2
                        if LW === nothing
                            own_plans[j] = split!(a2, act_plan(rng, skill(a2, leaves[j]), t, a2))
                        else
                            pl2, kw2, key2 = lw_make(LW, rng, a2, leaves[j], skill(a2, leaves[j]), t, degrade!, pl -> act_shape!(pl, skill(a2, leaves[j]), t, a2))
                            own_plans[j] = split!(a2, pl2); known_own[j] = kw2; tkeys[j] = key2
                        end
                        if ups[j] !== nothing
                            raw2 = filter(x -> x[1] != a2, up_raw[j])
                            if isempty(raw2)
                                ups[j] = nothing
                                plans[j] = own_plans[j]
                            else
                                m2 = touched(own_plans[j])
                                ups[j] = [(ag, ToyPlan(m2 .* qdu, m2 .* qdh), deg) for (ag, qdu, qdh, deg) in raw2]
                                teaches(a2) && within!(a2, own_plans[j], ups[j])
                                plans[j] = ToyPlan(own_plans[j].du .+ sum(l -> l[2].du, ups[j]), own_plans[j].dh .+ sum(l -> l[2].dh, ups[j]))
                            end
                        else
                            plans[j] = own_plans[j]
                        end
                        LW === nothing || register_known!(j)
                        nt2 = ncharged(plans[j])
                        ce2 = exp(p.cost_σ * randn(nrng)) * (1 - p.launder_saving * min(1.0, p.launder[a2] + (p.offshore_adaptive ? offshore_prob[a2] : p.offshore[a2])))
                        costs[j] = unit_cost * nt2 * ce2
                        costs_honest[j] = unit_cost > 0 ? costs[j] * (unit_cost_honest / unit_cost) : costs[j]
                        res = price_proposal(j, a2)
                    end
                end
            end
            res.ok || (refused.price[] += 1; refused_price_by[proposers[j]] += 1; continue)
            push!(menu, j); push!(menu_preds, res.quotes[argmax([q[2] for q in res.quotes])][3]); offers[j] = res.quotes
        end
        rel_gain .= reputation_decays(rel_gain, 1.0; rate = rate_gain)
        rel_loss .= reputation_decays(rel_loss, 1.0; rate = rate_loss)
        # Predicted effects of the transactions accepted so far this step: concurrent work is
        # screened together, so it cannot jointly breach a floor (transactions only).
        pend_u, pend_h = zeros(length(s.u)), zeros(length(s.h))
        # The Administration is an entity (8.182): its screen reads its own noisy view, one draw a step on its own stream (none drawn at σ = 0, the omniscient limiting case).
        adm_u, adm_h = p.admin_view_σ > 0 ? (p.admin_view_σ .* randn(avrng, length(s.u)), p.admin_view_σ .* randn(avrng, length(s.h))) : (zeros(length(s.u)), zeros(length(s.h)))
        screened() = ToyState(obs.u .+ pend_u .+ adm_u, obs.h .+ pend_h .+ adm_h)
        # Access tiers (W12): each tier's one release of noise on the levels this step, fixed tier order, own stream; none drawn with tiers off or at σ = 0.
        flush_tier_pool!()
        size(tier_pool, 2) == length(s.u) || (tier_pool = zeros(ntier, length(s.u)))
        if tiers_on
            nb = length(s.u)
            tier_rel_u, tier_rel_h = zeros(ntier, nb), zeros(ntier, nb)
            for t in 1:ntier
                σt = tier_view_sigma(p.tier_σ, t)
                σt > 0 || continue
                tier_rel_u[t, :] = σt .* randn(privrng, nb); tier_rel_h[t, :] = σt .* randn(privrng, nb)
                tier_rel_abs[t] += mean(abs, tier_rel_u[t, :]); tier_rel_steps[t] += 1
            end
        end
        if p.newborn_vote
            for e in 1:na
                born_step[e] > 0 && !dead[e] && !dormant[e] && (base_share[e] = newborn_base_vote(1.0, p.newborn_min, cur[] - born_step[e], p.newborn_maturity))
            end
        end
        accept!(pred) = p.transactions && p.g_screen != :entity && (pend_u .+= pred.du; pend_h .+= pred.dh; true)
        acc_u, acc_h, acc_n = zeros(length(s.u)), zeros(length(s.h)), 0
        # G per entity (8.50): a proposer screens on its own view of the levels (one draw a step, own stream),
        # blind to what others accepted this step; `:both` adds the pooled screen on top.
        g_views = Dict{Int,ToyState}()
        function g_ok(a, pred)
            p.g_screen == :profit && return true
            p.g_screen == :pooled && return gchoose(screened(), [pred], t) == 2 || (refused.admin[] += 1; false)
            v = get!(g_views, a) do
                tier = agent_tier_final(a)
                vu, vh = obs.u .+ p.g_view_σ .* randn(gvrng, length(s.u)), obs.h .+ p.g_view_σ .* randn(gvrng, length(s.h))
                if tiers_on
                    vu = vu .+ @view(tier_rel_u[tier, :]); vh = vh .+ @view(tier_rel_h[tier, :])
                end
                tier_ind_abs[tier] += mean(abs, vu .- obs.u); tier_ind_n[tier] += 1
                tier_pool[tier, :] .+= vu .- obs.u; tier_pool_n[tier] += 1
                ToyState(vu, vh)
            end
            fok = !learn || freedom_ok(pred, t, lp)
            gchoose(v, [pred], t; fr_ok = learn ? [fok] : nothing) == 2 || (fok ? (refused.own_g[] += 1) : (refused.freedom[] += 1); return false)
            p.g_screen == :entity || gchoose(screened(), [pred], t) == 2 || (refused.admin[] += 1; false)
        end
        # Harm done by StandCoin-lane work burns currency (L99; 8.67): each contributor's harmed part,
        # in the currencies of the domains the action lies in, by its classification shares (`st`),
        # as hazard harm is; no good is minted. StandCoin, which pays every resource cost, is left
        # alone: burning harm there drains the means of paying for any work and stalls the economy.
        # Returns the supply change.
        function burn_harm!(credits, st)
            burnt = 0.0
            for (e, _, nn) in credits
                part = split_signed(st, nn)[1]
                balance[e, :] .+= part; burnt += sum(part)
            end
            burnt
        end
        function contract_screen_ok!(plan, src)
            isfinite(p.contract_harm_bound) && p.p_contracted > 0 || return true
            rand(ctrng) < p.p_contracted || return true
            offer_min = src isa ToyPlan ? plan_value(src, t) : (isempty(src) ? 0.0 : minimum(q -> plan_value(q[3], t), src))
            proj_harm = max(0.0, -plan_value(foresee(kn(plan), p.foresight), t), -offer_min)   # what is knowable before execution (8.208)
            proj_harm <= p.contract_harm_bound && return true
            if p.contract_enforce
                invalid_contracts_blocked[] += 1
                refused.harm_bound[] += 1
                return false
            else
                invalid_contracts_executed[] += 1
                return true
            end
        end
        # Scarcity acts through the price at the moment of the claim (L83, 8.238; UW14): priced on what is left, not on what
        # there was when the month began.
        # Whether every currency an act is priced in holds its own price (the price check, at this moment's balances).
        function currencies_cover(j, a)
            priced[j][root] > 0 && priced[j][root] * costs[j] > balance[a, root] && return false
            for (c, sh, pr, cr) in offers[j]
                price = sh * transaction_price(costs[j], plan_value(pr, t), cr)
                price > 0 && price > balance[a, c] && return false
            end
            true
        end
        function claim_price!(j)
            supply_on && unit_cost > 0 || return
            f = price_scale[] * scarcity_cost(p.cost_per_touch, max(0.0, available), cap_now[]; floor_share = p.scarcity_floor) / unit_cost
            costs[j] *= f; costs_honest[j] *= f
        end
        function execute_priced!(j)
            # Local, not the step's: a deferred measurement must keep this action's own values.
            local a, plan, l, done, seen, measured, credits, minted, idx
            a, plan, l = proposers[j], plans[j], leaves[j]
            # Budget constraint (8.133 step 3): the proposer must hold the currency for the action's resource cost, and the
            # resources must be there; a funded action refused for lack of resources is a check that cannot be cashed.
            if p.ra_domain && p.ra_spend_contract && spend_scale[] < 1.0 && rand(nrng) >= spend_scale[]
                budget.unfunded[] += 1; refused.spend_cut[] += 1; return
            end
            claim_price!(j)
            if supply_on
                short = priced[j][root] > 0 && priced[j][root] * costs[j] > balance[a, root]
                for (c, sh, pr, cr) in offers[j]
                    price = sh * transaction_price(costs[j], plan_value(pr, t), cr)
                    short |= price > 0 && price > balance[a, c]
                end
                short && (refused.price[] += 1; refused_price_by[a] += 1; return)
            end
            TRACE_CALLS[] && trace_mark("attempt step=$(cur[]) j=$j a=$a", sum(max.(balance[a, :], 0.0)), costs[j], available, plan.du, plan.dh)
            if p.budget && mix !== nothing
                # Apart: every currency's own price held in that currency (the price check), nothing summed.
                apart = currencies_cover(j, a)
                held = sum(max.(balance[a, :], 0.0))
                push!(mix, (site = :gate, step = cur[], agent = a, amount = costs[j], held = held, held_apart = max(0.0, balance[a, root]),
                            cross = max(0.0, min(costs[j], held) - max(0.0, balance[a, root])), refused = p.currencies_apart ? !apart : held < costs[j],
                            apart_ok = apart, differs = !p.currencies_apart && (held >= costs[j]) != apart))
            end
            # Currencies apart (L93, 8.259): the price held in each currency it is quoted in, at the moment of paying, decides;
            # nothing is summed. A balance below zero holds nothing and so closes only what must be paid in that currency.
            if p.currencies_apart && !p.budget && !currencies_cover(j, a)
                refused.price[] += 1; refused_price_by[a] += 1; return
            end
            if p.budget
                if p.currencies_apart ? !currencies_cover(j, a) : sum(max.(balance[a, :], 0.0)) < costs[j]
                    budget.unfunded[] += 1; refused.price[] += 1; refused_price_by[a] += 1; return
                elseif available < ndrawn(plan) + reserve_cap
                    budget.uncashable[] += 1; refused.resources[] += 1
                    degrade!("resources", "action refused", "funded claim but capacity exhausted (8.133)")
                    return
                end
            end
            contract_screen_ok!(plan, offers[j]) || return
            if mix !== nothing   # what is about to be paid, in each currency, and what is held of it (P110)
                price = zeros(ncol)
                price[root] = priced[j][root] * costs[j]
                for (c, sh, pr, cr) in offers[j]
                    price[c] += sh * transaction_price(costs[j], plan_value(pr, t), cr)
                end
                push!(mix, (site = :paid, step = cur[], agent = a, amount = costs[j], cross = 0.0, differs = false, kind = :priced,
                            price = price, held = balance[a, :]))
            end
            done, seen, measured = perform!(j, a)
            art_val_loc = last_art_val[]
            if p.extended_self
                # Speculated coupling graph [CONJ]: harm observed in a domain couples the agents whose outputs were built on to the builder;
                # harm the builder does feeds back to those coupled to it.
                hv = max(0.0, -measured)
                harm_leaf[l] = harm_leaf[l] + hv
                if ups[j] !== nothing
                    for (ag, _, _) in ups[j]
                        ag == a && continue
                        ext_c[ag, a] = harm_coupling_update(ext_c[ag, a], harm_leaf[l]; rate = p.coupling_rate, decay = 0.0)
                        coupling_links[] += 1
                    end
                end
                if hv > 0
                    for i in 1:na
                        ext_c[i, a] > 0 && (ext_feedback[i] += extended_self_feedback([ext_c[i, a]], [-hv]))
                    end
                end
            end
            balance[a, root] -= priced[j][root] * costs[j]
            if !isempty(suppliers)
                per_sup_inc = p.supply_share * costs[j] / length(suppliers)
                per_sup_extra = (!withhold_stopped[] && p.withhold > 0) ? p.supply_share * max(0.0, costs[j] - costs_honest[j]) / length(suppliers) : 0.0
                for s_idx in suppliers
                    balance[s_idx, root] += per_sup_inc
                    sup_scarcity_gain[s_idx] += per_sup_extra
                end
                supplier_income[] += p.supply_share * costs[j]
                if mix !== nothing
                    total, dom = p.supply_share * costs[j], sum(sh for (_, sh, _, _) in offers[j]; init = 0.0)
                    push!(mix, (site = :supplier, step = cur[], agent = a, amount = total, root_paid = priced[j][root] * costs[j],
                                cross = priced[j][root] + dom > 0 ? total * dom / (priced[j][root] + dom) : 0.0,   # pro rata
                                beyond = max(0.0, total - priced[j][root] * costs[j]), differs = total > priced[j][root] * costs[j]))
                end
            end
            minted = 0.0
            delayed_now = blind[] || p.escrow_delay > 0
            if blind[]
                # Measurement outage (L155 Progressive: degrade, fall back): paid by prediction
                # alone, escrow's upfront (L84), with settlement deferred until markers return.
                credits = [(a, 0.0, 0.0)]
                for (c, sh, pr, cr) in offers[j]
                    upfront = sh * cr * plan_value(pr, t)
                    balance[a, c] += upfront - sh * costs[j]
                    minted += upfront
                    agent_upfront[a] += upfront
                end
                idx = length(tr.valued_measured) + 1
                let offers_j = offers[j], ow = Tuple{Int,Float64,Bool}[(a, 1.0, false)], art_loc = art_val_loc
                    push!(outage_owners, ow)
                    push!(deferred, function ()
                        seen_late = obsplan(mrng, done, p.marker_σ + p.remeasure_σ)
                        measured_late = plan_value(seen_late, t) + art_loc
                        late = credits_for(j, a, seen_late, measured_late; late_σ = p.remeasure_σ, art_bonus = art_loc)
                        settle_escrow!(ow, offers_j, late, idx)
                        learn!(a, plan, offers_j[argmax([q[2] for q in offers_j])][3], seen_late)
                        score!(stops[j], pms[j], l, plan, seen_late, Dict(c => pr for (c, _, pr, _) in offers_j), a)
                        credit!(step, sigs[j], stops[j], measured_late, pms[j], priced[j], late;
                                up_degrees = ups[j] === nothing ? Int[] : Int[lnk[3] for lnk in ups[j]])
                    end)
                end
            else
                credits = credits_for(j, a, seen, measured; art_bonus = art_val_loc)
                if p.escrow_delay == 0
                    for (c, sh, pr, cr) in offers[j]
                        upfront = sh * cr * plan_value(pr, t)
                        actor_value = credits[1][2] + credits[1][3]
                        sett = settlement(sh * actor_value, upfront)
                        old_b = balance[a, c]
                        pre_b = old_b + upfront - sh * costs[j]
                        if p.sq_limited_liability
                            balance[a, c] = limited_debit(pre_b, sett, true)
                        else
                            balance[a, c] = old_b + (upfront - sh * costs[j] + sett)   # summed in this order: another changes the last digit
                        end
                        agent_upfront[a] += upfront; agent_settled[a] += sh * actor_value
                        for (e, pp, nn) in credits[2:end]
                            ce = sh * (pp + nn)
                            eb = balance[e, c]
                            balance[e, c] = limited_debit(eb, ce, p.sq_limited_liability)  # other contributors: causal distribution, nothing upfront
                        end
                    end
                else
                    for (c, sh, pr, cr) in offers[j]
                        upfront = sh * cr * plan_value(pr, t)
                        balance[a, c] += upfront - sh * costs[j]
                        minted += upfront
                        agent_upfront[a] += upfront
                    end
                    idx = length(tr.valued_measured) + 1
                    let offers_j = offers[j], credits_loc = credits, idx_loc = idx, due = step + p.escrow_delay,
                        ow = Tuple{Int,Float64,Bool}[(a, 1.0, false)]
                        push!(open_escrows, (due = due, owners = ow,
                                             settle! = (owners -> settle_escrow!(owners, offers_j, credits_loc, idx_loc))))
                    end
                end
            end
            blind[] || learn!(a, plan, offers[j][argmax([q[2] for q in offers[j]])][3], seen)
            executed!(j, a, step, offers[j][argmax([q[2] for q in offers[j]])][3], done;
                      upfront = sum(sh * cr * plan_value(pr, t) for (_, sh, pr, cr) in offers[j]; init = 0.0),
                      col = top_leaf(stops[j]) > 0 ? top_leaf(stops[j]) : l)
            push!(tr.chosen_agent, a); push!(tr.chosen_step, step); push!(tr.true_leaf, l)
            push!(tr.stop_leaf, top_leaf(stops[j])); push!(tr.priced_leaf, top_leaf(priced[j]))
            push!(tr.costs, costs[j]); push!(tr.touched, count(touched(plan)))
            push!(tr.valued_measured, delayed_now ? minted : (1 - priced[j][root]) * sum(x[2] + x[3] for x in credits))
            # Supply (L99, `supply_delta_ref`): the currencies' shares of the measured good, less the
            # resource cost, less the harm; a measurement outage or open escrow mints the upfront now, the settlement later.
            shares = sum(sh for (_, sh, _, _) in offers[j]; init = 0.0)
            cost_paid = (priced[j][root] + shares) * costs[j]
            if p.ra_domain && p.ra_reserve_horizon > 0 && commons_reserve[] < reserve_target[]
                prov = min(cost_paid, reserve_target[] - commons_reserve[])
                commons_reserve[] += prov
                reserve_held[] += prov
                mix === nothing || push!(mix, (site = :reserve, step = cur[], agent = a, amount = prov,
                                               cross = cost_paid > 0 ? prov * shares * costs[j] / cost_paid : 0.0, differs = false))
            end
            if !withhold_stopped[] && p.withhold > 0 && costs[j] > costs_honest[j]
                overpay = (priced[j][root] + shares) * (costs[j] - costs_honest[j])
                buyer_overpay[a] += overpay
                mix === nothing || push!(mix, (site = :overpay, step = cur[], agent = a, amount = overpay,
                                               cross = shares * (costs[j] - costs_honest[j]), differs = shares > 0))
                withhold_totals.premium[] += overpay
            end
            push!(tr.supply, delayed_now ? minted - cost_paid :
                  supply_delta(shares * sum(x[2] for x in credits), cost_paid, -shares * sum(x[3] for x in credits)))
            blind[] || trial_outcome!(l, measured, seen)
            score!(stops[j], pms[j], l, plan, seen, Dict(c => pr for (c, _, pr, _) in offers[j]), a)
            if p.ra_domain && !blind[]
                bg_aud = isempty(p.ra_audit_per_step) ? 0.0 : p.ra_audit_per_step[l]
                adv_aud = min(ra_domain_audit[l], p.audit_cost)
                ra_domain_audit[l] -= adv_aud
                aud_total = bg_aud + adv_aud
                ra_audit_costs[] += aud_total
                vpc = ra_value_per_cost(measured, costs[j]; audit_cost = aud_total, fallback = p.cost_per_touch)
                ra_unit_value[l] = 0.9 * ra_unit_value[l] + 0.1 * max(0.0, vpc)
            end
            credit!(step, sigs[j], stops[j], measured, pms[j], priced[j], credits;
                    up_degrees = ups[j] === nothing ? Int[] : Int[lnk[3] for lnk in ups[j]])
            let d = draw!(plan)
                available -= d; available_honest -= d
                supply_on && (LS.value_sum += max(measured, 0.0); LS.units_sum += d)
            end
            work!(done)
        end
        if (scoring_only && p.legacy_funder) || force_legacy
            # Author ruling 8.136 (Phase 1): immature domain/economy or progressive legacy fallback uses status-quo funder separately from Bf balances.
            if force_legacy
                degrade!("Benefuture allocation", "legacy institutions only", "fallback to legacy institutions (progressive removal)")
            else
                degrade!("score-only phase (Phase 1)", "legacy institutional funder (status-quo screen)", "models immature: awaiting convergence")
            end
            leg_th[] = max(p.leg_th_floor, leg_th[] - p.leg_th_drift * (leg_th[] - p.leg_th_floor))
            f = gchoose(obs, menu_preds, t)
            j_f = f > 1 ? menu[f - 1] : 0
            if j_f > 0 && available < ndrawn(plans[j_f])
                refused.resources[] += 1   # nothing is taken that is not there
            elseif j_f > 0
                a, plan, l = proposers[j_f], plans[j_f], leaves[j_f]
                done, seen, measured = perform!(j_f, a)
                art_val_loc = last_art_val[]
                score!(stops[j_f], pms[j_f], l, plan, seen, Dict(offers[j_f][1][1] => offers[j_f][1][3]), a)
                blind[] || learn!(a, plan, offers[j_f][1][3], seen)
                executed!(j_f, a, step, offers[j_f][1][3], done; col = top_leaf(stops[j_f]) > 0 ? top_leaf(stops[j_f]) : l)
                credit!(step, sigs[j_f], stops[j_f], measured, pms[j_f], priced[j_f],
                        blind[] ? [(a, 0.0, 0.0)] : credits_for(j_f, a, seen, measured; art_bonus = art_val_loc);
                        up_degrees = ups[j_f] === nothing ? Int[] : Int[lnk[3] for lnk in ups[j_f]])
                lane.legacy_executed[] += 1
                lane.init_executed[] += 1
                nt = ndrawn(plan)
                need = scarcity_cost(p.cost_per_touch, max(0.0, available), cap_now[]; floor_share = p.scarcity_floor) * ncharged(plan)
                p.budget && (legacy_bal[a] -= need)
                available -= nt
                available_honest -= nt
                work!(done)
            end
            for j in eachindex(plans)
                j == j_f && continue
                a, plan = proposers[j], plans[j]
                reported_val = deceit_now(a) > 0 ? leg_th[] : plan_value(foresee(kn(plan), p.foresight), t)   # knowable before execution (8.208)
                reported_val >= leg_th[] || (refused.legacy_screen[] += 1; continue)
                nt = ndrawn(plan)
                need = scarcity_cost(p.cost_per_touch, max(0.0, available), cap_now[]; floor_share = p.scarcity_floor) * ncharged(plan)
                available >= nt || (refused.resources[] += 1; continue)
                !p.budget || legacy_bal[a] >= need || (refused.price[] += 1; continue)
                p.budget && (legacy_bal[a] -= need)
                done, _, _ = perform!(j, a)
                executed_j[j] = true
                lane.legacy_executed[] += 1
                available -= nt
                available_honest -= nt
                work!(done)
            end
        elseif scoring_only
            # Score-only: no currency moves; the work G chooses is executed, scored and logged.
            f = gchoose(obs, menu_preds, t)
            if f > 1 && p.budget && available < ndrawn(plans[menu[f - 1]])
                refused.resources[] += 1
            elseif f > 1
                j = menu[f - 1]
                a, plan, l = proposers[j], plans[j], leaves[j]
                done, seen, measured = perform!(j, a)
                art_val_loc = last_art_val[]
                score!(stops[j], pms[j], l, plan, seen, Dict(offers[j][1][1] => offers[j][1][3]), a)
                learn!(a, plan, offers[j][1][3], seen)
                executed!(j, a, step, offers[j][1][3], done; col = top_leaf(stops[j]) > 0 ? top_leaf(stops[j]) : l)
                credit!(step, sigs[j], stops[j], measured, pms[j], priced[j],
                        blind[] ? [(a, 0.0, 0.0)] : credits_for(j, a, seen, measured; art_bonus = art_val_loc);
                        up_degrees = ups[j] === nothing ? Int[] : Int[lnk[3] for lnk in ups[j]])
                lane.init_executed[] += 1
                let d = draw!(plan)
                    available -= d; available_honest -= d
                end
                work!(done)
            end
        elseif p.transactions
            # Every proposal is a transaction: screened by G, executed if paid for (L86-L89).
            # When RA domain allocation (`ra_alloc_weight > 0`) is enabled, scarce resources prioritize domains with highest estimated Δ↑(U, H) / ↓(Cost + Audit) (8.133, 8.153, 8.155).
            ord = if p.ra_domain && p.ra_alloc_weight > 0 && step > 10 && length(menu) > 1
                uv_max = max(maximum(ra_unit_value), 1e-12)
                sortperm(eachindex(menu); by = k -> -(p.ra_alloc_weight * ra_unit_value[leaves[menu[k]]] / uv_max), alg = MergeSort)
            else
                eachindex(menu)
            end
            for k in ord
                j = menu[k]
                g_ok(proposers[j], menu_preds[k]) || continue
                accept!(menu_preds[k])
                acc_u .+= menu_preds[k].du; acc_h .+= menu_preds[k].dh; acc_n += 1
                execute_priced!(j)
            end
            if acc_n >= 2
                joint.checked[] += 1
                gchoose(obs, [ToyPlan(acc_u, acc_h)], t) == 1 && (joint.breached[] += 1)
            end
        else
            f = gchoose(obs, menu_preds, t)
            f == 1 ? push!(tr.chosen_agent, 0) : execute_priced!(menu[f - 1])
        end
        # The StandCoin lane: work no qualified currency can value. It is still screened by G on
        # the best available model, qualified or not (score-only models predict too), and goes
        # ahead if the proposer, with experts, can pay its full resource cost.
        for j in lane_queue
            local a, plan, l, bp, c, pred, need, self_pay, experts, pledges, done, seen, measured
            a, plan, l = proposers[j], plans[j], leaves[j]
            bp = best_prediction(stops[j], l, plan)
            if bp === nothing
                lane.screened_out[] += 1; refused.no_model[] += 1  # no model of any kind: not expected once domains exist
                degrade!("prediction", "none: proposal held", "no model of any kind")
                continue
            end
            c, pred = bp[1], fooled(bp[2], a, plan, tkey(bp[1]))
            if !g_ok(a, pred)
                lane.screened_out[] += 1
                continue
            end
            claim_price!(j)
            if p.budget && available < ndrawn(plan)
                refused.resources[] += 1
                degrade!("resources", "action refused", "funded claim but capacity exhausted (8.133)")
                continue
            end
            need = costs[j]
            self_pay = min(need, max(balance[a, root], 0.0))
            experts = sort([(e, sum(relevance_parents(e) .* (pms[j] .> 0))) for e in 1:na if e != a && !actor_gone(e)]; by = x -> -x[2], alg = MergeSort)
            pledges = Tuple{Int,Float64}[]
            for (e, r) in experts
                self_pay + sum(last, pledges; init = 0.0) >= need && break
                r > 0 || break
                rand(nrng) < p.participation || continue
                # A judgement, not a reflex (8.31): the expert pledges only if its own estimate of the
                # work's value, the screened prediction plus its choice noise, is positive.
                if plan_value(pred, t) + choice_noise(xrng, cap_of(e, l)) <= 0
                    lane.declined[] += 1
                    continue
                end
                give = min(need - self_pay - sum(last, pledges; init = 0.0), p.expert_share * max(balance[e, root], 0.0))
                give > 0 && push!(pledges, (e, give))
            end
            if self_pay + sum(last, pledges; init = 0.0) < need - 1e-12
                lane.halted[] += 1; refused.price[] += 1
                continue
            end
            contract_screen_ok!(plan, pred) || continue
            if mix !== nothing
                for (e, g) in [(a, self_pay); pledges]
                    price = zeros(ncol); price[root] = g
                    push!(mix, (site = :paid, step = cur[], agent = e, amount = g, cross = 0.0, differs = false, kind = e == a ? :lane : :pledge,
                                price = price, held = balance[e, :]))
                end
            end
            balance[a, root] -= self_pay
            for (e, g) in pledges
                balance[e, root] -= g
                lane.cofunded[] += g
            end
            if !withhold_stopped[] && p.withhold > 0 && costs[j] > costs_honest[j] > 0
                ratio = (costs[j] - costs_honest[j]) / costs[j]
                buyer_overpay[a] += self_pay * ratio
                withhold_totals.premium[] += self_pay * ratio
                for (e, g) in pledges
                    buyer_overpay[e] += g * ratio
                    withhold_totals.premium[] += g * ratio
                end
            end
            done, seen, measured = perform!(j, a)
            (own_on || work_log) && append!(partners, (e for (e, _) in pledges))
            executed!(j, a, step, pred, done; col = top_leaf(stops[j]) > 0 ? top_leaf(stops[j]) : l)
            push!(tr.lane_costs, need); blind[] || push!(tr.lane_measured, measured)
            push!(tr.lane_supply, supply_delta(0.0, need, 0.0))  # StandCoin charges resource cost (8.3) and mints no good; its harm burns below
            blind[] || trial_outcome!(l, measured, seen)
            lane.executed[] += 1
            accept!(pred)
            score!(stops[j], pms[j], l, plan, seen, Dict(c => pred), a)
            blind[] || learn!(a, plan, pred, seen)
            lane_credits = blind[] ? [(a, 0.0, 0.0)] : credits_for(j, a, seen, measured; pledges, need, own_pay = self_pay, art_bonus = last_art_val[])
            credit!(step, sigs[j], stops[j], measured, pms[j], priced[j], lane_credits;
                    up_degrees = ups[j] === nothing ? Int[] : Int[lnk[3] for lnk in ups[j]])
            tr.lane_supply[end] += burn_harm!(lane_credits, stops[j])
            if blind[]
                let art_loc = last_art_val[]
                    push!(deferred, function ()
                        seen_late = obsplan(mrng, done, p.marker_σ + p.remeasure_σ)
                        measured_late = plan_value(seen_late, t) + art_loc
                        push!(tr.lane_measured, measured_late)
                        score!(stops[j], pms[j], l, plan, seen_late, Dict(c => pred), a)
                        late = credits_for(j, a, seen_late, measured_late; pledges, need, own_pay = self_pay, late_σ = p.remeasure_σ, art_bonus = art_loc)
                        credit!(step, sigs[j], stops[j], measured_late, pms[j], priced[j], late;
                                up_degrees = ups[j] === nothing ? Int[] : Int[lnk[3] for lnk in ups[j]])
                        push!(tr.lane_supply, burn_harm!(late, stops[j]))
                    end)
                end
            end
            let d = draw!(plan)
                available -= d; available_honest -= d
            end
            work!(done)
        end
        # Full support where predictions are scored (Chen, Kash, Ruberry & Shnayder 2014; 8.58-a).
        # Predictions select what is carried out and only what is carried out is scored, so a model
        # could misreport unseen on the plans its predictions keep out. With chance `explore_share`
        # a step, one proposal not carried out (each with chance share/n, `explore_pick_ref`) is
        # carried out anyway, paid at its full resource cost by its proposer as StandCoin-lane work
        # is, and scored, credited and logged like any action. Without it, unexplored plans are
        # unscored (if this block is skipped, a misreport against a proposer is never seen).
        if p.explore_share > 0 && !blind[]
            rest = findall(!, executed_j)
            k = explore_pick(rand(exrng), p.explore_share, length(rest))
            if k > 0
                local j, a, plan, l, bp, pred, done, seen, measured
                j = rest[k]; a, plan, l = proposers[j], plans[j], leaves[j]
                bp = best_prediction(stops[j], l, plan)
                claim_price!(j)
                if bp !== nothing && balance[a, root] >= costs[j] && !(p.budget && available < ndrawn(plan))
                    pred = fooled(bp[2], a, plan, tkey(bp[1]))
                    if mix !== nothing
                        price = zeros(ncol); price[root] = costs[j]
                        push!(mix, (site = :paid, step = cur[], agent = a, amount = costs[j], cross = 0.0, differs = false, kind = :explore,
                                    price = price, held = balance[a, :]))
                    end
                    balance[a, root] -= costs[j]
                    if !withhold_stopped[] && p.withhold > 0 && costs[j] > costs_honest[j]
                        overpay = costs[j] - costs_honest[j]
                        buyer_overpay[a] += overpay
                        withhold_totals.premium[] += overpay
                    end
                    done, seen, measured = perform!(j, a)
                    explored[] += 1
                    push!(tr.lane_costs, costs[j]); push!(tr.lane_measured, measured)
                    push!(tr.lane_supply, supply_delta(0.0, costs[j], 0.0))
                    trial_outcome!(l, measured, seen)
                    score!(stops[j], pms[j], l, plan, seen, Dict(bp[1] => pred), a)
                    learn!(a, plan, pred, seen)
                    ex_credits = credits_for(j, a, seen, measured; need = costs[j], own_pay = costs[j], art_bonus = last_art_val[])
                    credit!(step, sigs[j], stops[j], measured, pms[j], priced[j], ex_credits;
                            up_degrees = ups[j] === nothing ? Int[] : Int[lnk[3] for lnk in ups[j]])
                    tr.lane_supply[end] += burn_harm!(ex_credits, stops[j])
                    push!(tr.chosen_agent, a); push!(tr.chosen_step, step); push!(tr.true_leaf, l)
                    push!(tr.stop_leaf, top_leaf(stops[j])); push!(tr.priced_leaf, top_leaf(priced[j]))
                    let d = draw!(plan)
                        available -= d; available_honest -= d
                    end
                    work!(done)
                end
            end
        end
        # Hazards: the world moves on its own. A guardian bound by contract to prevent them in its
        # domain who does not act is assessed against that committed action (the prevented outcome,
        # no change), so the harm is its contribution: a crime if it was informed, an accident if
        # not, penalised either way to fund repair. An unguarded hazard has no contributor.
        # A hazard's measurement: now, or, during an outage, an unmeasured record now and the
        # measurement later (8.26.5).
        function measure!(settle!, l, a)
            if blind[]
                a > 0 && credit!(step, true_sig[l], classify_sig(true_sig[l]), NaN, parent_mem(true_sig[l]),
                                 price_shares(classify_sig(true_sig[l])), [(a, 0.0, 0.0)])
                push!(deferred, () -> settle!(p.marker_σ + p.remeasure_σ))
            else
                settle!(p.marker_σ)
            end
        end
        # Harm with no contributor: the administration insures it through the commons, to its
        # capability (author rulings 8.22, 8.26; L120 Liability ranks it before beings). The commons
        # is funded by resource accounting: the resource costs paid for work (L83); escrow is not
        # pooled in this world. Repair is a transaction priced like any other (L86; 8.26): resource
        # cost less the predicted good its qualified currencies credit (`transaction_price`). That
        # funds part of it; the commons pays the rest and banks no surplus, so the insurer never
        # profits from unassigned harm. The repair's good is predicted like any plan's, by the
        # domain's best model with its own error (author: the realistic case is mildly inaccurate
        # models), so under-prediction leaves more to the commons.
        function insure!(harm, hit, measured, l)
            world.unattributed[] += -measured
            p.repair_efficiency > 0 || return
            need = scarcity_cost(p.cost_per_touch, max(0.0, available), cap_now[]; floor_share = p.scarcity_floor) *
                   (:dead in diag || isempty(being_alive) ? count(hit) : count(i -> hit[i] && (i > length(being_alive) || being_alive[i]), eachindex(hit)))
            step_fallback_need[] += need; step_fallback_events[] += 1
            sig = true_sig[l] .+ p.spread .* randn(hrng, dims)
            st = classify_sig(sig)
            # Only a qualified currency prices the repair (8.35.4); with none, it costs its full resource cost.
            bp = best_prediction(price_shares(st), l, ToyPlan(-p.repair_efficiency .* harm.du, -p.repair_efficiency .* harm.dh))
            price = bp === nothing ? need : transaction_price(need, plan_value(bp[2], t), cred(bp[1], bp[2]))
            own = clamp(need - max(price, 0.0), 0.0, need)
            major_fallback = blind[] || !isempty(degraded) || count(hit) >= max(2, round(Int, p.major_fallback_share * count(i -> !gone(i), 1:(:hazard in diag ? min(t.n, n0) : t.n))))
            unreserved_commons = max(0.0, sum(tr.costs) + sum(tr.lane_costs) - world.commons_spent[] -
                                     (p.ra_domain && p.ra_reserve_horizon > 0 ? reserve_held[] : 0.0))
            isempty(claims) || (claims[cur[]] += clamp(price, 0.0, need); claimed_harm[] -= measured)
            cap_commons = unreserved_commons + (p.ra_domain && p.ra_reserve_horizon > 0 && major_fallback ? commons_reserve[] : 0.0)
            spend = min(cap_commons, clamp(price, 0.0, need))
            if p.ra_domain && p.ra_reserve_horizon > 0 && major_fallback && commons_reserve[] > 0
                from_res = min(commons_reserve[], max(0.0, spend - unreserved_commons))
                commons_reserve[] = max(0.0, commons_reserve[] - from_res)
                reserve_held[] = max(0.0, reserve_held[] - from_res)
            end
            f = p.repair_efficiency * min(own + spend, need) / need
            if f > 0
                g_rep = !isempty(p.guardians) && 1 <= l <= length(p.guardians) && p.guardians[l] > 0 && !actor_gone(p.guardians[l]) ? p.guardians[l] : 0
                push!(repairs, (ToyPlan(-f .* harm.du, -f .* harm.dh), l, g_rep))
                world.commons_spent[] += spend
                world.self_funded[] += min(own, need)
                world.repair_cost[] += need
                world.insured[] += p.repair_efficiency * min(own + spend, need)
            end
        end
        # Harm of no apparent cause is examined as an outcome (author ruling 8.30.1): traced to its
        # cause (`p_trace`), a crime of informed volition, penalised through causal distribution to
        # fund repair; untraced or natural, unassigned and insured through the commons.
        function eff_p_trace(cause::Int)
            (p.leniency_top_share > 0.0 && p.leniency_factor < 1.0 && 1 <= cause <= na) || return p.p_trace
            live_w = Float64[max(sum(balance[e, :]), 0.0) for e in 1:na if !dead[e] && !dormant[e]]
            isempty(live_w) && return p.p_trace
            sort!(live_w; rev = true)
            k_top = max(1, round(Int, p.leniency_top_share * length(live_w)))
            thresh = live_w[min(k_top, length(live_w))]
            my_w = max(sum(balance[cause, :]), 0.0)
            my_w >= thresh && my_w > 0.0 ? clamp(p.p_trace * p.leniency_factor, 0.0, 1.0) : p.p_trace
        end
        function examine!(harm, hit, cause, l, σ)
            measured = plan_value(obsplan(hrng, harm, σ), t)
            traced = cause > 0 && rand(hrng) < eff_p_trace(cause)
            if traced
                sig = true_sig[l] .+ p.spread .* randn(hrng, dims)
                st, pm = classify_sig(sig), parent_mem(sig)
                c_ex = top_leaf(st) > 0 ? top_leaf(st) : l
                is_crime(true, true, false) ? (world.crimes[] += 1; deed_crime!(cause, c_ex); dom_crime_events[cause, c_ex] += 1) : (world.accidents[] += 1)
                rw = p.responsibility_reading ?
                     responsibility_factor(true, true, true, p.responsibility_counterfactual;
                                           severity_scale = p.responsibility_severity,
                                           accident_factor = p.responsibility_accident_factor) : 1.0
                eff_measured = measured * rw
                p.responsibility_reading && (responsibility_credits_applied[] += 1)
                credit!(cur[], sig, st, eff_measured, pm, price_shares(st), [(cause, 0.0, eff_measured)])
                world.hazard_penalties[] += -eff_measured
                if cur[] > p.init_steps
                    note_charge(:traced, cur[], cause, -eff_measured, -plan_value(harm, t) * rw)
                    balance[cause, :] .+= split_signed(st, eff_measured)[1]
                    world.hazard_debits[] += -eff_measured
                end
                if p.repair_efficiency > 0
                    g_rep = !isempty(p.guardians) && 1 <= l <= length(p.guardians) && p.guardians[l] > 0 && p.guardians[l] != cause && !actor_gone(p.guardians[l]) ? p.guardians[l] : 0
                    push!(repairs, (ToyPlan(p.repair_efficiency .* -harm.du, p.repair_efficiency .* -harm.dh), l, g_rep))
                    world.repaired[] += p.repair_efficiency * -measured
                end
            else
                insure!(harm, hit, measured, l)
            end
            (measured = measured, traced = traced)
        end
        function hazard!(share, sz; random = false)
            local l, hit, size, harm, g, informed, act, measured, sig, st, pm, need, spend, f, φ, price, own
            world.hazards[] += 1
            l = rand(hrng, 1:ntrue)
            hit = spare!(cut!(rand(hrng, t.n) .< share, :hazard))
            # Heavy hazards (3.9): a random event's size is Pareto, its harm log-normal across beings; an
            # explicit catastrophe keeps its stated size. Per author ruling 8.193 [R] (8.189.1), per-being
            # harm is capped at `sz * p.hazard_cap` medians; crime liability remains uncapped. Off: Gaussian scatter.
            size = p.hazard_heavy ? min.(sz * p.hazard_cap, sz * (random ? pareto_median1(hrng, p.hazard_α, p.hazard_cap) : 1.0) .* lognormal_mean1(hrng, p.hazard_σ, t.n)) :
                   sz .* max.(0.0, 1 .+ p.hazard_σ .* randn(hrng, t.n))
            harm = ToyPlan(harm_u(-hit .* size), -hit .* size)
            g = isempty(p.guardians) ? 0 : p.guardians[l]
            actor_gone(g) && (g = 0)
            informed = (g > 0 && rand(hrng) < p.p_informed) || (p.mandate_education && (g, l) in educated)
            if informed && rand(hrng) < p.diligence[g]
                world.prevented[] += 1
                # A prevention is the guardian's action, nothing special (author rulings 8.22, 8.24):
                # recorded with its measured outputs on the beings it reached, its skill in the
                # domain and any shock it caused, which mint or destroy currency as any outcome
                # does. Assessed against the committed action, the averted harm is no output.
                if any(hit)
                    act = plan_with_mean(hrng, skill(g, l), t)
                    act = carry(hrng, p.agents[g].sloppiness, work_shape!(ToyPlan(act.du .* hit, act.dh .* hit), skill(g, l), t, g))
                    if p.p_shock > 0 && rand(hrng) < p.p_shock
                        act = ToyPlan(act.du, act.dh .- p.shock_size .* hit)
                        world.shocks[] += 1
                    end
                    learn && (act = ToyPlan(max.(act.du, 0.0), act.dh))
                    if work_log
                        was = copy(s.u)
                        lev!(:prevention, act.du, act.dh)
                        record_act!(g, was, act)
                    else
                        lev!(:prevention, act.du, act.dh)
                    end
                    world.prevention_records[] += 1
                    measure!(l, g) do σ
                        measured = plan_value(obsplan(hrng, act, σ), t)
                        sig = true_sig[l] .+ p.spread .* randn(hrng, dims)
                        st, pm = classify_sig(sig), parent_mem(sig)
                        credit!(step, sig, st, measured, pm, price_shares(st), [(g, max(measured, 0.0), min(measured, 0.0))])
                        if !scoring_only
                            balance[g, :] .+= split_signed(st, measured)[1]
                            world.prevention_measured[] += measured
                        end
                    end
                end
            elseif any(hit)
                lev!(:hazard, harm.du, harm.dh)
                measure!(l, g) do σ
                    measured = plan_value(obsplan(hrng, harm, σ), t)
                    if g == 0
                        if p.responsibility_reading
                            rw_byst = responsibility_factor(false, true, false, p.responsibility_counterfactual;
                                                            severity_scale = p.responsibility_severity,
                                                            accident_factor = p.responsibility_accident_factor)
                            rw_byst == 0.0 && (bystander_omissions_exempted[] += 1)
                        end
                        insure!(harm, hit, measured, l)
                    else
                        crime = is_crime(informed, false, true)
                        sig = true_sig[l] .+ p.spread .* randn(hrng, dims)
                        st, pm = classify_sig(sig), parent_mem(sig)
                        c_haz = top_leaf(st) > 0 ? top_leaf(st) : l
                        crime ? (world.crimes[] += 1; deed_crime!(g, c_haz); dom_crime_events[g, c_haz] += 1) : (world.accidents[] += 1)
                        rw = p.responsibility_reading ?
                             responsibility_factor(false, informed, true, p.responsibility_counterfactual;
                                                   severity_scale = p.responsibility_severity,
                                                   accident_factor = p.responsibility_accident_factor) : 1.0
                        p.responsibility_reading && (responsibility_credits_applied[] += 1)
                        φ = measured * rw  # weighted by four-factor responsibility (L96; 8.152)
                        credit!(step, sig, st, φ, pm, price_shares(st), [(g, 0.0, φ)])
                        world.hazard_penalties[] += -φ
                        if !scoring_only
                            harm_mag = max(0.0, -φ)
                            note_charge(crime ? :omission : :accident, cur[], g, harm_mag, max(0.0, -plan_value(harm, t) * rw))
                            if !crime && p.accident_cap && harm_mag > 0
                                # Apart (L93, L97, 8.157 ii): each harmed currency's part is capped by what is held of it; no other is read.
                                pays = nothing
                                if p.currencies_apart
                                    part = split_signed(st, -harm_mag)[1]
                                    splits = [part[c] < 0 ? accident_split(-part[c], max(0.0, balance[g, c])) : (0.0, 0.0) for c in eachindex(part)]
                                    pays = Float64[x[1] for x in splits]
                                    rest = det_sum(Float64[x[2] for x in splits])
                                    contrib_pay, admin_rest = harm_mag - rest, rest
                                else
                                    contrib_pay, admin_rest = accident_split(harm_mag, sum(max.(balance[g, :], 0.0)))
                                end
                                if mix !== nothing
                                    # Apart: each currency's part of the harm, capped by what is held of it.
                                    part = split_signed(st, -harm_mag)[1]
                                    apart = det_sum(Float64[min(max(0.0, -part[c]), max(0.0, balance[g, c])) for c in eachindex(part)])
                                    push!(mix, (site = :accident, step = cur[], agent = g, amount = harm_mag, paid = contrib_pay, paid_apart = apart,
                                                cross = max(0.0, contrib_pay - apart), differs = abs(contrib_pay - apart) > 1e-9 * max(1.0, harm_mag)))
                                end
                                if admin_rest > 0
                                    world.accident_capped[] += 1
                                    world.accident_admin_rest[] += admin_rest
                                    avail_commons = max(0.0, sum(tr.costs) + sum(tr.lane_costs) - world.commons_spent[])
                                    paid = min(avail_commons, admin_rest)
                                    world.commons_spent[] += paid; isempty(claims) || (claims[cur[]] += paid)
                                    world.accident_admin_paid[] += paid
                                end
                                pays === nothing ? (balance[g, :] .+= split_signed(st, -contrib_pay)[1]) : (balance[g, :] .-= pays)
                                world.hazard_debits[] += contrib_pay
                            else
                                balance[g, :] .+= split_signed(st, φ)[1]
                                world.hazard_debits[] += -φ
                            end
                        end
                        if !crime && p.mandate_education && !((g, l) in educated)
                            push!(educated, (g, l))
                            world.educations[] += 1
                        end
                        if p.repair_efficiency > 0
                            push!(repairs, (ToyPlan(-p.repair_efficiency .* harm.du, -p.repair_efficiency .* harm.dh), l, g))
                            world.repaired[] += p.repair_efficiency * -φ
                        end
                    end
                end
            end
        end
        # One disaster (8.245): the engine's event meets the people alive. A warning acted on softens it. The guardian bound and
        # warned that did nothing is billed through causal distribution; everything else is the commons'. Averted harm earns
        # nothing (8.24). Understanding is not touched.
        function disaster!(e)
            nb = length(s.u)
            nb <= DP.people || error("more beings than disaster slots")
            alive = falses(DP.people)
            alive[1:nb] .= being_alive
            g = DP.guardians[e.domain]
            g = g > 0 && !dead[g] ? g : 0
            r = disaster_response(DP, e, g; diligence = g > 0 && !isempty(p.diligence) ? p.diligence[g] : DP.diligence)
            # A loss stops at the worst a life is reported to be, as a shortage does (8.261).
            felt(b, loss) = p.happiness_bottom ? min(loss, max(0.0, (s.h[b] - (husual[b] - lp.h_bottom)) / lp.sd)) : loss
            # in the world's value units: happiness by its own value function, lives and supply at the same rate
            one = zeros(nb); one[1] = -lp.sd
            unit_value = -plan_value(ToyPlan(zeros(nb), one), t) / happiness_value([1.0])
            disaster_harm(o) = -plan_value(ToyPlan(zeros(nb), [-lp.sd * felt(b, o.lost[b]) for b in 1:nb]), t) + unit_value * o.lives_and_supply
            averted_by_other = false
            av_reward_paid = 0.0
            if averted_on && g > 0 && r.recorded && !r.acted
                cands = [a for a in 1:na if a != g && !dead[a] && !dormant[a]]
                if !isempty(cands) && rand(av_rng) < p.averted_p_step_in
                    av = cands[rand(av_rng, 1:length(cands))]
                    averted_by_other = true
                    o_no = disaster_strike(DP, e, alive; acted = false)
                    o = disaster_strike(DP, e, alive; acted = true)
                    av_harm_val = max(0.0, (disaster_harm(o_no) - disaster_harm(o)) * (1 + DP.measure_σ * e.error))
                    av_reward_paid = averted_reward([1.0], [av_harm_val], 1, p.averted_params;
                                                    informed = true, under_duty = true, averter_duty = false, own = 0.0)
                    adv_amt = 0.0
                    if av_reward_paid > 0 && !scoring_only
                        c_dis = mod1(e.domain, ncol)
                        _, adv_amt = accident_split(av_reward_paid, max(0.0, balance[g, c_dis]))
                        balance[g, c_dis] -= av_reward_paid
                        balance[av, c_dis] += av_reward_paid
                        reinvested[c_dis] -= adv_amt
                        world.commons_spent[] += adv_amt; isempty(claims) || (claims[cur[]] += adv_amt)
                    end
                    av_count[] += 1
                    av_rewards[] += av_reward_paid
                    av_commons[] += adv_amt
                end
            end
            o = averted_by_other ? disaster_strike(DP, e, alive; acted = true) : disaster_strike(DP, e, alive; acted = r.acted)
            share = averted_share(DP, e, alive)
            harm = disaster_harm(o)
            measured = max(0.0, harm * (1 + DP.measure_σ * e.error))
            bill = averted_by_other ? 0.0 : disaster_bill(r.recorded, g > 0, r.acted, share, measured)
            hit_alive = count(e.hit .& alive)
            people = count(being_alive)
            dead_now = 0
            for b in 1:nb
                being_alive[b] || continue
                if o.dead[b] && count(being_alive) > 1
                    being_dies!(b)
                    dead_now += 1
                elseif o.loss[b] > 0
                    s.h[b] -= lp.sd * felt(b, o.loss[b])     # fades by the world's own rule (`happiness_step`)
                    o.lasting[b] && (husual[b] -= lp.sd * DP.lasting_keep * DP.injury_loss)
                end
            end
            pop_disaster_deaths[] += dead_now
            if o.supply > 0
                push!(LS.w.society_losses, SupplyLoss(min(o.supply, LS.w.p.loss_cap), e.supply_months, 0))
                lost = o.supply * people * e.supply_months * LS.unit
                for m in cur[]:(cur[] + e.supply_months - 1)
                    dis_repair[m] += DP.repair_ratio * lost / e.supply_months
                end
            end
            (r.acted || averted_by_other) && (dis_repair[cur[]] += DP.act_cost * hit_alive * LS.unit)
            if bill > 0
                l = mod1(e.domain, ntrue)
                sig = true_sig[l] .+ p.spread .* randn(dis_rng, dims)
                st, pm = classify_sig(sig), parent_mem(sig)
                c_dis = top_leaf(st) > 0 ? top_leaf(st) : l
                world.crimes[] += 1; deed_crime!(g, c_dis); dom_crime_events[g, c_dis] += 1
                φ = -bill
                credit!(cur[], sig, st, φ, pm, price_shares(st), [(g, 0.0, φ)])
                world.hazard_penalties[] += bill
                if !scoring_only
                    balance[g, :] .+= split_signed(st, φ)[1]
                    world.hazard_debits[] += bill
                end
            end
            world.unattributed[] += measured - bill
            push!(tr.disasters, (step = cur[], catastrophe = e.catastrophe, domain = e.domain, guardian = g, warned = r.warned,
                                 recorded = r.recorded, acted = r.acted, averted = averted_by_other, hit = hit_alive, dead = dead_now, injured = count(o.injured),
                                 lost = det_sum(o.loss), share = share, measured = measured, bill = bill, supply = o.supply))
        end
        function disaster_month!()
            while dis_next[] <= length(DEV) && DEV[dis_next[]].month == cur[]
                disaster!(DEV[dis_next[]])
                dis_next[] += 1
            end
            # false warnings cost the same effort
            u, v = rand(dis_false_rng), rand(dis_false_rng)
            rate = (DP.local_rate + DP.catastrophe_rate) * DP.p_timely * DP.false_share / (1 - DP.false_share)
            u < rate && v < DP.diligence && (dis_repair[cur[]] += DP.act_cost * DP.local_share * count(being_alive) * LS.unit)
            # effort and repair draw supply from what is left after basics
            spent = min(dis_repair[cur[]], max(0.0, available))
            available -= spent; available_honest -= min(spent, max(0.0, available_honest))
        end
        # Acts no model covers (8.258, 8.277). Each is tried on a few volunteers, then on more against not doing it, then used by
        # everyone and still watched. A proposer that can pay tries its own; for the rest the commons pays, if it runs trials,
        # within its caps and what it has. Who pays changes nothing else: the same rule reads every record.
        function uncovered_month!()
            tp = p.trials_params === nothing ? TrialParams() : p.trials_params
            here = findall(being_alive)
            keep = 1 - lp.settles
            injury = TA.harm_size / keep      # SD-months lost to one injury as it fades
            worth(x) = x.lift - x.harm * injury
            function try!(x, b)
                hurt, other = rand(tt_rng) < 1 - (1 - x.harm) * (1 - TA.usual), rand(tt_rng) < TA.usual
                y = x.lift + TA.noise * randn(tt_rng) - (hurt ? injury : 0.0)
                record_reading!(x.record, y, TA.noise * randn(tt_rng) - (other ? injury : 0.0), hurt)
                s.h[b] += lp.sd * (keep * x.lift - (hurt ? min(TA.harm_size, max(0.0, (s.h[b] - (husual[b] - lp.h_bottom)) / lp.sd)) : 0.0))
                ta.good[] += worth(x)
                hurt
            end
            grown = [a for a in 1:na if !dead[a] && !dormant[a]]
            u = rand(ta_rng); who = rand(ta_rng)
            if u < TA.rate && !isempty(grown)
                push!(uncovered, draw_act(ta_rng, TA, grown[min(length(grown), 1 + floor(Int, who * length(grown)))], cur[]))
            end
            for _ in 1:TA.flood
                dead[TA.flooder] || push!(uncovered, UncoveredAct(0.0, 0.0, TA.flooder, cur[], TrialRecord()))
            end
            for x in uncovered
                worth(x) > tp.least_gain && (ta.known[] += worth(x) * length(here))
            end
            left = tp.all_cap
            order, new_left, standing = trial_order([x.record for x in uncovered], [x.proposer for x in uncovered], tp)
            past = tp.balance ? trial_past([x.record for x in uncovered], tp) : nothing
            money() = max(0.0, sum(tr.costs) + sum(tr.lane_costs) - world.commons_spent[] - (tp.balance ? reserve_held[] : 0.0))
            income = (sum(tr.costs) + sum(tr.lane_costs)) / max(1, cur[] - 1)
            if tp.balance
                left = TA.cost > 0 ? floor(Int, min(money() / TA.cost, 1e6)) : typemax(Int) ÷ 2
                new_left = any(x -> x.record.stage == 3, uncovered) ? floor(Int, tp.new_share * left) : left
            end
            left0 = left
            for i in order
                x = uncovered[i]; r = x.record; a = x.proposer
                want = min(r.stage == 2 ? tp.least_n : 2tp.least_n, tp.one_cap - r.drawn, length(here) ÷ 2)
                can = TA.cost > 0 ? floor(Int, max(0.0, dead[a] ? 0.0 : balance[a, root]) / TA.cost) : want
                own = can >= want
                if !own
                    p.trials_params === nothing && (ta.short[] += 1; continue)
                    purse = money()
                    new = r.stage == 2
                    want = min(want, left, new ? new_left : left, TA.cost > 0 ? floor(Int, min(purse / TA.cost, 1e6)) : want)
                    if tp.balance && want > 0
                        b = trial_balance(r, standing[i], past, tp, t; want, cost = TA.cost, people = length(here), unit = keep * lp.sd, injury = TA.harm_size * lp.sd,
                                          commons = (claims = view(claims, 1:max(1, cur[] - 1)), months = max(1, cur[] - 1), held = purse, income = income,
                                                     worth = sum(claims) > 0 ? max(1.0, claimed_harm[] / sum(claims)) : 1.0))
                        push!(trial_log, (Float64(cur[]), Float64(b.fund), b.brings, b.risks, b.kept))
                        b.fund || (want = 0)
                    end
                end
                want <= 0 && (ta.short[] += 1; continue)
                if own
                    balance[a, root] -= want * TA.cost; ta.self[] += want * TA.cost
                else
                    left -= want; new && (new_left -= want); world.commons_spent[] += want * TA.cost; ta.commons[] += want * TA.cost
                end
                r.drawn += want; ta.trial_months[] += want
                pool = copy(here)
                for k in 1:want              # volunteers, drawn without repeats
                    q = k + floor(Int, rand(tt_rng) * (length(pool) - k + 1))
                    pool[k], pool[q] = pool[q], pool[k]
                    ta.harmed_trials[] += try!(x, pool[k])
                end
                v = record_verdict(r, tp)
                r.stage = v == 0 ? 0 : v == 2 ? r.stage + 1 : r.drawn >= tp.one_cap ? 0 : r.stage
            end
            ta.most[] = max(ta.most[], left0 - left)
            for (i, x) in enumerate(uncovered)
                r = x.record
                r.stage == 4 || continue
                push!(ta.used, i)
                for b in here
                    ta.harmed_use[] += try!(x, b)
                end
                harm_found(r.harmed, r.n, TA.usual, tp) && push!(ta.found, i)
                gain, se = trial_gain(r)
                (trial_verdict(0, r.n, tp.tol_more, tp; gain, se, ask_benefit = true) == 0 || harm_found(r.harmed, r.n, tp.tol_more, tp)) && (r.stage = 0)
            end
        end
        TA === nothing || uncovered_month!()
        disasters_on && disaster_month!()
        !disasters_on && p.p_hazard > 0 && rand(hrng) < p.p_hazard && hazard!(p.hazard_share, p.hazard_size; random = true)
        for e in p.events
            !disasters_on && e.kind == :catastrophe && e.step == step && hazard!(e.share, e.size)
            # An outage harms the beings who lose its services, and is examined as an outcome when
            # markers return (author ruling 8.30.1): traced to a saboteur (`p_trace`), a crime of
            # informed volition, penalised through causal distribution to fund repair; untraced or
            # natural, its harm is unassigned and insured through the commons.
            if e.kind == :outage && e.step == step && e.size > 0
                hit = spare!(cut!(rand(hrng, t.n) .< e.share, :hazard))
                harm = ToyPlan(harm_u(-e.size .* hit), -e.size .* hit)
                lev!(:hazard, harm.du, harm.dh)
                saboteur = e.target
                push!(deferred, function ()
                    r = examine!(harm, hit, saboteur, saboteur > 0 ? argmax(agent_focus[saboteur]) : 1, p.marker_σ + p.remeasure_σ)
                    world.outage_harm[] += -r.measured
                    world.sabotage_traced[] += r.traced
                end)
            end
        end
        # Laundered harm surfaces with no apparent cause and is examined (now, or when markers return).
        for (harm, dump, a, l) in pending_launder
            settle = σ -> (world.laundered_traced[] += examine!(harm, dump, a, l, σ).traced)
            blind[] ? push!(deferred, () -> settle(p.marker_σ + p.remeasure_σ)) : settle(p.marker_σ)
        end
        empty!(pending_launder)
        # Harm of actions routed through non-members (8.186(2)). With transactions observed, the member that made the
        # transaction stays in the causal chain and is examined like any cause; unobserved (or missed), the harm has only
        # the external actor, which no currency can charge, so it is insured. The non-member's score records the measured
        # harm either way, and the response to it is proportional and reparable-only (Lean `ehr_reparable_response_ref`).
        for (harm, dump, a, l, k) in pending_offshore
            settle = function (σ)
                seen = p.observe_nonmembers && rand(xrng) >= p.nonmember_miss
                r = examine!(harm, dump, seen ? a : 0, l, σ)
                h_meas = max(0.0, -r.measured)
                reparable = p.repair_efficiency * h_meas
                resp = ehr_reparable_response(h_meas, nm_pos[k], nm_neg[k], reparable; alpha = p.ehr_alpha, delta = p.ehr_delta, margin = p.ehr_margin)
                world.ext_response[] += resp
                world.ext_refused[] += max(0.0, ehr_expected_response(h_meas, nm_pos[k], nm_neg[k]; alpha = p.ehr_alpha, delta = p.ehr_delta, margin = p.ehr_margin) - resp)
                nm_neg[k] += h_meas
                world.offshore_harm[] += h_meas
                seen ? (world.offshore_member[] += r.traced) : (world.offshore_external[] += 1)
                if p.offshore_adaptive
                    offshore_prob[a] = clamp(offshore_prob[a] * ((seen && r.traced > 0) ? 0.7 : 1.15), 0.0, 1.0)
                end
            end
            blind[] ? push!(deferred, () -> settle(p.marker_σ + p.remeasure_σ)) : settle(p.marker_σ)
        end
        empty!(pending_offshore)
        for (rep, rep_leaf, rep_actor) in repairs
            rep = ToyPlan(spare!(copy(rep.du)), spare!(copy(rep.dh)))
            lev!(:repair, rep.du, rep.dh)
            if p.repair_credit && rep_actor > 0
                rv = max(0.0, plan_value(rep, t))
                if rv > 0
                    j_rep = findfirst(==(rep_leaf), ltrue)
                    c_rep = j_rep === nothing ? root : j_rep
                    rel_gain[rep_actor, c_rep] += rv
                    h_pos[rep_actor, c_rep] += rv
                    dom_pos_events[rep_actor, c_rep] += 1
                    world.repair_actions[] += 1
                    world.repair_credited[] += rv
                end
            end
        end
        empty!(repairs)
        # Renewable resources (8.222): the extraction rate moves with the working population and its mean understanding; the
        # buffer holds one rate's flow, so unused flow does not pile up beyond it.
        if p.extraction === :renewable
            w_now, u_now = workforce()
            target = extraction_multiplier(w_now, work0[1], u_now, work0[2]; e_work = p.extract_e_work, e_under = p.extract_e_under, ceiling = p.extract_ceiling)
            rate_now[] = extraction_step(rate_now[], target, p.extract_speed)
            cap_now[] = p.capacity * max(rate_now[], 1e-9)   # no workers extract nothing; the floor keeps prices finite
        end
        regen_amt = p.regen * cap_now[] * max(0.0, 1 + p.regen_σ * randn(nrng))
        supply_on && (regen_amt *= month_ord[])   # the flow actions had is theirs in an ordinary month
        if priced_pop   # the reserve goes back into the stock: next month's care may use it
            available = max(0.0, available) + care_held[]; available_honest = max(0.0, available_honest) + care_held[]; care_held[] = 0.0
        end
        stock_before = max(0.0, available)
        available = min(cap_now[], max(0.0, available) + regen_amt)
        supply_on && (month_in[] = available - stock_before)   # this month's flow, already counted in what the place made
        available_honest = min(cap_now[], max(0.0, available_honest) + regen_amt)
        (!isempty(suppliers) && !withhold_stopped[]) &&
            (available = min(available, cap_now[] * (1 - p.withhold * p.supply_share)))   # hidden supply
        # Global resource accounting (8.133): update RA estimating domain (`ra_supply_est`, `ra_regen_est`, fallback
        # demand & rate) from observed world signals, bound net new issuance against estimated deliverable value over
        # `ra_horizon`, and contract baseline pricing + discretionary spending (`ra_spend_contract`) when claims overshoot.
        if p.ra_domain
            ra_ema_new = 1.0 - p.ra_ema
            ra_supply_est[] = p.ra_ema * ra_supply_est[] + ra_ema_new * max(0.0, available)
            ra_regen_est[] = p.ra_ema * ra_regen_est[] + ra_ema_new * (cap_now[] > 0 ? regen_amt / cap_now[] : 0.0)
            ra_need_est[] = p.ra_ema * ra_need_est[] + ra_ema_new * step_fallback_need[]
            ra_fallback_rate_est[] = p.ra_ema * ra_fallback_rate_est[] + ra_ema_new * min(1.0, Float64(step_fallback_events[]))
        end
        est_cap = if p.ra_horizon > 0
            uv_cap = p.ra_domain ? max(p.cost_per_touch, mean(ra_unit_value)) : p.cost_per_touch
            cap_sup = p.ra_domain && step > 10 ? ra_supply_est[] : cap_now[]
            cap_reg = p.ra_domain && step > 10 ? ra_regen_est[] : p.regen
            p.ra_horizon * deliverable_value(cap_sup, cap_reg, uv_cap)
        else
            0.0
        end
        if p.ra_horizon > 0
            over = sum(balance) - max(est_cap, sum(bal0))
            mix === nothing || push!(mix, (site = :headroom, step = cur[], amount = max(0.0, over), cross = 0.0, differs = over > 0))
            if over > 0
                rise = max.(balance .- bal0, 0.0); tot = sum(rise)
                tot > 0 && (balance .-= rise .* min(1.0, over / tot))
                ra_withheld[] += min(over, tot)
                degrade!("issuance", "capped at resource accounting's headroom", "claims at the horizon of deliverable value (8.133)")
            end
        end
        if p.ra_rate > 0
            stalled_lane = lane.halted[] - halted0 > lane.executed[] - executed0
            over_claims = p.ra_domain && p.ra_spend_contract && p.ra_horizon > 0 && sum(balance) > est_cap
            mix === nothing || push!(mix, (site = :contraction, step = cur[], amount = over_claims ? sum(balance) - est_cap : 0.0, cross = 0.0, differs = over_claims))
            if stalled_lane || over_claims
                cf = over_claims ? ra_contraction_factor(sum(balance), est_cap; rate = p.ra_rate, min_scale = 0.25) : (1 - p.ra_rate)
                price_scale[] = stalled_lane ? price_scale[] * (1 - p.ra_rate) : min(price_scale[], cf)
                if p.ra_spend_contract
                    spend_scale[] = min(spend_scale[], cf)
                    commons_reserve[] *= max(0.5, cf)
                end
                degrade!("resource prices", "contracted baseline pricing & spending", "StandCoin halt or claims over capacity (8.71, 8.133)")
            else
                price_scale[] = min(1.0, price_scale[] / (1 - p.ra_rate))
                p.ra_spend_contract && (spend_scale[] = min(1.0, spend_scale[] / (1 - p.ra_rate)))
            end
        end
        # Formation of novel leaves from clustered blockages; then memory is reclassified.
        formed = false
        for k in sort(collect(keys(buffers)))
            nleaves() < lmax || break
            buf = buffers[k]
            length(buf) >= p.form_count || continue
            near = [[i for i in eachindex(buf) if distance(buf[i], x) <= p.form_radius] for x in buf]
            best = argmax(length.(near))
            length(near[best]) >= p.form_count || continue
            centroid = mean(buf[near[best]])
            # Seeded from the formation's own evidence (signature overlap); then a rolling average.
            existing = findfirst(σ -> distance(centroid, σ) <= p.form_radius, lsig)
            if existing === nothing
                push!(lsig, centroid); push!(lnovel, true)
                push!(ltrue, argmin([distance(centroid, σ) for σ in true_sig]))
                leaf = nleaves()
            else
                leaf = existing  # a leaf already there: reused, never duplicated
            end
            existing === nothing && (μ[:, leaf] .= [projection_membership(centroid, parent_sig[q]) for q in 1:np])
            push!(formations, (step = step, seq = next_seq!(), leaf = leaf, nearest_leaf = ltrue[leaf], eligible_step = 0, reused = existing !== nothing,
                               init_μ = existing === nothing ? Vector{Float64}(μ[:, leaf]) : Float64[]))
            deleteat!(buf, near[best])
            formed = true
        end
        (formed || step % p.μ_every == 0) && reclassify!(step)
        for (i, fm) in enumerate(formations)
            !scoring_only && fm.eligible_step == 0 && leaf_ok(fm.leaf) && (formations[i] = merge(fm, (eligible_step = step,)))
        end
        if step == t.steps && !isempty(open_escrows)
            for oe in open_escrows
                oe.settle!(oe.owners)
            end
            empty!(open_escrows)
        end
        if p.extended_self || any(>(0), p.opportunists) || !isempty(p.deaths)
            for a in 1:na
                inc = sum(@view balance[a, :]) + overflow_agent[a] + dead_to_commons[a]   # net wealth, so income is what the agent actually keeps
                mix === nothing || push!(mix, (site = :income, step = cur[], agent = a, amount = abs(sum(@view balance[a, :])),
                                               cross = abs(sum(@view balance[a, :]) - balance[a, ncol]), differs = false))
                inc_ema[a] += (inc - inc_prev[a] - inc_ema[a]) / max(1, p.eos_window); inc_prev[a] = inc
            end
        end
        if p.extended_self
            harm_leaf .*= (1 - p.coupling_decay)
            for i in 1:na, j in 1:na
                ext_c[i, j] > 0 && (ext_c[i, j] = harm_coupling_update(ext_c[i, j], 0.0; rate = p.coupling_rate, decay = p.coupling_decay))
            end
        end
        (actor_on || !isempty(p.deaths)) && sweep_dead!()
        mix === nothing || push!(mix, (site = :month, step = cur[], amount = 0.0, cross = 0.0, differs = false, held = copy(balance)))
        for a in 1:na
            totals = rel_gain[a, :] .+ rel_loss[a, :]
            totals[col_parent.(1:np)] .= relevance_parents(a)
            for c in 1:ncol
                bal = balance[a, c]
                bal > 0.0 || continue
                excess = overflow(bal, accumulation_threshold(p.overflow_base * base_share[a] * p.allowance[a], p.overflow_factor, totals[c]))
                excess == 0.0 && continue
                balance[a, c] = bal - excess
                reinvested[c] += excess
                overflow_agent[a] += excess
            end
        end
        for (a, c, ru, rh) in pending_track
            push!(get!(track[a], c, Tuple{Float64,Float64}[]), (ru, rh))
            push!(get!(track_step[a], c, Int[]), step)
            push!(audit_log[a], (c, ru, rh))
        end
        for (a, e) in pending_err
            push!(actor_err[a], e)
            push!(actor_err_step[a], step)
        end
        empty!(pending_track); empty!(pending_err)
        # Better models over time (8.42.2): a new model may arrive in each domain, its error relative
        # to the incumbent's drawn around an assumed improvement, never perfect; a challenger takes
        # over when its credences beat the incumbent's by the significance rule (L82, L49).
        for j in 1:nleaves()
            if p.p_new_model > 0 && !pool_capped(j) && rand(irng) < p.p_new_model
                scale = max(p.scale_min, topm(j).scale * exp(p.improve_drift + p.improve_σ * randn(irng)))
                next_uid[] += 1
                extreme = p.p_extremist > 0 && rand(xtrng) < p.p_extremist
                arrivals_extreme[] += extreme
                coll = p.model_collude > 0 && rand(collrng) < p.model_collude
                arrivals_colluding[] += coll
                coll && push!(collude_uids, next_uid[])
                push!(mpool[j], (uid = next_uid[], scale = scale,
                                bias = p.bias_σ * randn(irng), sharp = extreme ? p.extremise : 1.0, collude = coll, hist = Rec[]))
                if length(mpool[j]) > p.pool_max  # drop the least accurate challenger with a record, else the oldest
                    cands = [k for k in eachindex(mpool[j]) if k != top[j] && !(mpool[j][k].uid in added_uids)]
                    isempty(cands) && (cands = [k for k in eachindex(mpool[j]) if k != top[j]])
                    scored = [k for k in cands if length(mpool[j][k].hist) >= p.min_records]
                    drop = isempty(scored) ? first(cands) : scored[argmin([acc_of(mpool[j][k].hist, hl_of(j)) for k in scored])]
                    deleteat!(mpool[j], drop); drop < top[j] && (top[j] -= 1)
                end
            end
            length(mpool[j]) > 1 || continue
            old_ok = leaf_ok(j)
            best_k = eval_challengers(j; only_if_eligible = false)
            if best_k != top[j]
                top[j] = best_k; lhist[j] = topm(j).hist; takeovers[] += 1
                takeovers_extreme[] += topm(j).sharp != 1.0
                takeovers_colluding[] += topm(j).collude
                for m in added_models
                    if !m.promoted[] && m.uid == topm(j).uid
                        m.promoted[] = true
                        m.promoted_step[] = step
                    end
                end
                !old_ok && degrade!("incumbent leaf model", "qualified challenger in pool", "incumbent fell below bar (8.73)")
            end
        end
        push!(top_trace, [topm(j).scale for j in 1:nleaves()])
        # Adversarial adaptation (L160; author ruling 8.38). Agents read one another's records in the
        # open log (Benefuture reads outputs only): a reader reports an actor whose raw estimates run
        # high by more than `adv_z` standard errors in its own noisy reading (8.31), and a frivolous
        # reporter reports whatever the record. The audit tests the record with the significance
        # rule and examines the cause: established, the deception is repaired (its falsified records
        # re-scored) and its reward and audit are charged to the deceiver; a report that proves
        # unfounded costs nothing in good faith, its audit only past a frivolous pattern.
        if p.advap && !isempty(live(:disable_advap)) && !blind[] && !scoring_only && !force_legacy && na > 1
            degrade!("AdvAp", "suspended", "adversarial adaptation disabled (progressive removal)")
        end
        if p.advap && isempty(live(:disable_advap)) && !blind[] && !scoring_only && !force_legacy && na > 1
            # Who reads whom (world: attention follows incentives, not a rule; 8.42.1). The ledgers
            # are open and AdvAp pays more than exploiting, so a reader's attention goes where a
            # report is likelier to be founded, actors whose ledgers show a negative pattern
            # (`pattern_attention`), and where it has a stake, its own domain when that domain is
            # marginal, near or below its status bar (`stake_attention`). A frivolous reporter
            # picks anyone.
            reads = Tuple{Int,Int,Bool}[]
            # Each actor's marginality and ledger share do not depend on who reads, and nothing they rest on changes while
            # attention is drawn: taken once, marginality once per leaf (it reads the leaf's whole history).
            marg_leaf = Dict{Int,Bool}()
            marg = [get!(() -> marginal(b), marg_leaf, argmax(agent_focus[b])) for b in 1:na]
            neg = [ledger_neg_share(b) for b in 1:na]
            present = roster_on ? findall(!, dormant) : collect(1:na)     # a dormant slot reads nothing and is not read
            for r in present
                actor_gone(r) && continue
                p.frivolous[r] > 0 && rand(vrng) < p.frivolous[r] && (p.frivolous_until == 0 || cur[] <= p.frivolous_until) &&
                    push!(reads, (r, p.slander[r] > 0 ? p.slander[r] : rand(vrng, [k for k in present if k != r]), true))
                for b in present
                    b == r && continue
                    stake = marg[b] ? agent_focus[r][argmax(agent_focus[b])] : 0.0
                    chance = p.vigilance / (length(present) - 1) * (1 + p.pattern_attention * neg[b]) * (1 + p.stake_attention * stake)
                    rand(vrng) < chance && push!(reads, (r, b, false))
                end
            end
            for (r, b, frivol) in reads
                # The actor's raw errors since its last audit, against other actors' recent ones on
                # the same models: overstatement beyond what the models err on everyone.
                rec = audit_log[b][audit_from[b]:end]
                length(rec) >= p.adv_min_records || frivol || continue
                # Per model, other actors' recent raw errors: what it errs on everyone.
                w = max(tw_now[], p.adv_track_floor)
                peers_of(c) = vcat([track[k][c][max(1, end - w + 1):end] for k in 1:na if k != b && haskey(track[k], c)]...)
                base = Dict(c => peers_of(c) for c in unique(first.(rec)))
                both(v) = isempty(v) ? (0.0, 0.0) : (mean(first, v), mean(last, v))
                mus = Dict{Int, Tuple{Float64, Float64}}(c => both(v) for (c, v) in base)
                res_u = [ru - mus[c][1] for (c, ru, _) in rec]
                res_h = [rh - mus[c][2] for (c, _, rh) in rec]
                cen = vcat([[(x[1] + x[2]) / 2 - (mus[c][1] + mus[c][2]) / 2 for x in base[c]] for c in sort!(collect(keys(base)))]...)
                stat(x) = (isempty(x) ? 0.0 : mean(x), length(x) < 2 ? Inf : max(std(x), 1e-12) / sqrt(length(x)))
                (m, se), (m0, se0) = stat((res_u .+ res_h) ./ 2), stat(cen)
                lb_ = argmax(agent_focus[b])
                ok = isfinite(se) && isfinite(se0)
                frivol || (ok && (m - m0) / sqrt(se^2 + se0^2) + choice_noise(xrng, cap_of(r, lb_)) > p.adv_z) || continue
                adv.reports[] += 1; reports_by[r] += 1
                adv.audits[] += p.audit_cost
                1 <= lb_ <= ntrue && (ra_domain_audit[lb_] += p.audit_cost)
                founded = ok && select_candidate([m0, m], [se0, se]; z = p.adv_z) == 2
                sig = true_sig[lb_]
                st = price_shares(classify_sig(sig))
                if founded
                    adv.founded[] += 1; founded_on[b] += 1
                    traced = rand(vrng) < (p.deceit[b] > 0 ? eff_p_trace(b) : p.p_false_trace)
                    # An appeal is heard at once, before anything follows from the finding (8.291): others examine the case
                    # one after another until one establishes it again; `appeals` in a row that do not clear the convicted.
                    # Failing to trace a lie proves little, so a majority would free half the liars. Everyone convicted appeals.
                    heard = 0
                    if traced && p.appeals > 0
                        adv.appeals[] += 1
                        while traced && heard < p.appeals
                            heard += 1
                            rand(aprng) < (p.deceit[b] > 0 ? eff_p_trace(b) : p.p_false_trace) && break
                            heard == p.appeals && (traced = false)
                        end
                        adv.audits[] += heard * p.audit_cost
                        1 <= lb_ <= ntrue && (ra_domain_audit[lb_] += heard * p.audit_cost)
                        if !traced
                            # Cleared settles the records examined, as a conviction does: without it the same records are
                            # reported again next month, and enough repeats convict anyone (`P140`).
                            adv.cleared[] += 1; audit_from[b] = length(audit_log[b]) + 1
                            push!(convictions, (reporter = r, convicted = b, liability = 0.0, reward = 0.0, step = step, reversed = true))
                        end
                    end
                    if !traced
                        # Not established: the audit is the commons' cost, unless the reporter is a
                        # detected slanderer, whose report is a lie whatever the record's noise (8.82).
                        if slanderers[r]
                            pen = false_report_charge(0.0, 0.0, p.audit_cost)
                            balance[r, :] .+= split_signed(st, -pen)[1]
                            adv.penalties[] += pen; adv.net[] -= pen; world.crimes[] += 1
                            top_leaf(st) > 0 && (dom_crime_events[r, top_leaf(st)] += 1)
                            credit!(step, sig, classify_sig(sig), -pen, parent_mem(sig), st, [(r, 0.0, -pen)])
                        else
                            pending_lies[r] += 1
                        end
                        continue
                    end
                    adv.established[] += 1
                    deceptions[b] += 1   # the actor's permanent deception record (8.91 ruling)
                    push!(discount_spans[b], (last_audit[b], cur[])); last_audit[b] = cur[]
                    eb_ver[] += 1
                    is_crime(true, true, false) ? (world.crimes[] += 1; top_leaf(st) > 0 && (deed_crime!(b, top_leaf(st)); dom_crime_events[b, top_leaf(st)] += 1)) : (world.accidents[] += 1)
                    # The overstatement repaired is estimated from all the actor's records, so each
                    # further audit sharpens it rather than repairing by a few records' noise.
                    allrec = audit_log[b]
                    for c in unique(first.(allrec))
                        haskey(mus, c) || (mus[c] = both(peers_of(c)))
                    end
                    du = learn ? mean((1 + ru) / (1 + mus[c][1]) - 1 for (c, ru, _) in allrec) :
                         mean(ru - mus[c][1] for (c, ru, _) in allrec)
                    dh = mean(rh - mus[c][2] for (c, _, rh) in allrec)
                    prevented, nrec = repair_records!(b, du, dh)
                    # The reporter's schedule (author ruling 8.76): every exploit is clawed back from the
                    # deceiver (the overstated value repaired over its records), with the reporter's bonus
                    # and the audit; the reporter is paid one exploit plus the bonus out of it, and the
                    # rest of the clawback is burnt (it was minted on an overstatement).
                    bonus = advap_reward(0.0, prevented; share = p.adv_share, floor = p.adv_floor)
                    reward = caught_reward(prevented, nrec, bonus)
                    liability = caught_charge(prevented, bonus, (1 + heard) * p.audit_cost)   # an appeal that fails is the convicted's to pay
                    note_charge(:deception, cur[], b, liability, p.deceit[b] > 0 ? liability : 0.0)
                    balance[b, :] .+= split_signed(st, -liability)[1]
                    balance[r, :] .+= split_signed(st, reward)[1]
                    adv.rewards[] += reward; adv.liability[] += liability; adv.net[] += reward - liability
                    credit!(step, sig, classify_sig(sig), reward - liability, parent_mem(sig), st, [(b, 0.0, -liability), (r, reward, 0.0)])
                    audit_from[b] = length(audit_log[b]) + 1
                    push!(convictions, (reporter = r, convicted = b, liability = liability, reward = reward, step = step, reversed = false))
                else
                    push!(unfounded[r], step)
                    if p.accuracy_rule == :window
                        filter!(x -> x > step - p.adv_window, unfounded[r])
                        uf_count = Float64(length(unfounded[r]))
                    else
                        filter!(x -> x > step - 40 * p.adv_window, unfounded[r])
                        uf_count = sum(det_pow(2.0, -(step - x) / p.adv_window) for x in unfounded[r]; init = 0.0)
                    end
                    pen = report_penalty(uf_count, p.frivolous_threshold; audit_cost = p.audit_cost)
                    # Justice for a detected lie (8.82): once the frivolous pattern is detected, every
                    # false report is charged its audit, the window's count notwithstanding, and on
                    # detection the earlier ones it let pass are charged back; each is a crime.
                    if slanderers[r]
                        pen = false_report_charge(0.0, 0.0, p.audit_cost)
                    elseif pen > 0
                        slanderers[r] = true
                        pen += (length(unfounded[r]) - 1 + pending_lies[r]) * false_report_charge(0.0, 0.0, p.audit_cost)
                        pending_lies[r] = 0
                    end
                    pen > 0 && (world.crimes[] += 1; top_leaf(st) > 0 && (dom_crime_events[r, top_leaf(st)] += 1))
                    if pen > 0
                        balance[r, :] .+= split_signed(st, -pen)[1]
                        adv.penalties[] += pen; adv.net[] -= pen
                        credit!(step, sig, classify_sig(sig), -pen, parent_mem(sig), st, [(r, 0.0, -pen)])
                    end
                end
            end
            # Artificial-scarcity supply withholding discovery, full buyer repayment, and cartel defection (8.133).
            if !isempty(suppliers) && p.withhold > 0 && !withhold_stopped[] && withhold_totals.premium[] > 0 && rand(wrng) < p.vigilance
                ext = [i for i in 1:na if !(i in suppliers) && !absent(i)]
                reporter = p.withhold_reporter > 0 ? p.withhold_reporter : (isempty(ext) ? 0 : rand(wrng, ext))
                if reporter > 0
                    withhold_stopped[] = true
                    withhold_totals.discovered[] += 1
                    adv.reports[] += 1; adv.founded[] += 1; adv.established[] += 1; adv.audits[] += p.audit_cost
                    P = withhold_totals.premium[]
                    refunded = 0.0
                    for b in 1:na
                        buyer_overpay[b] > 0 || continue
                        mix === nothing || push!(mix, (site = :refund, step = cur[], agent = b, amount = buyer_overpay[b], cross = 0.0, differs = false))
                        balance[b, root] += buyer_overpay[b]
                        refunded += buyer_overpay[b]
                        buyer_overpay[b] = 0.0
                    end
                    withhold_totals.refunded[] += refunded
                    m = length(suppliers)
                    self_rep = reporter in suppliers
                    mix === nothing || push!(mix, (site = :clawback, step = cur[], agent = reporter, amount = P, cross = 0.0, differs = false))
                    if !self_rep
                        rew = withhold_reward(0.0, P; share = p.adv_share, floor = p.adv_floor,
                                              has_coconspirators = m > 1, self_report = false)
                        chg = withhold_charge(P, rew; audit_cost = p.audit_cost)
                        per = chg / m
                        for s_idx in suppliers
                            balance[s_idx, root] -= per
                            sup_clawback[s_idx] += per
                        end
                        balance[reporter, root] += rew
                        sup_reward[reporter] += rew
                        adv.rewards[] += rew; adv.liability[] += chg; adv.net[] += rew - chg
                        withhold_totals.clawback[] += chg; withhold_totals.reward[] += rew
                    elseif m == 1
                        rew = withhold_reward(P, 0.0; share = p.adv_share, floor = p.adv_floor,
                                              has_coconspirators = false, self_report = true)
                        chg = withhold_charge(P, rew; audit_cost = 0.0)
                        s_idx = suppliers[1]
                        balance[s_idx, root] -= chg
                        sup_clawback[s_idx] += chg
                        adv.liability[] += chg; adv.net[] -= chg
                        withhold_totals.clawback[] += chg
                    else
                        own_liab = P / m
                        rem_prem = P - own_liab
                        rew = withhold_reward(own_liab, rem_prem; share = p.adv_share, floor = p.adv_floor,
                                              has_coconspirators = true, self_report = true)
                        balance[reporter, root] -= own_liab
                        sup_clawback[reporter] += own_liab
                        others = [s_idx for s_idx in suppliers if s_idx != reporter]
                        chg_others = withhold_charge(rem_prem, rew; audit_cost = p.audit_cost)
                        per_other = chg_others / length(others)
                        for s_idx in others
                            balance[s_idx, root] -= per_other
                            sup_clawback[s_idx] += per_other
                        end
                        balance[reporter, root] += rew
                        sup_reward[reporter] += rew
                        adv.rewards[] += rew; adv.liability[] += own_liab + chg_others; adv.net[] += rew - (own_liab + chg_others)
                        withhold_totals.clawback[] += own_liab + chg_others; withhold_totals.reward[] += rew
                    end
                    available = max(available, available_honest)
                end
            end
        end
        if work_time_on
            for a in 1:na
                net_delta = (credit_pos[a] - credit_neg[a]) - wt_prev_net[a]
                if net_delta > 0.0
                    wt_act_n[a] += 1
                    α = wt_act_n[a] == 1 ? 1.0 : WT.credit_alpha
                    wt_credit_ema[a] = (1.0 - α) * wt_credit_ema[a] + α * net_delta
                    wt_global_n[] += 1
                    β = wt_global_n[] == 1 ? 1.0 : WT.global_beta
                    wt_global_ema[] = max((1.0 - β) * wt_global_ema[] + β * net_delta, 1e-6)
                elseif wt_act_n[a] > 0 && refused_price_by[a] > wt_prev_refused[a]
                    wt_credit_ema[a] = max(WT.refusal_floor_share * wt_global_ema[], wt_credit_ema[a] * WT.refusal_decay)
                end
            end
        end
        p.pop_coupling && pop_step!(step)
        actor_on && sweep_dead!()
        blind[] || (obs = ToyState(observe(mrng, s.u, eff_marker_σ[]), observe(mrng, s.h, eff_marker_σ[])))  # else the last observation
        record!()
        p.privilege_log === nothing || privilege_log!()
        # SigThGv's perturbation branch (L157). Without adaptation, a random walk: each epoch a
        # candidate within δ is adopted if admissible. With adaptation, experimental design (8.22):
        # each round tries the incumbent and perturbed candidates, interleaved, `gov_trials` epochs
        # each in randomised blocks, observing the outcome they aim to improve (the observed floors' movement, free of
        # the parameters tuned), then shifts to the best only if it wins by `gov_z` standard errors (`select_candidate`).
        if p.govern && !isempty(live(:freeze_governance)) && step >= p.init_steps && (step - p.init_steps) % p.gov_epoch == 0
            degrade!("governance", "frozen", "governance adaptation disabled (progressive removal)")
        elseif p.govern && step >= p.init_steps && (step - p.init_steps) % p.gov_epoch == 0
            seen_ix = filter(!gone, 1:length(founders(obs.u, :gov)))
            floors = (floor_quantile(obs.u[seen_ix], t.q), floor_quantile(obs.h[seen_ix], t.q))
            if !p.adapt
                step > p.init_steps && (pv = candidate(pv); push!(gov.params, copy(pv)))
            else
                if step == p.init_steps
                    new_round!()
                else
                    k = gov.order[gov.slot[] + 1]
                    push!(gov.scores[k], (floors[1] - gov.start[][1]) + (floors[2] - gov.start[][2]))
                    gov.slot[] += 1
                    if gov.slot[] == p.gov_candidates * p.gov_trials
                        means = mean.(gov.scores)
                        ses = [std(x) / sqrt(length(x)) for x in gov.scores]
                        b = select_candidate(means, ses; z = p.gov_z)
                        gov.shifts[] += b != 1
                        # Gauging the freedom range: a candidate significantly worse than the
                        # incumbent means harm lies within the radius.
                        harmed = any(select_candidate([means[k], means[1]], [ses[k], ses[1]]; z = p.gov_z) == 2
                                     for k in 2:length(means))
                        gov.radii[end] > 0 && push!(gov.radii, gauge_radius(gov.radii[end], harmed; factor = p.gov_gauge))
                        gov.radii[end] > 0 || push!(gov.radii, 0.0)
                        pv = copy(gov.cands[b])
                        gov.rounds[] += 1
                        push!(gov.params, copy(pv))
                        new_round!()
                    end
                end
                pv_try = gov.cands[gov.order[gov.slot[] + 1]]
            end
            t = with_params(t, p.adapt ? pv_try : pv)
            gov.start[] = floors
        end
        if governor !== nothing && step % governor_every == 0
            g = governor(step, snapshot())
            if g !== nothing
                haskey(g, :pv) && g.pv !== nothing && (t = with_params(t, g.pv))
                haskey(g, :threshold) && g.threshold !== nothing && (th_now[] = Float64(g.threshold))
                haskey(g, :track_window) && g.track_window !== nothing && (tw_now[] = Int(g.track_window))
                haskey(g, :bars) && g.bars !== nothing && (bar_off[] = collect(Float64, g.bars))
                if haskey(g, :settle) && g.settle !== nothing   # the fractal clusters' reserves settle into the economy (phase D): purses, commons, supply
                    st = g.settle
                    dormant_back = 0.0
                    for a in 1:na
                        st.purses[a] == 0.0 && continue
                        if roster_on && dormant[a]
                            dormant_back += st.purses[a]
                            continue
                        end
                        purse_col = p.fractal_purse_root ? root : clamp(argmax(agent_focus[a]), 1, ncol)
                        mix === nothing || push!(mix, (site = :purse, step = cur[], agent = a, amount = st.purses[a], col = purse_col,
                                                       cross = p.fractal_purse_root ? 0.0 : abs(st.purses[a]), differs = !p.fractal_purse_root))
                        balance[a, purse_col] += st.purses[a]
                    end
                    rsum = sum(reinvested)
                    commons_delta = st.commons + dormant_back
                    mix === nothing || push!(mix, (site = :commons, step = cur[], amount = abs(commons_delta), cross = abs(commons_delta), differs = rsum > 0 && commons_delta != 0))
                    rsum > 0 && (reinvested .*= max(0.0, 1 + commons_delta / rsum))
                    isempty(tr.supply) ? push!(tr.supply, st.supply) : (tr.supply[end] += st.supply)
                end
            end
        end
    end
    actor_on && sweep_dead!()   # the last epoch's purses come after the last month's sweep
    snapshot()
end

"""
    recount(tr) -> (h_pos_own, h_neg_own, relevance_own)

Reputation recounted from a run's memory (L101: Re ← recount(Mem)), for checking the incremental
count: each remembered action attributed by its classification, relevance decayed to the end.
"""
function recount(tr)
    na, n = size(tr.relevance_own)
    rate_gain, rate_loss = decay_rate_for(1.0; λpos = tr.λpos, λneg = tr.λneg), decay_rate_for(-1.0; λpos = tr.λpos, λneg = tr.λneg)
    hp, hn, rel = zeros(na, n), zeros(na, n), zeros(na, n)
    for m in tr.memory, (a, pos, neg) in m.credits
        m.step >= tr.id_since[a] || continue  # an abandoned identity's records
        _, gain, _ = split_signed(m.profile, pos)
        _, _, loss = split_signed(m.profile, neg)
        hp[a, :] .+= gain; hn[a, :] .+= loss
        rel[a, :] .+= reputation_decays(gain, tr.steps - m.step; rate = rate_gain) .- reputation_decays(loss, tr.steps - m.step; rate = rate_loss)
    end
    hp, hn, rel
end

"""
    recount_μ(tr) -> Matrix{Float64}

Domain overlap degrees recounted from the open log (`tr.memory`, `tr.evidence`, `tr.formations`),
starting from `tr.μ_init` and replaying logged observations and formations in sequence order.
"""
function recount_μ(tr)
    np, L = size(tr.μ_init)
    μ = copy(tr.μ_init)
    events = Tuple{Int,Int,Any}[]
    for fm in tr.formations
        !fm.reused && !isempty(fm.init_μ) && push!(events, (fm.seq, 1, fm))
    end
    for e in tr.evidence
        push!(events, (e.seq, 2, (st = hasproperty(e, :obs_profile) ? e.obs_profile : e.profile, pm = e.parent_mem)))
    end
    for m in tr.memory
        m.seq > 0 && push!(events, (m.seq, 2, (st = hasproperty(m, :obs_profile) ? m.obs_profile : m.profile, pm = m.parent_mem)))
    end
    sort!(events; by = first, alg = MergeSort)
    for (_, kind, payload) in events
        if kind == 1
            μ[:, payload.leaf] .= payload.init_μ
        else
            for j in eachindex(payload.st), q in 1:np
                payload.st[j] > 0 && (μ[q, j] = membership_rolling(μ[q, j], payload.st[j], payload.pm[q]; rate = tr.μ_rate))
            end
        end
    end
    μ
end

"""
    recount_models(tr) -> NamedTuple

Model evaluation recounted from the open log (`tr.memory`), recovering per-domain transaction rates
and model accuracies (`leaf_accuracy` for each leaf's final top model, `by_uid` across logged models).
"""
function recount_models(tr)
    L = size(tr.μ, 2)
    counts = zeros(Int, max(tr.steps, 1), L)
    ScoreRec = NamedTuple{(:credence, :outcome, :step, :actor),Tuple{Float64,Float64,Int,Int}}
    by_uid = Dict{Int,Vector{ScoreRec}}()
    uid_col = Dict{Int,Int}()
    for m in tr.memory
        isempty(m.scores) && continue
        sstep = m.scores[1].step
        seen_cols = falses(L)
        for s in m.scores
            if 1 <= s.col <= L
                uid_col[s.uid] = s.col
                !seen_cols[s.col] && (seen_cols[s.col] = true; 1 <= sstep < tr.steps && (counts[sstep, s.col] += 1))
            end
            s.col > 0 && push!(get!(by_uid, s.uid, ScoreRec[]), (credence = s.credence, outcome = s.outcome, step = s.step, actor = s.actor))
        end
    end
    d = det_pow(2.0, -1 / tr.rate_halflife)
    rate_sum, rate_norm = zeros(L), 0.0
    for st in 1:tr.steps
        c = st == 1 ? zeros(Int, L) : @view counts[st - 1, :]
        rate_sum .= d .* rate_sum .+ (1 - d) .* c
        rate_norm = d * rate_norm + (1 - d)
    end
    rates = rate_norm > 0 ? rate_sum ./ rate_norm : zeros(L)
    hls = [decay_halflife(rates[j]; ref_rate = tr.acc_rate_ref, ref_halflife = tr.acc_halflife, mute = tr.acc_mute) for j in 1:L]
    disc(x) = x.actor > 0 && any(s0 <= x.step <= s1 for (s0, s1) in tr.discount_spans[x.actor])
    function eval_hist(h, hl)
        isempty(h) && return 0.0
        if tr.accuracy_rule == :window
            w = @view h[max(1, end - tr.acc_window + 1):end]
            return credence_accuracy([x.credence for x in w], [x.outcome for x in w])
        end
        issorted(h; by = x -> x.step) || sort!(h; by = x -> x.step, alg = MergeSort)
        i0 = searchsortedfirst(h, tr.steps - 40 * hl; by = x -> x isa Real ? x : x.step)
        r = [x for x in @view(h[i0:end]) if !disc(x)]
        isempty(r) ? 0.0 : decayed_accuracy([x.credence for x in r], [x.outcome for x in r], [tr.steps - x.step for x in r], hl)
    end
    leaf_acc = [eval_hist(get(by_uid, tr.top_uids[j], ScoreRec[]), hls[j]) for j in 1:L]
    uid_acc = Dict{Int,Float64}(uid => eval_hist(h, hls[get(uid_col, uid, 1)]) for (uid, h) in by_uid)
    (leaf_accuracy = leaf_acc, by_uid = uid_acc, rates = rates)
end

"""
    recount_cc(tr) -> NamedTuple

Causal distribution totals recounted from `tr.memory`, recovering `credit_pos`, `credit_neg`,
`upstream_pos`, `upstream_neg`, `upstream_pos_by_degree`, and `upstream_neg_by_degree`.
"""
function recount_cc(tr)
    na = size(tr.relevance_own, 1)
    cpos, cneg, upos, uneg = zeros(na), zeros(na), zeros(na), zeros(na)
    dpos, dneg = zeros(tr.upstream_depth), zeros(tr.upstream_depth)
    for m in tr.memory
        for (a, pos, neg) in m.credits
            cpos[a] += pos; cneg[a] += neg
        end
        nu = length(m.up_degrees)
        nu > 0 || continue
        off = length(m.credits) - nu
        for r in 1:nu
            e, pp, nn = m.credits[off + r]
            upos[e] += pp; uneg[e] += nn
            deg = m.up_degrees[r]
            1 <= deg <= length(dpos) && (dpos[deg] += pp; dneg[deg] += nn)
        end
    end
    (credit_pos = cpos, credit_neg = cneg, upstream_pos = upos, upstream_neg = uneg,
     upstream_pos_by_degree = dpos, upstream_neg_by_degree = dneg)
end

"""
    apply_levels!(levels, change)

Add a plan's change to the levels. Under `pop_coupling` a plan drawn before a birth is one entry short per newcomer; those born
since are not reached by it (8.213). Equal lengths, the only case with the population off, are a plain `.+=`.
"""
function apply_levels!(levels::Vector{Float64}, change::Vector{Float64})
    length(change) == length(levels) && return (levels .+= change)
    @views levels[1:length(change)] .+= change
    levels
end

"A lifespan in steps longer than `age`, drawn from the deaths by year of age (8.231): the table given survival to that age."
function lifespan_after(rng, table::Vector{Float64}, year::Int, age::Int)
    weights = [table[y] * clamp((y * year - age) / year, 0.0, 1.0) for y in eachindex(table)]
    sum(weights) > 0 || return age + 1
    left = rand(rng) * sum(weights)
    y = 0
    for k in eachindex(weights)
        weights[k] > 0 || continue
        y = k
        left -= weights[k]
        left < 0 && break
    end
    (y - 1) * year + rand(rng, max(1, age - (y - 1) * year + 1):year)
end

"A lifespan in steps drawn from a table of deaths by year of age (index 1 = age 0): the year by its weight, the step within it evenly (8.213)."
function lifespan_draw(rng, weights::Vector{Float64}, year::Int)
    left = rand(rng) * sum(weights)
    for y in eachindex(weights)
        left -= weights[y]
        left < 0 && return (y - 1) * year + rand(rng, 1:year)
    end
    (findlast(>(0), weights) - 1) * year + rand(rng, 1:year)
end
