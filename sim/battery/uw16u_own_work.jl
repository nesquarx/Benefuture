# UW16 step 3.4b (8.254, 8.261; P116): the actor learns from those it works with, judged against the four predictions fixed in
# COORDINATION before any code. `:bf` unified, `:stressed`, the living population, 120 months, births on, paired on seeds. `on` is
# the world as it is; `off` is `own_work = false`, the build of step 3.3 bit for bit. Both arms are read with the measurement
# diagnosis `:work_log` (no random draw, no state written). Readings over the whole run and from the month Benefuture's own pricing
# starts (each arm's own). The first build (which also read `use` from the records) is in `uw16u_own_work_build1.csv`.
# Usage: julia --project=sim -t 4 sim/battery/uw16u_own_work.jl --seeds 1933:1964 --out sim/battery/results
#        julia --project=sim sim/battery/uw16u_own_work.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW16U_ARMS = (on = true, off = false)

function uw16u_reading(seed::Integer, on::Bool; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, own_work = on)
    tr = Base.ScopedValues.with(BenefutureSim.POP_DIAG => [:work_log]) do
        run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                    unified = w.unified)
    end
    e = tr.econ_trace
    lv = e.pop.levels
    start = e.converge_step
    k = clamp(start + 1, 1, length(lv))   # `levels[1]` is the founding state
    after = lv[k:end]
    z = lv[end]
    base = (start = start, acts = length(e.exec_agent), priced = length(e.chosen_step),
            rate = length(e.chosen_step) / steps, rate_after = count(>=(start), e.chosen_step) / max(1, steps - start),
            floor_u = z.floor_u, median_u = z.median_u, floor_h = z.floor_h, median_h = z.median_h, sd_u0 = lv[1].sd_u,
            floor_u_all = mean(x.floor_u for x in lv[2:end]), median_u_all = mean(x.median_u for x in lv[2:end]),
            floor_h_all = mean(x.floor_h for x in lv[2:end]), median_h_all = mean(x.median_h for x in lv[2:end]),
            floor_u_after = mean(x.floor_u for x in after), median_u_after = mean(x.median_u for x in after),
            floor_h_after = mean(x.floor_h for x in after), median_h_after = mean(x.median_h for x in after),
            deaths = e.pop.deaths, births = e.pop.births, alive = e.pop.population_alive, actors_dead = count(e.dead))
    ap = e.actor_person
    log = e.work_log
    sd = LearningParams().sd
    use = log.use
    months(r) = sum(ap.band_months[r])
    share(r) = sum(use.band_use[r]) / max(1, sum(use.band_grown[r]))
    # the recorded share (what the records show), read in both arms; `use` itself is the constant half with the switch off
    people = use.person
    recorded = sum(x.used for x in people) / max(1, sum(x.months for x in people))
    # grown from the start to the end, by the share of months reached or acting: the fifth least and the fifth most
    stayed = [x for x in people if x.alive && x.months == steps]
    order = sortperm([x.busy / x.months for x in stayed]; alg = MergeSort)
    k = max(1, length(order) ÷ 5)
    change(ix) = mean((stayed[i].last - stayed[i].start) / sd for i in ix)
    busy(ix) = mean(stayed[i].busy / stayed[i].months for i in ix)
    byfifth(j) = mean(stayed[i].used / stayed[i].months for i in order[((j - 1) * k + 1):(j == 5 ? length(order) : j * k)])
    ages = (15:19, 20:29, 30:39, 40:49, 50:64, 65:90)
    bandsof(a) = (first(a) ÷ 5 + 1):min(25, last(a) ÷ 5 + 1)
    ageband = (bandsof(15:19), bandsof(20:29), bandsof(30:39), bandsof(40:49), bandsof(50:64), bandsof(65:90))
    merge(base, (share_in_use = sum(use.band_use) / max(1, sum(use.band_grown)), share_recorded = recorded,
                 use_15_19 = share(ageband[1]), use_20_29 = share(ageband[2]), use_30_39 = share(ageband[3]), use_40_49 = share(ageband[4]),
                 use_50_64 = share(ageband[5]), use_65_up = share(ageband[6]),
                 used_fifth1 = byfifth(1), used_fifth2 = byfifth(2), used_fifth3 = byfifth(3), used_fifth4 = byfifth(4), used_fifth5 = byfifth(5),
                 stayed = length(stayed), busy_least = busy(order[1:k]), busy_most = busy(order[(end - k + 1):end]),
                 change_least = change(order[1:k]), change_most = change(order[(end - k + 1):end]),
                 per_year_35_45 = 12 * sum(log.band_gain[8:9]) / months(8:9) / sd, per_year_grown = 12 * sum(log.band_gain) / months(1:25) / sd,
                 gain_work = (sum(x.gain for x in log.acts) + log.worked.learned) / sd, gain_own = log.worked.learned / sd,
                 worked_acts = log.worked.acts,
                 forgot = e.pop.body.faded / sd, breach = sum(x.above for x in log.acts) + log.worked.above, peak_raises = log.peak_raises, peak_rise = log.peak_rise / sd,
                 peak_u = z.peak_u))
