# W7c (8.182): composed :bf world, :entity vs :both with omniscient Administration (sigma 0) vs :both with the Administration's noisy view (sigma = CALIBRATED.view_σ), paired seeds.
# usage: REPO=<worktree> julia -t 1 --project=sim tools/battery/w7c_composed.jl OUTDIR SEEDLIST(comma)
ENV["BF_WORLD_ONLY"] = "1"
using Serialization
const OUT = ARGS[1]
const SEEDS = parse.(Int, split(ARGS[2], ","))
include(joinpath(ENV["REPO"], "sim/battery/long_horizon.jl"))
const ARMS = ((:entity, 0.0, "entity"), (:both, 0.0, "both0"), (:both, CALIBRATED.view_σ, "bothN"))
for seed in SEEDS, (scr, σa, nm) in ARMS
    f = joinpath(OUT, "$(nm)_$(seed).jls")
    isfile(f) && continue
    w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60, g_screen = scr, g_view_σ = CALIBRATED.view_σ, admin_view_σ = σa)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp = tr.success
    r = (seed = seed, screen = nm, floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, worst_drop = sp.worst_drop, peak_u = sp.peak_u)
    tmp = f * ".tmp.$(getpid())"; serialize(tmp, r); mv(tmp, f; force = true)
    println("done $nm $seed"); flush(stdout)
end
