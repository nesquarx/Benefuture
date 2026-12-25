# UW12 (8.231): the dead left out, births against care and reserve, world ages and births, deaths at every age, a short rehearsal.
# The predictions are those of the COORDINATION row UW12, fixed 2026-12-24 before any code (the birth reserve of 8.232 was added
# after them). `:bf` unified world with its stress events, one step one month, seeds paired, z = 2, Student-t inflated.
#
# Arms, 120 steps, seeds 501:532:
#   nobirth    living population, no birth proposed
#   births     living population (the build as it is)
#   deadseen   as `births`, the dead counted as before (`POP_DIAG = [:dead_seen]`, diagnosis)
#   buffer0    as `births`, no reserve (`pop_birth_buffer = 0`)
#   longreh    as `births`, the rehearsal run over every step (the old one), for timing and the claims' inputs
# Headcount only, 1,200 steps, seeds 501:524: births, buffer0.
#
# Read: births, deaths, headcount; founders' (the first 120 beings') mean growth of understanding, and the growth of their floor,
# median and peak of understanding and happiness; the success pattern; real falls of the peak by cause; refusals.
#   P1  births 18 to 23 and deaths 7 to 12 per run.        P2  125 to 140 alive at step 120.
#   P3  at 1,200 steps headcount above 120 in at least 80% of seeds.
#   P4  founders' growth of understanding 5% to 12% lower with births than without; no real fall of any level caused by a birth.
#   P5  `deadseen` against `births`: no level moves by 3 or more.
#   P6  wall time of one run at least 40% lower than with the long rehearsal (timed one at a time after a warm-up run).
# Run: julia -t 3 --project=sim sim/battery/uw12_population.jl        (rows to sim/battery/results/uw12_population*.csv)
#      julia --project=sim sim/battery/uw12_population.jl --report    (reads the CSVs)
# The arms were rerun after 8.239 on GitHub's runners (`pop_gates_uw12.jl`, `pop_gates_uw12_long.jl`); the timing rows are
# those of the local run, before 8.239.
using BenefutureSim, Printf, Statistics
using Base.ScopedValues: with

ENV["BF_WORLD_ONLY"] = "1"
include(joinpath(@__DIR__, "pop_gates.jl"))

const UW12_OUT = joinpath(@__DIR__, "results")
const UW12_ARMS = (:nobirth, :births, :deadseen, :buffer0, :longreh)
const UW12_LONG = (:births, :buffer0)
const FOUNDERS = 120

