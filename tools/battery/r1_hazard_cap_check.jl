# R1 (8.194, 8.193 [R] item 1): Measure pre-fix vs post-fix hazard_debits (seeds 1:36) and
# composed :bf equivalence (seeds 1:24) after capping per-being log-normal scatter at `sz * p.hazard_cap`.
# Usage:
#   julia -t 1 --project=sim tools/battery/r1_hazard_cap_check.jl pre /tmp/r1_pre.jls
#   julia -t 1 --project=sim tools/battery/r1_hazard_cap_check.jl post /tmp/r1_pre.jls

using BenefutureSim, Statistics, Printf, Serialization

const BF_WORLD_PATH = normpath(joinpath(@__DIR__, "..", "..", "sim", "battery", "long_horizon.jl"))
lh_mod = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Core.eval(lh_mod, :(using BenefutureSim, Statistics, Random, Printf, Dates))
    Base.include(lh_mod, BF_WORLD_PATH)
end

const SEEDS = 1:36
const METRICS = (:floor_u, :floor_h, :median_u, :median_h, :worst_drop)
const MARGINS = (floor_u = 2.0, floor_h = 2.0, median_u = 2.0, median_h = 2.0, worst_drop = 1.0)

function run_seed(seed::Int)
    w = Base.invokelatest(lh_mod.world, seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp = tr.success; et = tr.econ_trace
    (
        seed = seed,
        hazard_debits = et.hazard_debits,
        hazard_penalties = et.hazard_penalties,
        floor_u = sp.floor_u, floor_h = sp.floor_h,
        median_u = sp.median_u, median_h = sp.median_h,
        worst_drop = sp.worst_drop,
    )
end

mode = length(ARGS) >= 1 ? ARGS[1] : "pre"
cache_path = length(ARGS) >= 2 ? ARGS[2] : "/tmp/r1_pre.jls"

rs = [run_seed(s) for s in SEEDS]
hd = [r.hazard_debits for r in rs]
@printf("[%s] hazard_debits (seeds 1:36): seed8=%.2f, median=%.2f, p90=%.2f, max=%.2f (seed %d)\n",
        mode, rs[8].hazard_debits, median(hd), quantile(hd, 0.9), maximum(hd), argmax(hd))

if mode == "pre"
    serialize(cache_path, rs)
    println("Saved pre-fix baseline to $cache_path")
elseif mode == "post"
    pre = deserialize(cache_path)
    pre_hd = [r.hazard_debits for r in pre]
    @printf("[pre ] hazard_debits (seeds 1:36): seed8=%.2f, median=%.2f, p90=%.2f, max=%.2f (seed %d)\n",
            pre[8].hazard_debits, median(pre_hd), quantile(pre_hd, 0.9), maximum(pre_hd), argmax(pre_hd))
    println("\n=== R1 Composed :bf Paired Comparison (post minus pre, seeds 1:24) ===")
    for m in METRICS
        d = [getfield(rs[s], m) - getfield(pre[s], m) for s in 1:24]
        eq = equivalent(d; margin = MARGINS[m], z = 2.0)
        pe = paired_effect(d; z = 2.0)
        @printf("  %-10s | mean %+6.3f se %5.3f | CI [%+6.3f, %+6.3f] | eq(±%.1f): %-5s | n_nz=%d/24\n",
                String(m), eq.mean, pe.se, eq.lo, eq.hi, MARGINS[m], string(eq.equivalent), count(!=(0.0), d))
    end
end
