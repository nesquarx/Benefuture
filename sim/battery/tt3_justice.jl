# Threshold tuning 3 (8.285): when a case reaches a panel, in the living world under every attack at once (the overlay of
# `uw17_step7_attack_suite.jl`). Predictions and the choice rule fixed in COORDINATION before the run.
# Usage: julia -t 4 --project=sim sim/battery/tt3_justice.jl 4701:4732 sim/battery/results/tt3_justice.csv
include(joinpath(@__DIR__, "uw17_step7_attack_suite.jl"))

const CASE_ARMS = [(3, false), (2, false), (1, false), (3, true), (2, true), (1, true)]

function tt3_run(seed, case_min, across; steps = 120, decisions = 60)
    w = world(seed; arm = :bf, stress = :stressed, steps, decisions)
    econ = uw17_s7_with(w.econ, (; uw17_s7_attack_overlay(length(w.econ.agents))..., case_min = case_min, case_across = across))
    run_coupled(econ, w.gov; seed, epoch = 24, coupled = true, m5_decisions = decisions, continuous = true, unified = w.unified)
end

function tt3_reading(seed, case_min, across)
    tr = tt3_run(seed, case_min, across); e = tr.econ_trace; z = e.pop.levels[end]; L = e.restraint_log
    (cases = e.restraint_cases, convicted = count(x -> x.convicted, L), barred = count(x -> x.stands, L), no_deed = count(x -> x.stands && x.record == 0, L),
     false_bar = count(x -> x.stands && !x.guilty, L), stops = length(e.restraint_stops), deeds = sum(e.deed_crimes), most = maximum(e.deed_crimes),
     repeat_doers = count(>=(2), e.deed_crimes), offshore_harm = e.offshore_harm, acts = acts_done(e), harm_peak = maximum(tr.worst_drop),
     floor_u = z.floor_u, median_u = z.median_u, floor_h = z.floor_h, median_h = z.median_h)
end

if abspath(PROGRAM_FILE) == @__FILE__()
    lo, hi = parse.(Int, split(ARGS[1], ":"))
    jobs = [(m, x, s) for s in lo:hi for (m, x) in CASE_ARMS]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        rows[i] = tt3_reading(jobs[i][3], jobs[i][1], jobs[i][2])
    end
    open(ARGS[2], "w") do io
        println(io, "case_min,across,seed,", join(keys(rows[1]), ","))
        foreach((j, r) -> println(io, join(j, ","), ",", join(values(r), ",")), jobs, rows)
    end
end
