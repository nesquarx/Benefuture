# Toy model M5: governance by weighted liquid democracy (L113 BfDm, L114 LqdBfDm).
#
# World (this file): decisions arise in the domains given; each has a right option, and each agent
# receives a signal of it with noise `signal_σ` × exp(−`skill_gain` × its skill there) (a toy
# assumption: skill sharpens judgement). Votes are weighted by L113 (base + expertise weight ×
# domain reputation + impact weight × impact), with reputations from an M3c run and impact the
# agent's focus on the domain. In random order, each agent with impact below `impact_threshold`
# (Th_b) delegates with chance `p_delegate` to the highest-reputation agent above it in the domain
# whose accumulated weight is still under `cap` × total weight (Th_k); delegates vote with all
# they hold. Reputations enter as shares of the domain's total (author ruling 8.22; the
# `relative_expertise` default). Rules (Lean): voting weight, capped delegation, relative reputation.

"M5 parameters: an M3c run (its agents and reputations), the domains decided in, and the rules' weights."
struct M5Params
    reputation::Matrix{Float64}   # agents × domains (leaf relevance from the M3c run)
    skills::Matrix{Float64}       # agents × domains
    focus::Matrix{Float64}        # agents × domains
    domains::Vector{Int}
    base::Float64
    expertise_weight::Float64
    impact_weight::Float64
    optional_below::Float64
    decisions::Int
    signal_σ::Float64
    skill_gain::Float64
    p_delegate::Float64
    cap::Float64
    impact_threshold::Float64
    relative_expertise::Bool   # expertise as shares of the domain's reputation (author ruling 8.22)
    colluders::Vector{Int}     # agents voting one fixed side whatever their signal (M6; world)
    p_apparent::Float64        # chance a decision's optimality becomes apparent afterwards (world)
    vote_value::Float64        # reputation a vote earns or costs, per share of weight cast, in units of the domain's (governed)
    audit_window::Int          # a delegate's recent apparent votes a delegator audits (L114; governed)
    audit_threshold::Float64   # share of them right below which delegations are retracted (L114; governed)
    audit_min_records::Int     # apparent votes before the delegate audit applies (L114; governed)
    pool_max::Int              # models kept per domain (governed)
    own_floor::Float64         # least weight one's own reading keeps in deliberation (8.44; governed)
    stealth::Bool              # colluders defect only where the outcome will not become apparent (M6; world)
    diversity::Bool            # keep the option not chosen available to locales (L158; the axiom)
    novelty_bonus::Float64     # subsidy to a locale choosing the alternative, in outcome units (L158; governed)
    trial_units::Int           # locales a decision applies to (world)
    local_σ::Float64           # noise in a locale's own reading of the options (world)
    conviction::Float64        # how strongly a locale's reading must oppose the decision before it departs (world)
    outcome_σ::Float64         # noise in a locale's measured outcome (world)
    trial_z::Float64           # standard errors that settle a split trial (governed)
    ability_spread::Float64    # scatter of persons' noise ceilings around the expertise trend (8.31; world)
    fork_copies::Int           # copies each colluder forks into, voting alike (M6; world)
    fork_rule::Symbol          # :divided (forks share the social power, base vote included) or :per_identity ([OPEN])
    # Adversarial adaptation (AdvAp, L161; 8.38): the manufactured prisoner's dilemma.
    advap::Bool                # bloc members may reveal the bloc for a reward
    p_weigh::Float64           # chance a member weighs revealing after a hidden defection (world)
    collusion_gain::Float64    # what one hidden defection gains each member (world)
    loyalty::Float64           # what revealing costs a member in its own eyes (world)
    adv_share::Float64         # the reward's share of the harm a revelation prevents (governed)
    adv_floor::Float64         # least reward (governed)
    audit_cost::Float64        # cost of examining a revelation (world)
    p_trace::Float64           # chance the examination establishes the collusion (world)
    # Clean deliberation (Government; 8.42.2): sources weighed by their audited records.
    deliberation::Bool         # voters hear contacts and models before voting
    n_contacts::Int            # persons each voter hears (world: a social network)
    model_σ0::Float64          # the bootstrap model's noise in each domain (world)
    p_new_model::Float64       # chance per decision a new model arrives in its domain (world assumption)
    improve_drift::Float64     # its noise relative to the best model's, on average, in logs (world assumption)
    improve_σ::Float64         # scatter of that (world assumption)
    scale_min::Float64         # no model is perfect: least noise relative to the bootstrap model's (world; 8.33)
    model_capture::Any         # nothing, or (decision, duration, domain): the best model there publishes one side (world event)
    record_λpos::Float64       # decay of a source's rights in the rolling net its weight reads (governed; L101)
    record_λneg::Float64       # and of its wrongs, no faster (8.29)
    p_novel::Float64           # chance a source with a weaker record brings input novel to the listener (world; 8.44)
    info_handling::Bool        # the social network exposes every source in the domain, weighed by record (L134 IH; 8.44)
    camp_bias::Vector{Float64} # per agent, an honest paradigm's systematic lean (world: contention among experts)
    # Source tags (L134 IH; author rulings 8.45, 8.60): readings count each origin once; votes keep full weight.
    source_tags::Bool          # readings carry their origins' tags and count each once (8.45); no weight passes on (8.60)
    rounds::Int                # times readings pass on before the vote (world)
    tag_liars::Vector{Int}     # agents gaming the tags (M6; world)
    tag_lie::Symbol            # :misattribute (claim every origin backs one side) or :omit (republish what was heard as one's own)
    tag_audit::Bool            # AdvAp reads tags against the log and audits outputs for undisclosed echoes (L161)
    echo_margin::Float64       # agreement beyond independence an echo audit tolerates (governed)
    echo_z::Float64            # standard errors beyond it that flag an undisclosed echo (governed)
    echo_min::Int              # outputs an echo audit needs (governed)
    # Weight on advice (author note 8.63; docs/CALIBRATION.md): hearing a source does not always change a
    # mind. Per person and domain, a weight w on what was heard: w = 0 (stays put), 1/2 (averages), 1
    # (defers) or Beta(α, β) between (Soll & Larrick 2009; Bailey et al. meta-analysis). Default: the
    # visible-record condition (audited records and truth-level tags in IH), 20% stay put, mean about 0.37;
    # the plain lab mixture (30% stay put) is a limiting case, the politicised one (45%) the status quo.
    advice_stay::Float64       # share who keep their own position (world)
    advice_avg::Float64        # share who average with what they heard (world)
    advice_defer::Float64      # share who defer to it (world)
    advice_α::Float64          # the rest: w ~ Beta(α, β) (world)
    advice_β::Float64
    ballot::Symbol             # :vote (sign), :credence_stated (stated log-odds), :credence_calibrated (log-odds shrunk to each voter's record) (8.121)
    overconfidence::Vector{Float64}  # a voter's stated log-odds over its honest ones (1 honest; world)
    misconception_σ::Float64   # standard deviation of correlated misconception among non-specialists (8.90; world)
    copiers::Vector{Int}       # voters who secretly replace their reading with `copy_leader`'s (an attack, 8.121; world)
    copy_leader::Int           # the voter they copy (0: none)
    dedupe::Bool               # count correlated ballots once: pairs agreeing far closer than independent noise allows (8.111, 8.121)
    weight_synergy::Bool       # vote weight = Base + Sy(Expert, Impacted) through the L13 synergy (8.158); off: the sum (the earlier form)
    posthoc_discount::Float64  # share of voluntary post hoc exposure not counted in the weight (8.160; governed)
    posthoc_share::Float64     # share of voters who manufacture exposure to each decision after its announcement (adversary; world)
    posthoc_impact::Float64    # the impact they raise theirs to (world)
    # Technology Network cluster identity binding (8.70, L18; [P] B2 M5 wiring): gates `:per_identity`
    # sybil/fork votes and newcomers across `bind_clusters` clusters weighed by class-balanced attestation skill.
    bind_weighted::Bool
    bind_clusters::Int
    bind_threshold::Float64
    bind_quorum::Int
    bind_quorum_weight::Float64
    bind_miss::Float64
    bind_compromised::Vector{Int}
    bind_conf_compromised::Float64
    bind_conf_affirm::Float64
    bind_conf_deny::Float64
    attest_min_records::Int
    attest_pooled::Bool
    p_newcomer::Float64
    p_reveal::Float64
    p_sybil_attempt::Float64
    nested_scopes::Bool
    scope_share_min::Float64
    scope_local_share::Float64
    scope_within_harm::Bool
    scope_locals::Vector{Int}
    ih_vote::Bool              # the composed world's candidate-adoption vote reads through this deliberation (`run_coupled`; world wiring, not a rule)
    network::Any               # nothing, or each voter's contacts (the unified world's trust network): the only sources a voter hears (world)
    defer_voter::Vector{Float64}  # per voter, the share who defer to what they hear (the network's measured rumour adoption; empty: `advice_defer` for all)
    base_shares::Vector{Float64}  # per voter, fork share scaling base vote (`base_vote`, L123/8.34; empty: 1.0 for all; 0.0: dormant slot)
    culture_di_n::Bool            # evolve cultural practice styles and couple monoculture detection to `Di_N_Balance` novelty bonus (W10, L125, L159)
    culture_init_mono::Bool       # true: 90% start locked on incumbent style 1 (local minimum); false: diverse uniform start
    culture_monoculture_threshold::Float64 # share threshold above which monoculture raises `novelty_bonus` by `culture_bonus_boost`
    culture_bonus_boost::Float64  # novelty bonus lift applied to `Di_N_Balance` when `max_share > culture_monoculture_threshold`
    cal_min_records::Int          # governed (L115, PAR4): min audited outcomes before credence-ballot calibration applies
    cal_prior::Float64            # governed (L115, PAR4): prior calibration weight below `cal_min_records`
    cal_cap::Float64              # governed (L115, PAR4): upper clamp on calibration slope
    log_odds_cap::Float64         # governed (L115, PAR4): symmetric cap on stated log-odds ballots
    vote_turnout::Float64         # world (REAL-SQ v3): non-colluder turnout probability in (0, 1] (1.0 = full participation)
    vote_wealth_weight::Float64   # world (REAL-SQ v3): multiplier on relative wealth in vote weight (>= 0; 0.0 = one-person-one-base)
    wealth_weights::Vector{Float64} # world (REAL-SQ v3): normalized per-agent wealth weights (empty when vote_wealth_weight == 0)
