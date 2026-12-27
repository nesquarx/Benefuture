# Escrow (L84), reputation decay (L101), resource cost and pricing (L82, L83, L86, L99), computed by
# the Lean reference (`Escrow_split_ref`, `Rep_decay_ref`, `resource_cost_ref`,
# `transaction_price_ref`, `supply_delta_ref`, `competition_efficiency_ref`).

# using Random provided selectively by BenefutureSim

probability(p) = check(isfinite(p) && 0 <= p <= 1, "probability must lie in [0, 1]")

"""
    escrow_split(nominal, p_win) -> (upfront, hold)

Probabilistic escrow: pay `p_win` of the nominal value upfront and hold the rest for settlement.
"""
function escrow_split(nominal::Real, p_win::Real)
    check(isfinite(nominal), "nominal value must be finite")
    probability(p_win)
    (@lccall(sym(:bf_escrow_upfront), Float64, (Float64, Float64), nominal, p_win),
     @lccall(sym(:bf_escrow_hold), Float64, (Float64, Float64), nominal, p_win))
end

"""
    reputation_decay(score, dt; rate)

Reputation's relevance after `dt` without new contribution, decaying continuously at `rate`.
"""
function reputation_decay(score::Real, dt::Real; rate::Real)
    check(all(isfinite, (score, dt, rate)), "inputs must be finite")
    check(dt >= 0 && rate >= 0, "elapsed time and rate must be non-negative")
    @lccall(sym(:bf_rep_decay), Float64, (Float64, Float64, Float64), score, dt, rate)
end

"""
    reputation_decays(scores, dt; rate)

`reputation_decay` over every element of `scores` in one Lean call (same rule, same checks); the result has
the shape of `scores`.
"""
function reputation_decays(scores::AbstractArray{<:Real}, dt::Real; rate::Real)
    check(all(isfinite, scores) && isfinite(dt) && isfinite(rate), "inputs must be finite")
    check(dt >= 0 && rate >= 0, "elapsed time and rate must be non-negative")
    out = lean_floats(@lccall(sym(:bf_rep_decay_vec), Ptr{Cvoid}, (Ptr{Cvoid}, Float64, Float64), floatarray(vec(scores)), Float64(dt), Float64(rate)))
    reshape(out, size(scores))
end

"""
    resource_cost(physical; compute, network, time, compute_cost, network_cost, time_cost)

Resources an action consumes: physical `(quantity, unit cost)` pairs, plus compute, network and
time at their unit costs; infrastructure is a resource, not a fee.
"""
function resource_cost(physical; compute::Real, network::Real, time::Real,
                       compute_cost::Real, network_cost::Real, time_cost::Real)
    check_items(physical)
    xs = (compute, network, time, compute_cost, network_cost, time_cost)
    check(all(isfinite, xs) && all(>=(0), xs), "resource amounts and costs must be non-negative")
    @lccall(sym(:bf_resource_cost), Float64,
          (Ptr{Cvoid}, Ptr{Cvoid}, Float64, Float64, Float64, Float64, Float64, Float64),
          floatarray(mags(physical)), floatarray(weights(physical)),
          compute, network, time, compute_cost, network_cost, time_cost)
end

"Price of a transaction: resource cost less the credit expected with confidence `p_win`."
function transaction_price(cost::Real, credit::Real, p_win::Real)
    check(isfinite(cost) && isfinite(credit), "cost and credit must be finite")
    probability(p_win)
    @lccall(sym(:bf_transaction_price), Float64, (Float64, Float64, Float64), cost, credit, p_win)
end

"Change in currency supply: measured good less resource cost less harm."
function supply_delta(good::Real, cost::Real, harm::Real)
    check(all(isfinite, (good, cost, harm)), "inputs must be finite")
    @lccall(sym(:bf_supply_delta), Float64, (Float64, Float64, Float64), good, cost, harm)
end

"A currency's efficiency: value generated per resource and time consumed."
function competition_efficiency(dV::Real, cost::Real, dt::Real)
    check(all(isfinite, (dV, cost, dt)), "inputs must be finite")
    check(cost + dt > 0, "resource and time consumed must be positive")
    @lccall(sym(:bf_competition_efficiency), Float64, (Float64, Float64, Float64), dV, cost, dt)
end

"""
    settlement(measured, upfront)

Settlement of escrow: the measured value less what was paid upfront; negative is a clawback.
"""
function settlement(measured::Real, upfront::Real)
    check(isfinite(measured) && isfinite(upfront), "inputs must be finite")
    @lccall(sym(:bf_settlement), Float64, (Float64, Float64), measured, upfront)
end

"A contributor's share of one side of an outcome: its part over the side's total, in [0, 1]."
function cc_share(part::Real, side_total::Real)
    check(isfinite(part) && isfinite(side_total) && side_total != 0, "side total must be finite and non-zero")
    check(sign(part) * sign(side_total) >= 0, "a part lies on its side's sign")
    @lccall(sym(:bf_cc_share), Float64, (Float64, Float64), part, side_total)
end

"Causal distribution: contribution × outcome, net of escrow already paid upfront."
function cause_settlement(cc::Real, total::Real, upfront::Real)
    check(isfinite(total) && isfinite(upfront) && 0 <= cc <= 1, "contribution in [0, 1], amounts finite")
    @lccall(sym(:bf_cause_settlement), Float64, (Float64, Float64, Float64), cc, total, upfront)
end

"""
    carry_fee(maker_pos, contracted; accolade_rate, contract_share) -> fee

What carrying another's output on earns out of the maker's positive share (Lean `carry_fee_ref`):
an accolade outside contract, the contracted share under contract; nothing out of a loss.
"""
function carry_fee(maker_pos::Real, contracted::Bool; accolade_rate::Real, contract_share::Real)
    check(isfinite(maker_pos) && 0 <= accolade_rate <= 1 && 0 <= contract_share <= 1, "rates in [0, 1], share finite")
    @lccall(sym(:bf_carry_fee), Float64, (Float64, Float64, Float64, UInt8), maker_pos, accolade_rate, contract_share, contracted)
end

"""
    shapley(v) -> shares

Shapley shares of an outcome among n contributors, from coalition values indexed by bitmask:
`v[m + 1]` is the assessed outcome had only the contributors in m acted.
"""
function shapley(v)
    n = round(Int, log2(length(v)))
    check(length(v) >= 1 && 2^n == length(v) && all(isfinite, v), "one finite value per coalition (2^n of them)")
    n == 0 && return Float64[]
    lean_floats(@lccall(sym(:bf_shapley), Ptr{Cvoid}, (Csize_t, Ptr{Cvoid}), n, floatarray(v)))
end

# Governed thresholds for Shapley shares (sim/README.md, Governed thresholds): exact up to
# `SHAPLEY_EXACT_MAX` contributors (2^n coalition values), sampled beyond, with orderings enough
# that every share lies within `SHAPLEY_ε` × its marginal range of the exact share with
# probability at least 1 − `SHAPLEY_δ`.
const SHAPLEY_EXACT_MAX = 10
const SHAPLEY_ε = 0.05
const SHAPLEY_δ = 0.05

"""
    shapley_sampled(perms, vals) -> shares

Shapley shares by permutation sampling (Lean `shapley_sampled_ref`): `perms` is n × m, each column
an ordering of 1:n; `vals` is (n + 1) × m, the coalition values along each ordering (the empty
coalition first). Shares sum to v(all) − v(none) on every sample.
"""
function shapley_sampled(perms::AbstractMatrix{<:Integer}, vals::AbstractMatrix{<:Real})
    n, m = size(perms)
    check(m >= 1 && size(vals) == (n + 1, m) && all(isfinite, vals), "at least one ordering and n + 1 finite values along each")
    check(all(k -> sort(perms[:, k]) == 1:n, 1:m), "each column an ordering of 1:n")
    n == 0 && return Float64[]
    lean_floats(@lccall(sym(:bf_shapley_sampled), Ptr{Cvoid}, (Csize_t, Csize_t, Ptr{Cvoid}, Ptr{Cvoid}),
                      n, m, floatarray(vec(perms) .- 1), floatarray(vec(vals))))
