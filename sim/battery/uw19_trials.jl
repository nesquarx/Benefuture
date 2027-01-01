# UW17 trials in the living world (8.277, P133): `:bf` with acts no model covers arriving, trials funded by the commons against
# only proposers who can pay. Settings frozen and predictions fixed in COORDINATION ("UW17 trials, living") before the run.
# Usage: julia -t 4 --project=sim sim/battery/uw19_trials.jl 3901:3932 sim/battery/results/uw19_trials.csv
include(joinpath(@__DIR__, "pop_gates.jl"))

# Arms: `self` only proposers who can pay try theirs, `commons` trials funded by the commons, `flood` the same while one
# proposer adds five acts with nothing in them every month.
function uw19_reading(seed, arm)
    w = world(seed; arm = :bf, stress = :stressed, steps = 120, decisions = 60, uncovered = true, trials = arm != :self, flood = arm == :flood ? 5 : 0)
    e = run_coupled(w.econ, w.gov; seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified).econ_trace
    x, z = e.uncovered, e.pop.levels[end]
    good = [a for a in x.acts if a.worth > 0.05]
    (arrived = length(x.acts), worth_doing = length(good), worth_used = count(a -> a.used, good), used = count(a -> a.used, x.acts),
     useless_used = count(a -> a.used && a.worth <= 0, x.acts), good = x.good, known = x.known, harmed_trials = x.harmed_trials, harmed_use = x.harmed_use,
     trial_months = x.trial_months, commons = x.commons, self = x.self, most = x.most, insured = e.insured, commons_in = sum(e.costs) + sum(e.lane_costs),
     floor_u = z.floor_u, median_u = z.median_u, floor_h = z.floor_h, median_h = z.median_h, acts = acts_done(e))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    lo, hi = parse.(Int, split(ARGS[1], ":"))
    jobs = [(t, s) for s in lo:hi for t in (:self, :commons, :flood)]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        rows[i] = uw19_reading(jobs[i][2], jobs[i][1])
        println("done ", jobs[i]); flush(stdout)
    end
    open(ARGS[2], "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        foreach((j, r) -> println(io, j[1], ",", j[2], ",", join(values(r), ",")), jobs, rows)
    end
end
