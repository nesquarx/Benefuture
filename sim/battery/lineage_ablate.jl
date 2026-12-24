# SG8 (8.214) ablation of the S2 miss (added after 58 of 60 seeds at 10 years, before running it).
#   julia --project=sim sim/battery/lineage_ablate.jl --abl-worker=K/2 --cap=60        then --abl-analyse
# The miss: with the harm moved, distance weighting (D) is no better than whole records (W), nor than a cold id (K), and D holds out as few beings as K while W holds out more.
# Hypothesis: the inherited group names the old trait, so inheriting it protects nobody, whatever the weight; where the inherited group is still the right one, the weight matters, and a weight of one half
# loses the group. Test: the same change of 0.5 of the parts with the harm staying on its trait (U whole records, V distance weight). Predictions: U equivalent to keeping the id (L) within 10% (P0.6);
# V harms more than U at z = 3 (P0.6). If U is not, the hypothesis fails.
include(joinpath(@__DIR__, "lineage.jl"))
const ABL = (:U, :V)
abl_params(c) = ln_params(:D; variant_retrait = false, lineage_weight = c == :U ? :whole : :distance)
abl_path(k) = joinpath(LE_STATE, "lineage_abl_w$(k).csv")
function abl_load()
    rows = Dict{Tuple{Int,Symbol},Vector{Float64}}()
    for k in 1:4
        p = abl_path(k); isfile(p) || continue
        for l in eachline(p); c = split(l, ","); length(c) == 6 && (rows[(parse(Int, c[1]), Symbol(c[2]))] = parse.(Float64, c[3:6])); end
    end
    rows
end
if any(a -> startswith(a, "--abl-worker="), ARGS)
    k, of = parse.(Int, split(split(first(filter(a -> startswith(a, "--abl-worker="), ARGS)), "=")[2], "/"))
    done = keys(abl_load())
    open(abl_path(k), "a") do io
        for s in k:of:60, c in ABL
            (s, c) in done && continue
            tr = le_run(s, :bf, abl_params(c); steps = 120, decisions = 120)
            r = le_row(tr, 0.0); ac = tr.econ_trace.learned.actors
            println(io, join([s, c, (@sprintf("%.17g", Float64(x)) for x in (mean(get(ac, a, zeros(6))[5] for a in LN_MAKERS), r.held, r.executed, r.floor_u))...], ",")); flush(io)
        end
    end
elseif "--abl-analyse" in ARGS
    rows = abl_load(); main = ln_load(10)
    seeds = [s for s in 1:60 if all(haskey(rows, (s, c)) for c in ABL) && haskey(main, (s, :L))]
    n = length(seeds); li = findfirst(==(:loss), LN_COLS)
    col(c) = [c in ABL ? rows[(s, c)][1] : main[(s, c)][li] for s in seeds]
    keep = abs(mean(col(:L)))
    println("ablation, $n paired seeds, 10 years; held-out beings U ", mean(rows[(s, :U)][2] for s in seeds), " V ", mean(rows[(s, :V)][2] for s in seeds))
    for (a, b) in ((:U, :L), (:V, :L), (:V, :U))
        d = col(a) .- col(b); eq = equivalent(d; margin = 0.10 * keep, z = 3.0)
        @printf("  %s - %s loss %.3f se %.3f ci [%.3f, %.3f] more harm at z=3 %s equivalent within 10%% (%.2f) %s\n", a, b, mean(d), std(d) / sqrt(n), eq.lo, eq.hi,
                paired_effect(d; z = 3.0, direction = :down).significant, 0.1 * keep, eq.equivalent)
    end
end