end

"Orderings to sample for Shapley shares among n contributors (Lean `shapley_sample_count_ref`): ⌈ln(2n/δ) / (2ε²)⌉."
function shapley_sample_count(n::Integer; ε::Real, δ::Real)
    check(n >= 1 && isfinite(ε) && 0 < ε < 1 && isfinite(δ) && 0 < δ < 1, "n positive, ε and δ in (0, 1)")
    Int(@lccall(sym(:bf_shapley_sample_count), Csize_t, (Csize_t, Float64, Float64), n, ε, δ))
end

"""
    shapley_shares(val, n; rng, exact_max, ε, δ) -> shares

Shapley shares among n contributors from a coalition-value oracle `val(mask)` (bit i − 1 of
`mask` set when contributor i acts): exact (`shapley`) up to `exact_max` contributors, sampled
(`shapley_sampled`, orderings drawn from `rng`) beyond.
"""
function shapley_shares(val, n::Integer; rng::AbstractRNG, exact_max::Integer = SHAPLEY_EXACT_MAX,
                        ε::Real = SHAPLEY_ε, δ::Real = SHAPLEY_δ)
    check(0 <= n <= 62, "at most 62 contributors (coalitions are 62-bit masks)")
    n == 0 && return Float64[]
    n <= exact_max && return shapley([val(mask) for mask in 0:(2^n - 1)])
    m = shapley_sample_count(n; ε, δ)
    perms = reduce(hcat, [randperm(rng, n) for _ in 1:m])
    vals = zeros(n + 1, m)
    for k in 1:m
        mask = 0
        vals[1, k] = val(0)
        for p in 1:n
            mask |= 1 << (perms[p, k] - 1)
            vals[p + 1, k] = val(mask)
        end
    end
    shapley_sampled(perms, vals)
end

"""
    bound_shapley_shares(val, identities; rng, weights, exact_max, ε, δ) -> shares

Fork-family (bound-identity) Shapley shares (`B27`, `8.58-e`): contributors sharing the same
bound identity entry in `identities` act as a single player in the coalition game defined by
`val(raw_mask)`, and each bound family's Shapley share is conserved across its members (split
equally by default, or proportionally to non-negative `weights`). Eliminates false-name harm
splitting (`+0.267 -> 0.0`) while leaving every co-contributor's share identical to the unsplit game.
"""
function bound_shapley_shares(val, identities; rng::AbstractRNG = Xoshiro(0),
                              weights = nothing, exact_max::Integer = SHAPLEY_EXACT_MAX,
                              ε::Real = SHAPLEY_ε, δ::Real = SHAPLEY_δ)
    n = length(identities)
    check(0 <= n <= 62, "at most 62 contributors (coalitions are 62-bit masks)")
    n == 0 && return Float64[]
    weights !== nothing && check(length(weights) == n && all(w -> isfinite(w) && w >= 0, weights),
                                 "weights must be finite and non-negative per contributor")
    uids = unique(identities)
    k = length(uids)
    cluster_of = [findfirst(==(id), uids) for id in identities]
    lift(cmask) = sum((1 << (i - 1)) for i in 1:n if (cmask & (1 << (cluster_of[i] - 1))) != 0; init = 0)
    cluster_shares = shapley_shares(cmask -> val(lift(cmask)), k; rng, exact_max, ε, δ)
    shares = zeros(Float64, n)
    for c in 1:k
        members = findall(==(c), cluster_of)
        wsum = weights === nothing ? 0.0 : sum(w -> Float64(w), @view weights[members])
        if weights === nothing || wsum == 0.0
            each = cluster_shares[c] / length(members)
            for i in members
                shares[i] = each
            end
        else
            for i in members
                shares[i] = cluster_shares[c] * (Float64(weights[i]) / wsum)
            end
        end
    end
    shares
end

"Whether contributions come from the causal assessment (confident enough) rather than traversal (L94)."
function cc_assessed(confidence::Real; threshold::Real)
    check(all(x -> isfinite(x) && 0 <= x <= 1, (confidence, threshold)), "confidence and threshold in [0, 1]")
    @lccall(sym(:bf_cc_assessed), UInt8, (Float64, Float64), confidence, threshold) == 1
end

"Fallback shares by traversal (L95): net contributions weighted by decay^degree of separation, normalised."
function traversal_shares(net_contribution, degree; decay::Real)
    check(length(net_contribution) == length(degree) && all(x -> isfinite(x) && x >= 0, net_contribution) &&
          all(d -> isfinite(d) && d >= 0, degree), "one non-negative contribution and degree per link")
    check(isfinite(decay) && 0 < decay <= 1, "decay in (0, 1]")
    lean_floats(@lccall(sym(:bf_traversal_shares), Ptr{Cvoid}, (Ptr{Cvoid}, Ptr{Cvoid}, Float64),
                      floatarray(net_contribution), floatarray(degree), decay))
end

"Crime (L116): harm through informed volition or informed inaction against a committed action; else accident."
is_crime(informed::Bool, volition::Bool, breached_duty::Bool) =
    @lccall(sym(:bf_is_crime), UInt8, (UInt8, UInt8, UInt8), informed, volition, breached_duty) == 1

"""
    accident_split(harm, capacity) -> (contributor, admin)

Causal distribution capacity cap for an accident (Lean `accident_contributor_ref`,
`accident_admin_ref`; L96, author ruling 8.157 ii): the contributor pays at most `capacity`,
and the administration carries the rest (`contributor + admin == harm`).
"""
function accident_split(harm::Real, capacity::Real)
    check(isfinite(harm) && harm >= 0 && isfinite(capacity) && capacity >= 0,
          "harm and capacity must be finite and non-negative")
    (@lccall(sym(:bf_accident_contributor), Float64, (Float64, Float64), harm, capacity),
     @lccall(sym(:bf_accident_admin), Float64, (Float64, Float64), harm, capacity))
end

"""
    sanction_escrow_credence(credence, neg_share, deceptions, dom_neg_events, pattern_min; growth = 1.0, floor = 0.01) -> credence

Graduated escrow credence combining permanent `deceptions` and repeated domain negative
reputation pattern (`Lean sanction_escrow_credence_ref`; L117, author ruling 8.157 i & iii).
Below `pattern_min`, isolated lapses add zero escalation beyond `deceptions`.
"""
function sanction_escrow_credence(credence::Real, neg_share::Real, deceptions::Integer, dom_neg_events::Integer, pattern_min::Integer;
                                  growth::Real = 1.0, floor::Real = 0.01)
    check(0 <= credence <= 1 && 0 <= neg_share <= 1 && deceptions >= 0 && dom_neg_events >= 0 && pattern_min >= 0 &&
          isfinite(growth) && growth >= 0 && isfinite(floor) && 0 < floor <= 0.5,
          "credence and share in [0, 1]; counts >= 0; growth >= 0; floor in (0, 0.5]")
    @lccall(sym(:bf_sanction_escrow_credence), Float64,
          (Float64, Float64, Float64, Float64, Float64, Float64, Float64),
          credence, neg_share, Float64(deceptions), Float64(dom_neg_events), Float64(pattern_min), growth, floor)
end

