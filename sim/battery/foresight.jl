# SG4 (8.208): how much the coupled world's harm and floor results depend on per-being foresight.
# Run workers:  julia --project=sim sim/battery/foresight.jl --worker=K/4 --cap=120      (K = 1..4; one process each, rows to sim/battery/state/foresight_wK.csv)
# Analyse:      julia --project=sim sim/battery/foresight.jl --analyse [--dev]
#
# DESIGN (committed before the first measuring run, 2026-12-22; predictions are the SG4 row of COORDINATION.md, not reworded):
#  World: the shortest standard horizon of sim/battery/long_horizon.jl, the 10-year coupled world (120 steps, epoch 24, 120 governance decisions), stressed, arms `:bf` and `:status_quo`,
#         built by `world(seed; arm, stress = :stressed, steps = 120, decisions = 120)`, only `foresight` changed (1, 0, and 0.5 as a dose check). Run through `run_coupled(...; continuous = true)`.
#  Seeds: measuring seeds 1..cap, in order, paired (every arm and foresight on the same seed); development seeds 9001..9008 (timing, sanity, identity), never measuring.
#  Metrics (`tr.success`): floor_u (floor of understanding), floor_h, median_u, median_h, worst_drop (harm's peak: the deepest single-being drop), peak_u. Also per run: plans chosen by G
#         (`length(econ_trace.chosen_step)`), plans executed (`exec_step`), executed plans whose true value was negative (`neg_exec`) and the summed true loss of them (`neg_mass`), to rule out
#         degenerate explanations (G choosing nothing or everything).
#  Predictions (paired differences, foresight 0 minus 1, per arm; the :bf arm is primary):
#   P1 default identical: explicit foresight 1 equals the unchanged world, bit for bit (structural: development seeds here, tools/determinism/results/m1_t1.json for the probe traces).
#   P2 worst_drop deeper at z = 3 (direction :up). Smallest effect that matters: 0.30 (about a tenth of the foresight-1 level, 3.2).
#   P3 floor_u lower at z = 3 (direction :down). Smallest effect that matters: 2.0 (about 4% of the foresight-1 level, 55).
#   P4 median_u equivalent within 2% of its foresight-1 mean (margin = 0.02 x that mean), by equivalence (z = 2), never by non-significance.
#   P5 :bf ahead of :status_quo on floor_u at z = 3 with foresight 0 in both arms (paired :bf0 - :sq0, direction :up; smallest effect 2.0).
#  Seed rule: seeds are added in order until each of P2, P3, P5 has a standard error (t-inflated) at most a quarter of its smallest effect, and P4 at most a quarter of its margin (power of about
#         0.84 at the smallest effect), or the cap of 120 seeds is spent; the count and the resolution reached are reported. Floor at 12 seeds.
#  Dose check: foresight 0.5 reported against 1 and 0 on the same metrics (no prediction, a monotonic-dose look).
#  Misses and surprises: an ablation that identifies the cause is run before any is called unexplained (foresight applied to the choice only, to the scoring only).
#  ABLATION (added 2026-12-22 after the stressed readings, before running it): P2 missed in the stressed world (harm's peak there is 13.5, an order above what one plan can do, so the stress
#         events may set it). Prediction: in the `:unstressed` world (`--stress=unstressed`, seeds 1..60, same arms) the worst_drop level is far lower (under half of the stressed 13.5, P0.7) and foresight 0
#         deepens it by at least 0.30 at z = 3 in the :bf arm (P0.55). A deeper peak there with none in the stressed world says the stress events, not the choices, set the stressed peak.
#  ABLATION 2 (added after the unstressed readings, before running it): the unstressed prediction on the level held (worst_drop 4.2 against 13.5) but not on the effect (+0.16 +- 0.17 in :bf, 0 in
#         :status_quo, in a level identical across arms to the third decimal). Hypothesis: the peak is set by the hazard and side-effect hits (`p_hazard` 0.10, `p_side` 0.02), which no choice touches.
#         `--nohazard` sets both to 0 (with `--stress=unstressed`, seeds 1..40): worst_drop falls below 2.5 (P0.6) and foresight 0 then deepens it by at least 0.30 at z = 3 in :bf (P0.5).
#  Only distributional claims are portable across platforms (floating point moves single seeds), and all of these are.
ENV["BF_WORLD_ONLY"] = "1"
include(joinpath(@__DIR__, "long_horizon.jl"))
using Printf, Statistics

