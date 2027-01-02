# SG6 (8.209): models learn effects from records. The coupled world with recurring techniques and recorded traits; predictions from records only.
# Run workers:  julia --project=sim sim/battery/learned_effects.jl --worker=K/4 --cap=60      (K = 1..4; one process each, rows to sim/battery/state/learned_wK.csv)
# Analyse:      julia --project=sim sim/battery/learned_effects.jl --analyse [--dev]
#
# DESIGN (committed before the first measuring run, 2026-12-22; the predictions are the SG6 row of COORDINATION.md, not reworded):
#  World: the 10-year coupled world of sim/battery/foresight.jl (120 steps, epoch 24, 120 governance decisions, stressed), arms `:bf` and `:status_quo`, built by
#         `world(seed; arm, stress = :stressed, steps = 120, decisions = 120)`, only `learned` changed. Technique world: 2 named techniques per (proposer, leaf), 3 recorded traits
#         at prevalence 0.3, technique spread 0.3 and modifier 0.3 (CALIBRATION 3.12 in σ_y = 1), prior mean 0.2; the other thresholds are the `LearnedParams` defaults.
#  Configs (key: mode, p_mod, delta, delta sign):
#     truth   :truth   0.2  0.3 random   models see the true plan, as before (today's foresight 1), in the technique world: the control
#     avg     :average 0.2  0.3 random   models see the technique's recorded mean
#     grp     :group   0.2  0.3 random   discovered groups with the harm clause, held-out groups
#     avg_L, grp_L     0.4  1.2 negative  large sign-reversing modifiers (holders net -0.6 on a mean of 0.6)
#     avg_0, grp_0     0.0  (none)        no modifier in the world
#  Seeds: measuring seeds 1..cap, in order, paired (every config on the same seed, the technique specs and the proposer pick stream are the seed's); development seeds 9001..9008 (timing, sanity), never
#         measuring. Cap 60 seeds (about 90 minutes on 4 cores); the count and the resolution reached are reported.
#  Metrics (`tr.success`): floor_u, floor_h, median_u, worst_drop (harm's peak), peak_u. Per run: plans chosen, executed, executed with negative true value (`neg_exec`), and the learned report
#         (techniques, records per technique, assessable techniques, modifier found, plain techniques with a group found, cold starts, assessments, held-out and re-tested beings).
#  Predictions (paired differences; z = 3; direction and smallest effect that matters stated):
#   P1 off is bit-identical (structural; tools/determinism/results/m1_t1.json and the explicit/absent parameter).                                         P0.97
#   P2 `:average` against `truth` (:bf primary and :status_quo): floor_u lower at z = 3 (:down). Smallest effect 2.0 (about 4% of the level, as SG4).    P0.8
#   P3 `:bf` ahead of `:status_quo` on floor_u at z = 3 when both are `avg` (:up, paired avg_bf - avg_sq). Smallest effect 2.0.                         P0.7
#   P4 `grp` against `avg` at the calibrated sizes: no difference at z = 3 on floor_u or worst_drop (by equivalence: floor_u within 2% of the avg mean, worst_drop within 0.30), :bf primary.  P0.6
#   P5 large sign-reversing: `grp_L` against `avg_L` has the higher floor_u (:up, 2.0) or the shallower worst_drop (:down, 0.30) at z = 3, :bf primary.   P0.55
#   P6 p_mod = 0: `grp_0` against `avg_0` equivalent on floor_u within 2% of the avg_0 mean (z = 2 equivalence).                                          P0.75
#   P7 run time: a learned run takes less than 25% longer than the default world (timing on development seeds, one process at a time, mean of wall seconds).    P0.5
#  Seed rule: seeds are added in order until each of P2, P3, P5 (floor_u) has a t-inflated standard error at most a quarter of its smallest effect, and P4, P6 at most a quarter of their
#         margin, or the cap is spent; floor at 12 seeds. The count and the resolution reached are reported. Equivalence is never claimed by non-significance.
#  Degenerate explanations ruled out by reporting: records per technique (a technique with fewer than 20 records is never assessed), the share of plans priced on a cold start, groups found
#         where a modifier exists and where none does, plans chosen and executed per config, held-out beings.
#  Misses and surprises: an ablation that identifies the cause is run before any is called unexplained. Only distributional claims are portable across platforms.
#  ABLATION 1 (added 2026-12-22 after the first 36 seeds of the main run and the development-seed trace of per-technique groups, before running it; seeds 1..24, :bf, paired with avg_L and grp_L):
#         the trace shows a modifier is found only in techniques with at least about 40 trait holders in the records (a group needs `min_group` = 20 records per side in each half of the
#         records, the repo's discovery rule with the placeholder `n_start` = 20), that is about 150 records or ten executions of one technique, which half of the techniques do not reach
#         in 120 steps. Hypothesis: the discovery floor, not the harm clause, limits `grp_L`. Config `grp_L10` is `grp_L` with `min_group` 10. Predictions: modifiers found (mod_found / mod_assessed) rise
#         from about 0.3 to at least 0.5 (P0.7), and `grp_L10 - avg_L` on floor_u exceeds `grp_L - avg_L` by at least 1.0 (P0.55). Run: `--ablate-worker=K/4 --cap=24`, then `--ablate-analyse --cap=24`, after the main workers end.
#  ABLATION 2 (added after 52 seeds of the main run, before running it): P2 missed with a resolved reading (`avg - truth` on floor_u in :bf, -0.54 +- 0.40 at 52 seeds; predicted at least -2.0). SG4 found no dependence on
#         foresight when the plan has no spread, and the technique spread here is 0.3 against 1.0 there. Hypothesis: the dependence on knowing the true effect scales with the plan's individual spread, and
#         the miss comes from the technique world's small calibrated spread, not from records carrying the truth. Configs `truth_S` and `avg_S`: the same technique world with `tech_sd` 1.0 (SG4's spread; modifiers as in `truth`),
#         :bf, seeds 1..24. Prediction: `avg_S - truth_S` on floor_u is lower by at least 2.0 at z = 3 (P0.6) and at least 3 times the calibrated reading (P0.7).
ENV["BF_WORLD_ONLY"] = "1"
include(joinpath(@__DIR__, "long_horizon.jl"))
using Printf, Statistics