end

"Spearman's rank correlation, ties sharing their mean rank."
function spearman(x, y)
    rank(v) = [count(<(z), v) + (count(==(z), v) + 1) / 2 for z in v]
    length(x) > 2 && !allequal(x) && !allequal(y) ? cor(rank(x), rank(y)) : 0.0
end

function uw16u_main(args)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1701:1702"), ":"))
    out = get(opt, "--out", joinpath(@__DIR__, "results"))
    jobs = [(a, s) for s in lo:hi for a in keys(UW16U_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    mkpath(joinpath(@__DIR__, "state"))
    pt = progress_tracker(joinpath(@__DIR__, "state", "uw16u_own_work.progress"), "uw16u_own_work", length(jobs); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw16u_reading(jobs[i][2], getfield(UW16U_ARMS, jobs[i][1]))
        progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, string(jobs[i]))
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    progress_finish!(pt)
    mkpath(out)
    open(joinpath(out, "uw16u_own_work.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

function uw16u_report(dir)
    lines = readlines(joinpath(dir, "uw16u_own_work.csv"))
    head = split(lines[1], ",")
    rows = Dict{Tuple{String,Int},Dict{String,Float64}}()
    for l in lines[2:end]
        c = split(l, ",")
        rows[(String(c[1]), parse(Int, c[2]))] = Dict(String(head[i]) => parse(Float64, c[i]) for i in 3:length(c))
    end
    seeds = sort!(unique(last.(keys(rows))))
    n = length(seeds)
    col(a, k) = [rows[(a, s)][k] for s in seeds]
    t = 2.0 * (1 + 1.25 / max(n - 1, 1))
    function ci(x)
        m, se = mean(x), std(x) / sqrt(length(x))
        @sprintf("%.3f [%.3f, %.3f]", m, m - t * se, m + t * se)
    end
    println("seeds ", n, "; mean population SD of understanding at the start ", round(mean(col("on", "sd_u0")); digits = 3))
    println("\n| reading | off | on | on minus off |\n|---|---|---|---|")
    for k in ("start", "acts", "priced", "rate_after", "floor_u", "median_u", "peak_u", "floor_h", "median_h", "floor_u_all",
              "median_u_all", "floor_h_all", "median_h_all", "floor_u_after", "median_u_after", "floor_h_after", "median_h_after", "deaths",
              "births", "alive", "actors_dead", "share_in_use", "share_recorded", "use_15_19", "use_20_29", "use_30_39", "use_40_49",
              "use_50_64", "use_65_up", "used_fifth1", "used_fifth2", "used_fifth3", "used_fifth4", "used_fifth5", "stayed", "busy_least",
              "busy_most", "change_least", "change_most", "per_year_35_45", "per_year_grown", "gain_work", "gain_own", "worked_acts", "forgot",
              "breach", "peak_raises", "peak_rise")
        println("| ", k, " | ", @sprintf("%.4f", mean(col("off", k))), " | ", @sprintf("%.4f", mean(col("on", k))), " | ", ci(col("on", k) .- col("off", k)), " |")
    end
    for k in ("floor_u", "median_u", "floor_u_all", "median_u_all", "floor_u_after", "median_u_after")
        println("| ", k, " in start SDs | | | ", ci((col("on", k) .- col("off", k)) ./ col("off", "sd_u0")), " |")
    end
    for k in ("acts",)
        println(k, ", relative %: ", ci(100 .* (col("on", k) .- col("off", k)) ./ col("off", k)))
    end
    for a in ("off", "on")
        println(a, ": work at 35 to 45, SD a year ", ci(col(a, "per_year_35_45")), "; work raises the peak, times a run ", ci(col(a, "peak_raises")))
    end
end

if abspath(PROGRAM_FILE) == @__FILE__()
    length(ARGS) >= 2 && ARGS[1] == "--report" ? uw16u_report(ARGS[2]) : uw16u_main(ARGS)
end
