# UW16 stage 2x (L93, 8.256; P111): how much each place that adds or converts balances of different currencies decides in the
# living world. Measurement only. `:bf` unified, `:stressed`, the living population, 120 months, births on; the `stress` arm
# adds three catastrophes a decade. Each seed runs with the reading off and on and the traces are compared.
# Usage: julia --project=sim -t 2 sim/battery/uw16x_currencies.jl --seeds 1301:1316 --out sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Printf

const UW16X_ARMS = (default = (;), stress = (pop_disasters = BenefutureSim.stress_disasters(local_supply = 0.0, catastrophe_supply = 0.0),))

function uw16x_reading(seed::Integer, over::NamedTuple; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    function run()
        w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
        run_coupled(with_fields(w.econ, over), w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions,
                    continuous = true, unified = w.unified)
    end
    off = repr(run().econ_trace)
    log = Any[]
    on = Base.ScopedValues.with(BenefutureSim.MIX_LOG => log) do
        repr(run().econ_trace)
    end
    rows = Dict{Symbol,Vector{Float64}}()   # visits, amount, cross, differs, decisions, refused, extra
    for x in log
        r = get!(() -> zeros(7), rows, x.site)
        r[1] += 1; r[2] += x.amount; r[3] += x.cross
        r[4] += x.differs; r[5] += haskey(x, :of) ? x.of : 1
        haskey(x, :refused) && (r[6] += x.refused)
        x.site === :supplier && (r[7] += x.beyond)
        x.site === :gate && (r[7] += x.refused && x.apart_ok)
    end
    (identical = on == off, rows = rows)
end

function uw16x_main(args)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1301:1302"), ":"))
    out = get(opt, "--out", joinpath(@__DIR__, "results"))
    jobs = [(a, s) for s in lo:hi for a in keys(UW16X_ARMS)]
    res = Vector{Any}(undef, length(jobs))
    mkpath(joinpath(@__DIR__, "state"))
    pt = progress_tracker(joinpath(@__DIR__, "state", "uw16x_currencies.progress"), "uw16x_currencies", length(jobs); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed res[i] = uw16x_reading(jobs[i][2], getfield(UW16X_ARMS, jobs[i][1]))
        progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, string(jobs[i]))
        println("done ", jobs[i], " identical=", res[i].identical, " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    progress_finish!(pt)
    mkpath(out)
    open(joinpath(out, "uw16x_currencies.csv"), "w") do io
        println(io, "arm,seed,identical,site,visits,amount,cross,differs,decisions,refused,extra")
        for (j, r) in zip(jobs, res), site in sort!(collect(keys(r.rows)))
            println(io, j[1], ",", j[2], ",", r.identical, ",", site, ",", join((@sprintf("%.17g", v) for v in r.rows[site]), ","))
        end
    end
    for a in keys(UW16X_ARMS)
        rs = [r for (j, r) in zip(jobs, res) if j[1] == a]
        println("\n== ", a, ": ", length(rs), " seeds, identical ", count(r -> r.identical, rs))
        println("| site | visits/run | value/run | crossing/run | differs/decisions | refused | extra/run |")
        println("|---|---|---|---|---|---|---|")
        for site in sort!(collect(union((keys(r.rows) for r in rs)...)))
            t = sum(get(r.rows, site, zeros(7)) for r in rs)
            @printf("| %s | %.1f | %.4g | %.4g | %d / %d (%.2f%%) | %d | %.4g |\n", site, t[1] / length(rs), t[2] / length(rs),
                    t[3] / length(rs), t[4], t[5], 100 * t[4] / max(t[5], 1), t[6], t[7] / length(rs))
        end
    end
end

abspath(PROGRAM_FILE) == @__FILE__() && uw16x_main(ARGS)
