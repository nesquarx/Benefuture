# UW10 (8.227): records predict a distribution (`learned = :distribution`), against true plans at equal plan spread 1.0 and against plan-only.
# Design committed before any run (2026-12-24). Predictions: COORDINATION UW10 (not reworded here). Seeds 301:364, paired, z = 2 (t-inflated);
# no seed added, dropped or margin changed after reading. Every learned-world arm has plan spread `tech_sd` 1.0 (the default world's).
#   Arms: `plan` (`learned = nothing`), `truth` (the technique world, true plan predicted), `avg` (the recorded mean; context, no verdict),
#     `dist` (the arm under test).
#   Part 1, deceiver world (as UW10), p_side 0.2 and 0.05. "Honest actions" = G's selections by agents 1 to 6; "honest loss-making actions" =
#     those whose realised (true) value is below zero. V2a at 0.2: mean(dist) <= 0.75 mean(truth) loss-making, shown when `dist - 0.75 truth` is
#     below zero by the significance rule. V2b at 0.05: mean(dist) > 0.9 mean(truth) honest actions, shown when `dist - 0.9 truth` is above zero.
#   Part 2, composed `:bf` `unified` world (as UW10: default rates, stressed, 120 steps). V1: peak_u of `dist - truth`, lower bound > -3.0.
#     V3: every level gate of 8.211 (floor_u, floor_h, median_u, median_h, peak_u) on `dist - plan`, lower bound > -3.0; harm's peak upper
#     bound < +2.0 and governance accuracy within 0.02 read beside them. A default change would need all of V1 to V3 and the 8.211 gates, then a replication and 1,200 steps.
# Usage: julia --project=sim -t 4 sim/battery/uw10_dist.jl [--part 1|2] [--seeds 301:364] [--out dir]
using BenefutureSim, Printf, Statistics
const L = BenefutureSim

ENV["BF_WORLD_ONLY"] = "1"
include(joinpath(@__DIR__, "long_horizon.jl"))
include(joinpath(@__DIR__, "..", "test", "legacy.jl"))

with_fields(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)
const UW10_ARMS = (:plan, :truth, :avg, :dist)
learned_of(arm) = arm == :plan ? nothing : L.LearnedParams(mode = arm == :avg ? :average : arm == :dist ? :distribution : :truth, tech_sd = 1.0)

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
    (hon_actions = acts(x.exec_agent, 1:6) / 1, hon_loss = count((x.exec_agent .<= 6) .& (x.exec_true .< 0)) / 1, dec_actions = acts(x.exec_agent, 7:8) / 1, hon_chosen = acts(x.chosen_agent, 1:6) / 1,
     hon_bal = mean(sum(x.balance[1:6, :]; dims = 2)), dec_bal = mean(sum(x.balance[7:8, :]; dims = 2)),
     floor_u = x.floor_u[end], floor_h = x.floor_h[end], median_u = x.median_u[end], median_h = x.median_h[end],
     hazards = x.side_hazards, starts = diag(x, :start), averages = diag(x, :average), distributions = diag(x, :distribution), dropped = diag(x, :dropped), unregistered = diag(x, :unregistered))
end