"""
    rehabilitate_restraint(base_share, crime_events, pattern_min; decay = 0.7, min_share = 0.1) -> share

Domain-scoped rehabilitative proposal restraint for repeated crime patterns (`Prevent(Cr)`,
L117; Lean `rehabilitate_restraint_ref`, author ruling 8.157 i). Returns `base_share` below
`pattern_min` and decays toward `min_share` on repeat offenses.
"""
function rehabilitate_restraint(base_share::Real, crime_events::Integer, pattern_min::Integer;
                                decay::Real = 0.7, min_share::Real = 0.1)
    check(isfinite(base_share) && base_share >= 0 && crime_events >= 0 && pattern_min >= 0 &&
          isfinite(decay) && 0 <= decay <= 1 && isfinite(min_share) && 0 <= min_share <= base_share,
          "base_share >= 0; counts >= 0; decay in [0, 1]; min_share in [0, base_share]")
    @lccall(sym(:bf_rehabilitate_restraint), Float64,
          (Float64, Float64, Float64, Float64, Float64),
          base_share, Float64(crime_events), Float64(pattern_min), decay, min_share)
end

"""
    restraint_audit_prob(severity, duration, bar; duration_scale = 5.0, floor = 0.05) -> probability

Probability that a forcible restraint by the Administration is audited (`L121` DueProcess; Lean
`restraint_audit_prob_ref`, author ruling 8.169 c): rises with burden `severity * (1 + duration /
duration_scale)`, is 1 at and above the governed severity `bar`, and at least `floor` below it.
"""
function restraint_audit_prob(severity::Real, duration::Real, bar::Real; duration_scale::Real = 5.0, floor::Real = 0.05)
    check(isfinite(severity) && severity >= 0 && isfinite(duration) && duration >= 0 && isfinite(bar) && bar > 0 &&
          isfinite(duration_scale) && duration_scale > 0 && isfinite(floor) && 0 <= floor <= 1,
          "severity, duration >= 0; bar, duration_scale > 0; floor in [0, 1]")
    @lccall(sym(:bf_restraint_audit_prob), Float64, (Float64, Float64, Float64, Float64, Float64),
          severity, duration, duration_scale, bar, floor)
end

"""
    false_restraint_liability(upheld, kappa, cost) -> liability

Liability of the enforcing entity within the Administration for a restraint (`L120`; Lean
`false_restraint_liability_ref`, author ruling 8.169 ii): zero when the audit upholds it, else
`kappa * cost`. The commons funds the audit; the enforcer carries this.
"""
function false_restraint_liability(upheld::Bool, kappa::Real, cost::Real)
    check(isfinite(kappa) && kappa >= 0 && isfinite(cost) && cost >= 0, "kappa and cost non-negative")
    @lccall(sym(:bf_false_restraint_liability), Float64, (UInt8, Float64, Float64), upheld ? 0x01 : 0x00, kappa, cost)
end

"""
    credence_restraint_liability(conf, kappa, cost) -> liability

Credence-scaled liability (Lean `credence_restraint_liability_ref`, ruling 8.169 iii, a lead decision
pending author review): `kappa * cost * clamp(2 conf - 1, 0, 1)`, `conf` the audit's credence that the
restraint was false. Zero at `conf <= 1/2`; the binary liability at `conf = 1`.
"""
function credence_restraint_liability(conf::Real, kappa::Real, cost::Real)
    check(isfinite(conf) && 0 <= conf <= 1, "conf in [0, 1]")
    check(isfinite(kappa) && kappa >= 0 && isfinite(cost) && cost >= 0, "kappa and cost non-negative")
    @lccall(sym(:bf_credence_restraint_liability), Float64, (Float64, Float64, Float64), conf, kappa, cost)
end

"""
    restraint_balance_flawed(min_audits, false_n, true_n; ratio = 1.0) -> Bool

Alarm of the justice process (Lean `restraint_balance_flawed_ref`, ruling 8.170 e): true once at least
`min_audits` verdicts are audited and the audited findings of false restraint reach `ratio` times those
of true restraint. Reads audited outputs only.
"""
function restraint_balance_flawed(min_audits::Integer, false_n::Integer, true_n::Integer; ratio::Real = 1.0)
    check(min_audits >= 0 && false_n >= 0 && true_n >= 0 && isfinite(ratio) && ratio >= 0, "counts and ratio non-negative")
    @lccall(sym(:bf_restraint_balance_flawed), UInt8, (Float64, Float64, Float64, Float64),
          Float64(min_audits), Float64(false_n), Float64(true_n), Float64(ratio)) != 0
end

"""
    restraint_alarm_interval(min_audits, false_n, true_n; ratio = 1.0, z = 1.0) -> Bool

Interval alarm of the justice process (Lean `restraint_alarm_interval_ref`, ruling 8.175 (1)): true once at least
`min_audits` verdicts are audited and the audited false share's Wilson lower bound at `z` exceeds the bar
`ratio / (1 + ratio)` (equivalently `ratio * true_n < false_n` and `z^2 * ratio * (false_n + true_n) < (false_n - ratio * true_n)^2`).
Reads audited outputs only.
"""
function restraint_alarm_interval(min_audits::Integer, false_n::Integer, true_n::Integer; ratio::Real = 1.0, z::Real = 1.0)
    check(min_audits >= 0 && false_n >= 0 && true_n >= 0 && isfinite(ratio) && ratio >= 0 && isfinite(z) && z >= 0, "counts, ratio and z non-negative")
    @lccall(sym(:bf_restraint_alarm_interval), UInt8, (Float64, Float64, Float64, Float64, Float64),
          Float64(min_audits), Float64(false_n), Float64(true_n), Float64(ratio), Float64(z)) != 0
end

"""
    panel_voice(vw, uplift, minority) -> weight

Voice of a panel expert (Lean `panel_voice_ref`, `L115`): a minority-cluster expert's weight is raised
by `uplift` (never lowered); a majority expert's is unchanged.
"""
function panel_voice(vw::Real, uplift::Real, minority::Bool)
    check(isfinite(vw) && vw >= 0 && isfinite(uplift) && uplift >= 0, "weight and uplift non-negative")
    @lccall(sym(:bf_panel_voice), Float64, (Float64, Float64, UInt8), Float64(vw), Float64(uplift), minority ? 0x01 : 0x00)
end

"""
    responsibility_factor(is_act, is_informed, has_duty, counterfactual_ratio;
                          severity_scale = 1.0, accident_factor = 0.5) -> factor

Four-factor responsibility weight for causal distribution (`Responsibility(Informed, Counterfactual,
Severity, Duty)`, L96; Lean `responsibility_factor_ref`, author rulings 8.152 & 8.159).
Doing (`is_act = true`) and allowing (`is_act = false`) share parity when informed under duty;
bystander omissions (`!is_act && !has_duty`) return `0.0`.
"""
function responsibility_factor(is_act::Bool, is_informed::Bool, has_duty::Bool, counterfactual_ratio::Real;
                               severity_scale::Real = 1.0, accident_factor::Real = 0.5)
    check(all(isfinite, (counterfactual_ratio, severity_scale, accident_factor)),
          "responsibility inputs must be finite")
    @lccall(sym(:bf_responsibility_factor), Float64,
          (UInt8, UInt8, UInt8, Float64, Float64, Float64),
          UInt8(is_act), UInt8(is_informed), UInt8(has_duty),
          Float64(counterfactual_ratio), Float64(severity_scale), Float64(accident_factor))
end

# The governed parameter space (`Systems.ParamSpace` [R]; L158 SigThGv), in the order of `ParamVector`.
const PARAM_FIELDS = (:alpha, :beta, :gamma, :delta, :kappa, :q_plus, :q_minus, :lambda, :kappa_value, :kappa_harm,
                      :q_harm, :nu, :h_param, :lambda_plus, :lambda_minus, :th_sig, :th_gov, :fr_thConf, :fr_thHigh,
                      :sev_irreparable, :sev_irreversible, :sev_longterm, :sev_passing, :sev_timeLoss, :h_window,
                      :deleg_cap, :ehr_margin, :dist_weight)

