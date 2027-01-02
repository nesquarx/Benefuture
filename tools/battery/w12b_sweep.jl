# W12b (8.192): Sweep of privacy access-tier thresholds (`tier_thresholds`) and release noise (`tier_σ`)
# on composed `:bf` (`120` steps, `24` paired seeds `1:24`, margins `2.0` on floors/medians and `1.0` on `worst_drop`).
# Usage: julia --project=sim tools/battery/w12b_sweep.jl

using BenefutureSim, Statistics, Printf

const BF_WORLD_PATH = normpath(joinpath(@__DIR__, "..", "..", "sim", "battery", "long_horizon.jl"))
lh_mod = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Core.eval(lh_mod, :(using BenefutureSim, Statistics, Random, Printf, Dates))
    Base.include(lh_mod, BF_WORLD_PATH)
end

const SEEDS = 1:24
const METRICS = (:floor_u, :floor_h, :median_u, :median_h, :worst_drop)
const MARGINS = (floor_u = 2.0, floor_h = 2.0, median_u = 2.0, median_h = 2.0, worst_drop = 1.0)
const ARMS = [
    ("base",         Float64[],     Float64[]),
    ("th_90_97_s30", [0.90, 0.97],  [0.30, 0.15, 0.0]),
    ("th_75_90_s30", [0.75, 0.90],  [0.30, 0.15, 0.0]),
    ("th_60_80_s30", [0.60, 0.80],  [0.30, 0.15, 0.0]),
    ("th_75_90_s20", [0.75, 0.90],  [0.20, 0.10, 0.0]),
    ("th_60_80_s20", [0.60, 0.80],  [0.20, 0.10, 0.0]),
    ("th_60_80_s50", [0.60, 0.80],  [0.50, 0.25, 0.0]),
]

function run_arm(seed::Int, th::Vector{Float64}, sig::Vector{Float64})
    w = Base.invokelatest(lh_mod.world, seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60, tiers = false)
    econ = if isempty(sig)
        w.econ
    else
        e0 = w.econ
        ov = Dict{Symbol,Any}(:tier_thresholds => th, :tier_σ => sig)
        M3cParams((get(ov, f, getfield(e0, f)) for f in fieldnames(M3cParams))...)
    end
    tr = run_coupled(econ, w.gov; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp = tr.success
    et = tr.econ_trace
    @assert all(isfinite, (sp.floor_u, sp.floor_h, sp.median_u, sp.median_h, sp.worst_drop))
    (
        seed = seed,
        floor_u = sp.floor_u, floor_h = sp.floor_h,
        median_u = sp.median_u, median_h = sp.median_h,
        worst_drop = sp.worst_drop,
        tier_reader_err = et.tier_reader_err,
        tier_reads = et.tier_reads,
        access_tier_final = et.access_tier_final,
    )
end

results = Dict{String,Vector{Any}}()
for (name, th, sig) in ARMS
    @info "Running W12b arm" arm = name th = th sig = sig
    results[name] = [run_arm(s, th, sig) for s in SEEDS]
end

base = results["base"]
println("\n=== W12b Privacy Access-Tier Sweep (composed :bf, 120 steps, n = 24, paired vs base) ===")
for (name, th, sig) in ARMS
    name == "base" && continue
    rs = results[name]
    println("\n--- $name (thresholds=$th, sigma=$sig) ---")
    all_eq = true
    for m in METRICS
        d = [getfield(r, m) - getfield(b, m) for (r, b) in zip(rs, base)]
        eq = equivalent(d; margin = MARGINS[m], z = 2.0)
        pe = paired_effect(d; z = 2.0, direction = :down)
        all_eq &= eq.equivalent
        @printf("  %-10s | mean %+6.3f se %5.3f | CI [%+6.3f, %+6.3f] | eq(±%.1f): %-5s | down_sig: %s\n",
                String(m), eq.mean, pe.se, eq.lo, eq.hi, MARGINS[m], string(eq.equivalent), string(pe.significant))
    end
    t_all = vcat((r.access_tier_final for r in rs)...)
    counts = [count(==(t), t_all) for t in 1:3]
    out_pct = 100.0 * (1.0 - counts[1] / length(t_all))
    dec_t1_slots = sum(count(==(1), r.access_tier_final[end-1:end]) for r in rs)
    dec_t1_both_seeds = count(r -> all(==(1), r.access_tier_final[end-1:end]), rs)
    dec_t1_any_seeds = count(r -> any(==(1), r.access_tier_final[end-1:end]), rs)
    r_err = mean(r.tier_reader_err for r in rs)
    r_cnt = sum(r.tier_reads for r in rs)
    @printf("  SUMMARY: all_5_equiv=%s | final_tiers=%s | out_of_t1=%.1f%% | deceit_t1_slots=%d/48 (%.1f%%) | deceit_t1_both=%d/24 | err=%s | reads=%s\n",
            string(all_eq), string(counts), out_pct, dec_t1_slots, 100.0 * dec_t1_slots / 48.0,
            dec_t1_both_seeds, string(round.(r_err; digits = 4)), string(r_cnt))
end