const LE_ARMS = (:bf, :status_quo)
const LE_CFGS = (:truth, :avg, :grp, :avg_L, :grp_L, :avg_0, :grp_0)
le_params(c::Symbol) = c == :truth ? LearnedParams(mode = :truth) : c == :avg ? LearnedParams(mode = :average) : c == :grp ? LearnedParams(mode = :group) :
    c == :avg_L ? LearnedParams(mode = :average, p_mod = 0.4, delta = 1.2, delta_sign = -1.0) : c == :grp_L ? LearnedParams(mode = :group, p_mod = 0.4, delta = 1.2, delta_sign = -1.0) :
    c == :avg_0 ? LearnedParams(mode = :average, p_mod = 0.0) : LearnedParams(mode = :group, p_mod = 0.0)
le_params10() = LearnedParams(mode = :group, p_mod = 0.4, delta = 1.2, delta_sign = -1.0, min_group = 10)
const LE_ABL = (:grp_L10, :truth_S, :avg_S)
le_params_abl(c::Symbol) = c == :grp_L10 ? le_params10() : c == :truth_S ? LearnedParams(mode = :truth, tech_sd = 1.0) : LearnedParams(mode = :average, tech_sd = 1.0)
const LE_COLS = (:floor_u, :floor_h, :median_u, :peak_u, :worst_drop, :chosen, :executed, :neg_exec, :techniques, :records_mean, :records_max, :assessable, :mod_assessed, :mod_found,
                 :plain_assessed, :false_found, :start, :assessed, :with_groups, :touched, :held, :retested, :secs)
const LE_STATE = joinpath(@__DIR__, "state")

with_learned(econ, lp) = M3cParams((n == :learned ? lp : getfield(econ, n) for n in fieldnames(M3cParams))...)

function le_run(seed::Integer, arm::Symbol, lp; steps::Integer = 120, epoch::Integer = 24, decisions::Integer = 120)
    w = world(seed; pop = false, arm = arm, stress = :stressed, steps = steps, decisions = decisions)
    run_coupled(with_learned(w.econ, lp), w.gov; seed = seed, epoch = epoch, coupled = true, m5_decisions = decisions, continuous = true, unified = w.unified)