"The bootstrap parameter vector (`bootstrapParams`)."
function bootstrap_params()
    # The Lean constant is read once per process (it is a constant, and `harm_weight` and `fr_permissible`
    # take it as defaults on every call); each caller gets its own copy.
    cached = BOOTSTRAP_CACHE[]
    if cached === nothing || TRACE_CALLS[]
        check(@lccall(sym(:bf_param_count), Csize_t, (Ptr{Cvoid},), C_NULL) == length(PARAM_FIELDS), "field lists must agree")
        cached = lean_floats(@lccall(sym(:bf_bootstrap_params), Ptr{Cvoid}, (Ptr{Cvoid},), C_NULL))
        BOOTSTRAP_CACHE[] = cached
    end
    copy(cached)
end
const BOOTSTRAP_CACHE = Ref{Union{Nothing,Vector{Float64}}}(nothing)

"Whether a parameter vector is admissible: the ranges and joint constraints the proofs rely on."
function admissible(v)
    length(v) == length(PARAM_FIELDS) && all(isfinite, v) || return false
    @lccall(sym(:bf_admissible), UInt8, (Ptr{Cvoid},), floatarray(v)) == 1
end

"""
    select_candidate(means, ses; z) -> index

Adaptation as experimental design (Lean `select_candidate_ref`): the incumbent is first; shift to
the best candidate only if it beats the incumbent by `z` combined standard errors (1-based).
"""
function select_candidate(means, ses; z::Real)
    check(length(means) == length(ses) >= 1 && all(isfinite, means) && all(x -> isfinite(x) && x >= 0, ses),
          "one finite mean and non-negative standard error per candidate")
    check(isfinite(z) && z >= 0, "z non-negative")
    Int(@lccall(sym(:bf_select_candidate), Csize_t, (Ptr{Cvoid}, Ptr{Cvoid}, Float64), floatarray(means), floatarray(ses), z)) + 1
end

"""
    explore_pick(u, share, n) -> index

Full support where predictions are scored (Lean `explore_pick_ref`; Chen, Kash, Ruberry & Shnayder
2014): given a uniform draw `u`, the exploration share and the `n` proposals not carried out, the
1-based index of the one carried out anyway, or 0; each has chance `share / n`.
"""
function explore_pick(u::Real, share::Real, n::Integer)
    check(isfinite(u) && 0 <= u <= 1 && isfinite(share) && 0 <= share <= 1, "draw and share in [0, 1]")
    check(n >= 0, "count non-negative")
    Int(@lccall(sym(:bf_explore_pick), Csize_t, (Float64, Float64, Csize_t), u, share, n))
end

"""
    binding_admits(confidences, threshold; quorum) -> Bool

Identity binding (Lean `binding_admits_ref`; Technology Network): an identity is admitted as bound to
a distinct entity only when at least `quorum` clusters' confidences reach `threshold`.
"""
function binding_admits(confidences, threshold::Real; quorum::Integer)
    check(all(c -> isfinite(c) && 0 <= c <= 1, confidences) && isfinite(threshold) && 0 <= threshold <= 1,
          "confidences and threshold in [0, 1]")
    check(quorum >= 0, "quorum non-negative")
    @lccall(sym(:bf_binding_admits), UInt8, (Ptr{Cvoid}, Float64, Csize_t), floatarray(confidences), threshold, quorum) == 1
end

"""
    self_report_payout(n, e, bonus), caught_charge(clawback, bonus, audit_cost), caught_reward(clawback, n, bonus)

The reporter's schedule (Lean `self_report_payout_ref`, `caught_charge_ref`, `caught_reward_ref`;
author ruling 8.76): a self-reporter nets one exploit plus the bonus whatever it exploited before; an
exploiter caught by someone else is charged every exploit, the reporter's bonus and the audit; the
reporter is paid one exploit per exploiter plus the bonus.
"""
function self_report_payout(n::Real, e::Real, bonus::Real)
    check(isfinite(n) && n >= 0 && isfinite(e) && e >= 0 && isfinite(bonus) && bonus >= 0, "exploits, gain and bonus non-negative")
    @lccall(sym(:bf_self_report_payout), Float64, (Float64, Float64, Float64), n, e, bonus)
end
"Justice for a detected false report (Lean `false_report_charge_ref`; 8.82): the harm caused, the reward received and the audit."
function false_report_charge(harm::Real, reward::Real, audit_cost::Real)
    check(all(x -> isfinite(x) && x >= 0, (harm, reward, audit_cost)), "harm, reward and audit non-negative")
    @lccall(sym(:bf_false_report_charge), Float64, (Float64, Float64, Float64), harm, reward, audit_cost)
end
function caught_charge(clawback::Real, bonus::Real, audit_cost::Real)
    check(all(x -> isfinite(x) && x >= 0, (clawback, bonus, audit_cost)), "clawback, bonus and audit non-negative")
    @lccall(sym(:bf_caught_charge), Float64, (Float64, Float64, Float64), clawback, bonus, audit_cost)
end
function caught_reward(clawback::Real, n::Real, bonus::Real)
    check(all(x -> isfinite(x) && x >= 0, (clawback, n, bonus)), "clawback, exploits and bonus non-negative")
    @lccall(sym(:bf_caught_reward), Float64, (Float64, Float64, Float64), clawback, n, bonus)
end

"""
    ehr_expected_response(h, re_pos, re_neg; alpha, delta, margin) -> response

External harm response (Lean `ehr_expected_response_ref`; L117, `Governance.ExternalHarm` [R]): to a
harm `h` by an external aggressor, forgive with chance min(1, α·Re₊), overreact by `margin` with chance
min(1 − p_F, δ·Re₋), otherwise respond in proportion; the expected response is
h · (1 − p_F + margin · p_O).
"""
function ehr_expected_response(h::Real, re_pos::Real, re_neg::Real; alpha::Real, delta::Real, margin::Real)
    check(all(x -> isfinite(x) && x >= 0, (h, re_pos, re_neg, alpha, delta, margin)), "harm, ledgers, weights and margin non-negative")
    @lccall(sym(:bf_ehr_expected_response), Float64, (Float64, Float64, Float64, Float64, Float64, Float64), alpha, delta, margin, h, re_pos, re_neg)
end

"""
    ehr_reparable_response(h, re_pos, re_neg, reparable; alpha, delta, margin) -> response

The proportional external-harm response capped at what can be repaired (Lean `ehr_reparable_response_ref`;
`ReparableResponse.h_reparable`, 8.186(2)): the excess is refused, never converted into irreparable force.
"""
function ehr_reparable_response(h::Real, re_pos::Real, re_neg::Real, reparable::Real; alpha::Real, delta::Real, margin::Real)
    check(all(x -> isfinite(x) && x >= 0, (h, re_pos, re_neg, reparable, alpha, delta, margin)), "harm, ledgers, reparable share, weights and margin non-negative")
    @lccall(sym(:bf_ehr_reparable_response), Float64, (Float64, Float64, Float64, Float64, Float64, Float64, Float64), alpha, delta, margin, h, re_pos, re_neg, reparable)
end

"""
    class_balanced_skill(credences, outcomes) -> skill

Attestation skill read on each side (Lean `class_balanced_skill_ref`; [P], B2): skill against a coin
toss over real entities and over false identities separately, the worse side kept.
"""
function class_balanced_skill(credences, outcomes)
    check(length(credences) == length(outcomes), "one credence per outcome")
    check(all(c -> 0 <= c <= 1, credences) && all(o -> o in (0, 1), outcomes), "credences in [0, 1], outcomes 0 or 1")
    @lccall(sym(:bf_class_balanced_skill), Float64, (Ptr{Cvoid}, Ptr{Cvoid}),
          floatarray(collect(Float64, credences)), floatarray(collect(Float64, outcomes)))
