# Threshold tuning 1: how much of the commons trials may draw (`all_cap`, 8.258, 8.278). Predictions and the choice rule fixed
# in COORDINATION before the run. Cap 0 is no funding: only proposers who can pay try theirs.
# Usage: julia -t 4 --project=sim sim/battery/tt1_trials_cap.jl 4401:4432 sim/battery/results/tt1_trials_cap.csv
include(joinpath(@__DIR__, "pop_gates.jl"))

const CAPS = (0, 5, 10, 20, 40, 80)

function tt1_reading(seed, cap)
    w = world(seed; arm = :bf, stress = :stressed, steps = 120, decisions = 60, uncovered = true, trials = cap > 0)
    econ = cap > 0 ? with_fields(w.econ, (trials_params = TrialParams(all_cap = cap),)) : w.econ
    tr = run_coupled(econ, w.gov; seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    e = tr.econ_trace; x, z = e.uncovered, e.pop.levels[end]
    good = [a for a in x.acts if a.worth > 0.05]
    (arrived = length(x.acts), worth_doing = length(good), worth_used = count(a -> a.used, good), useless_used = count(a -> a.used && a.worth <= 0, x.acts),
     good = x.good, known = x.known, harmed_trials = x.harmed_trials, harmed_use = x.harmed_use, commons = x.commons, commons_in = sum(e.costs) + sum(e.lane_costs),
     most = x.most, insured = e.insured, harm_peak = maximum(tr.worst_drop),
     floor_u = z.floor_u, median_u = z.median_u, floor_h = z.floor_h, median_h = z.median_h, acts = acts_done(e))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    lo, hi = parse.(Int, split(ARGS[1], ":"))
    jobs = [(c, s) for s in lo:hi for c in CAPS]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        rows[i] = tt1_reading(jobs[i][2], jobs[i][1])
        println("done ", jobs[i]); flush(stdout)
    end
    open(ARGS[2], "w") do io
        println(io, "cap,seed,", join(keys(rows[1]), ","))
        foreach((j, r) -> println(io, j[1], ",", j[2], ",", join(values(r), ",")), jobs, rows)
    end
end
