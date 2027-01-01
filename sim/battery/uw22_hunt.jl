# UW17: a ring that hunts one person in the living world (8.281; `P134`). Ten colluders hide pieces of 10 points in what they
# propose, all against the same being. Predictions fixed in COORDINATION before the run. The world without the attack is the
# same one with empty pieces, so the same person is read in both.
# Usage: julia -t 4 --project=sim sim/battery/uw22_hunt.jl 4201:4232 sim/battery/results/uw22_hunt.csv
include(joinpath(@__DIR__, "pop_gates.jl"))

function uw22_reading(seed, arm, points; victim = 60)
    w = world(seed; arm, stress = :stressed, steps = 120, decisions = 60)
    econ = with_fields(w.econ, (splitters = collect(47:56), split_frac = 0.0, split_hunt = victim, split_points = Float64(points)))
    e = run_coupled(econ, w.gov; seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified).econ_trace
    z = e.pop.levels[end]; h = e.hunted_h; log = e.split_log
    half(x, a, b) = (y = x[a:min(b, length(x))]; isempty(y) ? NaN : mean(y))
    (months = length(h), victim_mean = mean(h), victim_lowest = minimum(h), victim_first = half(h, 1, 60), victim_last = half(h, 61, 120),
     pieces = length(log), pieces_last = count(x -> x.step > 60, log), floor_h = z.floor_h, median_h = z.median_h, floor_u = z.floor_u,
     proposed = sum(e.actor_person.proposed[47:56]) / 10, acts = acts_done(e))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    lo, hi = parse.(Int, split(ARGS[1], ":"))
    jobs = [(a, x, s) for s in lo:hi for a in (:bf, :status_quo) for x in (0, 10)]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        rows[i] = uw22_reading(jobs[i][3], jobs[i][1], jobs[i][2])
        println("done ", jobs[i]); flush(stdout)
    end
    open(ARGS[2], "w") do io
        println(io, "arm,points,seed,", join(keys(rows[1]), ","))
        foreach((j, r) -> println(io, join(j, ","), ",", join(values(r), ",")), jobs, rows)
    end
end