end

"""
    binding_admits_weighted(confidences, weights, threshold, quorum_weight) -> Bool

Identity binding weighted by attestation record (Lean `binding_admits_weighted_ref`; [P], B2): each
cluster's say is its attestation skill clipped to [0, 1]; admitted when the clusters reaching
`threshold` weigh at least `quorum_weight`.
"""
function binding_admits_weighted(confidences, weights, threshold::Real, quorum_weight::Real)
    check(length(confidences) == length(weights), "one weight per cluster")
    check(all(c -> isfinite(c) && 0 <= c <= 1, confidences) && all(isfinite, weights) && 0 <= threshold <= 1 && isfinite(quorum_weight) && quorum_weight >= 0,
          "confidences and threshold in [0, 1], finite weights, quorum weight non-negative")
    @lccall(sym(:bf_binding_admits_weighted), UInt8, (Ptr{Cvoid}, Ptr{Cvoid}, Float64, Float64),
          floatarray(collect(Float64, confidences)), floatarray(collect(Float64, weights)), threshold, quorum_weight) == 1
end

"""
    identity_confidence(start, clusters, weights; rate, disc, participation, part_cap, half) -> Float64

Identity confidence by independent attestation (Lean `identity_confidence_ref`; [P], 8.72, 8.167c): from `start` (0 for an identity
bound off an entry point) each attestation, in order, from a cluster (`clusters`) with the attester's own confidence (`weights`) adds
`rate` of the remaining distance to 1, discounted by `disc` per earlier attestation from the same cluster; participation (`participation`
steps, saturating at `part_cap`, half-way at `half`) amplifies what attestation earned and never replaces it.
"""
function identity_confidence(start::Real, clusters, weights; rate::Real, disc::Real, participation::Real, part_cap::Real, half::Real)
    check(length(clusters) == length(weights), "one weight per attestation")
    check(all(isfinite, clusters) && all(w -> isfinite(w) && 0 <= w <= 1, weights), "finite clusters, weights in [0, 1]")
    check(isfinite(start) && 0 <= start < 1 && isfinite(rate) && 0 <= rate < 1 && isfinite(disc) && 0 <= disc <= 1 &&
          isfinite(participation) && participation >= 0 && isfinite(part_cap) && 0 <= part_cap < 1 && isfinite(half) && half > 0,
          "start in [0, 1), rate in [0, 1), disc in [0, 1], participation non-negative, part_cap in [0, 1), half positive")
    @lccall(sym(:bf_identity_confidence), Float64, (Float64, Ptr{Cvoid}, Ptr{Cvoid}, Float64, Float64, Float64, Float64, Float64),
          start, floatarray(collect(Float64, clusters)), floatarray(collect(Float64, weights)), rate, disc, participation, part_cap, half)
end

"Gauging the freedom range (Lean `gauge_radius_ref`): harm within the radius shrinks it by `factor`, none widens it."
function gauge_radius(δ::Real, harmed::Bool; factor::Real)
    check(isfinite(δ) && δ > 0 && isfinite(factor) && factor > 1, "radius positive, factor above 1")
    @lccall(sym(:bf_gauge_radius), Float64, (Float64, UInt8, Float64), δ, harmed, factor)
end

"Controlled perturbation: `cand` if admissible and within δ of `cur` in every governed field, else `cur`."
function perturb(cur, cand, fields; δ::Real)
    check(length(cur) == length(cand) == length(PARAM_FIELDS) && all(isfinite, cand), "two full parameter vectors")
    check(all(i -> 1 <= i <= length(PARAM_FIELDS), fields) && isfinite(δ) && δ >= 0, "fields in range, δ non-negative")
    lean_floats(@lccall(sym(:bf_perturb_step), Ptr{Cvoid}, (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Float64),
                      floatarray(cur), floatarray(cand), floatarray(Float64.(fields) .- 1), δ))
end

"""
    deciding_scope(shares, within_harm; share_min = 0.8) -> Int

Narrowest 1-based scope index `i` where `within_harm[i]` holds and `shares[i] >= share_min`,
escalating to `length(shares)` (the outermost available scope) if any inner scope fails either check
(nested threshold scopes & subsidiarity by impact, L113/L135/L158; 8.150; Lean `deciding_scope_ref`).
"""
function deciding_scope(shares, within_harm; share_min::Real = 0.8)
    check(!isempty(shares) && length(shares) == length(within_harm), "non-empty shares and matching harm flags")
    check(all(isfinite, shares) && isfinite(share_min), "shares and share_min finite")
    wh = Float64[x ? 1.0 : 0.0 for x in within_harm]
    Int(@lccall(sym(:bf_deciding_scope), UInt64, (Ptr{Cvoid}, Ptr{Cvoid}, Float64),
              floatarray(shares), floatarray(wh), Float64(share_min))) + 1
end

"""
    divergence_weight(uncertainty, severity; severity_slope = 2.0) -> Float64

The share of the novelty bonus offered to sibling clusters to try a different option on the same decision (8.174, 8.42.3; Lean
`divergence_weight_ref`): rises with the impact uncertainty in [0, 1], falls with severity, zero once `severity * severity_slope >= 1`.
"""
function divergence_weight(uncertainty::Real, severity::Real; severity_slope::Real = 2.0)
    check(isfinite(uncertainty) && isfinite(severity) && isfinite(severity_slope), "divergence_weight: finite inputs")
    @lccall(sym(:bf_divergence_weight), Float64, (Float64, Float64, Float64), uncertainty, severity, severity_slope)
end

"""
    advap_reward(exploit_gain, prevented_harm; share, floor) -> reward

The reward for revealing successful gaming (AdvAp, L161; Lean `advap_reward_ref`): the exploit's
gain to a single entity plus `share` of the harm the revelation prevents, at least `floor`.
"""
function advap_reward(exploit_gain::Real, prevented_harm::Real; share::Real, floor::Real)
    check(isfinite(exploit_gain) && isfinite(prevented_harm), "gain and harm finite")
    check(isfinite(share) && share >= 0 && isfinite(floor) && floor >= 0, "share and floor finite, non-negative")
    @lccall(sym(:bf_advap_reward), Float64, (Float64, Float64, Float64, Float64), exploit_gain, prevented_harm, share, floor)
end

"What an established exploit's causal chain is charged: the reward and the audit (Lean `advap_liability_ref`)."
function advap_liability(reward::Real; audit_cost::Real)
    check(isfinite(reward) && isfinite(audit_cost) && audit_cost >= 0, "reward finite, audit cost finite, non-negative")
    @lccall(sym(:bf_advap_liability), Float64, (Float64, Float64), reward, audit_cost)
end

"""
    advap_recount_correct(held, votes, active, truth) -> Bool

AdvAp governance recount (`8.38`, `L161`; Lean `advap_recount_correct_ref`): sums `held[j] * votes[j]`
over indices where `active[j]`, and returns whether the recounted outcome matches `sign(truth)`
(exact zero honest tally resolves to `+1.0`).
"""
function advap_recount_correct(held, votes, active, truth::Real)
    check(length(held) == length(votes) == length(active) &&
          all(isfinite, held) && all(isfinite, votes) && isfinite(truth),
          "equal-length finite held weights, votes, active flags, and finite truth")
    act = Float64[x == true || (x isa Real && x != 0) ? 1.0 : 0.0 for x in active]
    @lccall(sym(:bf_advap_recount_correct), UInt8,
          (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Float64),
          floatarray(held), floatarray(votes), floatarray(act), Float64(truth)) == 1
end