const FS_ARMS = (:bf, :status_quo)
const FS_LEVELS = (1.0, 0.0, 0.5)
const FS_COLS = (:floor_u, :floor_h, :median_u, :median_h, :peak_u, :worst_drop, :chosen, :executed, :neg_exec, :neg_mass)
const FS_STATE = joinpath(@__DIR__, "state")
const FS_STRESS = let i = findfirst(a -> startswith(a, "--stress="), ARGS); i === nothing ? :stressed : Symbol(split(ARGS[i], "=")[2]) end
const FS_NOHAZ = "--nohazard" in ARGS
const FS_TAG = (FS_STRESS == :stressed ? "" : "_$(FS_STRESS)") * (FS_NOHAZ ? "_nohazard" : "")

with_foresight(econ, f) = M3cParams((get(FS_NOHAZ ? Dict{Symbol,Any}(:foresight => Float64(f), :p_hazard => 0.0, :p_side => 0.0) : Dict{Symbol,Any}(:foresight => Float64(f)), n, getfield(econ, n)) for n in fieldnames(M3cParams))...)

function fs_run(seed::Integer, arm::Symbol, f::Real; steps::Integer = 120, epoch::Integer = 24, decisions::Integer = 120, plain::Bool = false)
    w = world(seed; pop = false, arm = arm, stress = FS_STRESS, steps = steps, decisions = decisions)
    econ = plain ? w.econ : with_foresight(w.econ, f)
    run_coupled(econ, w.gov; seed = seed, epoch = epoch, coupled = true, m5_decisions = decisions, continuous = true, unified = w.unified)
end

function fs_row(tr)
    sp, et = tr.success, tr.econ_trace
    neg = [v for v in et.exec_true if v < 0]
    (floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, peak_u = sp.peak_u, worst_drop = sp.worst_drop,
     chosen = length(et.chosen_step), executed = length(et.exec_step), neg_exec = length(neg), neg_mass = -sum(neg; init = 0.0))
end

function fs_worker(k::Int, of::Int, cap::Int; seeds = nothing)
    mkpath(FS_STATE)
    mine = seeds === nothing ? collect(k:of:cap) : seeds
    path = joinpath(FS_STATE, "foresight$(FS_TAG)_w$(k).csv")
    pt = progress_tracker(joinpath(FS_STATE, "foresight$(FS_TAG)_w$(k).progress"), "SG4 foresight worker $k", length(mine); interval = 300.0)
    open(path, "a") do io
        for (i, s) in enumerate(mine)
            for arm in FS_ARMS, f in FS_LEVELS
                r = fs_row(fs_run(s, arm, f))
                println(io, join([s, arm, f, (@sprintf("%.17g", getfield(r, c)) for c in FS_COLS)...], ","))
            end
            flush(io)
            progress_tick!(pt, i, "seed $s done")
        end
    end
end

function fs_load(; dev::Bool = false)
    rows = Dict{Tuple{Int,Symbol,Float64},Vector{Float64}}()
    for k in 1:8
        p = joinpath(FS_STATE, "foresight$(FS_TAG)_w$(k).csv")
        isfile(p) || continue
        for l in eachline(p)
            c = split(l, ",")
            length(c) == 3 + length(FS_COLS) || continue
            s = parse(Int, c[1]); (s >= 9000) == dev || continue
            rows[(s, Symbol(c[2]), parse(Float64, c[3]))] = parse.(Float64, c[4:end])
        end
    end
    rows
end

col(rows, seeds, arm, f, c) = [rows[(s, arm, f)][findfirst(==(c), FS_COLS)] for s in seeds]
tinf(n) = BenefutureSim.t_inflation(n - 1)

