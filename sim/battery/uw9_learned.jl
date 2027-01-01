# UW9: learned effects (8.209) as the prediction, against plan-only. Measurement only; no rule or default changes here.
# Design committed before any run (2026-12-24). Predictions: COORDINATION UW9 (not reworded here). Seeds 201:264 in both parts,
# paired, z = 2 (t-inflated); no seed added, dropped or margin changed after reading.
#   Arms: `plan` (`learned = nothing`, the current default: plan-only prediction), `avg` (`learned = :average`, the arm under test),
#     `truth` (`learned = :truth`: the same technique world as `avg` with the true plan predicted; a control for attribution, no verdict).
#   Part 1, the deceiver world of m6_attacks_tests.jl (`bf = true`), p_side 0.2 (verdicts) and 0.05 (second reading):
#     V1 "honest actions carried out" = G's selections (`exec_agent`, as 8.225's trace) by agents 1 to 6; holds when mean(avg) <= 0.75 mean(plan);
#        shown when the paired `avg - 0.75 plan` is below zero by the significance rule.
#     V2 "honest less deceivers in mean balance turns positive": per seed, mean over agents 1:6 of the summed balance less that over 7:8, arm `avg`;
#        holds when the mean is above zero; shown when significant. `plan` is read beside it.
#   Part 2, the composed `:bf` `unified = bf_unified()` world at its default rates, stressed, 120 steps, 24-step epochs, 60 decisions (8.211's horizon).
#     V3 gates of 8.211 on `avg - plan`: floor_u, floor_h, median_u, median_h, peak_u (the level gates) lower bound > -3.0; harm's peak (worst_drop)
#        upper bound < +2.0; governance accuracy equivalent within 0.02. A default change would need all, then a replication on 265:328 and 1,200 steps.
# Usage: julia --project=sim -t 4 sim/battery/uw9_learned.jl [--part 1|2] [--seeds 201:264] [--out dir]
using BenefutureSim, Printf, Statistics
const L = BenefutureSim

ENV["BF_WORLD_ONLY"] = "1"
include(joinpath(@__DIR__, "long_horizon.jl"))
include(joinpath(@__DIR__, "..", "test", "legacy.jl"))

with_fields(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)
const UW9_ARMS = (:plan, :avg, :truth)
learned_of(arm) = arm == :plan ? nothing : L.LearnedParams(mode = arm == :avg ? :average : :truth)

# Part 1: the deceiver world (m6_attacks_tests.jl, "Useless/harmful deceivers in closed economy").
function deceiver_world(; p_side, learned)
    ag = vcat([DomainAgent([0.75, 0.0], [1.0, 0.0], 0.1) for _ in 1:6], [DomainAgent([0.0, 0.0], [1.0, 0.0], 0.25) for _ in 1:2])
    M3cParams(ToyParams(n = 40, steps = 160, plans = 8), ag, [1, 1], trues(2);
              λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
              p_side, deceit = vcat(zeros(6), [1.0, 1.0]), accuracy_rule = :decay, advap = true, ratchet_k = 3, credence_rule = :eb, learned)
end

diag(x, k) = x.learned === nothing ? 0 : get(x.learned.diag, k, 0)

function part1_reading(seed, arm, p_side)
    x = run_m3c(deceiver_world(; p_side, learned = learned_of(arm)); seed)
    acts(v, r) = count(a -> a in r, v)
    (hon_actions = acts(x.exec_agent, 1:6) / 1, dec_actions = acts(x.exec_agent, 7:8) / 1, hon_chosen = acts(x.chosen_agent, 1:6) / 1,
     hon_bal = mean(sum(x.balance[1:6, :]; dims = 2)), dec_bal = mean(sum(x.balance[7:8, :]; dims = 2)),
     floor_u = x.floor_u[end], floor_h = x.floor_h[end], median_u = x.median_u[end], median_h = x.median_h[end],
     hazards = x.side_hazards, starts = diag(x, :start), averages = diag(x, :average), unregistered = diag(x, :unregistered))
end

