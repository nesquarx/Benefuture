# UW18: is the living world fit to be the default of `:bf`? Gates, seeds and predictions fixed in COORDINATION before any run.
# Usage: julia -t 4 --project=sim sim/battery/uw18_gates.jl 3401:3464 sim/battery/results/uw18_gates.csv [steps]
include(joinpath(@__DIR__, "pop_gates.jl"))

function uw18_reading(seed, arm, steps)
    h = get(POP_HORIZONS, steps, (epoch = 25, decisions = steps))
    w = world(seed; arm, stress = :stressed, steps, decisions = h.decisions, pop = true)
    log = Any[]   # measurement only, read by no rule
    tr = run_coupled(with_fields(w.econ, (privilege_log = log,)), w.gov; seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true, unified = w.unified)
    e = tr.econ_trace
    a, z = e.pop.levels[1], e.pop.levels[end]
    acts = [count(s -> 12(y - 1) < s <= 12y, e.exec_step) for y in 1:steps÷12]
    grown(lo, hi) = (l = log[end]; x = l.true_u[l.alive .& (lo .<= l.years .< hi)]; isempty(x) ? NaN : mean(x))
    (sd = a.sd_u, young = grown(25, 35), old = grown(55, 65), (Symbol(k, :_, t) => getfield(l, k) for (t, l) in ((:start, a), (:end, z)) for k in (:floor_u, :median_u, :peak_u, :floor_h, :median_h))...,
     other_falls = count(f -> !(f.cause in (:death, :ageing, :forgetting)), e.peak_falls), headcount = e.pop.population_alive / w.econ.toy.n,
     harm_peak = maximum(tr.worst_drop), harm_peak_median = median(tr.worst_drop[2:end]),   # the deepest fall of one being in a month: worst, and in an ordinary month (L74)
     gov_acc = tr.gov_acc, acts = acts_done(e), acts_logged = length(e.exec_step), acts_least_year = minimum(acts), degraded = length(tr.degraded))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    lo, hi = parse.(Int, split(ARGS[1], ":")); steps = length(ARGS) > 2 ? parse(Int, ARGS[3]) : 120
    jobs = [(a, s) for s in lo:hi for a in (:bf, :status_quo)]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        rows[i] = uw18_reading(jobs[i][2], jobs[i][1], steps)
        println("done ", jobs[i]); flush(stdout)
    end
    open(ARGS[2], "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        foreach((j, r) -> println(io, j[1], ",", j[2], ",", join(values(r), ",")), jobs, rows)
    end
end