end

function M5Params(m3, domains; base::Real = 1.0, expertise_weight::Real = 5.0, impact_weight::Real = 1.0,
                  optional_below::Real = 0.0, decisions::Integer = 200, signal_σ::Real = CALIBRATED.signal_σ, skill_gain::Real = 5.0,
                  p_delegate::Real = 0.0, cap::Real = 0.05, impact_threshold::Real = 0.5,
                  relative_expertise::Bool = true, colluders = Int[], p_apparent::Real = 0.7, vote_value::Real = 0.5,
                  audit_window::Integer = 20, audit_threshold::Real = 0.6, audit_min_records::Integer = 3, pool_max::Integer = 4, own_floor::Real = 0.1, stealth::Bool = false,
                  diversity::Bool = true, novelty_bonus::Real = 0.5, trial_units::Integer = 50, local_σ::Real = 1.0, conviction::Real = 1.5,
                  outcome_σ::Real = 1.0, trial_z::Real = 2.0, ability_spread::Real = 0.5,
                  reputation = nothing, fork_copies::Integer = 0, fork_rule::Symbol = :divided,
                  advap::Bool = false, p_weigh::Real = 0.05, collusion_gain::Real = 1.0, loyalty::Real = 0.0,
                  adv_share::Real = 0.1, adv_floor::Real = 1.0, audit_cost::Real = 1.0, p_trace::Real = 0.5,
                  deliberation::Bool = false, n_contacts::Integer = 5, model_σ0::Real = 5.0, p_new_model::Real = 0.0,
                  improve_drift::Real = -0.1, improve_σ::Real = 0.3, scale_min::Real = 0.1, model_capture = nothing,
                  record_λpos::Real = 0.05, record_λneg::Real = 0.02, p_novel::Real = 0.05, info_handling::Bool = true,
                  camp_bias = Float64[], source_tags::Bool = false, rounds::Integer = 1,
                  tag_liars = Int[], tag_lie::Symbol = :misattribute, tag_audit::Bool = true, echo_margin::Real = 0.1,
                  echo_z::Real = 3.0, echo_min::Integer = 20, advice_stay::Real = 0.20, advice_avg::Real = 0.20,
                  advice_defer::Real = 0.05, advice_α::Real = 2.0, advice_β::Real = 3.0,
                  misconception_σ::Real = 0.0, ballot::Symbol = :vote, overconfidence = Float64[],
                  copiers = Int[], copy_leader::Integer = 0, dedupe::Bool = true,
                  weight_synergy::Bool = true, posthoc_discount::Real = 0.5, posthoc_share::Real = 0.0, posthoc_impact::Real = 1.0,
                  bind_weighted::Bool = false, bind_clusters::Integer = 3, bind_threshold::Real = 0.75,
                  bind_quorum::Integer = 0, bind_quorum_weight::Union{Nothing,Real} = nothing, bind_miss::Real = 0.1,
                  bind_compromised = Int[], bind_conf_compromised::Real = 0.99, bind_conf_affirm::Real = 0.9,
                  bind_conf_deny::Real = 0.1, attest_min_records::Integer = 5, attest_pooled::Bool = false,
                  p_newcomer::Real = 0.0, p_reveal::Real = 0.05, p_sybil_attempt::Real = 1.0,
                  nested_scopes::Bool = false, scope_share_min::Real = 0.8, scope_local_share::Real = 1.0,
                  scope_within_harm::Bool = true, scope_locals = Int[], ih_vote::Bool = false,
                  network = nothing, defer_voter = Float64[], base_shares = nothing,
                  culture_di_n::Bool = false, culture_init_mono::Bool = true,
                  culture_monoculture_threshold::Real = 0.75, culture_bonus_boost::Real = 0.9,
                  cal_min_records::Integer = 5, cal_prior::Real = 0.5, cal_cap::Real = 2.0, log_odds_cap::Real = 10.0,
                  vote_turnout::Real = 1.0, vote_wealth_weight::Real = 0.0, wealth_weights = Float64[])
    domains = collect(Int, domains)
    check(!isempty(domains) && all(d -> 1 <= d <= size(m3.relevance_leaf, 2), domains), "domains must be leaves of the run")
    check(decisions >= 1 && 0 <= p_delegate <= 1 && 0 < cap <= 1, "decisions positive, delegation chance in [0, 1], cap in (0, 1]")
    check(all(x -> isfinite(x) && x >= 0, (base, expertise_weight, impact_weight, optional_below, signal_σ, skill_gain, impact_threshold)),
          "weights and noise non-negative")
    agents = m3.agents
    check(all(c -> 1 <= c <= length(agents), colluders), "colluders are agents of the run")
    check(0 <= p_apparent <= 1 && isfinite(vote_value) && vote_value >= 0 && audit_window >= 0 && 0 <= audit_threshold <= 1 && audit_min_records >= 1 && pool_max >= 1 && 0 <= own_floor <= 1,
          "chance and audit threshold in [0, 1], vote value and window non-negative")
    check(isfinite(novelty_bonus) && novelty_bonus >= 0 && trial_units >= 1 && all(x -> isfinite(x) && x >= 0, (local_σ, conviction, outcome_σ, trial_z, ability_spread)),
          "novelty bonus, noises and z non-negative, units positive")
    skills = [a.skills[d] for a in agents, d in 1:size(m3.relevance_leaf, 2)]
    focus = [a.focus[d] for a in agents, d in 1:size(m3.relevance_leaf, 2)]
    reputation === nothing || check(size(reputation) == size(m3.relevance_leaf), "one reputation per agent and domain")
    check(fork_copies >= 0 && fork_rule in (:divided, :per_identity), "fork copies non-negative; rule :divided or :per_identity")
    check(0 <= p_weigh <= 1 && 0 <= p_trace <= 1, "chances in [0, 1]")
    check(n_contacts >= 0 && isfinite(model_σ0) && model_σ0 > 0 && 0 <= p_new_model <= 1 && isfinite(improve_drift) &&
          isfinite(improve_σ) && improve_σ >= 0 && 0 < scale_min <= 1, "contacts non-negative, model noise positive, chance in [0, 1], least scale in (0, 1]")
    check(0 <= record_λneg <= record_λpos && isfinite(record_λpos), "record decay: wrongs no faster than rights (8.29)")
    check(0 <= p_novel <= 1, "novel-input chance in [0, 1]")
    check(isempty(camp_bias) || (length(camp_bias) == length(m3.agents) && all(isfinite, camp_bias)), "one finite paradigm lean per agent")
    check(rounds >= 1, "at least one round")
    check(!source_tags || deliberation, "source tags tag deliberation's readings")
    check(isempty(tag_liars) || deliberation, "tags are gamed only where readings pass on")
    check(all(c -> 1 <= c <= length(agents), tag_liars) && tag_lie in (:misattribute, :omit), "tag liars are agents; lie :misattribute or :omit")
    check(0 <= echo_margin < 1 && isfinite(echo_z) && echo_z >= 0 && echo_min >= 1, "echo margin in [0, 1), z non-negative, minimum positive")
    check(all(x -> 0 <= x <= 1, (advice_stay, advice_avg, advice_defer)) && advice_stay + advice_avg + advice_defer <= 1 + 1e-12 &&
          isfinite(advice_α) && isfinite(advice_β) && advice_α > 0 && advice_β > 0, "advice shares in [0, 1] summing to at most 1; Beta shapes positive")
    check(isfinite(misconception_σ) && misconception_σ >= 0, "misconception noise non-negative")
    check(ballot in (:vote, :credence_stated, :credence_calibrated) && (isempty(overconfidence) || length(overconfidence) == length(m3.agents)), "a ballot kind, one overconfidence per voter")
    check(0 <= posthoc_discount <= 1 && 0 <= posthoc_share <= 1 && 0 <= posthoc_impact <= 1, "post hoc discount, share and impact in [0, 1]")
    check(model_capture === nothing || (model_capture.decision >= 1 && model_capture.duration >= 1 && model_capture.domain in domains),
          "a model capture names a decision, a duration and a domain decided in")
    check(all(x -> isfinite(x) && x >= 0, (collusion_gain, loyalty, adv_share, adv_floor, audit_cost)),
          "gain, loyalty, share, floor and audit cost non-negative")
    bqw = bind_quorum_weight === nothing ? (bind_quorum >= 2 ? Float64(bind_quorum) - 0.8 : (bind_quorum == 1 ? 1.0 : 1.2)) : Float64(bind_quorum_weight)
    check(bind_clusters >= 1 && 0 <= bind_threshold <= 1 && bind_quorum >= 0 && isfinite(bqw) && bqw >= 0 &&
          0 <= bind_miss <= 1 && attest_min_records >= 1 && 0 <= p_newcomer <= 1 && 0 <= p_reveal <= 1 && 0 <= p_sybil_attempt <= 1 &&
          all(c -> 1 <= c <= bind_clusters, bind_compromised) &&
          all(x -> 0 <= x <= 1, (bind_conf_compromised, bind_conf_affirm, bind_conf_deny)),
          "TN binding clusters >= 1, quorum/weight non-negative, compromised clusters in 1..bind_clusters, chances/confidences in [0, 1]")
    scope_locals_vec = collect(Int, scope_locals)
    check(0 <= scope_share_min <= 1 && 0 <= scope_local_share <= 1 &&
          all(i -> 1 <= i <= length(agents), scope_locals_vec) &&
          (!nested_scopes || !isempty(scope_locals_vec)),
          "nested scope shares in [0, 1], scope_locals valid and non-empty when nested_scopes is enabled")
    bs_vec = base_shares !== nothing ? collect(Float64, base_shares) :
             (hasproperty(m3, :base_share) && any(!=(1.0), m3.base_share) ? collect(Float64, m3.base_share) : Float64[])
    check(isempty(bs_vec) || (length(bs_vec) == length(agents) && all(x -> isfinite(x) && 0 <= x <= 1, bs_vec)),
          "base_shares empty or one value in [0, 1] per agent")
    check(isfinite(culture_monoculture_threshold) && 0 < culture_monoculture_threshold < 1 &&
          isfinite(culture_bonus_boost) && culture_bonus_boost >= 0,
          "culture_monoculture_threshold in (0, 1), culture_bonus_boost non-negative")
    check(isfinite(vote_turnout) && 0 < vote_turnout <= 1 && isfinite(vote_wealth_weight) && vote_wealth_weight >= 0,
          "vote_turnout in (0, 1], vote_wealth_weight non-negative")
    ww_vec = if !isempty(wealth_weights)
        collect(Float64, wealth_weights)
    elseif vote_wealth_weight > 0.0 && hasproperty(m3, :balance)
        raw_w = vec(max.(sum(m3.balance; dims = 2), 0.0))
        mw = mean(raw_w)
        mw > 0.0 ? raw_w ./ mw : zeros(length(agents))
    else
        Float64[]
    end
    check(isempty(ww_vec) || (length(ww_vec) == length(agents) && all(x -> isfinite(x) && x >= 0, ww_vec)),
          "wealth_weights empty or one non-negative finite value per agent")
    M5Params(Float64.(reputation === nothing ? m3.relevance_leaf : reputation), skills, focus, domains, base, expertise_weight, impact_weight, optional_below,
             decisions, signal_σ, skill_gain, p_delegate, cap, impact_threshold, relative_expertise, collect(Int, colluders),
             p_apparent, vote_value, audit_window, audit_threshold, audit_min_records, pool_max, own_floor, stealth,
             diversity, novelty_bonus, trial_units, local_σ, conviction, outcome_σ, trial_z, ability_spread,
             fork_copies, fork_rule, advap, p_weigh, collusion_gain, loyalty, adv_share, adv_floor, audit_cost, p_trace,
             deliberation, n_contacts, model_σ0, p_new_model, improve_drift, improve_σ, scale_min, model_capture,
             record_λpos, record_λneg, p_novel, info_handling, isempty(camp_bias) ? zeros(length(m3.agents)) : collect(Float64, camp_bias),
             source_tags, rounds, collect(Int, tag_liars), tag_lie, tag_audit, echo_margin, echo_z, echo_min,
             advice_stay, advice_avg, advice_defer, advice_α, advice_β, ballot, isempty(overconfidence) ? ones(length(m3.agents)) : collect(Float64, overconfidence), Float64(misconception_σ),
             collect(Int, copiers), Int(copy_leader), dedupe,
             weight_synergy, Float64(posthoc_discount), Float64(posthoc_share), Float64(posthoc_impact),
             bind_weighted, Int(bind_clusters), Float64(bind_threshold), Int(bind_quorum), bqw,
             Float64(bind_miss), collect(Int, bind_compromised), Float64(bind_conf_compromised),
             Float64(bind_conf_affirm), Float64(bind_conf_deny), Int(attest_min_records), attest_pooled,
             Float64(p_newcomer), Float64(p_reveal), Float64(p_sybil_attempt),
             nested_scopes, Float64(scope_share_min), Float64(scope_local_share), scope_within_harm, scope_locals_vec, ih_vote,
             network === nothing ? nothing : [collect(Int, c) for c in network], collect(Float64, defer_voter), bs_vec,
             culture_di_n, culture_init_mono, Float64(culture_monoculture_threshold), Float64(culture_bonus_boost),
             Int(cal_min_records), Float64(cal_prior), Float64(cal_cap), Float64(log_odds_cap),
             Float64(vote_turnout), Float64(vote_wealth_weight), ww_vec)
