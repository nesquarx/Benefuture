# Threshold tuning 2, cause: does a longer horizon help by itself, or through resource prices cut without limit while interim
# StandCoin work stalls (`ra_rate`, 8.71)? Each horizon with the cut and without it.
# Usage: julia -t 4 --project=sim sim/battery/tt2_horizon.jl 4601:4616 sim/battery/results/tt2_horizon.csv [any third word: the cut only as it is] [horizons]
include(joinpath(@__DIR__, "tt2_screen.jl"))

function tt2_horizon_reading(seed, h, rate)
    w = world(seed; arm = :bf, stress = :stressed, steps = 120, decisions = 60)
    tr = run_coupled(with_fields(tt2_econ(w.econ, :horizon, h), (ra_rate = rate,)), w.gov; seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    e = tr.econ_trace; z = e.pop.levels[end]; per = e.costs ./ max.(1, e.touched)
    (floor_u = z.floor_u, median_u = z.median_u, floor_h = z.floor_h, median_h = z.median_h, acts = acts_done(e), own = length(e.costs), paid = sum(e.costs),
     lowest_price = minimum(per), price = mean(per), in_debt = count(<(0), e.balance), balances = sum(e.balance), withheld = sum(e.ra_withheld))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    lo, hi = parse.(Int, split(ARGS[1], ":"))
    jobs = [(h, r, s) for s in lo:hi for h in (length(ARGS) > 3 ? parse.(Int, split(ARGS[4], ",")) : (120, 240, 480)) for r in (length(ARGS) > 2 ? (0.2,) : (0.2, 0.0))]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        rows[i] = tt2_horizon_reading(jobs[i][3], jobs[i][1], jobs[i][2])
    end
    open(ARGS[2], "w") do io
        println(io, "horizon,ra_rate,seed,", join(keys(rows[1]), ","))
        foreach((j, r) -> println(io, join(j, ","), ",", join(values(r), ",")), jobs, rows)
    end
end