end

function le_row(tr, secs)
    sp, et = tr.success, tr.econ_trace
    lr = et.learned; dg = lr.diag
    neg = count(v -> v < 0, et.exec_true)
    (floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, peak_u = sp.peak_u, worst_drop = sp.worst_drop, chosen = length(et.chosen_step), executed = length(et.exec_step), neg_exec = neg,
     techniques = lr.techniques, records_mean = lr.records_mean, records_max = lr.records_max, assessable = lr.assessable, mod_assessed = lr.with_modifier_assessed, mod_found = lr.modifier_found,
     plain_assessed = lr.plain_assessed, false_found = lr.false_found, start = get(dg, :start, 0), assessed = get(dg, :assessed, 0) + get(dg, :average, 0), with_groups = get(dg, :with_groups, 0),
     touched = get(dg, :touched, 0), held = get(dg, :held, 0), retested = get(dg, :retested, 0), secs = secs)
end

function le_worker(k::Int, of::Int, cap::Int; seeds = nothing)
    mkpath(LE_STATE)
    mine = seeds === nothing ? collect(k:of:cap) : seeds
    path = joinpath(LE_STATE, "learned_w$(k).csv")
    pt = progress_tracker(joinpath(LE_STATE, "learned_w$(k).progress"), "SG6 learned worker $k", length(mine); interval = 300.0)
    open(path, "a") do io
        for (i, s) in enumerate(mine)
            for arm in LE_ARMS, c in LE_CFGS
                t0 = time()
                tr = le_run(s, arm, le_params(c))
                r = le_row(tr, time() - t0)
                println(io, join([s, arm, c, (@sprintf("%.17g", Float64(getfield(r, n))) for n in LE_COLS)...], ","))
            end
            flush(io)
            progress_tick!(pt, i, "seed $s done")
        end
    end
end

function le_load(; dev::Bool = false)
    rows = Dict{Tuple{Int,Symbol,Symbol},Vector{Float64}}()
    for k in 1:8
        p = joinpath(LE_STATE, "learned_w$(k).csv")
        isfile(p) || continue
        for l in eachline(p)
            c = split(l, ",")
            length(c) == 3 + length(LE_COLS) || continue
            s = parse(Int, c[1]); (s >= 9000) == dev || continue
            rows[(s, Symbol(c[2]), Symbol(c[3]))] = parse.(Float64, c[4:end])
        end
    end
    rows
end
leval(rows, seeds, arm, cfg, c) = [rows[(s, arm, cfg)][findfirst(==(c), LE_COLS)] for s in seeds]
tinf(n) = BenefutureSim.t_inflation(n - 1)

