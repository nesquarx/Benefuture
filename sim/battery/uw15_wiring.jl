# UW15 stage 2a (8.245, P105): disasters wired into the living world, judged against the predictions fixed in COORDINATION
# (UW15 stage 2a row) before any code. `:bf` unified with the living population, 120 steps, births on, seeds 901:932, paired.
# Arms: `sourced` (the living world as it is), `today` (the world before: random hazards and three catastrophes), `stress`
# (`stress_disasters`: three catastrophes a decade on top of the sourced local ones), `stress_today` (the same with the
# earlier reserve rule). One row per seed and arm.
# Usage: julia --project=sim -t 4 sim/battery/uw15_wiring.jl --seeds 901:932 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics

const UW15_STRESS = stress_disasters(local_supply = 0.0)
const UW15_ARMS = (sourced = NamedTuple(),
                   today = (pop_disasters = nothing,),
                   stress = (pop_disasters = UW15_STRESS,),
                   stress_today = (pop_disasters = UW15_STRESS, pop_supply = LivingSupply(rule = :today)))

function uw15_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
    levels = Any[]
    econ = with_fields(w.econ, merge(getfield(UW15_ARMS, arm), (privilege_log = levels,)))
    tr = run_coupled(econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                     unified = w.unified)
    e = tr.econ_trace
    lv = e.pop.levels
    a, z = lv[1], lv[end]
    s = e.living_supply
    # beings keep their index, so a fall of anyone's understanding shows as a lower entry a month later
    falls = 0
    for k in 2:length(levels), b in eachindex(levels[k-1].true_u)
        falls += levels[k].true_u[b] < levels[k-1].true_u[b] - 1e-12
    end
    bal = vec(sum(e.balance, dims = 2))
    billed = zeros(length(bal))
    for d in e.disasters
        d.bill > 0 && (billed[d.guardian] += d.bill)
    end
    size = median(abs.(bal))
    owing = any(i -> billed[i] > 0 && -bal[i] > 20 * size, eachindex(bal))
    cats = count(d -> d.catastrophe, e.disasters)
    (events = length(e.disasters), catastrophes = cats, disaster_deaths = e.pop.disaster_deaths, deaths = e.pop.deaths,
     injured = sum((d.injured for d in e.disasters); init = 0), lost = det_sum([d.lost for d in e.disasters]),
     bills = count(d -> d.bill > 0, e.disasters), billed = det_sum(billed), max_owed = max(0.0, -minimum(bal)),
     median_balance = size, owing_over_20 = owing, understanding_falls = falls,
     floor_u = z.floor_u, median_u = z.median_u, floor_u_gain = (z.floor_u - a.floor_u) / a.sd_u,
     sd_u = a.sd_u, floor_h = z.floor_h, median_h = z.median_h,
     unmet_months = s.unmet_months, unmet_harm = s.unmet_harm, ordinary_lost = s.ordinary_lost, min_stock = s.min_stock,
     alive = e.pop.population_alive, births = e.pop.births, degraded = length(tr.degraded),
     dates = string(hash([(d.step, d.catastrophe, d.domain) for d in e.disasters])))
end

function uw15_main(args = ARGS)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "901:902"), ":"))
    shard, out = get(opt, "--shard", "0"), get(opt, "--out", "results")
    jobs = [(a, s) for s in lo:hi for a in keys(UW15_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw15_reading(jobs[i][2], jobs[i][1])
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    file = joinpath(out, "uw15_wiring.$shard.csv")
    open(file, "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
    print(read(file, String))   # the job log is the fallback when artifacts cannot be fetched
end

abspath(PROGRAM_FILE) == @__FILE__() && uw15_main()
