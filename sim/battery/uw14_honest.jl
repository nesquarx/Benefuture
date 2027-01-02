# UW14 stage 3 (8.91 addendum, P104): honest misses, judged against the predictions fixed in COORDINATION (UW14 stage 3 row)
# before any code. `:bf` unified with the living population, 120 steps, births on, seeds 801:832, paired. Arms: `new` (the
# world as it is) and `old` (`pma_escalates`: each miss counted as a deception and a harmful outcome, the world before).
# One row per seed and arm.
# Usage: julia --project=sim -t 4 sim/battery/uw14_honest.jl --seeds 801:832 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Base.ScopedValues: with

const UW14D_ARMS = (new = (pma_escalates = false,), old = (pma_escalates = true,))

function uw14d_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
    econ = with_fields(w.econ, getfield(UW14D_ARMS, arm))
    quotes = Any[]
    tr = with(BenefutureSim.QUOTE_LOG => quotes) do
        run_coupled(econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                    unified = w.unified)
    end
    e = tr.econ_trace
    lv = e.pop.levels
    a, z = lv[1], lv[end]
    gain(f) = (getfield(z, f) - getfield(a, f)) / a.sd_u
    # neither a liar nor the planted slanderer; the stored results were read without the second condition (corrected in 8.248)
    honest(x) = econ.deceit[x.agent] == 0 && econ.frivolous[x.agent] == 0
    hq = filter(honest, quotes)
    years = Dict{Tuple{Int,Int},Bool}()                     # (proposer, year) of every honest quote: was any escalated
    for x in hq
        k = (x.agent, (x.step - 1) ÷ 12)
        years[k] = get(years, k, false) | x.escalated
    end
    share(xs, f) = isempty(xs) ? 0.0 : count(f, xs) / length(xs)
    r = e.refusals
    (quotes = length(quotes), at_floor = share(quotes, x -> x.credence <= 0.0101),
     honest_at_floor = share(hq, x -> x.credence <= 0.0101), honest_quotes = length(hq),
     honest_years = length(years), honest_years_escalated = count(values(years)),
     price = r.price, executed = length(e.valued_measured), proposals = length(e.valued_measured) + sum(values(r)),
     resources = r.resources, own_g = r.own_g, floor_gain = gain(:floor_u), median_gain = gain(:median_u),
     months_lost = count(x -> x.fallen > 0, lv), floor_u = z.floor_u, floor_h = z.floor_h, median_h = z.median_h,
     liars = count(>(0), econ.deceit), alive = e.pop.population_alive, births = e.pop.births, degraded = length(tr.degraded))
end

function uw14d_main(args = ARGS)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "801:802"), ":"))
    shard, out = get(opt, "--shard", "0"), get(opt, "--out", "results")
    jobs = [(a, s) for s in lo:hi for a in keys(UW14D_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw14d_reading(jobs[i][2], jobs[i][1])
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    file = joinpath(out, "uw14_honest.$shard.csv")
    open(file, "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((@sprintf("%.17g", v) for v in values(r)), ","))
        end
    end
    print(read(file, String))   # the job log is the fallback when artifacts cannot be fetched
end

abspath(PROGRAM_FILE) == @__FILE__() && uw14d_main()
