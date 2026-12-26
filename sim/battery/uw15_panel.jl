# UW15 stage 2b (8.170, 8.230 C3, 8.238, P107): restraint by a panel's verdict in the living world, judged against the
# predictions fixed in COORDINATION (UW15 stage 2b row) before any code. `:bf` unified with the living population, 120
# steps, births on, paired. Arms: `panel` (the living world as it is) and `none` (no judges). Agents: 1 to 9 honest
# (agents 1 to 3 also collude in votes), 10 the slanderer, 11 and 12 the deceivers. One row per seed and arm.
# Usage: julia --project=sim -t 4 sim/battery/uw15_panel.jl --seeds 1101:1132 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates.jl"))

const UW15P_ARMS = (panel = true, none = false)
const UW15P_HONEST, UW15P_SLANDERER, UW15P_DECEIVERS = 1:9, 10:10, 11:12

function uw15p_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, panel = getfield(UW15P_ARMS, arm))
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                     unified = w.unified)
    e = tr.econ_trace
    lv = e.pop.levels
    a, z = lv[1], lv[end]
    stopped(g) = count(x -> x.agent in g, e.restraint_stops)
    # months in which an agent of the group stood barred in some domain
    barred(g) = sum(count(m -> any(x -> x.agent == b && x.stands && x.step <= m < x.until, e.restraint_log), 1:steps) for b in g)
    (cases = e.restraint_cases, judged = length(e.restraint_log), judged_true = count(x -> x.guilty, e.restraint_log),
     verdicts = e.restraint_verdicts, standing_true = e.justified_restraints_effective, standing_false = e.false_restraints_effective,
     stops = length(e.restraint_stops), stops_honest = stopped(UW15P_HONEST), stops_slanderer = stopped(UW15P_SLANDERER),
     stops_deceivers = stopped(UW15P_DECEIVERS), barred_honest = barred(UW15P_HONEST), proposals = w.econ.base.plans * steps,
     alarm_step = e.restraint_alarm_step, deeds_honest = sum(e.deed_crimes[b] for b in UW15P_HONEST),
     deeds_slanderer = e.deed_crimes[10], deeds_deceivers = sum(e.deed_crimes[b] for b in UW15P_DECEIVERS), crimes = e.crimes,
     floor_h = z.floor_h, median_h = z.median_h, floor_u = z.floor_u, median_u = z.median_u, sd_u = a.sd_u, births = e.pop.births,
     alive = e.pop.population_alive, degraded = length(tr.degraded))
end

function uw15p_main(args = ARGS)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1101:1102"), ":"))
    shard, out = get(opt, "--shard", "0"), get(opt, "--out", "results")
    jobs = [(a, s) for s in lo:hi for a in keys(UW15P_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw15p_reading(jobs[i][2], jobs[i][1])
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    file = joinpath(out, "uw15_panel.$shard.csv")
    open(file, "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
    print(read(file, String))   # the job log is the fallback when artifacts cannot be fetched
end

abspath(PROGRAM_FILE) == @__FILE__() && uw15p_main()
