# usage: REPO=<worktree> julia -t 1 --project=sim rep_worker.jl OUTDIR SEEDLIST(comma)
ENV["BF_WORLD_ONLY"] = "1"
using Serialization
const OUT = ARGS[1]
const SEEDS = parse.(Int, split(ARGS[2], ","))
include(joinpath(ENV["REPO"], "sim/battery/long_horizon.jl"))
const BAR = Ref(:murphy)
dormant_flags(on::Bool; n::Integer = 120) = on ? (budget = true, endowment = 20.0, capacity = 10.0 * n, regen = 0.05, cost_per_touch = 0.05,
    ra_rate = 0.2, ra_horizon = 5.0, ra_domain = true, ra_alloc_weight = 1.0, ra_reserve_horizon = 12.0, ra_spend_contract = true,
    converge_init = true, bar_rule = BAR[], legacy_funder = true, responsibility_reading = true, repair_credit = true, accolade_counterfactual = true,
    proposal_pma = true, proposal_eta = 2, proposal_confidence = 1.5) : (;)
for seed in SEEDS, rule in (:brier, :murphy)
    f = joinpath(OUT, "$(rule)_$(seed).jls")
    isfile(f) && continue
    BAR[] = rule
    w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 300, decisions = 60)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp = tr.success
    r = (seed = seed, rule = rule, floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, worst_drop = sp.worst_drop,
         gov_acc = tr.gov_acc, converged = tr.converged, converge_step = tr.converge_step)
    tmp = f * ".tmp.$(getpid())"; serialize(tmp, r); mv(tmp, f; force = true)
    println("done $rule $seed converged=$(r.converged) step=$(r.converge_step)"); flush(stdout)
end
