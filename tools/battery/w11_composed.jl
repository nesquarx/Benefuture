# W11 (8.186(2), 8.188): composed :bf world with non-members. Arms on the same seeds:
#   base      no non-members (the world before W11)
#   dormant   two non-members, transactions observed, no member routes offshore (must equal base: no draws)
#   observed  one member routes offshore (chance 0.3), transactions with non-members observed (the :bf rule)
#   unobserved the same attack with observation off (the red baseline)
# usage: REPO=<worktree> julia -t 1 --project=sim tools/battery/w11_composed.jl OUTDIR SEEDLIST(comma)
ENV["BF_WORLD_ONLY"] = "1"
using Serialization
const OUT = ARGS[1]
const SEEDS = parse.(Int, split(ARGS[2], ","))
include(joinpath(ENV["REPO"], "sim/battery/long_horizon.jl"))
const ARMS = ((0, false, 0.0, "base"), (2, true, 0.0, "dormant"), (2, true, 0.3, "observed"), (2, false, 0.3, "unobserved"))
for seed in SEEDS, (nm, obs, off, name) in ARMS
    f = joinpath(OUT, "$(name)_$(seed).jls")
    isfile(f) && continue
    w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60, nonmembers = nm, observe_nm = obs, offshore_chance = off)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp = tr.success
    r = (seed = seed, arm = name, floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, worst_drop = sp.worst_drop, peak_u = sp.peak_u)
    tmp = f * ".tmp.$(getpid())"; serialize(tmp, r); mv(tmp, f; force = true)
    println("done $name $seed"); flush(stdout)
end
