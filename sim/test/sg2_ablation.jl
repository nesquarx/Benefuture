# SG2 ablation (BACKPROPAGATION 8.206): is the median loss of the per-group arm, and its worse harm when the harmed trait is hidden, caused
# by scoring "not shown" groups at zero? Same worlds and arms as sg2_measurements.jl; fresh seeds (1001 onward); paired.
#   julia --project=sim sim/test/sg2_ablation.jl <first seed> <last seed> <out.csv>     one shard
#   julia --project=sim sim/test/sg2_ablation.jl report <csv>...
# Arms: A population average; Bz not shown scored at zero (as built); Be at its estimate; Bw not given (re-test share only).
# Predictions, fixed before the first run (z = 3; smallest effects: harm's peak 0.6, floor 0.5, median 0.02):
#   a1 hetero: Be's median growth is above Bz's (P0.75); a2 hetero: Be's median is not lower than A's by more than 0.02 (P0.45);
#   a3 hetero: Be's harm peak is still shallower than A's (P0.7); a4 hidden trait: Be's harm peak is shallower than Bz's (P0.7);
#   a5 hidden trait: Be's harm peak is within 1.2 of A's (P0.55); a6 hetero: Bw's harm peak is shallower than Be's (P0.8), its median lower than Be's (P0.6).
# Added after the development seeds (9001 to 9004), before any measuring seed: there Be chose no harming intervention while one that helps
# everyone was in the pool, so the 'hard' pool drops the help-everyone interventions: a7 hard: Be's harm peak is shallower than A's (P0.6);
#   a8 hard, trait hidden: Be's harm peak is not deeper than A's by more than 1.2 (P0.6). Each arm's harming choices per run are counted.
using BenefutureSim, Printf
include(joinpath(@__DIR__, "sg2_worlds.jl"))
const ARMS = [("A", :A, :zero), ("Bz", :B, :zero), ("Be", :B, :estimate), ("Bw", :B, :withhold)]
const WORLDS = [("hetero", false, :hetero), ("hidden", true, :hetero), ("hard", false, :hard), ("hardhidden", true, :hard)]
g(r) = (maximum(r.tr.worst_drop), r.tr.floor_u[end] - r.tr.floor_u[1], r.tr.median_u[end] - r.tr.median_u[1], count(k -> k in (1, 2), r.chosen))
if ARGS[1] != "report"
    open(ARGS[3], "w") do io
        for s in parse(Int, ARGS[1]):parse(Int, ARGS[2]), (w, hide, p) in WORLDS, (n, a, u) in ARMS
            println(io, join((s, w, n, g(sg2_run(s, a; pool = sg2_pool(p), hide, unshown = u))...), ",")); flush(io)
        end
    end
else
    D = Dict{Tuple{String,String,Int},NTuple{4,Float64}}()
    for f in ARGS[2:end], l in eachline(f)
        x = split(l, ","); D[(x[2], x[3], parse(Int, x[1]))] = Tuple(parse.(Float64, x[4:7]))
    end
    seeds = sort(unique(k[3] for k in keys(D)))
    col(w, n, i) = [D[(w, n, s)][i] for s in seeds]
    m(x) = det_mean(x); se(x) = det_std(x) / sqrt(length(x))
    println(length(seeds), " seeds")
    for (w, _, _) in WORLDS, (i, q) in enumerate(("harm peak", "floor", "median", "harming"))
        @printf("%s %-9s %s\n", w, q, join([@sprintf("%s %.3f", n, m(col(w, n, i))) for (n, _, _) in ARMS], "  "))
        for (a, b) in (("Be", "Bz"), ("Be", "A"), ("Bw", "Be"), ("Bw", "A"))
            d = col(w, a, i) .- col(w, b, i); @printf("    %s-%s %+.3f se %.3f t %+.1f\n", a, b, m(d), se(d), m(d) / se(d))
        end
    end
end