function uw12_run(seed, arm; steps = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
    over = arm == :nobirth ? (pop_p_birth = 0.0, pop_birth_per_being = 0.0) : arm == :buffer0 ? (pop_birth_buffer = 0.0,) : (;)
    unified = arm == :longreh ? BenefutureSim._with_fields(w.unified, Dict{Symbol,Any}(:rehearsal_steps => steps)) : w.unified
    with(BenefutureSim.POP_DIAG => (arm == :deadseen ? [:dead_seen] : Symbol[])) do
        run_coupled(with_fields(w.econ, over), w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions,
                    continuous = true, unified = unified)
    end
end

function uw12_row(seed, arm; steps = 120)
    secs = @elapsed tr = uw12_run(seed, arm; steps = steps)
    e, sp, pop = tr.econ_trace, tr.success, tr.pop
    u0, h0 = e.start_u[1:FOUNDERS], e.start_h[1:FOUNDERS]
    u1, h1 = e.being_u[1:FOUNDERS], e.being_h[1:FOUNDERS]
    q = 0.1
    growth(f, a, b) = f(b) - f(a)
    flo(x) = BenefutureSim.floor_quantile(x, q)
    falls = e.peak_falls
    causes = (:work, :side_effect, :hazard, :prevention, :repair, :teaching, :research, :death)
    (arm = arm, seed = seed, steps = steps, seconds = secs, births = pop.births, deaths = pop.deaths, alive = pop.population_alive,
     refused_capacity = pop.support.refused_capacity, refused_choice = pop.support.refused_choice,
     f_growth_u = mean(u1) - mean(u0), f_growth_h = mean(h1) - mean(h0),
     f_floor_u = growth(flo, u0, u1), f_floor_h = growth(flo, h0, h1), f_median_u = growth(median, u0, u1),
     f_median_h = growth(median, h0, h1), f_peak_u = growth(maximum, u0, u1), f_peak_h = growth(maximum, h0, h1),
     floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, growth_peak_u = sp.peak_u,
     peak_falls = length(falls), peak_fall_sum = sum((f.drop for f in falls); init = 0.0),
     (; (Symbol(:falls_, c) => count(f -> f.cause === c, falls) for c in causes)...)...,
     p_informed = tr.unified.econ_inputs.p_informed, p_side = tr.unified.econ_inputs.p_side)
end

function uw12_write(path, rows)
    open(path, "w") do io
        println(io, join(keys(rows[1]), ","))
        for r in rows
            println(io, join((v isa AbstractFloat ? @sprintf("%.17g", v) : string(v) for v in values(r)), ","))
        end
    end
end

function uw12_read(path)
    lines = readlines(path); names = Tuple(Symbol.(split(lines[1], ",")))
    [NamedTuple{names}(Tuple(k == 1 ? Symbol(v) : parse(Float64, v) for (k, v) in enumerate(split(l, ",")))) for l in lines[2:end]]
end

function uw12_batch(jobs, path, label; steps)
    rows = Vector{Any}(undef, length(jobs))
    pt = progress_tracker(joinpath(@__DIR__, "state", "$label.progress"), label, length(jobs); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        rows[i] = uw12_row(jobs[i][2], jobs[i][1]; steps = steps)
        progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, string(jobs[i]))
        println("done ", jobs[i], " in ", round(rows[i].seconds; digits = 1), " s"); flush(stdout)
        lock(pt.lock) do   # rows so far, so a stopped run keeps them
            uw12_write(path, [rows[k] for k in eachindex(rows) if isassigned(rows, k)])
        end
    end
    progress_finish!(pt)
    uw12_write(path, rows)
    rows
end

function uw12_report()
    rows = uw12_read(joinpath(UW12_OUT, "uw12_population.csv"))
    timing = uw12_read(joinpath(UW12_OUT, "uw12_population_timing.csv"))
    long = uw12_read(joinpath(UW12_OUT, "uw12_population_long.csv"))
    of(rs, a) = sort([r for r in rs if r.arm === a]; by = r -> r.seed)
    col(a, k; rs = rows) = Float64[getfield(r, k) for r in of(rs, a)]
    ms(x) = @sprintf("%.3f ± %.3f", mean(x), std(x) / sqrt(length(x)))
    keys_ = [k for k in keys(rows[1]) if k ∉ (:arm, :seed, :steps)]
    arms = [a for a in UW12_ARMS if any(r -> r.arm === a, rows)]   # the long rehearsal is run locally only
    println("== arm means ± se (n = ", length(of(rows, :births)), ")")
    for k in keys_
        println(rpad(k, 18), join((rpad("$a " * ms(col(a, k)), 36) for a in arms), " "))
    end
    println("\n== paired differences (mean ± se, significant at z = 2)")
    for (a, b) in ((:births, :nobirth), (:births, :deadseen), (:births, :buffer0), (:births, :longreh)), k in keys_
        b in arms || continue
        d = col(a, k) .- col(b, k)
        up, down = paired_effect(d; z = 2, direction = :up), paired_effect(d; z = 2, direction = :down)
        println(rpad("$a-$b", 18), rpad(k, 18), ms(d), up.significant ? " up" : down.significant ? " down" : "",
                "  max|d| ", @sprintf("%.4g", maximum(abs, d)))
    end
    b = of(rows, :births); n = length(b)
    share(f, rs) = (k = count(f, rs); p = proportion_interval(k, length(rs)); "$k/$(length(rs)) = $(round(p.p, digits = 3)) [$(round(p.lo, digits = 3)), $(round(p.hi, digits = 3))]")
    println("\n== predictions")
    println("P1 births ", ms(col(:births, :births)), " in 18..23: ", share(r -> 18 <= r.births <= 23, b),
            "; deaths ", ms(col(:births, :deaths)), " in 7..12: ", share(r -> 7 <= r.deaths <= 12, b))
    println("P2 alive ", ms(col(:births, :alive)), " in 125..140: ", share(r -> 125 <= r.alive <= 140, b))
    for a in UW12_LONG
        rs = of(long, a)
        println("P3 ", a, " alive at 1,200 ", ms(col(a, :alive; rs = long)), ", above 120: ", share(r -> r.alive > 120, rs),
                ", range ", extrema(col(a, :alive; rs = long)), ", births ", ms(col(a, :births; rs = long)), ", deaths ",
                ms(col(a, :deaths; rs = long)), ", refused for care ", ms(col(a, :refused_capacity; rs = long)))
    end
    g1, g0 = col(:births, :f_growth_u), col(:nobirth, :f_growth_u)
    rel = 1 .- g1 ./ g0
    println("P4 founders' growth of U: births ", ms(g1), ", nobirth ", ms(g0), "; ratio of means lower by ",
            @sprintf("%.2f%%", 100 * (1 - mean(g1) / mean(g0))), "; per seed ", ms(100 .* rel), " %")
    for k in (:f_growth_u, :f_growth_h, :f_floor_u, :f_floor_h, :f_median_u, :f_median_h, :f_peak_u, :f_peak_h)
        x, y = col(:births, k), col(:nobirth, k)
        println("   ", rpad(k, 12), "seeds falling with births ", count(<(0), x), ", without ", count(<(0), y),
                ", falling with births only ", count(i -> x[i] < 0 <= y[i], 1:n))
    end
    for k in (:floor_u, :floor_h, :median_u, :median_h, :growth_peak_u)
        q = equivalent(col(:births, k) .- col(:deadseen, k); margin = 3.0, z = 2)
        println("P5 ", rpad(k, 14), "births - deadseen ", @sprintf("%.3f [%.3f, %.3f]", q.mean, q.lo, q.hi), " within 3: ", q.equivalent)
    end
    t1, t0 = col(:births, :seconds; rs = timing), col(:longreh, :seconds; rs = timing)
    println("P6 seconds: short ", ms(t1), ", long ", ms(t0), "; lower by ", ms(100 .* (1 .- t1 ./ t0)), " %")
end

function uw12_main(args = ARGS)
    "--report" in args && return uw12_report()
    mkpath(UW12_OUT); mkpath(joinpath(@__DIR__, "state"))
    for a in UW12_ARMS
        uw12_row(500, a)   # warm-up
    end
    timing = [uw12_row(s, a) for s in 501:508 for a in (:births, :longreh)]   # one at a time
    uw12_write(joinpath(UW12_OUT, "uw12_population_timing.csv"), timing)
    println("timing done"); flush(stdout)
    uw12_batch([(a, s) for s in 501:532 for a in UW12_ARMS], joinpath(UW12_OUT, "uw12_population.csv"), "uw12_population"; steps = 120)
    uw12_batch([(a, s) for s in 501:524 for a in UW12_LONG], joinpath(UW12_OUT, "uw12_population_long.csv"), "uw12_population_long"; steps = 1200)
    uw12_report()
end

abspath(PROGRAM_FILE) == @__FILE__() && uw12_main()