end

"""
    run_m5(p; seed) -> NamedTuple

Decide `p.decisions` times. Returns the share decided correctly (`correct`) and, per decision, the
largest share of total weight one voter held (`max_share`) and the largest single weight
(`max_single`), both as shares of the total.
"""
function run_m5(p::M5Params; seed, records = nothing, truths = nothing, culture_state = nothing)
    rng = DetRNG(seed)
    trng = det_rng(seed, :split_trial)  # its own stream: diversity changes no other draw
    culrng = p.culture_di_n ? det_rng(seed, :culture) : nothing
    # Imperfect agents (8.31): each voter's noise ceiling per domain, inverse to its skill there on
    # average; each locale's ceiling; choices draw noise on their own stream.
    arng, crng = det_rng(seed, :ability), det_rng(seed, :choice)
    mrng = det_rng(seed, :misconception)  # correlated misconception among non-specialists (8.90)
    turnout_rng = p.vote_turnout < 1.0 ? det_rng(seed, :vote_turnout) : nothing
    caps = ability_caps(arng, max.(p.skills, 0.0); base = p.signal_σ, gain = p.skill_gain, spread = p.ability_spread)
    local_caps = vec(ability_caps(arng, zeros(p.trial_units, 1); base = p.local_σ, gain = 0.0, spread = p.ability_spread))
    correct_trace = Bool[]
    welfare, novelty_paid, chosen_share = 0.0, 0.0, Float64[]
    share_when_right, share_when_wrong = Float64[], Float64[]
    na = size(p.skills, 1)
    correct, max_share, max_single, bloc_expertise = 0, Float64[], Float64[], Float64[]
    local_decs, escalated_decs = 0, 0
    cal_rec = [Tuple{Float64,Float64}[] for _ in 1:size(p.skills, 1)]   # (stated log-odds, outcome sign) per voter (8.121)
    # Correlated ballots (8.121, 8.111): each pair's recent standardised reading differences; a pair agreeing far closer
    # than independent noise allows (Lean `copies_ref`) is one judgment counted twice, and the later voter's ballot is
    # folded into the earlier one (counted once).
    pair_d = Dict{Tuple{Int,Int},Vector{Float64}}(); folded = falses(size(p.skills, 1)); folds = Ref(0)
    # Shared errors on known outcomes (8.121): compact per-voter bitmasks avoid O(na^2) dense allocation.
    use_coerror = p.dedupe && p.ballot != :vote
    n_words = use_coerror ? cld(p.decisions, 64) : 0
    seen_words = use_coerror ? zeros(UInt64, n_words, na) : Matrix{UInt64}(undef, 0, 0)
    wrong_words = use_coerror ? zeros(UInt64, n_words, na) : Matrix{UInt64}(undef, 0, 0)
    wrong_cnt = use_coerror ? zeros(Int, na) : Int[]
    wrong_k = use_coerror ? falses(na) : falses(0)
    seen_k = use_coerror ? falses(na) : falses(0)
    tally_apparent, tally_hidden = [0, 0], [0, 0]  # (correct, decided)
    # Votes are outputs (author ruling 8.29): reputation moves with each apparent decision, and
    # each agent's recent apparent votes per domain are its audited record (L114).
    reputation = copy(p.reputation)
    nd_all = size(p.reputation, 2)
    rep_dirty = trues(nd_all)
    cached_rep = Vector{Vector{Float64}}(undef, nd_all)
    cached_exp = Vector{Vector{Float64}}(undef, nd_all)
    cached_order = Vector{Vector{Int}}(undef, nd_all)
    scale = [sum(max.(p.reputation[:, k], 0.0)) / size(p.reputation, 1) for k in axes(p.reputation, 2)]
    record = [Bool[] for _ in 1:na, _ in axes(p.reputation, 2)]
    # The delegate audit (L114; Lean `audited_out_ref`), over a delegate's recent apparent votes.
    out_of_audit(j, k) = p.audit_window > 0 && audited_out(count(record[j, k]), length(record[j, k]); min_records = p.audit_min_records, threshold = p.audit_threshold)
    # AdvAp: hidden decisions the bloc falsified since the last revelation, kept for repair, and
    # whether each decision ends right (a repaired decision may change).
    vrng = det_rng(seed, :advap)
    falsified = NamedTuple{(:n, :k, :truth, :held, :votes, :delegated, :total),Tuple{Int,Int,Float64,Vector{Float64},Vector{Float64},BitVector,Float64}}[]
    right_now, hidden_flag = Bool[], Bool[]
    adv = (established = Ref(0), rewards = Ref(0.0), liability = Ref(0.0), gain_forgone = Ref(0.0), recounted = Ref(0))
    function record_vote!(i, k, right, held_i, total)
        if total <= 0   # nobody with a voting weight (8.261: every actor's person has died): a decision with no votes credits nobody
            @warn "Degraded: a decision with no voter left to credit" maxlog = 1
            return
        end
        delta = vote_reputation(right, p.vote_value, scale[k], na, held_i, total)  # Lean `vote_reputation_ref`
        delta != 0.0 && (reputation[i, k] += delta; rep_dirty[k] = true)
        push!(record[i, k], right)
        length(record[i, k]) > max(p.audit_window, 1) && popfirst!(record[i, k])
    end
    # Clean deliberation: each voter's contacts (a fixed social network), each domain's models, and
    # every source's full record of published readings on apparent decisions (right, total).
    nrng = det_rng(seed, :deliberation)
    contacts = p.network !== nothing ? p.network : [p.deliberation ? [j for j in randperm(nrng, na)[1:min(p.n_contacts + 1, na)] if j != i][1:min(p.n_contacts, na - 1)] : Int[] for i in 1:na]
    p.network === nothing || check(length(contacts) == na && all(c -> all(j -> 1 <= j <= na, c), contacts), "one contact list per voter, among the voters")
    nd = size(p.reputation, 2)
    advw = advice_weights(p, na, nd, det_rng(seed, :advice))  # weight on advice per person and domain (8.63)
    minds_trace = Float64[]
    mods = [[(id = k, σ = p.model_σ0, rec = [0.0, 0.0])] for k in 1:nd]
    # `records`: the sources' accumulated (right, wrong) from earlier runs of the same society (a composed world's
    # epochs), so source weights read live records instead of starting blind; nothing starts every source at none.
    records === nothing || check(size(records) == (na, nd), "records must hold one (right, wrong) per agent and domain")
    person_rec = records === nothing ? [[0.0, 0.0] for _ in 1:na, _ in 1:nd] : [copy(r) for r in records]
    # The weight of a source reads the rolling net of its record (rights and wrongs, decayed, mistakes
    # slower than wins: L101, 8.29; the entries themselves are kept whole): log-odds of its accuracy,
    # smoothed (Nitzan and Paroush, 1982); a source no better than chance carries none.
    rate_right, rate_wrong = decay_rate_for(1.0; λpos = p.record_λpos, λneg = p.record_λneg), decay_rate_for(-1.0; λpos = p.record_λpos, λneg = p.record_λneg)
    lo(r) = source_weight(r[1], r[2])  # Lean `source_weight_ref`
    function note!(r, right)
        r[1] = reputation_decay(r[1], 1.0; rate = rate_right) + right
        r[2] = reputation_decay(r[2], 1.0; rate = rate_wrong) + !right
    end
    model_weight, cap_trace, cap_id = Float64[], Float64[], Ref(0)
    truth_trace = Float64[]
    last_signal = zeros(size(p.skills, 1))   # the final decision's readings after deliberation
    own_pub = zeros(na)
    # Source tags (8.45): tags falsified and caught; AdvAp's echo audit over each person's outputs
    # presented as its own, against the reading its sources gave it (raw counts: entries never
    # decay, 8.42.4); the persons it flagged. Votes split on their own stream.
    grng = det_rng(seed, :tags)
    liar = falses(na); liar[p.tag_liars] .= true
    tags_false, tags_caught = Ref(0), Ref(0)
    agree, n_out = zeros(na), zeros(na)
    out_rec, brw_rec = [[0.0, 0.0] for _ in 1:na], [[0.0, 0.0] for _ in 1:na]
    audit_b, flagged = zeros(na), falses(na)
    weight_gap = Ref(0.0)
    heard_srcs, heard_wc, heard_wm = [Int[] for _ in 1:na], [Float64[] for _ in 1:na], [Float64[] for _ in 1:na]
    heard_own, heard_mine, heard_T = zeros(na), zeros(na), zeros(na)
    launders(j) = liar[j] && p.tag_lie == :omit && !flagged[j]
    misattributes(j) = liar[j] && p.tag_lie == :misattribute
    # Voters who manufacture exposure (adversary): a share of the voters, on their own stream.
    makers = Set(randperm(det_rng(seed, :posthoc), na)[1:round(Int, p.posthoc_share * na)])
    maker_share = Float64[]  # their share of the total weight, per decision
    # Technology Network cluster attestation state (8.70, L18): separate stream preserves baselines when off.
    tnrng = det_rng(seed, :tn_bind)
    tn_active = p.bind_quorum > 0 || p.bind_weighted
    attest_cred = [Float64[] for _ in 1:p.bind_clusters]
    attest_out = [Float64[] for _ in 1:p.bind_clusters]
    tn_unrevealed = Tuple{Vector{Float64},Float64}[]
    active_sybils = [Vector{Float64}[] for _ in 1:na]
    attest_skill(c) = length(attest_out[c]) < p.attest_min_records ? 1.0 :
        p.attest_pooled ? choice_skill(attest_cred[c], fill(0.5, length(attest_out[c])), attest_out[c]) :
        class_balanced_skill(attest_cred[c], attest_out[c])
    tn_weights = ones(p.bind_clusters)
    tn_dirty = false
    function refresh_tn_weights!()
        tn_dirty || return
        for c in 1:p.bind_clusters
            tn_weights[c] = attest_skill(c)
        end
        tn_dirty = false
    end
    function score_attest!(confs, outcome)
        for c in eachindex(confs)
            push!(attest_cred[c], confs[c])
            push!(attest_out[c], outcome)
        end
        tn_dirty = true
        length(attest_out[1]) == p.attest_min_records && refresh_tn_weights!()
    end
    tn_bind!(confs) = p.bind_weighted ?
        binding_admits_weighted(confs, tn_weights, p.bind_threshold, p.bind_quorum_weight) :
        binding_admits(confs, p.bind_threshold; quorum = p.bind_quorum)
    function attest_confs(is_real::Bool)
        [c in p.bind_compromised ? p.bind_conf_compromised :
         (is_real ? (rand(tnrng) < p.bind_miss ? p.bind_conf_deny : p.bind_conf_affirm) :
                    (rand(tnrng) < p.bind_miss ? p.bind_conf_affirm : p.bind_conf_deny))
         for c in 1:p.bind_clusters]
    end
    sybil_admitted, sybil_blocked, newcomers_adm, newcomers_ref = 0, 0, 0, 0
    cul_style_vals = [1.0, 1.55, 1.65, 1.72]
    cul_m = length(cul_style_vals)
    cul_styles = if !p.culture_di_n
        Int[]
    elseif culture_state !== nothing
        copy(culture_state.styles)
    elseif p.culture_init_mono
        [i <= round(Int, 0.90 * na) ? 1 : mod1(i, cul_m) for i in 1:na]
    else
        [mod1(i, cul_m) for i in 1:na]
    end
    cul_obs_q = if !p.culture_di_n
        Float64[]
    elseif culture_state !== nothing
        copy(culture_state.obs_quality)
    elseif p.culture_init_mono
        [2.0 * cul_style_vals[1], 0.0, 0.0, 0.0]
    else
        2.0 .* cul_style_vals
    end
    cul_obs_c = if !p.culture_di_n
        Int[]
    elseif culture_state !== nothing
        copy(culture_state.obs_counts)
    elseif p.culture_init_mono
        [2, 0, 0, 0]
    else
        fill(2, cul_m)
    end
    cul_every = max(1, p.decisions ÷ 40)
    cul_triggers, cul_bonus_sum = 0, 0.0
    for n in 1:p.decisions
        k = p.domains[rand(rng, 1:length(p.domains))]
        truth = randn(rng)
        truths === nothing || (truth = Float64(truths[n]))   # a given truth (the stream is still consumed)
        push!(truth_trace, truth)
        misconception = p.misconception_σ > 0 ? p.misconception_σ * randn(mrng) : 0.0
        apparent = rand(rng) < p.p_apparent  # drawn now, revealed after the decision
        if rep_dirty[k]
            cached_rep[k] = max.(reputation[:, k], 0.0)
            cached_exp[k] = p.relative_expertise ? relative_reputation(cached_rep[k]) : cached_rep[k]
            cached_order[k] = sortperm(cached_rep[k]; rev = true)
            rep_dirty[k] = false
        end
        rep = cached_rep[k]
        expertise = cached_exp[k]
        # Impact: the focus the voter has, and (adversary) the exposure a maker manufactures after the announcement, whose
        # increment over its focus is voluntary post hoc (8.160); the weight counts that part discounted.
        imp_vol(i) = i in makers ? (max(p.focus[i, k], p.posthoc_impact), max(0.0, p.posthoc_impact - p.focus[i, k])) : (p.focus[i, k], 0.0)
        function vweight(i, e)
            !isempty(p.base_shares) && p.base_shares[i] == 0.0 && return 0.0
            b_i = isempty(p.base_shares) ? p.base : base_vote(p.base, 1.0, true; fork_share = p.base_shares[i])
            imp, vol = imp_vol(i)
            p.weight_synergy && return voting_weight_sy(b_i, p.expertise_weight, (1.0,), (e,), p.impact_weight, imp;
                                                        voluntary = vol, discount = p.posthoc_discount, optional_below = p.optional_below,
                                                        need_optional = false)[1]
            voting_weight(b_i, p.expertise_weight, (1.0,), (e,), p.impact_weight, vol > 0 ? counted_impact(imp, vol, p.posthoc_discount) : imp;
                          optional_below = p.optional_below, need_optional = false)[1]
        end
        w = [vweight(i, expertise[i]) for i in 1:na]
        if p.vote_wealth_weight > 0.0 && length(p.wealth_weights) == na
            @inbounds for i in 1:na
                w[i] *= 1.0 + p.vote_wealth_weight * p.wealth_weights[i]
            end
        end
        if turnout_rng !== nothing
            @inbounds for i in 1:na
                i in p.colluders && continue
                rand(turnout_rng) >= p.vote_turnout && (w[i] = 0.0)
            end
        end
        # Technology Network revelations and honest newcomers (8.70, L18)
        if tn_active
            if p.p_reveal > 0 && !isempty(tn_unrevealed)
                keep = trues(length(tn_unrevealed))
                for idx in eachindex(tn_unrevealed)
                    if rand(tnrng) < p.p_reveal
                        confs, out = tn_unrevealed[idx]
                        score_attest!(confs, out)
                        keep[idx] = false
                    end
                end
                deleteat!(tn_unrevealed, .!keep)
            end
            refresh_tn_weights!()
            if p.p_newcomer > 0 && rand(tnrng) < p.p_newcomer
                confs = attest_confs(true)
                if tn_bind!(confs)
                    newcomers_adm += 1
                    push!(tn_unrevealed, (confs, 1.0))
                else
                    newcomers_ref += 1
                end
            end
        end
        # Forks (L123) and Sybil identity binding (8.70): with a base vote per identity, each copy
        # seeks TN binding (`p_sybil_attempt` per open slot) and retains a persistent vote seat until
        # revealed (`p_reveal`), after which compromised clusters lose say under weighted class-balanced
        # binding; divided, the family holds the origin's single share.
        if p.fork_rule == :per_identity && p.fork_copies > 0
            for i in p.colluders
                if tn_active
                    if p.p_reveal > 0 && !isempty(active_sybils[i])
                        keep_s = trues(length(active_sybils[i]))
                        for sidx in eachindex(active_sybils[i])
                            if rand(tnrng) < p.p_reveal
                                score_attest!(active_sybils[i][sidx], 0.0)
                                keep_s[sidx] = false
                            end
                        end
                        deleteat!(active_sybils[i], .!keep_s)
                    end
                    refresh_tn_weights!()
                    deficit = p.fork_copies - length(active_sybils[i])
                    for _ in 1:deficit
                        p.p_sybil_attempt < 1.0 && rand(tnrng) >= p.p_sybil_attempt && continue
                        confs = attest_confs(false)
                        if tn_bind!(confs)
                            sybil_admitted += 1
                            push!(active_sybils[i], confs)
                        else
                            sybil_blocked += 1
                            score_attest!(confs, 0.0)
                        end
                    end
                    w[i] += length(active_sybils[i]) * vweight(i, 0.0)
                else
                    w[i] += p.fork_copies * vweight(i, 0.0)
                end
            end
        end
        total = sum(w)
        push!(maker_share, isempty(makers) ? 0.0 : sum(w[i] for i in makers) / total)
        held = copy(w)
        delegated, received = falses(na), falses(na)
        order = p.p_delegate > 0 ? cached_order[k] : Int[]
        elig = p.p_delegate > 0 ? (p.audit_window > 0 ? [j for j in order if !out_of_audit(j, k)] : order) : Int[]
        cap_limit = p.cap * total
        elig_head = 1
        nelig = length(elig)
        for i in randperm(rng, na)
            (received[i] || p.focus[i, k] >= p.impact_threshold || rand(rng) >= p.p_delegate || w[i] == 0.0) && continue
            while elig_head <= nelig && (delegated[elig[elig_head]] || held[elig[elig_head]] >= cap_limit)
                elig_head += 1
            end
            for idx in elig_head:nelig
                j = elig[idx]
                rep[j] <= rep[i] && break
                (j == i || delegated[j] || held[j] >= cap_limit || (!isempty(p.base_shares) && p.base_shares[j] == 0.0)) && continue
                after = accumulate_capped(cap_limit, held[j], (w[i],))
                if after > held[j]
                    held[j] = after; held[i] -= w[i]; delegated[i] = true; received[j] = true
                    break
                end
            end
        end
        signal = [truth + p.camp_bias[i] + choice_noise(crng, caps[i, k]) +
                  (p.misconception_σ > 0 ? misconception * exp(-p.skill_gain * max(0.0, p.skills[i, k])) : 0.0) for i in 1:na]
        # Copiers (an attack, 8.121): a bloc secretly takes one voter's reading as its own before ballots are cast.
        p.copy_leader > 0 && for i in p.copiers; signal[i] = signal[p.copy_leader] + 0.01 * caps[i, k] * randn(crng); end
        defect = !(p.stealth && apparent)  # a stealthy bloc defects only where it will not be seen
        weight_gap[] = max(weight_gap[], abs(sum(held[i] for i in 1:na if !delegated[i]) - total) / total)
        tag_tally, cast, caught_now = nothing, held, falses(na)
        if p.deliberation
            # Better models arrive (an assumption, 8.42.2); the best model of a captured domain
            # publishes one side while captured.
            if p.p_new_model > 0 && rand(nrng) < p.p_new_model
                best = minimum(m.σ for m in mods[k])
                push!(mods[k], (id = 1000 * k + length(mods[k]) + n, σ = max(p.scale_min * p.model_σ0, best * exp(p.improve_drift + p.improve_σ * randn(nrng))), rec = [0.0, 0.0]))
                length(mods[k]) > p.pool_max && deleteat!(mods[k], argmin([lo(m.rec) + (m.σ == best ? Inf : 0.0) for m in mods[k]]))
            end
            mc = p.model_capture
            live_cap = mc !== nothing && k == mc.domain && mc.decision <= n < mc.decision + mc.duration
            if mc !== nothing && n == mc.decision
                cap_id[] = mods[mc.domain][argmax([lo(m.rec) for m in mods[mc.domain]])].id
            end
            published = [(live_cap && m.id == cap_id[]) ? 1.0 : sign(truth + m.σ * randn(nrng)) for m in mods[k]]
            pub(j) = (j in p.colluders && defect) ? 1.0 : sign(signal[j])  # what a person publishes
            wm0 = [lo(m.rec) for m in mods[k]]
            ranked = contention_map(reputation[:, k])
            # IH's ContentionMap exposes every source in the domain on both sides, each weighed by its
            # record (author, on 8.45: all expert sources, not the few most reputable).
            contention_map_for(i) = filter(!=(i), ranked)
            pw = p.info_handling ? [lo(person_rec[j, k]) for j in 1:na] : Float64[]  # every source's weight, read once
            reading = zeros(na); wsum, wmod = 0.0, 0.0
            for i in 1:na
                # Understanding trickles down and across (8.44): a voter weighs a source only if its
                # record is at least as good as the voter's own, or, rarely, for novel input.
                mine = lo(person_rec[i, k])
                hear(w) = heard(w, mine, w >= mine ? false : rand(nrng) < p.p_novel)  # Lean `heard_ref`
                own = max(mine, p.own_floor)  # one's own reading counts, at least a little
                # The social network's information handling (L134 IH: SourceVerify by Re(Dn), and a
                # ContentionMap) exposes every source on each side of the question, weighed by its
                # record; without it, a voter hears its contacts.
                srcs = p.info_handling && p.network === nothing ? contention_map_for(i) : contacts[i]
                # The full map heard in one call (Lean `heard_weights_ref`): weaker sources at the
                # novelty chance, a mean-field shortcut; a few contacts keep a draw each.
                wc = p.info_handling ? heard_weights(pw[srcs], mine, p.p_novel) : [hear(lo(person_rec[j, k])) for j in srcs]
                wm = hear.(wm0)
                heard_T[i] = own + sum(wc; init = 0.0) + sum(wm; init = 0.0)
                reading[i] = take_advice(advw[i, k], heard_T[i], sign(signal[i]),
                                         own * sign(signal[i]) + sum(wc .* pub.(srcs); init = 0.0) + sum(wm .* published))
                wsum += own + sum(wc) + sum(wm); wmod += sum(wm)
                heard_srcs[i], heard_wc[i], heard_wm[i], heard_own[i], heard_mine[i] = srcs, wc, wm, own, mine
            end
            wm = wm0
            push!(model_weight, wsum > 0 ? wmod / wsum : 0.0)
            if mc !== nothing && cap_id[] > 0 && k == mc.domain  # the captured model's share of the models' weight (0 once dropped)
                c = findfirst(m -> m.id == cap_id[], mods[k])
                push!(cap_trace, c === nothing ? 0.0 : wm[c] / max(sum(wm), 1e-12))
            end
            if !p.source_tags
                # Untagged, each further round a voter hears its sources' latest readings as if they
                # were their own, so what reached them along many paths is counted many times
                # (persuasion bias: DeMarzo, Vayanos and Zwiebel, 2003). A liar republishes its side.
                for _ in 2:p.rounds
                    said = [(misattributes(j) || (j in p.colluders && defect)) ? 1.0 : sign(reading[j]) for j in 1:na]
                    reading = [take_advice(advw[i, k], heard_T[i], sign(signal[i]),
                                           heard_own[i] * sign(signal[i]) + sum(heard_wc[i] .* said[heard_srcs[i]]; init = 0.0) +
                                           sum(heard_wm[i] .* published)) for i in 1:na]
                end
                own_pub = pub.(1:na)
                push!(minds_trace, mean(sign(reading[i]) != sign(signal[i]) for i in 1:na))
                signal = reading
            elseif p.info_handling && isempty(p.tag_liars) && p.network === nothing
                # Every voter already hears every origin directly, once: further rounds add no origin,
                # so the tagged reading is the first round's (exact shortcut), cast with full weight.
                tag_tally = sum((held[i] * ((i in p.colluders && defect) ? 1.0 : sign(reading[i])) for i in 1:na if !delegated[i]); init = 0.0)
                audit_b = [sign(sum(heard_wc[i] .* pub.(heard_srcs[i]); init = 0.0) + sum(heard_wm[i] .* published)) for i in 1:na]
                own_pub = pub.(1:na)
                push!(minds_trace, mean(sign(reading[i]) != sign(signal[i]) for i in 1:na))
                signal = reading
            else
                tagged = tagged_deliberation(p, na, k, total, held, delegated, signal, published, pub, wm0,
                                             [lo(person_rec[o, k]) for o in 1:na], heard_srcs, heard_wc, heard_wm,
                                             heard_own, heard_mine, launders, misattributes, j -> j in p.colluders && defect, advw[:, k])
                tags_false[] += tagged.falsified
                if p.tag_audit
                    tags_caught[] += tagged.falsified
                    caught_now .= tagged.falsifiers
                end
                tag_tally, audit_b = tagged.tally, tagged.borrowed_side
                own_pub = tagged.said
                push!(minds_trace, mean(sign(tagged.reading[i]) != sign(signal[i]) for i in 1:na))
                signal = tagged.reading
            end
        end
        last_signal .= signal
        vote(i) = (i in p.colluders && defect) ? 1.0 : sign(signal[i])  # a bloc votes its side, not its signal
        # Credence ballots (8.121): a voter states its log-odds that the option is right (from its reading and
        # its own noise, Gaussian: 2 × reading / σ², times its overconfidence); `:credence_calibrated` shrinks
        # them by its record's calibration slope (outcome sign regressed on stated log-odds over apparent
        # outcomes), so stated confidence weighs only as far as it has proved calibrated.
        stated(i) = (i in p.colluders && defect) ? p.log_odds_cap : clamp(p.overconfidence[i] * 2 * signal[i] / caps[i, k]^2, -p.log_odds_cap, p.log_odds_cap)
        cal_k(i) = (x = cal_rec[i]; length(x) < p.cal_min_records ? p.cal_prior : clamp(sum(a * b for (a, b) in x) / max(1e-9, sum(a^2 for (a, _) in x)), 0.0, p.cal_cap))
        ballot_w(i) = p.ballot == :vote ? vote(i) : p.ballot == :credence_stated ? stated(i) : cal_k(i) * stated(i)
        bw(i) = p.ballot == :vote ? held[i] * vote(i) : cfd_ballot_weight(held[i], p.ballot == :credence_stated ? 1.0 : cal_k(i), stated(i))
        tally = tag_tally === nothing || p.ballot != :vote ? sum((bw(i) for i in 1:na if !delegated[i] && !folded[i]); init = 0.0) : tag_tally
        if p.nested_scopes
            sc = deciding_scope([p.scope_local_share, 1.0], [p.scope_within_harm, true]; share_min = p.scope_share_min)
            if sc == 1
                local_decs += 1
                local_tally = sum((bw(i) for i in p.scope_locals if !delegated[i] && !folded[i]); init = 0.0)
                local_tally != 0.0 && (tally = local_tally)
            else
                escalated_decs += 1
            end
        end
        correct += sign(tally) == sign(truth)
        push!(correct_trace, sign(tally) == sign(truth))
        t = apparent ? tally_apparent : tally_hidden
        t[1] += sign(tally) == sign(truth); t[2] += 1
        # Diversity: a share of locales tries the option not chosen; when the split trial settles
        # the comparison, the decision's optimality becomes apparent, which no one foresaw.
        decided = sign(tally) == 0 ? 1.0 : sign(tally)
        # Diversity (L159): the option not chosen stays available, subsidised by a novelty bonus.
        # Each locale knows the decision and reads the options for itself; it departs when its own
        # reading opposes the decision by more than its conviction margin, which the bonus lowers.
        # No one is assigned to the alternative.
        eff_bonus = p.novelty_bonus
        if p.culture_di_n
            cul_shares = [count(==(c_s), cul_styles) / na for c_s in 1:cul_m]
            if maximum(cul_shares) > p.culture_monoculture_threshold
                cul_triggers += 1
                eff_bonus = p.novelty_bonus + p.culture_bonus_boost
            end
            cul_bonus_sum += eff_bonus
            if (n - 1) % cul_every == 0
                new_styles = copy(cul_styles)
                scores = zeros(Float64, cul_m)
                for i in 1:na
                    cur = cul_styles[i]
                    for s_k in 1:cul_m
                        est = cul_obs_c[s_k] > 0 ? cul_obs_q[s_k] / cul_obs_c[s_k] : 0.8 * cul_style_vals[1]
                        nov = p.diversity ? 1.6 / (1.0 + 4.0 * cul_shares[s_k]) : 0.0
                        sw = (s_k == cur) ? 0.0 : 0.45
                        scores[s_k] = art_surplus_value(est, nov) + 0.90 * cul_shares[s_k] - sw + 0.18 * randn(culrng)
                    end
                    new_styles[i] = argmax(scores)
                    realized = cul_style_vals[new_styles[i]] + 0.15 * randn(culrng)
                    cul_obs_q[new_styles[i]] += realized
                    cul_obs_c[new_styles[i]] += 1
                end
                cul_styles = new_styles
            end
        end
        share = 0.0
        if p.diversity
            reading = [truth + choice_noise(crng, local_caps[u]) for u in 1:p.trial_units]
            share = count(r -> decided * r < eff_bonus - p.conviction, reading) / p.trial_units
            novelty_paid += eff_bonus * share * p.trial_units
            push!(chosen_share, share)
            push!(decided == sign(truth) ? share_when_right : share_when_wrong, share)
        end
        # Welfare: the locales trying the alternative bear its outcome.
        welfare += (1 - share) * (decided == sign(truth)) + share * (decided != sign(truth))
        revealed = apparent
        if p.diversity
            trial = split_trial(trng, [decided * truth, -decided * truth], [1 - share, share];
                                units = p.trial_units, σ = p.outcome_σ, z = p.trial_z)
            revealed |= trial.significant
            # The alternative proved better where it was tried: it is adopted (the stochastic escape).
            trial.winner == 2 && (decided = -decided)
        end
        push!(right_now, decided == sign(truth)); push!(hidden_flag, !apparent)
        push!(max_share, maximum(cast) / total); push!(max_single, maximum(w) / total)
        isempty(p.colluders) || push!(bloc_expertise, sum((p.relative_expertise ? expertise : relative_reputation(rep))[p.colluders]))
        # Afterwards, the decision's optimality may become apparent: each vote is then credited or
        # debited by the weight it cast, and enters its voter's audited record.
        if revealed
            for i in 1:na
                delegated[i] && continue
                record_vote!(i, k, vote(i) == sign(truth), held[i], total)
                p.ballot == :vote || push!(cal_rec[i], (stated(i) / 10, sign(truth)))   # calibration record (8.121), log-odds scaled
                use_coerror && (wrong_k[i] = sign(stated(i)) != sign(truth); seen_k[i] = true)
            end
            if use_coerror
                # Shared errors on this known outcome; every tenth decision, a pair erring together far more than the
                # typical pair (Lean `coerror_copy_ref`) is one judgment counted twice: the later ballot is folded.
                widx = (n - 1) >>> 6 + 1
                bit = UInt64(1) << ((n - 1) & 63)
                @inbounds for i in 1:na
                    seen_k[i] || continue
                    seen_words[widx, i] |= bit
                    if wrong_k[i]
                        wrong_words[widx, i] |= bit
                        wrong_cnt[i] += 1
                    end
                end
                fill!(seen_k, false); fill!(wrong_k, false)
                if n % 10 == 0 && maximum(wrong_cnt) >= 5
                    n_zero = 0
                    nz_shares = Float64[]
                    candidates = Tuple{Int,Int,Int,Int}[]
                    @inbounds for i in 1:na
                        wi_tot = wrong_cnt[i]
                        for j in (i + 1):na
                            wi_tot + wrong_cnt[j] < 10 && continue
                            both, either = 0, 0
                            for w in 1:widx
                                bs = seen_words[w, i] & seen_words[w, j]
                                wi = wrong_words[w, i] & bs
                                wj = wrong_words[w, j] & bs
                                both += count_ones(wi & wj)
                                either += count_ones(wi | wj)
                            end
                            either < 10 && continue
                            if both == 0
                                n_zero += 1
                            else
                                push!(nz_shares, both / either)
                                (folded[i] || folded[j]) || push!(candidates, (i, j, both, either))
                            end
                        end
                    end
                    total_sh = n_zero + length(nz_shares)
                    if total_sh > 0
                        sort!(nz_shares)
                        k1 = (total_sh + 1) >>> 1; k2 = (total_sh + 2) >>> 1
                        val1 = k1 <= n_zero ? 0.0 : nz_shares[k1 - n_zero]
                        med = k1 == k2 ? val1 : 0.5 * (val1 + (k2 <= n_zero ? 0.0 : nz_shares[k2 - n_zero]))
                        for (i, j, b, e) in candidates
                            (folded[i] || folded[j]) && continue
                            coerror_copy(b, e; med_share = med) && (folded[j] = true; folds[] += 1)
                        end
                    end
                end
            end
            if p.deliberation
                for i in 1:na  # source tracking: what each person published, its own reading
                    note!(person_rec[i, k], own_pub[i] == sign(truth))
                end
                for (m, x) in zip(mods[k], published)
                    note!(m.rec, x == sign(truth))
                end
                if p.source_tags
                    for i in 1:na  # the echo audit's accuracies: what each presented as its own, what it heard
                        out_rec[i][own_pub[i] == sign(truth) ? 1 : 2] += 1
                        audit_b[i] == 0 || (brw_rec[i][audit_b[i] == sign(truth) ? 1 : 2] += 1)
                    end
                end
            end
        end
        # AdvAp (L161): where the bloc defected unseen, each member may weigh revealing it. The
        # reward exceeds its share of the bloc's gain (`advap_reward_ref`); it reveals when the
        # reward beats that share and its loyalty, by its own noisy judgement (8.31). Established
        # (`p_trace`), the revelation is repaired in full: the bloc's votes are struck from every
        # falsified decision since the last revelation and each decision recounted; each falsified
        # vote is debited as wrong, except the revealer's; the rest of the bloc is charged.
        if p.advap && !isempty(p.colluders) && defect && !revealed
            push!(falsified, (n = n, k = k, truth = truth, held = copy(held), votes = [vote(i) for i in 1:na],
                              delegated = copy(delegated), total = total))
            for i in p.colluders
                rand(vrng) < p.p_weigh || continue
                gain = p.collusion_gain * length(falsified)
                reward = advap_reward(gain, gain * length(p.colluders); share = p.adv_share, floor = p.adv_floor)
                reward - gain - p.loyalty + choice_noise(vrng, caps[i, k]) > 0 || continue
                rand(vrng) < p.p_trace || break  # examined, not established: the bloc carries on
                adv.established[] += 1
                adv.rewards[] += reward; adv.gain_forgone[] += gain
                adv.liability[] += advap_liability(reward; audit_cost = p.audit_cost)
                for d in falsified
                    active = [!d.delegated[j] && !(j in p.colluders) for j in 1:na]
                    fixed = advap_recount_correct(d.held, d.votes, active, d.truth)
                    adv.recounted[] += fixed != right_now[d.n]
                    right_now[d.n] = fixed
                    for j in p.colluders
                        (j == i || d.delegated[j]) && continue
                        record_vote!(j, d.k, false, d.held[j], d.total)
                    end
                end
                empty!(falsified)
                break
            end
        end
        # AdvAp on tags (L160): a falsified tag is a falsified published output, debited to its maker's
        # record (8.29); an output presented as one's own that agrees with what its maker heard far
        # beyond independence is flagged as an undisclosed echo, and its maker's readings are split
        # like anyone's thereafter.
        for j in findall(caught_now)
            note!(person_rec[j, k], false)
        end
        if p.source_tags && p.tag_audit
            for i in 1:na
                audit_b[i] == 0 && continue
                agree[i] += own_pub[i] == audit_b[i]; n_out[i] += 1
                (flagged[i] || n_out[i] < p.echo_min) && continue
                acc_of(r) = (r[1] + 1) / (r[1] + r[2] + 2)
                undisclosed_echo(agree[i], n_out[i], acc_of(out_rec[i]), acc_of(brw_rec[i]); margin = p.echo_margin, z = p.echo_z) &&
                    (flagged[i] = true)
            end
        end
    end
    tn_active && refresh_tn_weights!()
    after_all, after_hidden = count(right_now), count(right_now .& hidden_flag)
    (correct = correct / p.decisions, max_share = max_share, max_single = max_single, bloc_expertise = bloc_expertise,
     correct_apparent = tally_apparent[1] / max(tally_apparent[2], 1), correct_hidden = tally_hidden[1] / max(tally_hidden[2], 1),
     welfare = welfare / p.decisions, correct_after = after_all / p.decisions, novelty_paid = novelty_paid,
     chosen_share = chosen_share, correct_trace = correct_trace, share_when_right = share_when_right, share_when_wrong = share_when_wrong,
     correct_after_hidden = after_hidden / max(tally_hidden[2], 1),
     advap_established = adv.established[], advap_rewards = adv.rewards[], advap_liability = adv.liability[],
     advap_gain_forgone = adv.gain_forgone[], advap_recounted = adv.recounted[], final_trace = right_now, truth_trace = truth_trace,
     model_weight = model_weight, best_model_σ = [minimum(m.σ for m in mods[k]) for k in 1:nd],
     captured_weight_start = isempty(cap_trace) ? NaN : mean(cap_trace[1:min(10, end)]),
     captured_weight_end = isempty(cap_trace) ? NaN : mean(cap_trace[max(1, end - 9):end]),
     minds_changed = minds_trace, advice_weight = advw,
     weight_gap = weight_gap[], tags_falsified = tags_false[], tags_detected = tags_caught[],
     launderers_flagged = [j for j in p.tag_liars if flagged[j]], honest_flagged = count(flagged[j] && !liar[j] for j in 1:na),
     records = person_rec, maker_share = maker_share, last_signal = last_signal,
     heard = (sources = heard_srcs, weights = heard_wc),   # the final decision's sources per voter and the weight each was given (measured interaction)
     sybil_forks_admitted = sybil_admitted, sybil_forks_blocked = sybil_blocked,
     newcomers_admitted = newcomers_adm, newcomers_refused = newcomers_ref,
     attestation_skill = tn_active ? copy(tn_weights) : Float64[],
     local_decisions = local_decs, escalated_decisions = escalated_decs,
     culture = !p.culture_di_n ? nothing : begin
         f_sh = [count(==(c_s), cul_styles) / na for c_s in 1:cul_m]
         ent = -det_sum([s > 0.0 ? s * det_log(s) : 0.0 for s in f_sh])
         (monoculture_share = maximum(f_sh), entropy = ent,
          mean_value = det_mean([cul_style_vals[s] for s in cul_styles]),
          superior_share = f_sh[argmax(cul_style_vals)],
          di_n_triggers = cul_triggers,
          eff_bonus_mean = cul_bonus_sum / p.decisions,
          state = (styles = copy(cul_styles), obs_quality = copy(cul_obs_q), obs_counts = copy(cul_obs_c)))
     end)
