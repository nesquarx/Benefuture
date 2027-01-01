# Precompile workload (SP2): compile the coupled run into the package image, so a fresh process (every
# battery worker) does not spend its first minute or more compiling it. It mirrors the `L3.1` world of
# `sim/battery/long_horizon.jl` in miniature; only the code paths matter, and no result is kept. Drift
# from that world costs start-up time, never results. Opt-in (`sim/precompile_optin/README.md`), because
# building the image costs far more than one compile and every source edit would pay it again.

const PRECOMPILE_OPTIN = normpath(joinpath(@__DIR__, "..", "precompile_optin"))
include_dependency(PRECOMPILE_OPTIN)

function precompile_world(arm::Symbol)
    bf = arm == :bf
    seed, n, steps, na = 1, 40, 30, 12
    skills = draw_skills(DetRNG(20261102 + seed), na, 4, [1, 3]; median = 0.6)
    agents = [DomainAgent(skills[a, :], [0.5, 0.0, 0.5, 0.0], CALIBRATED.sloppiness) for a in 1:na]
    deceit = zeros(na); deceit[na - 1] = 1.0; deceit[na] = 1.0
    frivolous = zeros(na); frivolous[na - 2] = 0.5
    extra = bf ? (ra_rate = 0.2, ra_horizon = 5.0, ra_domain = true, ra_alloc_weight = 1.0, ra_reserve_horizon = 12.0, ra_spend_contract = false,
        converge_init = true, bar_rule = :murphy, legacy_funder = true, responsibility_reading = true, repair_credit = true, accolade_counterfactual = true,
        proposal_pma = true, proposal_eta = 2, proposal_confidence = 1.5, deaths = [(12, na - 5), (21, na - 4)], extended_self = true,
        opportunists = [a in (na - 5, na - 4) ? 10.0 : 0.0 for a in 1:na], defect_harm = 40.0, tier_thresholds = [0.75, 0.90], tier_σ = [0.3, 0.15, 0.0],
        newborn_vote = true, newborn_min = 0.1, newborn_maturity = 10) : (;)
    view = bf ? CALIBRATED.view_σ : 0.0
    econ = M3cParams(ToyParams(n = n, steps = steps, plans = 10), agents, [1, 1, 2, 2], trues(4);
        init_steps = 5, λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
        p_upstream = 0.4, upstream_depth = bf ? 2 : 1, tree_liability = bf, p_contracted = bf ? 0.25 : 0.0, sanction_min_share = bf ? 1.0 : 0.1,
        guardians = [1, 2, 3, 4], p_hazard = 0.10, p_side = 0.02, repair_efficiency = 0.5,
        deceit = deceit, on_off = 25, frivolous = frivolous, slander = zeros(Int, na), p_new_model = 0.01,
        events = [shock(:breakthrough; step = 8, duration = 20, size = 0.5, target = 1), shock(:catastrophe; step = 10, share = 0.4, size = 20.0),
                  shock(:outage; step = 14, duration = 2), shock(:capture; step = 18, duration = 3, size = 2.5, target = 1)],
        accuracy_rule = bf ? :decay : :window, advap = bf, ratchet_k = bf ? 3 : 0, credence_rule = bf ? :eb : :normal, bind_weighted = bf, fork_bind = bf,
        budget = true, endowment = 20.0, capacity = 10.0 * n, regen = 0.05, cost_per_touch = 0.05, extra...,
        open_entry = false, entrants = 0, adaptive_proposals = false, g_screen = bf ? :entity : :pooled, g_view_σ = view,
        nonmembers = bf ? 2 : 0, observe_nonmembers = bf, nonmember_pricing = bf, offshore = Float64[],
        pop_coupling = false, pop_p_birth = 0.02, pop_lifespan = 0, pop_birth_baseline = false)
    ih = bf ? (deliberation = true, info_handling = true, source_tags = true, tag_audit = true, ih_vote = true) : (;)
    gov(trace) = M5Params(trace, 1:4; decisions = 30, colluders = [1, 2, 3], stealth = true, loyalty = 2.0, p_delegate = 0.2, p_new_model = 0.01, advap = bf, ih...)
    unified = bf ? UnifiedParams(liar_community = 1, identity = IdentityParams(newcomers = 2, sybils = 2, binding = true), economy = true,
                                 scoped = true, settle = true, fractal = FractalParams(overlapping = true, ballots = true)) : false
    run_coupled(econ, gov; seed = seed, epoch = 10, coupled = true, m5_decisions = 30, continuous = true, unified = unified)
end

if ccall(:jl_generating_output, Cint, ()) == 1 && isfile(joinpath(PRECOMPILE_OPTIN, "on"))
    try
        __init__()
        foreach(precompile_world, (:bf, :status_quo))
    finally
        # Nothing from the workload may be carried into the image: handles and caches start empty.
        LIB[] = C_NULL
        SYMS[] = Dict{Symbol,Ptr{Cvoid}}()
        clear_sym_slots!()
        BOOTSTRAP_CACHE[] = nothing
        empty!(HARM_SCHEDULE)
        delete!(task_local_storage(), :bf_memo_accuracy)
        delete!(task_local_storage(), :bf_memo_murphy)
        delete!(task_local_storage(), :bf_memo_resolution)
    end
end
