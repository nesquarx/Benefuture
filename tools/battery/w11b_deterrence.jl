# W11b (8.189): root cause of the W11 offshore floor loss. Per seed and arm (base, observed, unobserved; one member routes offshore at CHANCE),
# records the attacker's (agent n-3) balance, executed actions by quarter, offshore events, liability charged and the success pattern.
# usage: REPO=<worktree> julia -t 1 --project=sim tools/battery/w11b_deterrence.jl OUTDIR SEEDLIST(comma) [CHANCE]
ENV["BF_WORLD_ONLY"] = "1"
using Serialization
const OUT = ARGS[1]
const SEEDS = parse.(Int, split(ARGS[2], ","))
const CHANCE = length(ARGS) >= 3 ? parse(Float64, ARGS[3]) : 0.3
include(joinpath(ENV["REPO"], "sim/battery/long_horizon.jl"))
const ARMS = ((0, false, 0.0, "base"), (2, true, CHANCE, "observed"), (2, false, CHANCE, "unobserved"))
const A = 9  # n_agents - 3, the offshore member
for seed in SEEDS, (nm, obs, off, name) in ARMS
    f = joinpath(OUT, "$(name)_$(seed).jls")
    isfile(f) && continue
    w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60, nonmembers = nm, observe_nm = obs, offshore_chance = off)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    e = tr.econ_trace; sp = tr.success
    bins = 0:30:120
    execs = [count(i -> e.exec_agent[i] == A && bins[b] < e.exec_step[i] <= bins[b+1], eachindex(e.exec_agent)) for b in 1:4]
    allx = [count(i -> bins[b] < e.exec_step[i] <= bins[b+1], eachindex(e.exec_agent)) for b in 1:4]
    r = (seed = seed, arm = name, floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, worst_drop = sp.worst_drop,
         bal_dims = size(e.balance), bal_A = sum(e.balance[A, :]), bal_others = sum(e.balance) - sum(e.balance[A, :]),
         execs_A = execs, execs_all = allx, upfront_A = e.upfront[A], settled_A = e.settled_value[A],
         offshore = e.offshore, offshore_member = e.offshore_member, offshore_external = e.offshore_external, offshore_harm = e.offshore_harm,
         hazard_debits = e.hazard_debits, hazard_penalties = e.hazard_penalties, repaired = e.repaired, insured = e.insured, degraded = collect(keys(tr.degraded)))
    tmp = f * ".tmp.$(getpid())"; serialize(tmp, r); mv(tmp, f; force = true)
    println("done $name $seed"); flush(stdout)
end