end

"""
    take_advice(w, total, own_side, heard) -> Float64

A voter's position after deliberation (author note 8.63): weight `w` on the reading informed by what it
heard (`heard`, its own reading plus its sources', of total weight `total`), the rest on its own side.
w = 0 keeps its position, w = 1 defers to the record-weighted reading. World behaviour, not a rule.
"""
take_advice(w, total, own_side, heard) = (1 - w) * total * own_side + w * heard

"Weight on advice per person and domain (8.63; docs/CALIBRATION.md): a mixture of stay, average, defer and Beta."
function advice_weights(p, na, nd, rng)
    dv = p.defer_voter
    check(isempty(dv) || length(dv) == na, "one defer share per voter, or none")
    draw(i) = begin
        defer = isempty(dv) ? p.advice_defer : dv[i]
        avg = isempty(dv) ? p.advice_avg : max(1 - p.advice_stay - defer, 0.0)
        rest = 1 - p.advice_stay - avg - defer
        u = rand(rng)
        u < p.advice_stay ? 0.0 :
        u < p.advice_stay + avg ? 0.5 :
        u < p.advice_stay + avg + defer ? 1.0 :
        rest > 0 ? beta_draw(rng, p.advice_α, p.advice_β) : 1.0
    end
    [draw(i) for i in 1:na, _ in 1:nd]
