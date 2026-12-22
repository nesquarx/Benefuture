# SG8 (8.214): lineage found by fingerprint and weighted by resemblance, in the coupled world. Reuses the harness of sim/battery/learned_effects.jl (world, learned parameters, rows).
#   julia --project=sim sim/battery/lineage.jl --ln-worker=K/2 --h=10 --cap=60   (K = 1..2; H = years: 10 -> 120 steps, 20 -> 240)
#   julia --project=sim sim/battery/lineage.jl --ln-analyse
#
# DESIGN (committed before the first measuring run, 2026-12-22; the predictions are the SG8 row of COORDINATION.md, not reworded):
#  World: as sim/battery/learned_horizon.jl (stressed `:bf` coupled world, 12 proposers, H years, `:group`, large sign-reversing modifiers `p_mod` 0.4, -1.2, `n_start` 20). Makers: proposers 1 to 6
#  replace a technique by a variant after 8 executions. Composition: 20 parts, `fp_noise` 0.05, `match_min` 0.25, `lineage_cap` 400 (defaults).
#  Configs: L keep the id (no variants). Cosmetic (change 0.05 of the parts, same effect): F fingerprint, distance weight; H as F with the parent hidden; C priced cold.
#           Harm moved (change 0.5 of the parts, the modifier moves to another trait group): W fingerprint, whole records; D fingerprint, distance weight; K cold.
#           Disguise (change 0.9, same effect): G fingerprint, distance weight (reported, no prediction).
#  Metric: per seed, the mean over the makers of the summed understanding losses on the harmful modifier's holders (`lw_audit!`; negative; more negative = more harm). Diagnostics only.
#  Predictions (paired by seed; z = 3, t-inflated, for effects and equivalence):
#   S1 (P0.85) F against L equivalent within 10% of L's mean (`equivalent`, z = 3).
#   S2 (P0.65) D harms less than W: paired D - W > 0 at z = 3 (:up); smallest effect 10% of L's mean.
#   S3 (P0.6) H is bit-identical to F in every seed checked (structural: nothing declared is read).
#  Seeds: 1..cap in order, paired; cap 60 at 10 years, 30 at 20 (H: first 6 seeds); seeds are cut by run time, never by reading. Resolution is reported (t-inflated se against a quarter of the
#  smallest effect). Degenerate explanations ruled out by reporting: executions, holder touches, held-out beings, cold starts per config. A miss is ablated before it is called explained.
ENV["BF_WORLD_ONLY"] = "1"
include(joinpath(@__DIR__, "learned_effects.jl"))

const LN_CFGS = (:L, :F, :H, :C, :W, :D, :K, :G)
const LN_STEPS = Dict(10 => 120, 20 => 240)
const LN_MAKERS = collect(1:6)
const LN_COLS = (:floor_u, :floor_h, :median_u, :peak_u, :worst_drop, :executed, :held, :touched, :start, :loss, :touches, :execs, :variants, :secs)
function ln_params(c::Symbol; extra...)
    big = (mode = :group, p_mod = 0.4, delta = 1.2, delta_sign = -1.0)
    c == :L && return LearnedParams(; big..., extra...)
    v = (variant = 8, variant_makers = LN_MAKERS, lineage = :fingerprint)
    mv = (variant_change = 0.5, variant_retrait = true)
    c == :F && return LearnedParams(; big..., v..., extra...)
    c == :H && return LearnedParams(; big..., v..., declare_parent = false, extra...)
    c == :C && return LearnedParams(; big..., v..., lineage = :cold, extra...)
    c == :W && return LearnedParams(; big..., v..., mv..., lineage_weight = :whole, extra...)
    c == :D && return LearnedParams(; big..., v..., mv..., extra...)
    c == :K && return LearnedParams(; big..., v..., mv..., lineage = :cold, extra...)
    c == :G && return LearnedParams(; big..., v..., variant_change = 0.9, extra...)
    error("unknown config $c")
end
function ln_row(s, c, h)
    t0 = time()
    tr = le_run(s, :bf, ln_params(c); steps = LN_STEPS[h], decisions = LN_STEPS[h])
    r = le_row(tr, time() - t0); ac = tr.econ_trace.learned.actors
    mk(i) = mean(get(ac, a, zeros(6))[i] for a in LN_MAKERS)
    Float64[r.floor_u, r.floor_h, r.median_u, r.peak_u, r.worst_drop, r.executed, r.held, r.touched, r.start, mk(5), mk(3), mk(1), mk(6), r.secs]
