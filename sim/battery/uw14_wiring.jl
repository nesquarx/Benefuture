# UW14 stage 2 (8.234, 8.242): everyone's basics and reserves in the living world, judged against the predictions fixed in
# COORDINATION (UW14 stage 2 row) before any code. `:bf` unified with the living population, 120 steps, births on, seeds
# 801:832, paired. Arms: `ra` (the living supply as built), `today` (the reserve rule in use before), `none` (no reserve),
# `without` (the world after UW13: no living supply). One row per seed and arm.
# Usage: julia --project=sim -t 4 sim/battery/uw14_wiring.jl --seeds 801:832 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates.jl"))

uw14_supply(rule) = LivingSupply(rule = rule)
const UW14_ARMS = (ra = (pop_supply = uw14_supply(:ra),), today = (pop_supply = uw14_supply(:today),),
                   none = (pop_supply = uw14_supply(:none),), without = (pop_supply = nothing,))

function uw14_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
    tr = run_coupled(with_fields(w.econ, getfield(UW14_ARMS, arm)), w.gov; seed = seed, epoch = h.epoch, coupled = true,
                     m5_decisions = h.decisions, continuous = true, unified = w.unified)
    e = tr.econ_trace
    lv = e.pop.levels
    a, z = lv[1], lv[end]
    gain(f) = (getfield(z, f) - getfield(a, f)) / a.sd_u
    r = e.refusals
    s = e.living_supply
    have(f, d) = s === nothing ? d : Float64(getfield(s, f))
    (unmet_months = have(:unmet_months, 0.0), unmet_harm = have(:unmet_harm, 0.0), ordinary_lost = have(:ordinary_lost, 0.0),
     ordinary_while_unmet = have(:ordinary_while_unmet, 0.0), min_stock = have(:min_stock, 0.0), stock = have(:stock, 0.0),
     spare = have(:spare, 0.0), value_use = have(:value_use, 0.0), unit = have(:unit, 0.0),
     floor_gain = gain(:floor_u), median_gain = gain(:median_u), months_lost = count(x -> x.fallen > 0, lv),
     floor_h = z.floor_h, median_h = z.median_h, resources = r.resources, price = r.price, own_g = r.own_g,
     proposals = length(e.valued_measured) + sum(values(r)), executed = length(e.valued_measured),
     per_head_first = have(:per_head_first, 0.0), per_head_last = have(:per_head_last, 0.0),
     proposed = have(:proposed, 0.0), barred = have(:barred, 0.0),
     alive = e.pop.population_alive, births = e.pop.births, degraded = length(tr.degraded))
end

function uw14_main(args = ARGS)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "801:802"), ":"))
    shard, out = get(opt, "--shard", "0"), get(opt, "--out", "results")
    jobs = [(a, s) for s in lo:hi for a in keys(UW14_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw14_reading(jobs[i][2], jobs[i][1])
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    file = joinpath(out, "uw14_wiring.$shard.csv")
    open(file, "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((@sprintf("%.17g", v) for v in values(r)), ","))
        end
    end
    print(read(file, String))   # the job log is the fallback when artifacts cannot be fetched
end

abspath(PROGRAM_FILE) == @__FILE__() && uw14_main()