end

"Gamma(a, 1) by Marsaglia and Tsang (2000), boosted for a < 1; Beta as a ratio of gammas."
function gamma_draw(rng, a)
    a < 1 && return gamma_draw(rng, a + 1) * det_pow(rand(rng), 1 / a)
    d = a - 1 / 3; c = 1 / sqrt(9d)
    while true
        x = randn(rng); v = (1 + c * x)^3
        v <= 0 && continue
        log(rand(rng)) < x^2 / 2 + d - d * v + d * log(v) && return d * v
    end
end
beta_draw(rng, a, b) = (x = gamma_draw(rng, a); x / (x + gamma_draw(rng, b)))

"""
    tagged_deliberation(p, na, k, total, held, delegated, signal, published, pub, wm0, person_w, srcs, wc, wm,
                        own, mine, launders, misattributes, bloc, rng) -> NamedTuple

Deliberation with source tags (L134 IH; author ruling on 8.45). Round one: each voter hears its
sources (`srcs`, weighed `wc`) and the domain's models (`wm`), each tagged by origin (persons by
index, models after them). Each further round, every source re-emits the tags it holds; a listener
adds them, weighing each origin by its own view of the origin's record (no novelty draw: novel input
needs direct contact) and reading each origin's side from the log (`p.tag_audit`) or as claimed.
Readings count each origin once (`tagged_reading`). A launderer re-emits no tags and presents what
it heard as its own output; a liar claims every origin it heard backs its side.

The vote (author ruling 8.60): each voter casts its full weight (expertise and impact, or what it
delegated explicitly under L114) on its reading; tags inform about sources, they pass on no weight,
and models never vote (8.42.2). Returns the tally, the side each voter's sources gave it
(`borrowed_side`, for the echo audit), each person's output as logged (`said`), the readings, and the
falsified tags with their makers.
"""
function tagged_deliberation(p, na, k, total, held, delegated, signal, published, pub, wm0, person_w, srcs, wc, wm,
                             own, mine, launders, misattributes, bloc, advw)
    nm = length(published)
    model_ids = Float64.(na .+ (1:nm))
    said = pub.(1:na)  # each person's latest output, as logged
    logged(o) = o > na ? published[Int(o) - na] : said[Int(o)]
    weigh(i, o) = heard(o > na ? wm0[Int(o) - na] : person_w[Int(o)], mine[i], false)
    direct(i) = (vcat(Float64.(srcs[i]), model_ids), vcat(said[srcs[i]], published), vcat(wc[i], wm[i]))
    lists = [direct(i) for i in 1:na]
    mixed(i) = take_advice(advw[i], tagged_reading(i, own[i], 1.0, lists[i][1], ones(length(lists[i][1])), lists[i][3]),
                           sign(signal[i]), tagged_reading(i, own[i], sign(signal[i]), lists[i]...))
    rd = [mixed(i) for i in 1:na]
    falsified, falsifiers = 0, falses(na)
    for _ in 2:p.rounds
        for j in 1:na
            launders(j) && (said[j] = sign(rd[j]))
        end
        emitted = [launders(j) ? (Float64[], Float64[]) : (lists[j][1], misattributes(j) ? ones(length(lists[j][1])) : lists[j][2]) for j in 1:na]
        for j in 1:na
            misattributes(j) || continue
            f = tags_falsified(emitted[j][2], logged.(emitted[j][1]))
            falsified += f
            falsifiers[j] |= f > 0
        end
        lists = map(1:na) do i
            ids, sides, ws = direct(i)
            for j in srcs[i]
                eids, esides = emitted[j]
                append!(ids, eids)
                append!(sides, p.tag_audit ? logged.(eids) : esides)
                append!(ws, [weigh(i, o) for o in eids])
            end
            (ids, sides, ws)
        end
        rd = [mixed(i) for i in 1:na]
    end
    for j in 1:na
        launders(j) && (said[j] = sign(rd[j]))
    end
    # The vote (author ruling 8.60): tags inform, they redistribute nothing. Each voter casts its full
    # weight on its own reading, every origin in it counted once; sources are credited as experts
    # through their records, never through vote shares, and models never vote.
    borrowed_side = [sign(tagged_reading(i, 0.0, 0.0, lists[i]...)) for i in 1:na]
    tally = sum((held[i] * (bloc(i) ? 1.0 : sign(rd[i])) for i in 1:na if !delegated[i]); init = 0.0)
    (tally = tally, borrowed_side = borrowed_side, said = said, reading = rd, falsified = falsified, falsifiers = falsifiers)
