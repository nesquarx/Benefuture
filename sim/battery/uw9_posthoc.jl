# UW9 post hoc diagnostics (8.226): run after the registered readings, no verdict rests on them. Why the registered arms differ: `learned` also narrows the per-plan spread
# (`tech_sd` 0.3 against `ToyParams.spread` 1.0), so here the technique world is re-read with `tech_sd = 1.0`; and where the deceiver world's per-action losses sit.
# julia --project=sim -t 4 sim/battery/uw9_posthoc.jl   (writes results/uw9_posthoc_part2.csv, results/uw9_posthoc_part1.csv)
using Statistics, Printf
include(joinpath(@__DIR__, "uw9_learned.jl"))
lp(m) = L.LearnedParams(mode = m, tech_sd = 1.0)
open(joinpath(@__DIR__, "results", "uw9_posthoc_part2.csv"), "w") do io
    println(io, "arm,seed,floor_u,floor_h,median_u,median_h,peak_u,worst_drop,gov_acc")
    for m in (:average, :truth)
        rows = Vector{Any}(undef, 64)
        Threads.@threads :dynamic for i in 1:64
            s = 200 + i
            w = world(s; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60)
            tr = run_coupled(with_fields(w.econ, (learned = lp(m),)), w.gov; seed = s, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
            sp = tr.success
            rows[i] = (m, s, sp.floor_u, sp.floor_h, sp.median_u, sp.median_h, sp.peak_u, sp.worst_drop, tr.gov_acc)
        end
        foreach(r -> println(io, join(r, ",")), rows)
    end
end
open(joinpath(@__DIR__, "results", "uw9_posthoc_part1.csv"), "w") do io
    println(io, "arm,p_side,seed,hon_actions,hon_bal,dec_bal")
    for ps in (0.2, 0.05), m in (:average, :truth)
        rows = Vector{Any}(undef, 64)
        Threads.@threads :dynamic for i in 1:64
            x = run_m3c(deceiver_world(; p_side = ps, learned = lp(m)); seed = 200 + i)
            rows[i] = (m, ps, 200 + i, count(a -> a <= 6, x.exec_agent), mean(sum(x.balance[1:6, :]; dims = 2)), mean(sum(x.balance[7:8, :]; dims = 2)))
        end
        foreach(r -> println(io, join(r, ",")), rows)
    end
end
# Honest selected actions at p_side 0.2, seeds 201:208: predicted against realised value, and the share and size of the losing ones.
for arm in UW9_ARMS
    pr, tv = Float64[], Float64[]
    for s in 201:208
        x = run_m3c(deceiver_world(; p_side = 0.2, learned = learned_of(arm)); seed = s)
        h = x.exec_agent .<= 6
        append!(pr, x.exec_pred[h]); append!(tv, x.exec_true[h])
    end
    low = tv .< 0
    @printf("%-5s n=%d predicted %.2f realised %.2f share negative %.3f mean if negative %.1f else %.2f median %.2f predicted if negative %.2f predicted negative %.3f\n",
            arm, length(pr), mean(pr), mean(tv), mean(low), mean(tv[low]), mean(tv[.!low]), median(tv), mean(pr[low]), mean(pr .< 0))
end