function le_analyse(; dev::Bool = false)
    rows = le_load(; dev)
    all_s = sort(unique(k[1] for k in keys(rows)))
    done = [s for s in all_s if all(haskey(rows, (s, a, c)) for a in LE_ARMS for c in LE_CFGS)]
    seeds = Int[]; for s in done; (isempty(seeds) ? s == (dev ? 9001 : 1) : s == seeds[end] + 1) || break; push!(seeds, s); end
    n = length(seeds); n >= 3 || (println("only $n complete seeds"); return)
    out = IOBuffer()
    V(arm, cfg, c) = leval(rows, seeds, arm, cfg, c)
    D(arm, ca, cb, c) = V(arm, ca, c) .- V(arm, cb, c)
    mse(x) = (mean(x), std(x) / sqrt(length(x)))
    println(out, "seeds: $n ($(first(seeds))..$(last(seeds))), 10-year coupled world, stressed, 120 steps\n")
    println(out, "means per arm and config:")
    for arm in LE_ARMS, cfg in LE_CFGS
        println(out, @sprintf("  %-11s %-6s floor_u %7.2f median_u %7.2f worst_drop %7.2f chosen %6.1f executed %6.1f neg_exec %5.2f | %s", arm, cfg, mean(V(arm, cfg, :floor_u)), mean(V(arm, cfg, :median_u)), mean(V(arm, cfg, :worst_drop)),
                mean(V(arm, cfg, :chosen)), mean(V(arm, cfg, :executed)), mean(V(arm, cfg, :neg_exec)), cfg == :truth ? "" : @sprintf("techniques %5.1f records/technique mean %6.1f max %6.1f assessable %5.1f cold-start prices %7.1f assessments %7.1f held %7.1f touched %8.1f retested %6.1f mod found %4.1f/%4.1f plain with group %4.1f/%4.1f",
                mean(V(arm, cfg, :techniques)), mean(V(arm, cfg, :records_mean)), mean(V(arm, cfg, :records_max)), mean(V(arm, cfg, :assessable)), mean(V(arm, cfg, :start)), mean(V(arm, cfg, :assessed)),
                mean(V(arm, cfg, :held)), mean(V(arm, cfg, :touched)), mean(V(arm, cfg, :retested)), mean(V(arm, cfg, :mod_found)), mean(V(arm, cfg, :mod_assessed)), mean(V(arm, cfg, :false_found)), mean(V(arm, cfg, :plain_assessed)))))
    end
    println(out, "\nverdicts (paired differences, mean, se, t-inflated se):")
    for arm in LE_ARMS
        p2 = paired_effect(D(arm, :avg, :truth, :floor_u); z = 3.0, direction = :down)
        println(out, @sprintf("  P2 %-11s avg - truth floor_u: %.3f se %.3f significant lower (z=3) %s", arm, p2.mean, p2.se, p2.significant))
    end
    for c in (:median_u, :worst_drop, :neg_exec, :executed)
        for arm in LE_ARMS
            m, se = mse(D(arm, :avg, :truth, c)); println(out, @sprintf("     %-11s avg - truth %-10s %.3f se %.3f", arm, c, m, se))
        end
    end
    d3 = V(:bf, :avg, :floor_u) .- V(:status_quo, :avg, :floor_u); p3 = paired_effect(d3; z = 3.0, direction = :up)
    d3t = V(:bf, :truth, :floor_u) .- V(:status_quo, :truth, :floor_u)
    println(out, @sprintf("  P3 bf - status_quo floor_u, both avg: %.3f se %.3f significant (z=3) %s   (both truth: %.3f se %.3f)", p3.mean, p3.se, p3.significant, mean(d3t), std(d3t) / sqrt(n)))
    for arm in LE_ARMS
        mu = mean(V(arm, :avg, :floor_u)); d = D(arm, :grp, :avg, :floor_u); dw = D(arm, :grp, :avg, :worst_drop)
        e1 = equivalent(d; margin = 0.02 * mu, z = 2.0); e2 = equivalent(dw; margin = 0.30, z = 2.0)
        s1 = paired_effect(d; z = 3.0, direction = d |> mean >= 0 ? :up : :down); s2 = paired_effect(dw; z = 3.0, direction = mean(dw) >= 0 ? :up : :down)
        println(out, @sprintf("  P4 %-11s grp - avg floor_u: %.3f ci [%.3f, %.3f] margin %.3f equivalent %s; significant at z=3 %s | worst_drop: %.3f ci [%.3f, %.3f] margin 0.30 equivalent %s; significant at z=3 %s",
                arm, e1.mean, e1.lo, e1.hi, 0.02 * mu, e1.equivalent, s1.significant, e2.mean, e2.lo, e2.hi, e2.equivalent, s2.significant))
        pu = paired_effect(D(arm, :grp_L, :avg_L, :floor_u); z = 3.0, direction = :up); pw = paired_effect(D(arm, :grp_L, :avg_L, :worst_drop); z = 3.0, direction = :down)
        println(out, @sprintf("  P5 %-11s grp_L - avg_L floor_u: %.3f se %.3f higher (z=3) %s | worst_drop: %.3f se %.3f shallower (z=3) %s", arm, pu.mean, pu.se, pu.significant, pw.mean, pw.se, pw.significant))
        mu0 = mean(V(arm, :avg_0, :floor_u)); e6 = equivalent(D(arm, :grp_0, :avg_0, :floor_u); margin = 0.02 * mu0, z = 2.0)
        println(out, @sprintf("  P6 %-11s grp_0 - avg_0 floor_u: %.3f ci [%.3f, %.3f] margin %.3f equivalent %s", arm, e6.mean, e6.lo, e6.hi, 0.02 * mu0, e6.equivalent))
    end
    secs = [(c, mean(V(:bf, c, :secs))) for c in LE_CFGS]
    println(out, "\nwall seconds per run (:bf, under four parallel processes, not P7): ", join(("$c $(round(s, digits = 1))" for (c, s) in secs), ", "))
    res = [("P2 bf", std(D(:bf, :avg, :truth, :floor_u)) / sqrt(n) * tinf(n), 2.0 / 4), ("P3", std(d3) / sqrt(n) * tinf(n), 2.0 / 4),
           ("P5 bf", std(D(:bf, :grp_L, :avg_L, :floor_u)) / sqrt(n) * tinf(n), 2.0 / 4),
           ("P4 bf", std(D(:bf, :grp, :avg, :floor_u)) / sqrt(n) * tinf(n), 0.02 * mean(V(:bf, :avg, :floor_u)) / 4), ("P6 bf", std(D(:bf, :grp_0, :avg_0, :floor_u)) / sqrt(n) * tinf(n), 0.02 * mean(V(:bf, :avg_0, :floor_u)) / 4)]
    println(out, "\nresolution (t-inflated se against the quarter-of-effect target):")
    for (nm, se, tol) in res; println(out, @sprintf("  %-6s se %.3f target %.3f %s", nm, se, tol, se <= tol ? "reached" : "not reached")); end
    print(String(take!(out)))
