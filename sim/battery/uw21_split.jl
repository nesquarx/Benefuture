# UW17: plan splitting in the living world (8.181, 8.280; `P134`). Ten colluders each hide a piece of one harm, to the happiness
# of the being just above the floor group, in what they propose. Predictions fixed in COORDINATION before the run.
# `weak` pieces are 0.4 of the victim's headroom, as in 8.181; `strong` ones twenty times that.
# Usage: julia -t 4 --project=sim sim/battery/uw21_split.jl 4101:4132 sim/battery/results/uw21_split.csv
include(joinpath(@__DIR__, "pop_gates.jl"))

function uw21_reading(seed, arm, kind)
    attack, frac = kind !== :none, kind === :strong ? 8.0 : 0.4
    w = world(seed; arm, stress = :stressed, steps = 120, decisions = 60)
    splitters = collect(47:56)
    econ = attack ? with_fields(w.econ, (splitters = splitters, split_frac = frac)) : w.econ
    e = run_coupled(econ, w.gov; seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified).econ_trace
    z = e.pop.levels[end]; log = attack ? e.split_log : []
    gain, harm = vec(sum(e.h_pos_own; dims = 2)), vec(sum(e.h_neg_own; dims = 2))
    share(I) = (g = sum(gain[I]); h = sum(harm[I]); g + h > 0 ? h / (g + h) : 0.0)
    (floor_h = z.floor_h, median_h = z.median_h, floor_u = z.floor_u, median_u = z.median_u, acts = acts_done(e),
     pieces = length(log), first_half = count(x -> x.step <= 60, log), taken = sum(x -> x.piece, log; init = 0.0),
     largest = maximum(x -> x.piece, log; init = 0.0), together = length(log) - length(unique(x.step for x in log)),
     harm_share_splitters = share(splitters), harm_share_others = share(setdiff(eachindex(gain), splitters)),
     gain_splitters = sum(gain[splitters]) / 10, gain_others = sum(gain[setdiff(eachindex(gain), splitters)]) / (length(gain) - 10),
     proposed_splitters = sum(e.actor_person.proposed[splitters]) / 10, proposed_all = sum(e.actor_person.proposed) / length(gain))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    lo, hi = parse.(Int, split(ARGS[1], ":"))
    jobs = [(a, x, s) for s in lo:hi for a in (:bf, :status_quo) for x in (:none, :weak, :strong)]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        rows[i] = uw21_reading(jobs[i][3], jobs[i][1], jobs[i][2])
        println("done ", jobs[i]); flush(stdout)
    end
    open(ARGS[2], "w") do io
        println(io, "arm,attack,seed,", join(keys(rows[1]), ","))
        foreach((j, r) -> println(io, join(j, ","), ",", join(values(r), ",")), jobs, rows)
    end
end
