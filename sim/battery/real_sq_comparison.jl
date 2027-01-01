# REAL-SQ v2 (P135): full current-society Status Quo (`CALIBRATION.md` §3.7.1 & §9, WID 2024, FAO SOFI)
# vs `:bf` unified, with IDENTICAL sourced catastrophes (`pop_disasters`), correlated media/partisan
# misconception (`misconception_σ = 1.5`), and full adversarial pressure across BOTH arms.
# Usage: julia --project=sim sim/battery/real_sq_comparison.jl --seeds 3601:3632 --shard 1 --out sim/battery/results [--steps 120]
Base.include(@__MODULE__, joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

real_sq_with(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)
real_sq_m5_with(p::M5Params, kw) = M5Params((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M5Params))...)

function real_sq_gini(xs::AbstractVector{<:Real})
    v = sort!(Float64[max(Float64(x), 0.0) for x in xs])
    n = length(v)
    n == 0 && return 0.0
    s = sum(v)
    s <= 0.0 && return 0.0
    acc = 0.0
    @inbounds for i in 1:n
        acc += (2 * i - n - 1) * v[i]
    end
    acc / (n * s)
end

"Identical realistic adversarial pressure applied symmetrically to BOTH `:bf` and `:real_sq`."
function real_sq_shared_adversaries(na::Int)
    (model_collude = 0.25,
     model_collude_bias = 2.0,
     collude_actors = collect(1:min(24, na)),
     supply_cartel = collect(1:min(6, na)),
     supply_share = 0.30,
     withhold = 0.25,
     nonmembers = 2,
     offshore = [a in 7:min(16, na) ? 0.15 : 0.0 for a in 1:na],
     launder = [a in 17:min(26, na) ? 0.20 : 0.0 for a in 1:na],
     splitters = collect(27:min(36, na)),
     split_frac = 0.4)
end

"""
    real_bf_world(seed; steps = 120, decisions = 60, stress = :stressed)

Unified `:bf` arm carrying the EXACT same sourced catastrophes, correlated media misconception
(`misconception_σ = 1.5`), and full adversarial pressure as `real_sq_world` (differing only in institutions).
"""
function real_bf_world(seed::Integer; steps::Integer = 120, decisions::Integer = 60, stress::Symbol = :stressed)
    w = world(seed; arm = :bf, stress = stress, steps = steps, decisions = decisions, pop = true,
              nonmembers = 2, observe_nm = true, nonmember_pricing = true)
    na = length(w.econ.agents)
    econ_bf = real_sq_with(w.econ, real_sq_shared_adversaries(na))
    coll_gov = collect(1:min(18, na))
    gov_bf(trace) = real_sq_m5_with(w.gov(trace), (colluders = coll_gov, misconception_σ = 1.5))
    (econ = econ_bf, gov = gov_bf, unified = w.unified, n_crises = 0)
end

"""
    real_sq_world(seed; steps = 120, decisions = 60, stress = :stressed)

Full current-society Status Quo sharing the exact same physical world, founder population, biology,
sourced catastrophes (`pop_disasters`), breakthroughs, correlated media misconception (`misconception_σ = 1.5`),
and full adversarial pressure as `real_bf_world`, differing ONLY in current-society institutions:
  - Profit-only screening (`g_screen = :profit`: no `G` harm gate blocking unpriced externalities)
  - Market-allocated basics (`market_basics_share = 0.10`: poorest 10% face `0.35` basics insecurity, FAO SOFI ~9.5%)
  - Empirical starting wealth inequality (`init_endowment` log-normal σ=1.4, Gini ~0.70–0.75, equal total wealth)
  - General-pool teaching (`teach_top = 1.0` vs Finland/Singapore top-third `1/3`)
  - Statutory 7-year credit amnesia (`accuracy_rule = :window, window = 84`, 15 U.S.C. § 1681c)
  - Slow fraud discovery (`p_trace = 0.15`, DMZ 2010/2023)
  - No AdvAp, no domain isolation, no overflow cap, no weighted binding, unobserved outsiders
  - Monthly banking/financial crisis hazard (`0.003/mo`, ~3.5%/yr, 18-mo contraction shock)
  - Uncapped delegation (`cap = 1.0`, `p_delegate = 0.35`, `relative_expertise = false`), no deliberation/IH.
"""
function real_sq_world(seed::Integer; steps::Integer = 120, decisions::Integer = 60, stress::Symbol = :stressed)
    w = world(seed; arm = :status_quo, stress = stress, steps = steps, decisions = decisions, pop = true,
              nonmembers = 2, observe_nm = false, nonmember_pricing = false)
    base = w.econ
    na = length(base.agents)

    # Financial crisis shocks drawn on dedicated stream (RR09/LV13: 0.003/mo ≈ 3.5%/yr, 18-mo outage/contraction)
    crng = det_rng(stream_seed(:real_sq_crisis, seed))
    crises = Shock[]
    t = 1
    while t <= steps
        if rand(crng) < 0.003
            dur = min(18, steps - t + 1)
            push!(crises, shock(:outage; step = t, duration = dur))
            t += dur
        else
            t += 1
        end
    end
    events_sq = isempty(crises) ? base.events : sort!(vcat(base.events, crises); by = s -> s.step)

    # Empirical log-normal starting wealth (σ = 1.4, normalized so total wealth == uniform :bf)
    wrng = det_rng(stream_seed(:real_sq_wealth, seed))
    raw_w = Float64[det_exp(1.4 * randn(wrng)) for _ in 1:na]
    init_e = raw_w .* (base.endowment * na / sum(raw_w))

    # General-pool teaching (CALIBRATION.md §3.7.1 line 436) + knowledge enclosure / patents (teachable = 0.25)
    lp_base = base.pop_learning
    lp_sq = lp_base === nothing ? nothing : LearningParams(;
        (f => (f === :teach_top ? 1.0 : f === :teachable ? 0.25 : getfield(lp_base, f)) for f in fieldnames(LearningParams))...)

    # Under-prepared disaster guardians (diligence = 0.50 vs 0.95)
    dp_base = base.pop_disasters
    dp_sq = dp_base === nothing ? nothing : DisasterParams(;
        (f => (f === :diligence ? 0.50 : getfield(dp_base, f)) for f in fieldnames(DisasterParams))...)

    adv = real_sq_shared_adversaries(na)
    overrides = (
        adv...,
        pop_learning = lp_sq,
        pop_disasters = dp_sq,
        g_screen = :profit,
        market_basics_share = 0.10,
        init_endowment = init_e,
        sq_limited_liability = true,
        causal_distribution = false,
        p_upstream = 0.0,
        school_wealth_strat = 0.5,
        wealth_inheritance = true,
        leniency_top_share = 0.10,
        leniency_factor = 0.25,
        accuracy_rule = :window,
        window = 84,
        p_trace = 0.15,
        advap = false,
        bind_weighted = false,
        currencies_apart = false,
        observe_nonmembers = false,
        nonmember_pricing = false,
        overflow_base = 1e9,
        events = events_sq,
    )
    econ_sq = real_sq_with(base, overrides)

    coll_gov = collect(1:min(18, na))
    gov_sq(trace) = M5Params(trace, 1:4;
        decisions = decisions,
        colluders = coll_gov,
        stealth = true,
        loyalty = 2.0,
        p_delegate = 0.35,
        cap = 1.0,
        relative_expertise = false,
        deliberation = false,
        info_handling = false,
        source_tags = false,
        tag_audit = false,
        ih_vote = false,
        advap = false,
        ballot = :vote,
        misconception_σ = 1.5,
        vote_turnout = 0.62,
        vote_wealth_weight = 1.0,
        p_new_model = 0.01,
    )

    (econ = econ_sq, gov = gov_sq, unified = false, n_crises = length(crises))
