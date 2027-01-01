# W12 + W6n (8.190, 8.191): composed :bf world, paired seeds taken by precision (`seeds_until_stable`), not a fixed count.
# Arms on the same seeds:
#   tiers   :  base (no tiers) vs privacy tiers on (thresholds [0.9, 0.97], noise [0.3, 0.15, 0])
#   newborn :  open entry with 4 entrant slots, full vote at entry vs newborn base vote (minimum 0.1, maturity 40)
# Equivalence margins stated before measuring (8.190): floors and medians 2.0, worst drop 1.0 (z = 2, equivalence interval of the paired difference).
# usage: REPO=<worktree> julia -t 1 --project=sim tools/battery/w12_composed.jl OUTDIR [MAXSEEDS=24] [tiers|newborn]
# Results are cached per (arm, seed) so the run resumes after an interruption; the analysis is tools/battery/w12_composed_analyse.jl.
ENV["BF_WORLD_ONLY"] = "1"
using Serialization
const OUT = ARGS[1]
const MAXS = length(ARGS) >= 2 ? parse(Int, ARGS[2]) : 24
include(joinpath(ENV["REPO"], "sim/battery/long_horizon.jl"))
mkpath(OUT)
const METRICS = (:floor_u, :floor_h, :median_u, :median_h, :worst_drop)
const MARGIN = (floor_u = 2.0, floor_h = 2.0, median_u = 2.0, median_h = 2.0, worst_drop = 1.0)
const ARMS = (("tiers_base", (; tiers = false)), ("tiers_on", (; tiers = true)),
              ("newborn_base", (; entrants = 4, newborn = false)), ("newborn_on", (; entrants = 4, newborn = true)))
function reading(name, kw, seed)
    f = joinpath(OUT, "$(name)_$(seed).jls")
    isfile(f) && return deserialize(f)
    w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60, kw...)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp = tr.success; et = tr.econ_trace
    r = (seed = seed, arm = name, floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, worst_drop = sp.worst_drop, peak_u = sp.peak_u,
         entries = hasproperty(et, :entries) ? Float64(et.entries) : 0.0,
         tier_reader_err = hasproperty(et, :tier_reader_err) ? et.tier_reader_err : Float64[],
         tier_reads = hasproperty(et, :tier_reads) ? et.tier_reads : Int[],
         access_tier_final = hasproperty(et, :access_tier_final) ? et.access_tier_final : Int[])
    tmp = f * ".tmp.$(getpid())"; serialize(tmp, r); mv(tmp, f; force = true)
    println("done $name $seed"); flush(stdout)
    r
end
# Pair by precision: add seeds until every metric's paired-difference standard error (t-inflated) is within a quarter of its margin, up to MAXS.
for (base, on) in (("tiers_base", "tiers_on"), ("newborn_base", "newborn_on"))
    length(ARGS) >= 3 && !startswith(base, ARGS[3]) && continue   # optional third argument: "tiers" or "newborn" runs one pair
    kb, ko = Dict(ARMS)[base], Dict(ARMS)[on]
    ds = Dict(m => Float64[] for m in METRICS)
    for seed in 1:MAXS
        b, o = reading(base, kb, seed), reading(on, ko, seed)
        for m in METRICS; push!(ds[m], getfield(o, m) - getfield(b, m)); end
        seed >= 8 || continue
        all(m -> std(ds[m]) / sqrt(seed) * BenefutureSim.t_inflation(seed - 1) <= MARGIN[m] / 4, METRICS) && (println("stable at $seed seeds ($base vs $on)"); break)
    end
end
