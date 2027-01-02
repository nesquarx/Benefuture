# UW16 stage 1b (8.253, P109): the body in the living world, judged against the six predictions fixed in COORDINATION (UW16
# stage 1b row) before any code. `:bf` unified with the living population, 120 months, births on, paired on seeds. Arms:
# `body` (the world as it is) and `off` (no body: the build before, bit for bit), then the sweep. `shortage_*` arms put the
# same body figures in a world where basics run short. One row per seed and arm.
# Usage: julia --project=sim -t 2 sim/battery/uw16_body.jl --seeds 1301:1332 --arms main --out sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))

# Losses far above the sourced record, at the sourced share of basics.
const UW16_SHORT = LivingSupply(params = SupplyParams(places = 1, audit_rate = 0.0, society_rate = 6.0, society_scale = 2.0,
                                                       place_rate = 6.0, place_scale = 2.0))
uw16_body(; kw...) = (pop_body = BodyParams(; kw...),)

const UW16_ARMS = (
    main = (body = (;), off = (pop_body = nothing,)),
    use = (use0 = uw16_body(use = 0.0), use25 = uw16_body(use = 0.25), use75 = uw16_body(use = 0.75), use100 = uw16_body(use = 1.0)),
    fed = (food15 = uw16_body(food_share = 0.15), food100 = uw16_body(food_share = 1.0),
           hazard_half = uw16_body(scale = 37.5), hazard_double = uw16_body(scale = 150.0)),
    shortage = (shortage_off = (pop_supply = UW16_SHORT, pop_body = nothing), shortage = (pop_supply = UW16_SHORT,),
                shortage_food15 = (pop_supply = UW16_SHORT, uw16_body(food_share = 0.15)...),
                shortage_food100 = (pop_supply = UW16_SHORT, uw16_body(food_share = 1.0)...),
                shortage_half = (pop_supply = UW16_SHORT, uw16_body(scale = 37.5)...),
                shortage_double = (pop_supply = UW16_SHORT, uw16_body(scale = 150.0)...)),
)

function uw16_reading(seed::Integer, over::NamedTuple; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
    tr = run_coupled(with_fields(w.econ, over), w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions,
                     continuous = true, unified = w.unified)
    e = tr.econ_trace
    lv = e.pop.levels
    a, z = lv[1], lv[end]
    b = e.pop.body
    cause(c) = sum((f.drop for f in e.peak_falls if f.cause == c); init = 0.0)
    (floor_u0 = a.floor_u, floor_u = z.floor_u, median_u0 = a.median_u, median_u = z.median_u, peak_u0 = a.peak_u, peak_u = z.peak_u,
     floor_h = z.floor_h, median_h = z.median_h, adults = z.adults, alive = e.pop.population_alive, births = e.pop.births,
     deaths = e.pop.deaths, hunger_deaths = b === nothing ? 0 : b.hunger_deaths, hungry_months = b === nothing ? 0 : b.hungry_months,
     unmet_months = e.living_supply.unmet_months, aged = b === nothing ? 0.0 : b.aged, faded = b === nothing ? 0.0 : b.faded,
     records_fall = b === nothing ? 0 : count(i -> b.records[i+1] < b.records[i], 1:(length(b.records) - 1)),
     peak_ageing = cause(:ageing), peak_forgetting = cause(:forgetting), peak_death = cause(:death),
     degraded = length(tr.degraded))
end

function uw16_main(args = ARGS)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1301:1302"), ":"))
    out = get(opt, "--out", "results")
    arms = getfield(UW16_ARMS, Symbol(get(opt, "--arms", "main")))
    jobs = [(a, s) for s in lo:hi for a in keys(arms)]
    rows = Vector{Any}(undef, length(jobs))
    name = "uw16_body_" * get(opt, "--arms", "main")
    pt = progress_tracker(joinpath(@__DIR__, "state", name * ".progress"), name, length(jobs); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw16_reading(jobs[i][2], getfield(arms, jobs[i][1]))
        progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, string(jobs[i]))
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    progress_finish!(pt)
    mkpath(out)
    file = joinpath(out, "uw16_body_" * get(opt, "--arms", "main") * ".csv")
    open(file, "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

abspath(PROGRAM_FILE) == @__FILE__() && uw16_main()
