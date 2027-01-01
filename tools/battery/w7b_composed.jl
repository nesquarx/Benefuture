# W7b (8.181): composed :bf world, G per entity vs pooled vs both, paired seeds. Per seed it writes the success pattern and the double-spend counts.
# usage: REPO=<worktree> julia -t 1 --project=sim tools/battery/w7b_composed.jl OUTDIR SEEDLIST(comma)
ENV["BF_WORLD_ONLY"] = "1"
using Serialization
const OUT = ARGS[1]
const SEEDS = parse.(Int, split(ARGS[2], ","))
include(joinpath(ENV["REPO"], "sim/battery/long_horizon.jl"))
for seed in SEEDS, scr in (:pooled, :entity, :both)
    f = joinpath(OUT, "$(scr)_$(seed).jls")
    isfile(f) && continue
    w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60, g_screen = scr, g_view_σ = CALIBRATED.view_σ)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp = tr.success
    r = (seed = seed, screen = scr, floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, worst_drop = sp.worst_drop, peak_u = sp.peak_u)
    tmp = f * ".tmp.$(getpid())"; serialize(tmp, r); mv(tmp, f; force = true)
    println("done $scr $seed"); flush(stdout)
end
