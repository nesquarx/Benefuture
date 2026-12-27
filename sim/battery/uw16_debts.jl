# UW16 stage 2 (8.133, 8.193, L117; P110): debts bind, with rehabilitation, judged against the six predictions fixed in
# COORDINATION (UW16 stage 2 row) before any code. `:bf` unified, `:stressed`, the living population, 120 months, births on,
# paired on seeds. Arms: `on` (the world as it is) and `off` (no switch: the build before, bit for bit), sweeps of the share
# of earnings that goes to debt and of the fading, and the pair again under three catastrophes a decade. One row per seed and
# arm. Agents: 1 to 9 honest, 10 the slanderer, 11 and 12 the deceivers; agents 1 to 4 are guardians.
# Usage: julia --project=sim -t 2 sim/battery/uw16_debts.jl --seeds 1201:1232 --arms main --out sim/battery/results
#        julia --project=sim sim/battery/uw16_debts.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW16D_STRESS = (pop_disasters = BenefutureSim.stress_disasters(local_supply = 0.0, catastrophe_supply = 0.0),)
uw16d(; kw...) = (debts = DebtParams(; kw...),)

const UW16D_ARMS = (
    main = (on = (;), off = (debts = nothing,)),
    sweep = (share0 = uw16d(share = 0.0), share10 = uw16d(share = 0.1), share25 = uw16d(share = 0.25), share50 = uw16d(share = 0.5),
             nofade = uw16d(fade = false), lneg01 = (λneg = 0.01,), lneg04 = (λneg = 0.04,)),
    stress = (stress_on = UW16D_STRESS, stress_off = (; UW16D_STRESS..., debts = nothing)),
)

const UW16D_LIARS = 10:12
const UW16D_GUARDIANS = 1:4

# Agents in net debt for 12 months running or more, liars aside: whether each still acts at a quarter or more of its rate before.
function uw16d_retired(net, acts, died, months)
    n, ok = 0, 0
    for a in 1:length(net[1])
        a in UW16D_LIARS && continue
        last = min(months, get(died, a, months + 1) - 1)
        from, run = 0, 0
        for m in 1:last
            run = net[m][a] < 0 ? run + 1 : 0
            run == 12 && (from = m - 11; break)
        end
        from > 1 || continue
        stop = from
        while stop < last && net[stop + 1][a] < 0
            stop += 1
        end
        count_in(lo, hi) = count(x -> x.agent == a && x.kind != :pledge && lo <= x.step <= hi, acts)
        before = count_in(1, from - 1) / (from - 1)
        before > 0 || continue
        n += 1
        ok += count_in(from, stop) / (stop - from + 1) >= 0.25 * before
    end
    (n, ok)
end

# Guardians billed more than 20 times the usual balance (the median positive balance the month before): whether each still acts
# within a year, and whether what it has paid rises in every whole year it lives after.
function uw16d_billed(e, died, months)
    big, acted, rising, rising_of = 0, 0, 0, 0
    seen = Set{Int}()
    for d in e.disasters
        g = d.guardian
        (d.bill > 0 && g in UW16D_GUARDIANS && !(g in seen) && 2 <= d.step <= months - 12) || continue
        usual = median(Float64[max(x, 0.0) for x in e.debt.net[d.step - 1]])
        d.bill > 20 * usual || continue
        push!(seen, g)
        big += 1
        acted += any(x -> x.agent == g && x.kind != :pledge && d.step < x.step <= d.step + 12, e.debt.acts)
        isempty(e.debt.paid_log) && continue
        last = min(months, get(died, g, months + 1) - 1)
        years = (last - d.step) ÷ 12
        years >= 1 || continue
        rising_of += 1
        rising += all(y -> e.debt.paid_log[d.step + 12y][g] > e.debt.paid_log[d.step + 12(y - 1)][g], 1:years)
    end
    (big, acted, rising, rising_of)
end

