# W8 (8.187): composed :bf world, morality off vs on (deaths + opportunists + speculated harm graph), paired seeds.
# usage: REPO=<worktree> julia -t 1 --project=sim tools/battery/w8_composed.jl OUTDIR SEEDLIST(comma)
ENV["BF_WORLD_ONLY"] = "1"
using Serialization
const OUT = ARGS[1]
const SEEDS = parse.(Int, split(ARGS[2], ","))
include(joinpath(ENV["REPO"], "sim/battery/long_horizon.jl"))
const ARMS = ((false, false, "off"), (true, true, "on"))
for seed in SEEDS, (mor, ext, nm) in ARMS
    f = joinpath(OUT, "$(nm)_$(seed).jls")
    isfile(f) && continue
    w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60, morality = mor)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp = tr.success; et = tr.econ_trace
    r = (seed = seed, arm = nm, floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, worst_drop = sp.worst_drop, peak_u = sp.peak_u,
         eos = hasproperty(et, :eos_trials) ? et.eos_trials : Int[], links = hasproperty(et, :coupling_links) ? et.coupling_links : 0,
         to_commons = hasproperty(et, :dead_to_commons) ? sum(et.dead_to_commons) : 0.0)
    tmp = f * ".tmp.$(getpid())"; serialize(tmp, r); mv(tmp, f; force = true)
    println("done $nm $seed"); flush(stdout)
end