"""
    report_penalty(unfounded, threshold; audit_cost) -> penalty

What an unfounded report costs its reporter (Lean `report_penalty_ref`): nothing in good faith,
its audit once the reporter's unfounded reports in the window exceed `threshold`.
"""
function report_penalty(unfounded::Integer, threshold::Real; audit_cost::Real)
    check(unfounded >= 0 && isfinite(threshold) && threshold >= 0, "count and threshold non-negative")
    check(isfinite(audit_cost) && audit_cost >= 0, "audit cost finite, non-negative")
    @lccall(sym(:bf_report_penalty), Float64, (Float64, Float64, Float64), unfounded, threshold, audit_cost)
end

"""
    escape_accept(means, ses; gains, harms, irreparable, z) -> Bool

The debatable escape's acceptance (Lean `escape_accept_ref`; L157; author rulings 8.26.3, 8.38.2):
the proposal (index 2; the incumbent first) beats the incumbent by `z` standard errors, its gains
exceed its harms where tried, and it caused no irreparable harm.
"""
function escape_accept(means, ses; gains::Real, harms::Real, irreparable::Integer, z::Real)
    check(length(means) == length(ses) == 2 && all(isfinite, means) && all(s -> isfinite(s) && s >= 0, ses), "incumbent and proposal: finite means, standard errors")
    check(isfinite(gains) && gains >= 0 && isfinite(harms) && harms >= 0 && irreparable >= 0, "gains, harms and irreparable count non-negative")
    check(isfinite(z) && z >= 0, "z non-negative")
    @lccall(sym(:bf_escape_accept), UInt8, (Ptr{Cvoid}, Ptr{Cvoid}, Float64, Float64, Float64, Float64),
          floatarray(Float64.(means)), floatarray(Float64.(ses)), gains, harms, irreparable, z) == 1
end

"""
    ratchet_credence(credence, neg_share) -> credence

Escrow credence for an actor whose reputation ledgers (L101) show a negative share `neg_share`:
pulled towards a coin toss in proportion (Lean `ratchet_credence_ref`; L84; 8.42.1).
"""
function ratchet_credence(credence::Real, neg_share::Real)
    check(0 <= credence <= 1 && 0 <= neg_share <= 1, "credence and negative share in [0, 1]")
    @lccall(sym(:bf_ratchet_credence), Float64, (Float64, Float64), credence, neg_share)
end

"""
    persistence(significance; z) -> Int

Consecutive trailing audit intervals whose overstatement significance (t-inflated standard errors,
oldest first) exceeds `z`; a non-deceptive interval resets it (Lean `persistence_ref`; 8.91).
"""
function persistence(significance; z::Real = 2.0)
    check(all(isfinite, significance) && isfinite(z), "significances and z finite")
    Int(@lccall(sym(:bf_persistence), UInt32, (Ptr{Cvoid}, Float64), floatarray(Float64.(significance)), z))
end

"""
    overstatement_significance(errors) -> Float64

One interval's signed errors (quoted minus measured): their mean over its t-inflated standard error.
"""
function overstatement_significance(errors)
    n = length(errors)
    n < 2 && return 0.0
    m = sum(errors) / n
    s = sqrt(sum(e -> (e - m)^2, errors) / (n - 1) / n) * t_inflation(n - 1)
    s > 0 ? m / s : (m > 0 ? Inf : 0.0)
end

"""
    escalated_credence(credence, neg_share, persistence; growth = 0.5, cap = 4.0) -> credence

`ratchet_credence` with the distance from a coin toss further divided by `(1 + growth)^persistence`,
the factor at most `cap` (Lean `escalated_credence_ref`; 8.91).
"""
function escalated_credence(credence::Real, neg_share::Real, persistence::Integer; growth::Real = 0.5, cap::Real = 4.0)
    check(0 <= credence <= 1 && 0 <= neg_share <= 1, "credence and negative share in [0, 1]")
    check(persistence >= 0 && isfinite(growth) && growth > 0 && isfinite(cap) && cap >= 1, "persistence non-negative, growth positive, cap at least 1")
    @lccall(sym(:bf_escalated_credence), Float64, (Float64, Float64, Float64, Float64, Float64), credence, neg_share, persistence, growth, cap)
end

"Event probability from an as-of record of `k` occurrences in `n` trials, Laplace-smoothed (Lean `event_rate_ref`; 8.87)."
function event_rate(k::Real, n::Real)
    check(0 <= k <= n && isfinite(n), "0 ≤ k ≤ n")
    @lccall(sym(:bf_event_rate), Float64, (Float64, Float64), k, n)
end

"Sources' probabilities pooled by their record weights (Lean `pooled_probability_ref`; 8.87)."
function pooled_probability(probs, weights)
    check(length(probs) == length(weights) && all(p -> 0 <= p <= 1, probs) && all(>=(0), weights), "one weight ≥ 0 per probability in [0, 1]")
    @lccall(sym(:bf_pooled_probability), Float64, (Ptr{Cvoid}, Ptr{Cvoid}), floatarray(collect(Float64, probs)), floatarray(collect(Float64, weights)))
end

"An option's expected effect over its scenarios (Lean `expected_effect_ref`; 8.87)."
function expected_effect(probs, effects)
    check(length(probs) == length(effects) && all(isfinite, effects), "one effect per probability")
    @lccall(sym(:bf_expected_effect), Float64, (Ptr{Cvoid}, Ptr{Cvoid}), floatarray(collect(Float64, probs)), floatarray(collect(Float64, effects)))
end

"Escrow credence after `repeats` discovered deceptions (Lean `repeat_escrow_credence_ref`; author ruling on 8.91)."
function repeat_escrow_credence(credence::Real, neg_share::Real, repeats::Integer; growth::Real, floor::Real)
    check(0 <= credence <= 1 && 0 <= neg_share <= 1 && repeats >= 0 && growth >= 0 && 0 < floor <= 0.5, "credence, share in [0, 1]; repeats ≥ 0; growth ≥ 0; floor in (0, 0.5]")
    @lccall(sym(:bf_repeat_escrow_credence), Float64, (Float64, Float64, Csize_t, Float64, Float64), credence, neg_share, repeats, growth, floor)
end

"""
    pragmatic_understanding(map_fit, wt, ce, acc, cy; th = 0.0)

Pragmatic understanding of a thing by a model (L31, Lean `pragmatic_understanding_ref`; proposal 8.98):
map fit × the weighted mean of causal explanation × prediction accuracy × (1 − complexity) over the items
whose weight P(X|T)·P(i|T,X)·Impact(i) reaches `th`.
"""
function pragmatic_understanding(map_fit::Real, wt, ce, acc, cy; th::Real = 0.0)
    check(length(wt) == length(ce) == length(acc) == length(cy), "one weight, explanation, accuracy and complexity per item")
    check(0 <= map_fit <= 1 && all(x -> 0 <= x <= 1, ce) && all(x -> 0 <= x <= 1, acc) && all(x -> 0 <= x <= 1, cy) && all(>=(0), wt),
          "map fit, explanation, accuracy and complexity in [0, 1]; weights non-negative")
    f(x) = floatarray(collect(Float64, x))
    @lccall(sym(:bf_pragmatic_understanding), Float64, (Float64, Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Float64),
          Float64(map_fit), f(wt), f(ce), f(acc), f(cy), Float64(th))
end

"Prediction accuracy net of irreducible uncertainty (Lean `relative_accuracy_ref`; author ruling 8.103)."
function relative_accuracy(credences, outcomes)
    check(length(credences) == length(outcomes) && all(c -> 0 <= c <= 1, credences) && all(o -> o in (0, 1), outcomes),
          "one credence in [0, 1] per outcome of 0 or 1")
    @lccall(sym(:bf_relative_accuracy), Float64, (Ptr{Cvoid}, Ptr{Cvoid}), floatarray(collect(Float64, credences)), floatarray(collect(Float64, outcomes)))
end