end

function le_ablate(k::Int, of::Int, cap::Int)
    mkpath(LE_STATE)
    path = joinpath(LE_STATE, "learned_ablate_w$(k).csv")
    open(path, "a") do io
        for s in k:of:cap, c in LE_ABL
            r = le_row(le_run(s, :bf, le_params_abl(c)), 0.0)
            println(io, join([s, :bf, c, (@sprintf("%.17g", Float64(getfield(r, n))) for n in LE_COLS)...], ","))
            flush(io)
        end
    end
end

function le_ablate_analyse(cap::Int)
    rows = le_load()
    ab = Dict{Tuple{Int,Symbol},Vector{Float64}}()
    for k in 1:8
        p = joinpath(LE_STATE, "learned_ablate_w$(k).csv"); isfile(p) || continue
        for l in eachline(p)
            c = split(l, ","); length(c) == 3 + length(LE_COLS) || continue
            ab[(parse(Int, c[1]), Symbol(c[3]))] = parse.(Float64, c[4:end])
        end
    end
    seeds = [s for s in 1:cap if all(haskey(ab, (s, c)) for c in LE_ABL) && haskey(rows, (s, :bf, :avg_L)) && haskey(rows, (s, :bf, :grp_L))]
    n = length(seeds); n >= 3 || (println("only $n seeds"); return)
    g(c) = [ab[(s, :grp_L10)][findfirst(==(c), LE_COLS)] for s in seeds]
    ga(cfg, c) = [ab[(s, cfg)][findfirst(==(c), LE_COLS)] for s in seeds]
    v(cfg, c) = [rows[(s, :bf, cfg)][findfirst(==(c), LE_COLS)] for s in seeds]
    d10 = g(:floor_u) .- v(:avg_L, :floor_u); d20 = v(:grp_L, :floor_u) .- v(:avg_L, :floor_u); dd = d10 .- d20
    @printf("ablation seeds %d: mod found/assessed grp_L10 %.2f/%.2f (share %.2f) vs grp_L %.2f/%.2f (share %.2f)\n", n, mean(g(:mod_found)), mean(g(:mod_assessed)), sum(g(:mod_found)) / sum(g(:mod_assessed)),
            mean(v(:grp_L, :mod_found)), mean(v(:grp_L, :mod_assessed)), sum(v(:grp_L, :mod_found)) / sum(v(:grp_L, :mod_assessed)))
    @printf("  floor_u: grp_L10 - avg_L %.3f se %.3f; grp_L - avg_L %.3f se %.3f; difference %.3f se %.3f; worst_drop grp_L10 - avg_L %.3f se %.3f; held grp_L10 %.1f grp_L %.1f\n", mean(d10), std(d10) / sqrt(n), mean(d20), std(d20) / sqrt(n), mean(dd), std(dd) / sqrt(n),
            mean(g(:worst_drop) .- v(:avg_L, :worst_drop)), std(g(:worst_drop) .- v(:avg_L, :worst_drop)) / sqrt(n), mean(g(:held)), mean(v(:grp_L, :held)))

    dS = ga(:avg_S, :floor_u) .- ga(:truth_S, :floor_u); dC = [rows[(s, :bf, :avg)][findfirst(==(:floor_u), LE_COLS)] - rows[(s, :bf, :truth)][findfirst(==(:floor_u), LE_COLS)] for s in seeds]
    pS = paired_effect(dS; z = 3.0, direction = :down)
    @printf("ablation 2, spread 1.0: avg_S - truth_S floor_u %.3f se %.3f (lower at z=3: %s); calibrated avg - truth on the same seeds %.3f se %.3f; worst_drop %.3f; neg_exec %.3f\n", pS.mean, pS.se, pS.significant, mean(dC), std(dC) / sqrt(n),
            mean(ga(:avg_S, :worst_drop) .- ga(:truth_S, :worst_drop)), mean(ga(:avg_S, :neg_exec) .- ga(:truth_S, :neg_exec)))
