# UW13 stage 2 (8.238): realistic learning in the living world, judged against the predictions fixed in COORDINATION (UW13 row)
# before any code. `:bf` unified with the living population and one gate, 120 steps, seeds 701:732, births on and off (paired).
# Levels are the grown beings', in the standard deviation of adults at the start. One row per seed and arm.
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_uw13.jl --seeds 701:732 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates.jl"))

const UW13_ARMS = (births = (;), nobirths = (pop_p_birth = 0.0, pop_birth_per_being = 0.0))

function uw13_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
    tr = run_coupled(with_fields(w.econ, getfield(UW13_ARMS, arm)), w.gov; seed = seed, epoch = h.epoch, coupled = true,
                     m5_decisions = h.decisions, continuous = true, unified = w.unified)
    e = tr.econ_trace
    lv = e.pop.levels
    a, z = lv[1], lv[end]
    gain(f) = (getfield(z, f) - getfield(a, f)) / a.sd_u
    owed = [-sum(e.balance[i, :]) for i in axes(e.balance, 1)]
    held = sort(-owed)
    med = (held[(end + 1) ÷ 2] + held[end ÷ 2 + 1]) / 2
    debt = maximum(owed) <= 0 ? 0.0 : med > 0 ? maximum(owed) / med : Inf
    r = e.refusals
    proposals = length(e.valued_measured) + sum(values(r))
    (months_lost = count(x -> x.fallen > 0, lv), beings_lost = sum(x.fallen for x in lv),
     peak_falls = length(e.peak_falls), peak_falls_not_death = count(f -> f.cause !== :death, e.peak_falls),
     floor_gain = gain(:floor_u), median_gain = gain(:median_u), peak_gain = gain(:peak_u),
     floor_h0 = a.floor_h, floor_h1 = z.floor_h, median_h0 = a.median_h, median_h1 = z.median_h,
     freedom = r.freedom, proposals = proposals, own_g = r.own_g, price = r.price, resources = r.resources, executed = length(e.valued_measured),
     gov_acc = tr.gov_acc, debt_ratio = debt, median_balance = med, max_owed = maximum(owed),
     alive = e.pop.population_alive, births = e.pop.births, deaths = e.pop.deaths, degraded = length(tr.degraded))
end

function uw13_main(args = ARGS)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "701:702"), ":"))
    shard, out = get(opt, "--shard", "0"), get(opt, "--out", "results")
    jobs = [(a, s) for s in lo:hi for a in keys(UW13_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw13_reading(jobs[i][2], jobs[i][1])
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    file = joinpath(out, "pop_gates_uw13.$shard.csv")
    open(file, "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((@sprintf("%.17g", v) for v in values(r)), ","))
        end
    end
    print(read(file, String))   # the job log is the fallback when artifacts cannot be fetched
end

abspath(PROGRAM_FILE) == @__FILE__() && uw13_main()