"Measurement chains (8.107): whether the dependency graph `adj` (adj[i, j] > 0: reading i takes j as input) is acyclic (Lean `acyclic_ref`)."
function chains_acyclic(adj::AbstractMatrix)
    n = size(adj, 1); check(size(adj, 2) == n, "square dependency matrix")
    @lccall(sym(:bf_acyclic), UInt8, (Ptr{Cvoid}, Csize_t), floatarray(vec(permutedims(Float64.(adj)))), n) == 1
end

"Overlap-discounted pooling of readings (8.107, Lean `pooled_reading_ref`): (value, effective credence)."
function pooled_reading(values, credences, overlap::AbstractMatrix)
    n = length(values); check(length(credences) == n && size(overlap) == (n, n), "one credence per reading, n × n overlap")
    r = lean_floats(@lccall(sym(:bf_pooled_reading), Ptr{Cvoid}, (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}),
                          floatarray(collect(Float64, values)), floatarray(collect(Float64, credences)), floatarray(vec(permutedims(Float64.(overlap))))))
    (value = r[1], credence = r[2])
end

"Divergence between chains (8.107, Lean `chains_diverge_ref`): some pair differs by more than `z` combined standard errors."
chains_diverge(values, ses; z::Real = 3.0) =
    @lccall(sym(:bf_chains_diverge), UInt8, (Ptr{Cvoid}, Ptr{Cvoid}, Float64), floatarray(collect(Float64, values)), floatarray(collect(Float64, ses)), Float64(z)) == 1

"Strong per-being reading over the long-term projection with understanding offsetting happiness (Lean `lt_offset_admissible_ref`; author ruling 8.116)."
lt_offset_admissible(du, dh, base_h; nha::Bool = false, retention = 0.3, compounding = 1.5, offset_scale = 0.05, soft_bar = 0.05) =
    @lccall(sym(:bf_lt_offset_admissible), UInt8, (Float64, Float64, Float64, UInt8, Float64, Float64, Float64, Float64),
          Float64(du), Float64(dh), Float64(base_h), UInt8(nha), Float64(retention), Float64(compounding), Float64(offset_scale), Float64(soft_bar)) == 1

"Environmental health harm blocks an option beyond the least among the options (Lean `env_health_blocked_ref`; author ruling 8.118)."
env_health_blocked(harm, least; tol = 1e-9, nha::Bool = false) =
    @lccall(sym(:bf_env_health_blocked), UInt8, (Float64, Float64, Float64, UInt8), Float64(harm), Float64(least), Float64(tol), UInt8(nha)) == 1

"A confidence ballot's weight (Lean `cfd_ballot_weight_ref`; LqCfdBfDm, author ruling 8.121)."
cfd_ballot_weight(vw, calibration, logodds; cap = 10.0) =
    @lccall(sym(:bf_cfd_ballot_weight), Float64, (Float64, Float64, Float64, Float64), Float64(vw), Float64(calibration), Float64(logodds), Float64(cap))

"Undeclared copying: standardised differences agreeing far closer than independent noise allows (Lean `copies_ref`; 8.111, 8.121)."
copies(diffs; min_n::Integer = 20, below::Real = 0.2) =
    @lccall(sym(:bf_copies), UInt8, (Ptr{Cvoid}, Csize_t, Float64), floatarray(Float64.(diffs)), Csize_t(min_n), Float64(below)) == 1

"Copied judgments err together: shared-error share near one and above the typical pair's (Lean `coerror_copy_ref`; 8.121)."
coerror_copy(both, either; min_either::Real = 10, med_share::Real = 0.0, floor_share::Real = 0.9, margin::Real = 0.3) =
    @lccall(sym(:bf_coerror_copy), UInt8, (Float64, Float64, Float64, Float64, Float64, Float64),
          Float64(both), Float64(either), Float64(min_either), Float64(med_share), Float64(floor_share), Float64(margin)) == 1

"A signed error's mean is significant under repeated looks: beyond z·√(1 + ln(n/n0)) standard errors (Lean `sequential_significant_ref`; 8.107)."
sequential_significant(mean, sd, n; n0::Integer = 5, z::Real = 3.0) =
    @lccall(sym(:bf_sequential_significant), UInt8, (Float64, Float64, Csize_t, Csize_t, Float64), Float64(mean), Float64(sd), Csize_t(n), Csize_t(n0), Float64(z)) == 1

"A fork's part of an identity's amount (balance, liability, reputation, base vote), conserving the family total (Lean `fork_split_ref`; L123, 8.34)."
fork_split(amount, shares) = lean_floats(@lccall(sym(:bf_fork_split), Ptr{Cvoid}, (Float64, Ptr{Cvoid}), Float64(amount), floatarray(Float64.(shares))))

"Policy-level irreparable harm blocks an option beyond the least among the options (Lean `irreparable_blocked_ref`; author ruling 8.124)."
irreparable_blocked(harm, least; tol = 1e-9, nha::Bool = false) =
    @lccall(sym(:bf_irreparable_blocked), UInt8, (Float64, Float64, Float64, UInt8), Float64(harm), Float64(least), Float64(tol), UInt8(nha)) == 1

"Irreparable harm in death-equivalents: deaths plus persistent understanding loss (Lean `irreparable_equivalent_ref`; on 8.124)."
irreparable_equivalent(deaths, du, pop, base_u, base_h; compounding = 1.5, persistence = 0.5) =
    @lccall(sym(:bf_irreparable_equivalent), Float64, (Float64, Float64, Float64, Float64, Float64, Float64, Float64),
          Float64(deaths), Float64(du), Float64(pop), Float64(base_u), Float64(base_h), Float64(compounding), Float64(persistence))

"New issuance allowed so claims outstanding stay within `horizon` steps of deliverable value (Lean `issuance_headroom_ref`; L83, 8.133)."
issuance_headroom(claims, deliverable_per_step, horizon) =
    @lccall(sym(:bf_issuance_headroom), Float64, (Float64, Float64, Float64), Float64(claims), Float64(deliverable_per_step), Float64(horizon))

"A measured outcome is on track when it reaches the prediction less the confidence band (Lean `prediction_on_track_ref`; 8.134)."
prediction_on_track(measured, predicted, confidence_band) =
    @lccall(sym(:bf_prediction_on_track), UInt8, (Float64, Float64, Float64), Float64(measured), Float64(predicted), Float64(confidence_band)) == 1

"A decision is judged once its ETA plus ETA grace has elapsed (Lean `resolution_due_ref`; 8.134)."
resolution_due(steps_since_adoption, eta, eta_grace) =
    @lccall(sym(:bf_resolution_due), UInt8, (Csize_t, Csize_t, Csize_t), Csize_t(steps_since_adoption), Csize_t(eta), Csize_t(eta_grace)) == 1

"Deliverable value per step: supply × regeneration rate × value per unit (Lean `deliverable_value_ref`; L83, 8.133)."
deliverable_value(supply, regen_rate, unit_value) =
    @lccall(sym(:bf_deliverable_value), Float64, (Float64, Float64, Float64), Float64(supply), Float64(regen_rate), Float64(unit_value))

"""
    ra_value_per_cost(measured_gain, resource_cost; audit_cost = 0.0, fallback = resource_cost) -> value_per_cost

Resource accounting's estimated value per unit of `(Cost + Audit)` (Lean `ra_value_per_cost_ref`;
L83, rulings 8.133 & 8.155): measured `U`/`H` value delivered divided by `resource_cost + max(0, audit_cost)`.
"""
function ra_value_per_cost(measured_gain::Real, resource_cost::Real; audit_cost::Real = 0.0, fallback::Real = resource_cost)
    check(all(isfinite, (measured_gain, resource_cost, audit_cost, fallback)), "RA inputs must be finite")
    @lccall(sym(:bf_ra_value_per_cost), Float64, (Float64, Float64, Float64, Float64),
          Float64(measured_gain), Float64(resource_cost), Float64(audit_cost), Float64(fallback))