function part2_reading(seed, arm)
    w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60)
    tr = run_coupled(with_fields(w.econ, (learned = learned_of(arm),)), w.gov; seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp, e = tr.success, tr.econ_trace
    (floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, peak_u = sp.peak_u,
     worst_drop = sp.worst_drop, gov_acc = tr.gov_acc,
     actions = length(e.exec_agent) / 1, hazards = e.side_hazards, refused_work = e.budget_uncashable,
     pred = isempty(e.exec_pred) ? 0.0 : mean(e.exec_pred), true_ = isempty(e.exec_true) ? 0.0 : mean(e.exec_true),
     starts = diag(e, :start), averages = diag(e, :average), distributions = diag(e, :distribution), dropped = diag(e, :dropped), unregistered = diag(e, :unregistered), reads = diag(e, :reads),
     degraded = length(tr.degraded))
end

function uw10_main(args = ARGS)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "301:364"), ":"))
    part, out = get(opt, "--part", "1"), get(opt, "--out", joinpath(@__DIR__, "results"))
    jobs = part == "1" ? [(a, s, ps) for s in lo:hi for ps in (0.2, 0.05) for a in UW10_ARMS] : [(a, s, 0.02) for s in lo:hi for a in UW10_ARMS]
    rows = Vector{Any}(undef, length(jobs))
    pt = L.progress_tracker(joinpath(@__DIR__, "state", "uw10_part$part.progress"), "uw10 part $part", length(jobs); interval = 300.0)
    n = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        a, s, ps = jobs[i]
        rows[i] = part == "1" ? part1_reading(s, a, ps) : part2_reading(s, a)
        L.progress_tick!(pt, Threads.atomic_add!(n, 1) + 1, "$(jobs[i])")
        println("done ", jobs[i]); flush(stdout)
    end
    mkpath(out)
    open(joinpath(out, "uw10_part$part.csv"), "w") do io
        println(io, "arm,seed,p_side,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", j[3], ",", join((@sprintf("%.17g", v) for v in values(r)), ","))
        end
    end
    uw10_report(part, jobs, rows)
end

function uw10_report(part, jobs, rows)
    col(a, ps, k) = [Float64(getfield(rows[i], k)) for i in eachindex(jobs) if jobs[i][1] == a && jobs[i][3] == ps]
    ci(d) = (m = mean(d); h = 2 * L.t_inflation(length(d) - 1) * std(d) / sqrt(length(d)); @sprintf("%+.3f ± %.3f [%+.3f, %+.3f] (n=%d)", m, h, m - h, m + h, length(d)))
    for ps in sort(unique(j[3] for j in jobs); rev = true)
        println("## part $part, p_side $ps")
        for k in keys(rows[1])
            println(rpad(string(k), 14), join((@sprintf("%s %10.3f", a, mean(col(a, ps, k))) for a in UW10_ARMS), "  "),
                    "   dist-truth ", ci(col(:dist, ps, k) .- col(:truth, ps, k)), "   dist-plan ", ci(col(:dist, ps, k) .- col(:plan, ps, k)), "   avg-truth ", ci(col(:avg, ps, k) .- col(:truth, ps, k)))
        end
        if part == "1"
            if ps == 0.2
                d = col(:dist, ps, :hon_loss); t = col(:truth, ps, :hon_loss)
                println("V2a loss-making honest actions dist/truth ", mean(d) / mean(t), "  dist - 0.75 truth: ", ci(d .- 0.75 .* t), "  shown: ", paired_effect(d .- 0.75 .* t; direction = :down).significant)
            else
                d = col(:dist, ps, :hon_actions); t = col(:truth, ps, :hon_actions)
                println("V2b honest actions dist/truth ", mean(d) / mean(t), "  dist - 0.9 truth: ", ci(d .- 0.9 .* t), "  shown: ", paired_effect(d .- 0.9 .* t).significant)
            end
            for a in UW10_ARMS
                println("honest less deceivers, ", a, ": ", ci(col(a, ps, :hon_bal) .- col(a, ps, :dec_bal)))
            end
        else
            for (a, b) in ((:dist, :truth), (:dist, :plan), (:avg, :truth), (:truth, :plan))
                d(k) = col(a, ps, k) .- col(b, ps, k)
                for k in (:floor_u, :floor_h, :median_u, :median_h, :peak_u)
                    r = equivalent(d(k); margin = 3.0)
                    println("gate ", a, "-", b, " ", k, ": ", ci(d(k)), " lower ", r.lo, " ", r.lo > -3.0 ? "PASS" : "FAIL")
                end
                r = equivalent(d(:worst_drop); margin = 2.0, side = :upper)
                println("gate ", a, "-", b, " worst_drop: upper ", r.hi, " ", r.hi < 2.0 ? "PASS" : "FAIL")
                r = equivalent(d(:gov_acc); margin = 0.02)
                println("gate ", a, "-", b, " gov_acc: [", r.lo, ", ", r.hi, "] ", r.equivalent ? "PASS" : "FAIL")
            end
        end
    end
end

abspath(PROGRAM_FILE) == @__FILE__() && uw10_main()