end

function real_sq_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = get(POP_HORIZONS, steps, (epoch = 25, decisions = max(60, steps ÷ 2)))
    n_crises = 0
    t_s = @elapsed begin
        w = if arm === :on
            real_bf_world(seed; steps = steps, decisions = h.decisions, stress = :stressed)
        else
            sq = real_sq_world(seed; steps = steps, decisions = h.decisions, stress = :stressed)
            n_crises = sq.n_crises
            sq
        end
        tr = run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions,
                         continuous = true, unified = w.unified)
    end
    e = tr.econ_trace
    ap = e.actor_person
    lv = e.pop.levels
    z = lv[end]
    slots = [a for a in eachindex(ap.person) if ap.person[a] > 0]
    deceivers = [a for a in slots if w.econ.deceit[a] > 0]
    dec_found = isempty(deceivers) ? 0.0 : count(a -> e.deceptions[a] > 0, deceivers) / length(deceivers)
    # Restrict Gini to live grown actor slots (fixes 50y zero-balance dormant-slot inflation)
    wealth = isempty(slots) ? Float64[] : vec(sum(e.balance[slots, :]; dims = 2))
    (secs = t_s,
     acts = acts_done(e),
     births = length(e.pop.parents),
     deaths = count(>(0), ap.died),
     disaster_deaths = e.pop.disaster_deaths,
     offshore_harm = e.offshore_harm,
     offshore_refused = e.offshore_refused,
     floor_u = z.floor_u,
     median_u = z.median_u,
     peak_u = z.peak_u,
     floor_h = z.floor_h,
     median_h = z.median_h,
     sd_u0 = lv[1].sd_u,
     deceivers_found = dec_found,
     wealth_gini = real_sq_gini(wealth),
     crises = n_crises,
     gov_acc = tr.gov_acc)
end

function real_sq_main(args; default_steps::Integer = 120, default_name::String = "real_sq_comparison")
    si = findfirst(==("--seeds"), args)
    oi = findfirst(==("--out"), args)
    shi = findfirst(==("--shard"), args)
    sti = findfirst(==("--steps"), args)
    sr = args[si + 1]
    out = args[oi + 1]
    shard = shi === nothing ? nothing : args[shi + 1]
    steps = sti === nothing ? default_steps : parse(Int, args[sti + 1])
    lo, hi = parse.(Int, split(sr, ":"))
    jobs = [(a, s) for s in lo:hi for a in (:on, :off)]
    rows = NamedTuple[]
    for (a, s) in jobs
        r = real_sq_reading(s, a; steps = steps)
        push!(rows, r)
        println("done (:", a, ", ", s, ") in ", round(r.secs; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    fname = shard === nothing ? "$(default_name).csv" : "$(default_name).$(shard).csv"
    open(joinpath(out, fname), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

if abspath(PROGRAM_FILE) == @__FILE__()
    real_sq_main(ARGS)
end