end

"""
    ra_commons_reserve(expected_need, fallback_rate; horizon = 1.0) -> reserve_target

Commons reserve target estimated by resource accounting for progressive-complexity fallbacks
(Lean `ra_commons_reserve_ref`; 8.133): `max(0, expected_need) * max(0, fallback_rate) * max(0, horizon)`.
"""
function ra_commons_reserve(expected_need::Real, fallback_rate::Real; horizon::Real = 1.0)
    check(all(isfinite, (expected_need, fallback_rate, horizon)), "RA reserve inputs must be finite")
    @lccall(sym(:bf_ra_commons_reserve), Float64, (Float64, Float64, Float64),
          Float64(expected_need), Float64(fallback_rate), Float64(horizon))
end

"""
    ra_contraction_factor(claims, deliverable_cap; rate = 0.0, min_scale = 0.1) -> factor

Resource-accounting contraction multiplier (Lean `ra_contraction_factor_ref`; 8.71 (2) & 8.133):
`1.0` inside deliverable capacity, otherwise contracts baseline pricing and spending toward `min_scale`.
"""
function ra_contraction_factor(claims::Real, deliverable_cap::Real; rate::Real = 0.0, min_scale::Real = 0.1)
    check(all(isfinite, (claims, deliverable_cap, rate, min_scale)) && 0 <= rate <= 1 && 0 <= min_scale <= 1,
          "RA contraction inputs finite, rate & min_scale in [0, 1]")
    @lccall(sym(:bf_ra_contraction_factor), Float64, (Float64, Float64, Float64, Float64),
          Float64(claims), Float64(deliverable_cap), Float64(rate), Float64(min_scale))
end

"""
    withhold_charge(market_premium, reward; audit_cost) -> charge

What discovered artificial-scarcity supply withholding costs (Lean `withhold_charge_ref`; 8.133):
the entire market-wide scarcity premium buyers overpaid across all trades, plus the AdvAp reporter
reward and the audit cost.
"""
function withhold_charge(market_premium::Real, reward::Real; audit_cost::Real)
    check(isfinite(market_premium) && isfinite(reward) && isfinite(audit_cost) && audit_cost >= 0,
          "premium and reward finite; audit cost finite, non-negative")
    @lccall(sym(:bf_withhold_charge), Float64, (Float64, Float64, Float64),
          Float64(market_premium), Float64(reward), Float64(audit_cost))
end

"""
    withhold_reward(own_liability, remaining_premium; share, floor, has_coconspirators = false, self_report = false) -> reward

AdvAp reward for reporting artificial-scarcity supply withholding (Lean `withhold_reward_ref`; 8.133):
a lone self-reporter earns 0; a first reporter in a supply cartel recovers its own liability share
plus the AdvAp bounty on the remaining colluders' share; an external reporter earns the bounty on
the prevented harm.
"""
function withhold_reward(own_liability::Real, remaining_premium::Real;
                         share::Real, floor::Real, has_coconspirators::Bool = false, self_report::Bool = false)
    check(isfinite(own_liability) && isfinite(remaining_premium), "liabilities finite")
    check(isfinite(share) && share >= 0 && isfinite(floor) && floor >= 0, "share and floor finite, non-negative")
    @lccall(sym(:bf_withhold_reward), Float64, (Float64, Float64, Float64, Float64, UInt8, UInt8),
          Float64(own_liability), Float64(remaining_premium), Float64(share), Float64(floor),
          UInt8(has_coconspirators), UInt8(self_report))
end

"""
    effective_independent_judges(both, either; prior = zeros(size(both)...), min_either = 10, baseline = 0.25) -> Float64

Effective number of independent judges from settled shared-error counts `both` and `either`
(`n × n` matrices) with cold-start declared source/method similarity `prior` used only where
`either < min_either` (Lean `effective_independent_judges_ref`; 8.139, 8.146).
"""
function effective_independent_judges(both::AbstractMatrix, either::AbstractMatrix;
                                      prior::AbstractMatrix = zeros(size(both)...),
                                      min_either::Real = 10.0, baseline::Real = 0.25)
    n = size(both, 1)
    check(size(both) == (n, n) && size(either) == (n, n) && size(prior) == (n, n),
          "both, either and prior must be square matrices of identical size")
    check(isfinite(min_either) && min_either >= 0 && isfinite(baseline) && 0 <= baseline < 1,
          "min_either non-negative, baseline in [0, 1)")
    flat(M) = floatarray([Float64(M[i, j]) for i in 1:n for j in 1:n])
    @lccall(sym(:bf_effective_independent_judges), Float64,
          (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Csize_t, Float64, Float64),
          flat(both), flat(either), flat(prior), Csize_t(n), Float64(min_either), Float64(baseline))
end

"""
    trust_cascade(shared_floor, unmitigated, eff_clusters) -> Float64

Required trust at a layer: halves per effectively independent cluster and floors at `shared_floor`
(reality/shared-error floor, Lean `trust_cascade_ref`; L162, 8.139).
"""
function trust_cascade(shared_floor::Real, unmitigated::Real, eff_clusters::Real)
    check(isfinite(shared_floor) && shared_floor >= 0 && isfinite(unmitigated) && unmitigated >= 0 &&
          isfinite(eff_clusters) && eff_clusters >= 0, "trust cascade inputs finite and non-negative")
    @lccall(sym(:bf_trust_cascade), Float64, (Float64, Float64, Float64),
          Float64(shared_floor), Float64(unmitigated), Float64(eff_clusters))
end

"""
    may_spend(cost, upfront, spendable) -> Bool

Lean `may_spend_ref` (8.133, L117): what an act costs beyond its own upfront is no more than what its payer can spend.
"""
may_spend(cost::Real, upfront::Real, spendable::Real) =
    @lccall(sym(:bf_may_spend), UInt8, (Float64, Float64, Float64), cost, upfront, spendable) != 0

"""
    debt_month(owed, kept, earned, share) -> (owed, kept, paid, charged)

Lean `debt_month_ref` (L117): one month of an account that owes; a death is a month with `share = 1`.
"""
function debt_month(owed::Real, kept::Real, earned::Real, share::Real)
    check(all(isfinite, (owed, kept, earned, share)) && owed >= 0 && 0 <= share <= 1, "finite amounts, owed >= 0, share in [0, 1]")
    r = lean_floats(@lccall(sym(:bf_debt_month), Ptr{Cvoid}, (Float64, Float64, Float64, Float64), owed, kept, earned, share))
    (owed = r[1], kept = r[2], paid = r[3], charged = r[4])
end

"""
    relevant_count(count, relevant, total) -> Int

Lean `relevant_count_ref` (8.157 i): the part of a permanent count still relevant for pricing.
"""
relevant_count(count::Integer, relevant::Real, total::Real) =
    Int(@lccall(sym(:bf_relevant_count), Float64, (Float64, Float64, Float64), count, relevant, total))

"""
    DebtParams(; share = 1.0, fade = true)

Debts bind, with rehabilitation (8.133, 8.193; L117; UW16 stage 2; probe P110). `share` of a debtor's net monthly earnings goes
to its debt (governed; default 1: reparation "as much as possible" (Justice), basics being covered whatever is owed and work that
pays its own price staying open; the status-quo baseline, the ceiling on garnishment of disposable earnings in 15 U.S.C. §1673,
is 0.25 and is swept). With `fade` the record of
crimes and harm is read for pricing by its relevance, which fades (`λneg`, slower than `λpos` for wins); the record itself is
permanent, and the count of proven deceptions is read whole.
"""
Base.@kwdef struct DebtParams
    share::Float64 = 1.0
    fade::Bool = true
end