function fs_analyse(; dev::Bool = false)
    rows = fs_load(; dev)
    all_s = sort(unique(k[1] for k in keys(rows)))
    done = [s for s in all_s if all(haskey(rows, (s, a, f)) for a in FS_ARMS for f in FS_LEVELS)]
    # the in-order complete prefix
    seeds = Int[]; for s in done; (isempty(seeds) ? s == (dev ? 9001 : 1) : s == seeds[end] + 1) || break; push!(seeds, s); end
    n = length(seeds); n >= 3 || (println("only $n complete seeds"); return)
    out = IOBuffer()
    println(out, "seeds: $n (", first(seeds), "..", last(seeds), "), 10-year coupled world, $(FS_STRESS)$(FS_NOHAZ ? " no hazards" : ""), 120 steps")
    function d(arm, c, fa, fb) col(rows, seeds, arm, fa, c) .- col(rows, seeds, arm, fb, c) end
    mean_se(x) = (mean(x), std(x) / sqrt(length(x)))
    println(out, "\nmeans per arm (foresight 1 / 0.5 / 0):")
    for arm in FS_ARMS, c in FS_COLS
        ms = [mean(col(rows, seeds, arm, f, c)) for f in (1.0, 0.5, 0.0)]
        println(out, @sprintf("  %-11s %-10s %10.3f %10.3f %10.3f", arm, c, ms...))
    end
    println(out, "\npaired differences, foresight 0 minus 1 (mean, se, n, z-effect read):")
    for arm in FS_ARMS, c in FS_COLS
        x = d(arm, c, 0.0, 1.0); m, se = mean_se(x)
        println(out, @sprintf("  %-11s %-10s %10.3f  se %8.3f  t-inflated se %8.3f", arm, c, m, se, se * tinf(n)))
    end
    println(out, "\npaired differences, foresight 0.5 minus 1 (dose check):")
    for arm in FS_ARMS, c in (:floor_u, :median_u, :worst_drop, :chosen)
        x = d(arm, c, 0.5, 1.0); m, se = mean_se(x)
        println(out, @sprintf("  %-11s %-10s %10.3f  se %8.3f", arm, c, m, se))
    end
    println(out, "\nverdicts:")
    for arm in FS_ARMS
        p2 = paired_effect(d(arm, :worst_drop, 0.0, 1.0); z = 3.0, direction = :up)
        p3 = paired_effect(d(arm, :floor_u, 0.0, 1.0); z = 3.0, direction = :down)
        mu1 = mean(col(rows, seeds, arm, 1.0, :median_u))
        p4 = equivalent(d(arm, :median_u, 0.0, 1.0); margin = 0.02 * mu1, z = 2.0)
        println(out, @sprintf("  %-11s P2 worst_drop deeper: mean %.3f se %.3f significant(z=3) %s | P3 floor_u lower: mean %.3f se %.3f significant %s | P4 median_u: mean %.3f ci [%.3f, %.3f] margin %.3f equivalent %s",
                arm, p2.mean, p2.se, p2.significant, p3.mean, p3.se, p3.significant, p4.mean, p4.lo, p4.hi, 0.02 * mu1, p4.equivalent))
    end
    d5 = col(rows, seeds, :bf, 0.0, :floor_u) .- col(rows, seeds, :status_quo, 0.0, :floor_u)
    p5 = paired_effect(d5; z = 3.0, direction = :up)
    d5b = col(rows, seeds, :bf, 1.0, :floor_u) .- col(rows, seeds, :status_quo, 1.0, :floor_u)
    println(out, @sprintf("  P5 bf - sq floor_u at foresight 0: mean %.3f se %.3f significant(z=3) %s   (at foresight 1: mean %.3f se %.3f)", p5.mean, p5.se, p5.significant, mean(d5b), std(d5b) / sqrt(n)))
    # resolution reached against the seed rule
    res = [("P2 bf", std(d(:bf, :worst_drop, 0.0, 1.0)) / sqrt(n) * tinf(n), 0.30 / 4), ("P3 bf", std(d(:bf, :floor_u, 0.0, 1.0)) / sqrt(n) * tinf(n), 2.0 / 4),
           ("P5", std(d5) / sqrt(n) * tinf(n), 2.0 / 4), ("P4 bf", std(d(:bf, :median_u, 0.0, 1.0)) / sqrt(n) * tinf(n), 0.02 * mean(col(rows, seeds, :bf, 1.0, :median_u)) / 4)]
    println(out, "\nresolution (t-inflated se against the quarter-of-effect target):")
    for (nm, se, tol) in res; println(out, @sprintf("  %-6s se %.3f target %.3f %s", nm, se, tol, se <= tol ? "reached" : "not reached")); end
    print(String(take!(out)))
end

if any(a -> startswith(a, "--worker="), ARGS)
    spec = split(split(first(filter(a -> startswith(a, "--worker="), ARGS)), "=")[2], "/")
    cap = let i = findfirst(a -> startswith(a, "--cap="), ARGS); i === nothing ? 120 : parse(Int, split(ARGS[i], "=")[2]) end
    dev = "--dev" in ARGS
    fs_worker(parse(Int, spec[1]), parse(Int, spec[2]), cap; seeds = dev ? collect(9000 .+ (parse(Int, spec[1]):parse(Int, spec[2]):8)) : nothing)
elseif "--analyse" in ARGS
    fs_analyse(; dev = "--dev" in ARGS)
elseif "--identity" in ARGS
    for s in (9001, 9002), arm in FS_ARMS
        a = fs_run(s, arm, 1.0; plain = true); b = fs_run(s, arm, 1.0)
        same = fs_row(a) == fs_row(b) && a.econ_trace.exec_true == b.econ_trace.exec_true && a.econ_trace.floor_u == b.econ_trace.floor_u && a.econ_trace.balance == b.econ_trace.balance
        println("identity seed $s $arm: ", same)
    end
end