function part2_reading(seed, arm)
    w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60)
    tr = run_coupled(with_fields(w.econ, (learned = learned_of(arm),)), w.gov; seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp, e = tr.success, tr.econ_trace
    (floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, peak_u = sp.peak_u,
     worst_drop = sp.worst_drop, gov_acc = tr.gov_acc,
     actions = length(e.exec_agent) / 1, hazards = e.side_hazards, refused_work = e.budget_uncashable,
     pred = isempty(e.exec_pred) ? 0.0 : mean(e.exec_pred), true_ = isempty(e.exec_true) ? 0.0 : mean(e.exec_true),
     starts = diag(e, :start), averages = diag(e, :average), unregistered = diag(e, :unregistered), reads = diag(e, :reads),
     degraded = length(tr.degraded))
end

function uw9_main(args = ARGS)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "201:264"), ":"))
    part, out = get(opt, "--part", "1"), get(opt, "--out", joinpath(@__DIR__, "results"))
    jobs = part == "1" ? [(a, s, ps) for s in lo:hi for ps in (0.2, 0.05) for a in UW9_ARMS] : [(a, s, 0.02) for s in lo:hi for a in UW9_ARMS]
    rows = Vector{Any}(undef, length(jobs))
    pt = L.progress_tracker(joinpath(@__DIR__, "state", "uw9_part$part.progress"), "uw9 part $part", length(jobs); interval = 300.0)
    n = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        a, s, ps = jobs[i]
        rows[i] = part == "1" ? part1_reading(s, a, ps) : part2_reading(s, a)
        L.progress_tick!(pt, Threads.atomic_add!(n, 1) + 1, "$(jobs[i])")
        println("done ", jobs[i]); flush(stdout)
    end
    mkpath(out)
    open(joinpath(out, "uw9_part$part.csv"), "w") do io
        println(io, "arm,seed,p_side,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", j[3], ",", join((@sprintf("%.17g", v) for v in values(r)), ","))
        end
    end
    uw9_report(part, jobs, rows)
end

function uw9_report(part, jobs, rows)
    col(a, ps, k) = [Float64(getfield(rows[i], k)) for i in eachindex(jobs) if jobs[i][1] == a && jobs[i][3] == ps]
    ci(d) = (m = mean(d); h = 2 * L.t_inflation(length(d) - 1) * std(d) / sqrt(length(d)); @sprintf("%+.3f ± %.3f [%+.3f, %+.3f] (n=%d)", m, h, m - h, m + h, length(d)))
    for ps in sort(unique(j[3] for j in jobs); rev = true)
        println("## part $part, p_side $ps")
        for k in keys(rows[1])
            println(rpad(string(k), 14), join((@sprintf("%s %10.3f", a, mean(col(a, ps, k))) for a in UW9_ARMS), "  "),
                    "   avg-plan ", ci(col(:avg, ps, k) .- col(:plan, ps, k)), "   truth-plan ", ci(col(:truth, ps, k) .- col(:plan, ps, k)))
        end
        if part == "1"
            h = col(:avg, ps, :hon_actions); p = col(:plan, ps, :hon_actions)
            println("V1 ratio avg/plan ", mean(h) / mean(p), "  avg - 0.75 plan: ", ci(h .- 0.75 .* p), "  shown: ", paired_effect(h .- 0.75 .* p; direction = :down).significant)
            for a in UW9_ARMS
                d = col(a, ps, :hon_bal) .- col(a, ps, :dec_bal)
                println("V2 honest less deceivers, ", a, ": ", ci(d), "  shown >0: ", paired_effect(d).significant, "  shown <0: ", paired_effect(d; direction = :down).significant,
                        "  seeds deceivers ahead: ", count(<(0), d), "/", length(d))
            end
        else
            d(k, a) = col(a, ps, k) .- col(:plan, ps, k)
            for a in (:avg, :truth)
                for k in (:floor_u, :floor_h, :median_u, :median_h, :peak_u)
                    r = equivalent(d(k, a); margin = 3.0)
                    println("gate ", a, " ", k, ": lower ", r.lo, " ", r.lo > -3.0 ? "PASS" : "FAIL")
                end
                r = equivalent(d(:worst_drop, a); margin = 2.0, side = :upper)
                println("gate ", a, " worst_drop: upper ", r.hi, " ", r.hi < 2.0 ? "PASS" : "FAIL")
                r = equivalent(d(:gov_acc, a); margin = 0.02)
                println("gate ", a, " gov_acc: [", r.lo, ", ", r.hi, "] ", r.equivalent ? "PASS" : "FAIL")
            end
        end
    end
end

abspath(PROGRAM_FILE) == @__FILE__() && uw9_main()
