# UW15 stage 2c (8.234, 8.242, P106): idle spare capacity paid for in the living world, judged against the predictions fixed
# in COORDINATION (UW15 stage 2c row) before any code. `:bf` unified with the living population, 120 steps, births on, seeds
# 1001:1032, paired. Arms: `billed` (the living world as it is), `unbilled` (`bill_idle = false`), `today` (the earlier
# reserve rule, which holds no spare capacity). One row per seed and arm.
# The first build (seeds 1001:1032, `uw15_idle.csv`) left capacity run unbilled; the second bills all capacity held and runs
# seeds 1033:1064 (`uw15_idle_held.csv`).
# Usage: julia --project=sim -t 4 sim/battery/uw15_idle.jl --seeds 1033:1064 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates.jl"))

const UW15D_ARMS = (billed = LivingSupply(), unbilled = LivingSupply(bill_idle = false), today = LivingSupply(rule = :today))

function uw15d_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
    econ = with_fields(w.econ, (pop_supply = getfield(UW15D_ARMS, arm),))
    tr = run_coupled(econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                     unified = w.unified)
    e = tr.econ_trace
    lv = e.pop.levels
    a, z = lv[1], lv[end]
    s = e.living_supply
    (ordinary_lost = s.ordinary_lost, unmet_months = s.unmet_months, unmet_harm = s.unmet_harm, spare = s.spare, stock = s.stock,
     min_stock = s.min_stock, idle_paid = s.idle_paid, idle_unpaid = s.idle_unpaid, floor_h = z.floor_h, median_h = z.median_h,
     floor_u = z.floor_u, median_u = z.median_u, sd_u = a.sd_u, births = e.pop.births, alive = e.pop.population_alive,
     degraded = length(tr.degraded))
end

function uw15d_main(args = ARGS)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1001:1002"), ":"))
    shard, out = get(opt, "--shard", "0"), get(opt, "--out", "results")
    jobs = [(a, s) for s in lo:hi for a in keys(UW15D_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw15d_reading(jobs[i][2], jobs[i][1])
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    file = joinpath(out, "uw15_idle.$shard.csv")
    open(file, "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
    print(read(file, String))   # the job log is the fallback when artifacts cannot be fetched
end

abspath(PROGRAM_FILE) == @__FILE__() && uw15d_main()