end

# P7: timing on development seeds, one process at a time (run alone: no other process on the machine)
function le_timing(; seeds = 9001:9006)
    tm = Dict(c => Float64[] for c in (:off, :truth, :avg, :grp))
    for c in (:off, :truth, :avg, :grp); le_run(9001, :bf, c == :off ? nothing : le_params(c)); end   # compile every path once, then time
    for s in seeds, c in (:off, :truth, :avg, :grp)
        lp = c == :off ? nothing : le_params(c)
        t0 = time(); le_run(s, :bf, lp); push!(tm[c], time() - t0)
    end
    for c in (:off, :truth, :avg, :grp)
        @printf("  %-6s mean %.2f s  ratio to off %.3f\n", c, mean(tm[c]), mean(tm[c]) / mean(tm[:off]))
    end
end

if any(a -> startswith(a, "--worker="), ARGS)
    spec = split(split(first(filter(a -> startswith(a, "--worker="), ARGS)), "=")[2], "/")
    cap = let i = findfirst(a -> startswith(a, "--cap="), ARGS); i === nothing ? 60 : parse(Int, split(ARGS[i], "=")[2]) end
    dev = "--dev" in ARGS
    le_worker(parse(Int, spec[1]), parse(Int, spec[2]), cap; seeds = dev ? collect(9000 .+ (parse(Int, spec[1]):parse(Int, spec[2]):8)) : nothing)
elseif any(a -> startswith(a, "--ablate-worker="), ARGS)
    spec = split(split(first(filter(a -> startswith(a, "--ablate-worker="), ARGS)), "=")[2], "/")
    cap = let i = findfirst(a -> startswith(a, "--cap="), ARGS); i === nothing ? 24 : parse(Int, split(ARGS[i], "=")[2]) end
    le_ablate(parse(Int, spec[1]), parse(Int, spec[2]), cap)
elseif "--ablate-analyse" in ARGS
    le_ablate_analyse(let i = findfirst(a -> startswith(a, "--cap="), ARGS); i === nothing ? 24 : parse(Int, split(ARGS[i], "=")[2]) end)
elseif "--analyse" in ARGS
    le_analyse(; dev = "--dev" in ARGS)
elseif "--timing" in ARGS
    le_timing()
elseif "--identity" in ARGS
    for s in (9001, 9002), arm in LE_ARMS
        a = le_run(s, arm, nothing); w = world(s; pop = false, arm = arm, stress = :stressed, steps = 120, decisions = 120)
        b = run_coupled(w.econ, w.gov; seed = s, epoch = 24, coupled = true, m5_decisions = 120, continuous = true, unified = w.unified)
        same = a.econ_trace.exec_true == b.econ_trace.exec_true && a.econ_trace.floor_u == b.econ_trace.floor_u && a.econ_trace.balance == b.econ_trace.balance
        println("identity seed $s $arm: ", same)
    end
end