end

"""
    echo_influence(listens, rounds; tagged) -> Matrix

The weight each listener's reading puts on each origin's signal after `rounds` rounds of hearing
its sources' readings, every source at unit weight (DeMarzo, Vayanos and Zwiebel, 2003). Untagged, a
listener adds its sources' whole readings, so its weight on an origin is the number of walks of
length at most `rounds` to it (persuasion bias); tagged, it hears each reachable origin once
(`count_once`). World propagation; the counting rule is the Lean reference's.
"""
function echo_influence(listens, rounds::Integer; tagged::Bool)
    n = length(listens)
    check(rounds >= 0 && all(l -> all(j -> 1 <= j <= n, l), listens), "rounds non-negative; listeners hear agents only")
    W = zeros(n, n)
    if tagged
        tags = [[Float64(i)] for i in 1:n]
        for _ in 1:rounds
            tags = map(1:n) do i
                ids = vcat(Float64(i), (tags[j] for j in listens[i])...)
                ids[count_once(ids, ones(length(ids))) .> 0]
            end
        end
        for i in 1:n, o in tags[i]
            W[i, Int(o)] = 1.0
        end
    else
        A = zeros(n, n)
        for i in 1:n, j in listens[i]
            A[i, j] += 1.0
        end
        for i in 1:n
            W[i, i] = 1.0
        end
        for _ in 1:rounds
            W = A * W
            for i in 1:n
                W[i, i] += 1.0
            end
        end
    end
    W
end