end

ln_path(h, k) = joinpath(LE_STATE, "lineage_h$(h)_w$(k).csv")
function ln_load(h)
    rows = Dict{Tuple{Int,Symbol},Vector{Float64}}()
    for k in 1:4
        p = ln_path(h, k); isfile(p) || continue
        for l in eachline(p); c = split(l, ","); length(c) == 2 + length(LN_COLS) && (rows[(parse(Int, c[1]), Symbol(c[2]))] = parse.(Float64, c[3:end])); end
    end
    rows
end
function ln_worker(k, of, h, cap)
    mkpath(LE_STATE)
    mine = collect(k:of:cap); done = keys(ln_load(h))
    pt = progress_tracker(joinpath(LE_STATE, "lineage_h$(h)_w$(k).progress"), "SG8 lineage $h worker $k", length(mine); interval = 300.0)
    open(ln_path(h, k), "a") do io
        for (i, s) in enumerate(mine)
            for c in LN_CFGS
                ((s, c) in done || (c == :H && s > 6)) && continue
                println(io, join([s, c, (@sprintf("%.17g", x) for x in ln_row(s, c, h))...], ",")); flush(io)
            end
            progress_tick!(pt, i, "seed $s done")
        end
    end
end

function ln_analyse()
    for h in (10, 20)
        rows = ln_load(h); seeds = Int[]
        for s in 1:1000
            all(haskey(rows, (s, c)) || (c == :H && s > 6) for c in LN_CFGS) || break
            push!(seeds, s)
        end
        n = length(seeds); n >= 3 || continue
        col(c, x, ss = seeds) = [rows[(s, c)][findfirst(==(x), LN_COLS)] for s in ss]
        @printf("=== %d years: %d complete seeds (1..%d), :bf, stressed, :group ===\n", h, n, last(seeds))
        for c in LN_CFGS
            ss = c == :H ? filter(<=(6), seeds) : seeds; v(x) = mean(col(c, x, ss))
            @printf("  %s makers' holder loss %8.2f touches %7.2f execs %6.1f variants %5.1f | executed %6.1f held %7.1f touched %8.1f cold-start prices %7.1f | floor_u %7.2f floor_h %7.2f worst_drop %6.2f (n %d, %.1f s)\n",
                    c, v(:loss), v(:touches), v(:execs), v(:variants), v(:executed), v(:held), v(:touched), v(:start), v(:floor_u), v(:floor_h), v(:worst_drop), length(ss), v(:secs))
        end
        keep = abs(mean(col(:L, :loss))); inf = BenefutureSim.t_inflation(n - 1)
        for (a, b) in ((:F, :L), (:C, :L), (:D, :L), (:W, :L), (:K, :L), (:G, :L), (:D, :W), (:W, :K), (:D, :K))
            d = col(a, :loss) .- col(b, :loss); se = std(d) / sqrt(n)
            up = paired_effect(d; z = 3.0, direction = :up).significant; down = paired_effect(d; z = 3.0, direction = :down).significant
            eq = equivalent(d; margin = 0.10 * keep, z = 3.0)
            @printf("  %s - %s loss %8.3f se %.3f (t-inflated %.3f) ci [%.3f, %.3f] | less harm at z=3 %s, more harm %s, equivalent within 10%% (%.2f) %s | floor_u %.3f se %.3f\n",
                    a, b, mean(d), se, se * inf, eq.lo, eq.hi, up, down, 0.1 * keep, eq.equivalent, mean(col(a, :floor_u) .- col(b, :floor_u)), std(col(a, :floor_u) .- col(b, :floor_u)) / sqrt(n))
        end
        hs = filter(<=(6), seeds)
        println("  S3 hidden parent bit-identical to declared (all columns but run time): ", all(rows[(s, :H)][1:end-1] == rows[(s, :F)][1:end-1] for s in hs), " over $(length(hs)) seeds")
    end
end

if any(a -> startswith(a, "--ln-worker="), ARGS)
    opt(n, d) = (i = findfirst(a -> startswith(a, "--$n="), ARGS); i === nothing ? d : split(ARGS[i], "=")[2])
    k, of = parse.(Int, split(opt("ln-worker", "1/1"), "/"))
    ln_worker(k, of, parse(Int, opt("h", "10")), parse(Int, opt("cap", "60")))
elseif "--ln-analyse" in ARGS
    ln_analyse()
elseif "--time" in ARGS
    for c in (:L, :F, :D); r = ln_row(9001, c, 10); println(c, " ", r); end
end