function uw16d_reading(seed::Integer, over::NamedTuple; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
    tr = run_coupled(with_fields(w.econ, over), w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions,
                     continuous = true, unified = w.unified)
    e = tr.econ_trace
    lv = e.pop.levels
    a, z = lv[1], lv[end]
    D = e.debt
    died = Dict(b => s for (s, b) in w.econ.deaths)
    months = length(D.net)
    acts = D.acts
    mine = [x for x in acts if x.kind != :pledge]
    n12, ok12 = uw16d_retired(D.net, acts, died, months)
    big, big_acted, rising, rising_of = uw16d_billed(e, died, months)
    dead = [b for b in eachindex(D.still_owed) if e.dead[b]]
    # Accounts whose bill can never be paid (a million or more in net debt): their acts before and after, and those after
    # that cost anything beyond their own upfront.
    huge, huge_months, huge_acts, huge_priced, before_months, before_acts = 0, 0, 0, 0, 0, 0
    for a in 1:length(D.net[1])
        from = findfirst(m -> D.net[m][a] < -1e6, 1:months)
        from === nothing && continue
        last = min(months, get(died, a, months + 1) - 1)
        huge += 1
        huge_months += max(0, last - from)
        before_months += from - 1
        for x in mine
            x.agent == a || continue
            x.step < from && (before_acts += 1)
            from < x.step <= last && (huge_acts += 1; huge_priced += x.price > 1e-9)
        end
    end
    (floor_u = z.floor_u, median_u = z.median_u, peak_u0 = a.peak_u, peak_u = z.peak_u, sd_u0 = a.sd_u, floor_h = z.floor_h,
     median_h = z.median_h, adults = z.adults, alive = e.pop.population_alive, births = e.pop.births, deaths = e.pop.deaths,
     actions = length(mine), debt_acts_paying = count(x -> x.net < 0 && x.price > 0, mine), debt_pledges = count(x -> x.kind == :pledge && x.net < 0, acts), lane = e.lane_executed, crimes = e.crimes,
     debt_months = count(<(0), reduce(vcat, D.net)) / (months * length(D.net[1])), debt_acts = count(x -> x.net < 0, mine),
     overspent = count(x -> x.price > max(x.net, 0.0) + 1e-9, acts), beyond_own = count(x -> x.price > max(x.held, 0.0) + 1e-9, acts),
     debtors12 = n12, debtors12_active = ok12, big_bills = big, big_acted = big_acted, big_rising = rising, big_rising_of = rising_of,
     charged = sum(D.charged), paid = sum(D.paid), owed = sum(D.still_owed[b] for b in eachindex(D.still_owed) if !e.dead[b]; init = 0.0),
     unpaid = sum(D.still_owed[b] for b in dead; init = 0.0), repaired = e.repaired,
     huge = huge, huge_months = huge_months, huge_acts = huge_acts, huge_priced = huge_priced, before_months = before_months,
     before_acts = before_acts, unmet_months = e.living_supply.unmet_months, unmet_harm = e.living_supply.unmet_harm, degraded = length(tr.degraded))
end

function uw16d_main(args)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1201:1202"), ":"))
    out = get(opt, "--out", joinpath(@__DIR__, "results"))
    group = get(opt, "--arms", "main")
    arms = getfield(UW16D_ARMS, Symbol(group))
    jobs = [(a, s) for s in lo:hi for a in keys(arms)]
    rows = Vector{Any}(undef, length(jobs))
    name = "uw16_debts_" * group
    mkpath(joinpath(@__DIR__, "state"))
    pt = progress_tracker(joinpath(@__DIR__, "state", name * ".progress"), name, length(jobs); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw16d_reading(jobs[i][2], getfield(arms, jobs[i][1]))
        progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, string(jobs[i]))
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    progress_finish!(pt)
    mkpath(out)
    open(joinpath(out, name * ".csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

# --- report -----------------------------------------------------------------------------------------------------------
# Student-t quantile factor for z = 2 (two-sided 95.45%), by degrees of freedom.
uw16d_t(df) = 2.0 * (1 + 1.25 / max(df, 1))   # ≥ the exact factor for df ≥ 10; 2.08 at df = 31

function uw16d_read(dir)
    rows = Dict{Tuple{String,Int},Dict{String,Float64}}()
    for f in readdir(dir; join = true)
        occursin(r"uw16_debts_[a-z]+\.csv$", f) || continue
        lines = readlines(f)
        head = split(lines[1], ",")
        for l in lines[2:end]
            c = split(l, ",")
            rows[(String(c[1]), parse(Int, c[2]))] = Dict(String(head[i]) => parse(Float64, c[i]) for i in 3:length(c))
        end
    end
    rows
end

function uw16d_report(dir)
    rows = uw16d_read(dir)
    seeds(a) = sort!([s for (b, s) in keys(rows) if b == a])
    col(a, k) = [rows[(a, s)][k] for s in seeds(a)]
    function ci(x)
        m, se = mean(x), std(x) / sqrt(length(x))
        (m, m - uw16d_t(length(x) - 1) * se, m + uw16d_t(length(x) - 1) * se)
    end
    fmt(x) = @sprintf("%.2f [%.2f, %.2f]", ci(x)...)
    arms = unique(first.(keys(rows)))
    ref(a) = startswith(a, "stress") ? "stress_off" : "off"
    keys_ = ("floor_h", "median_h", "floor_u", "median_u", "peak_change", "deaths", "actions", "debt_months", "debt_acts", "debt_acts_paying", "debt_pledges", "overspent", "beyond_own", "unmet_harm")
    for s in seeds("off"), a in arms
        haskey(rows, (a, s)) && (rows[(a, s)]["peak_change"] = rows[(a, s)]["peak_u"] - rows[(a, s)]["peak_u0"])
    end
    println("## Means by arm (", length(seeds("off")), " seeds)\n")
    println("| arm | ", join(keys_, " | "), " | charged | paid | owed | unpaid |")
    println("|", "---|"^(length(keys_) + 5))
    for a in sort(arms)
        println("| ", a, " | ", join((@sprintf("%.3g", mean(col(a, k))) for k in keys_), " | "), " | ",
                join((@sprintf("%.3g", mean(col(a, k))) for k in ("charged", "paid", "owed", "unpaid")), " | "), " |")
    end
    println("\n## Paired differences from the build before (mean [z = 2, t-inflated])\n")
    dk = ("floor_h", "median_h", "floor_u", "median_u", "peak_change", "deaths", "actions", "debt_months", "debt_acts", "debt_acts_paying", "unmet_harm", "repaired")
    println("| arm | ", join(dk, " | "), " |")
    println("|", "---|"^(length(dk) + 1))
    for a in sort(arms)
        a in ("off", "stress_off") && continue
        println("| ", a, " | ", join((fmt(col(a, k) .- col(ref(a), k)) for k in dk), " | "), " |")
    end
    println("\n## Predictions' counts, pooled over seeds\n")
    println("| arm | debtors12 | still active | big bills | acted within a year | paid rose yearly (of those a year or more) | conservation gap |")
    println("|---|---|---|---|---|---|---|")
    for a in sort(arms)
        t(k) = Int(sum(col(a, k)))
        gap = maximum(abs.(col(a, "charged") .- col(a, "paid") .- col(a, "owed") .- col(a, "unpaid")) ./ max.(col(a, "charged"), 1.0))
        println("| ", a, " | ", t("debtors12"), " | ", t("debtors12_active"), " | ", t("big_bills"), " | ", t("big_acted"), " | ",
                t("big_rising"), " of ", t("big_rising_of"), " | ", @sprintf("%.1e", gap), " |")
    end
end

if abspath(PROGRAM_FILE) == @__FILE__()
    length(ARGS) >= 2 && ARGS[1] == "--report" ? uw16d_report(ARGS[2]) : uw16d_main(ARGS)
end
