# UW16 stage 2b (8.257, 8.259; P110): debts in their own domain, judged against the five predictions fixed in COORDINATION
# before any code. `:bf` unified, `:stressed`, the living population, 120 months, births on, paired on seeds. `on` is the world
# as it is; `off` turns `currencies_apart` off, which is main bit for bit. The stress pair adds three catastrophes a decade.
# Debts are read per agent and per currency. Agents 10 to 12 are the planted liars.
# Usage: julia --project=sim -t 2 sim/battery/uw16y_debts.jl --seeds 1401:1432 --out sim/battery/results
#        julia --project=sim sim/battery/uw16y_debts.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW16Y_STRESS = (pop_disasters = BenefutureSim.stress_disasters(local_supply = 0.0, catastrophe_supply = 0.0),)
const UW16Y_ARMS = (on = (;), off = (currencies_apart = false,), stress_on = UW16Y_STRESS, stress_off = (; UW16Y_STRESS..., currencies_apart = false))
const UW16Y_LIARS = 10:12

# Runs of 12 months or more with a negative balance, per agent and currency: whether the agent still acts at a quarter or more
# of its rate before, and whether it acts in that very currency during the run. `months[m]` is the balance matrix, `acts` the
# (step, agent, price) of every act paid for.
function uw16y_debtors(months, acts, died)
    T = length(months)
    na, ncol = size(months[1])
    pairs, pairs_active, pairs_in = 0, 0, 0
    agents, active, inside = Set{Int}(), Set{Int}(), Set{Int}()
    seen_act = Set{Int}()
    for a in 1:na, c in 1:ncol
        a in UW16Y_LIARS && continue
        last = min(T, get(died, a, T + 1) - 1)
        from, run = 0, 0
        for m in 1:last
            run = months[m][a, c] < -1e-9 ? run + 1 : 0
            run == 12 && (from = m - 11; break)
        end
        from > 1 || continue
        stop = from
        while stop < last && months[stop + 1][a, c] < -1e-9
            stop += 1
        end
        mine = (x for x in acts if x.agent == a)
        before = count(x -> x.step < from, mine) / (from - 1)
        before > 0 || continue
        during = count(x -> from <= x.step <= stop, mine) / (stop - from + 1)
        works = count(x -> from <= x.step <= stop && x.price[c] != 0, mine) > 0
        pairs += 1; pairs_active += during >= 0.25 * before; pairs_in += works
        if !(a in agents)   # an agent is judged active on its first such debt, and as working in it if it does so in any
            push!(agents, a); during >= 0.25 * before && push!(active, a)
        end
        works && push!(inside, a)
    end
    (debtors = length(agents), active = length(active), inside = length(inside), pairs = pairs, pairs_active = pairs_active, pairs_in = pairs_in)
end

function uw16y_reading(seed::Integer, over::NamedTuple; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
    log = Any[]
    tr = Base.ScopedValues.with(BenefutureSim.MIX_LOG => log) do
        run_coupled(with_fields(w.econ, over), w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions,
                    continuous = true, unified = w.unified)
    end
    e = tr.econ_trace
    lv = e.pop.levels
    a, z = lv[1], lv[end]
    paid = [x for x in log if x.site === :paid]
    months = [x.held for x in log if x.site === :month]
    died = Dict(b => s for (s, b) in w.econ.deaths)
    D = uw16y_debtors(months, [x for x in paid if x.kind !== :pledge], died)
    (floor_u = z.floor_u, median_u = z.median_u, peak_u0 = a.peak_u, peak_u = z.peak_u, sd_u0 = a.sd_u, floor_h = z.floor_h,
     median_h = z.median_h, deaths = e.pop.deaths, alive = e.pop.population_alive, actions = count(x -> x.kind !== :pledge, paid),
     short_paid = count(x -> any(c -> x.price[c] > 0 && x.price[c] > max(x.held[c], 0.0) + 1e-9, eachindex(x.price)), paid),
     refused_other = count(x -> x.site === :gate && x.refused && x.apart_ok, log),
     cluster_converted = count(x -> x.site === :purse && x.amount != 0, log),
     debtors = D.debtors, active = D.active, inside = D.inside, pairs = D.pairs, pairs_active = D.pairs_active, pairs_in = D.pairs_in)
end

function uw16y_main(args)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1401:1402"), ":"))
    out = get(opt, "--out", joinpath(@__DIR__, "results"))
    jobs = [(a, s) for s in lo:hi for a in keys(UW16Y_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    mkpath(joinpath(@__DIR__, "state"))
    pt = progress_tracker(joinpath(@__DIR__, "state", "uw16y_debts.progress"), "uw16y_debts", length(jobs); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw16y_reading(jobs[i][2], getfield(UW16Y_ARMS, jobs[i][1]))
        progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, string(jobs[i]))
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    progress_finish!(pt)
    mkpath(out)
    open(joinpath(out, "uw16y_debts.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

function uw16y_report(dir)
    lines = readlines(joinpath(dir, "uw16y_debts.csv"))
    head = split(lines[1], ",")
    rows = Dict{Tuple{String,Int},Dict{String,Float64}}()
    for l in lines[2:end]
        c = split(l, ",")
        rows[(String(c[1]), parse(Int, c[2]))] = Dict(String(head[i]) => parse(Float64, c[i]) for i in 3:length(c))
    end
    seeds = sort!(unique(last.(keys(rows))))
    col(a, k) = [rows[(a, s)][k] for s in seeds]
    t = 2.0 * (1 + 1.25 / max(length(seeds) - 1, 1))
    function ci(x)
        m, se = mean(x), std(x) / sqrt(length(x))
        @sprintf("%.3f [%.3f, %.3f]", m, m - t * se, m + t * se)
    end
    println("seeds ", length(seeds), "; mean population SD of understanding at the start ", round(mean(col("on", "sd_u0")); digits = 3))
    for (on, off) in (("on", "off"), ("stress_on", "stress_off"))
        println("\n== ", on, " against ", off)
        println("| reading | off | on | on minus off |\n|---|---|---|---|")
        for k in ("floor_h", "median_h", "floor_u", "median_u", "deaths", "alive", "actions")
            println("| ", k, " | ", @sprintf("%.3f", mean(col(off, k))), " | ", @sprintf("%.3f", mean(col(on, k))), " | ", ci(col(on, k) .- col(off, k)), " |")
        end
        println("| actions, relative | | | ", ci(100 .* (col(on, "actions") .- col(off, "actions")) ./ col(off, "actions")), " % |")
        for a in (off, on)
            n(k) = Int(sum(col(a, k)))
            println(a, ": short payments ", n("short_paid"), ", refused for another currency ", n("refused_other"), ", cluster purses paid into one currency ", n("cluster_converted"),
                    "; debtor agents ", n("debtors"), ", still active ", n("active"), ", working in that currency ", n("inside"),
                    "; agent-currency debts ", n("pairs"), ", active ", n("pairs_active"), ", worked in ", n("pairs_in"))
        end
    end
end

if abspath(PROGRAM_FILE) == @__FILE__()
    length(ARGS) >= 2 && ARGS[1] == "--report" ? uw16y_report(ARGS[2]) : uw16y_main(ARGS)
end
