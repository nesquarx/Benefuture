# UW6 (8.222, 8.223): renewable resources with a moving extraction rate, and the 8.221 fixes. Measurement design, committed
# Since 8.231 (UW12) the expected-draw admission is gone and the care check takes a reserve: rerun the arms as published
# from commit 4a9d0fc9. On later code the old admission is read as the care check with no reserve.
# before any measuring run (2026-12-24). Seeds 1:64, paired, z = 2 (t-inflated); no seeds added or dropped after reading.
#   Arms (pop_gates_uw4's `off`, `nobirth`, `on`: no living population; living, mixed start, no births; with priced births):
#     <arm>          the new rules (renewable rate, draws by output, expected-draw admission, dead undrawn, paired streams)
#     <arm>_old      every one of them off (the 8.219 build: fixed stock, every covered head drawn, care units admission,
#                    dead drawn, old streams): checked bit-identical to that build on seeds off 1, nobirth 1, on 1, on 2.
#     <arm>_<fix>    one fix alone on top of `_old`: `dead`, `streams`, `draw`, `extract`.
#     on_careonly    the new rules with admission on care units only (ablation of admission).
#   Gates (8.211, on `on - nobirth`): floors and medians of understanding and happiness, adults' cell (maturity to 65) and
#     everyone's success pattern, and the peak of understanding, non-inferior within 3.0 (lower bound > -3.0); harm's peak
#     upper bound < +2.0; governance accuracy equivalent within 0.02. At 1,200 steps also headcount within 0.5 to 2 times 120
#     in every seed of `on`, and levels of `on` against `off` (the same gates).
#   Also: refused funded work (the economy's `budget_uncashable`; the first run read the coupled run's `degraded`, which
#     does not carry it, and is re-run for this column), the extraction rate at the end, births, births refused for capacity, living at the end.
#   Predictions: COORDINATION UW6 (not reworded here). "Refused funded work falls by at least half" is read as the mean of
#     `on` against `on_old` (and `nobirth` against `nobirth_old`). "Stopping the dead's draw alone" is `off_dead - off_old`
#     (nobody dies with the population off), and `nobirth_dead - nobirth_old`, where deaths happen, is read beside it.
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_uw6.jl --seeds 1:64 --shard 1 --out results [--arms a,b]
include(joinpath(@__DIR__, "pop_gates_uw4.jl"))
using Base.ScopedValues: with

const UW6_OLD = (extraction = :fixed, draw_rule = :per_head, pop_birth_buffer = 0.0)
const UW6_FIX = (dead = ((;), :dead), streams = ((;), :streams), draw = ((draw_rule = :by_output,), nothing),
                 extract = ((extraction = :renewable,), nothing))
# arm name => (base arm, parameter overrides, diagnostic switches)
function uw6_arm(name::Symbol)
    base, fix = (split(string(name), "_"; limit = 2)..., "")[1:2]
    base, fix = Symbol(base), Symbol(fix)
    fix === Symbol("") && return (base, (;), Symbol[])
    fix === :old && return (base, UW6_OLD, [:dead, :streams])
    fix === :careonly && return (base, (pop_birth_buffer = 0.0,), Symbol[])
    over, drop = UW6_FIX[fix]
    (base, merge(UW6_OLD, over), filter(!=(drop), [:dead, :streams]))
end
const UW6_ARMS = [:off, :nobirth, :on, :off_old, :nobirth_old, :on_old,
                  :off_dead, :nobirth_dead, :on_dead, :nobirth_streams, :on_streams, :off_streams,
                  :off_draw, :nobirth_draw, :on_draw, :off_extract, :nobirth_extract, :on_extract, :on_careonly]

function uw6_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    base, over, diag = uw6_arm(arm)
    on, params = UW4_ARMS[base]
    h = POP_HORIZONS[steps]
    with(BenefutureSim.POP_DIAG => diag) do
        w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = on)
        tr = run_coupled(with_fields(w.econ, merge(params, over)), w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true, unified = w.unified)
        sp, pop = tr.success, tr.pop
        cell(k) = pop === nothing ? NaN : (rs = filter(r -> r.grouping == :life_stage && r.group == :adult, pop.groups[end]); isempty(rs) ? NaN : Float64(getfield(only(rs), k)))
        (floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, peak_u = sp.peak_u,
         worst_drop = sp.worst_drop, gov_acc = tr.gov_acc,
         adult_floor_u = cell(:floor_u), adult_floor_h = cell(:floor_h), adult_median_u = cell(:median_u), adult_median_h = cell(:median_h),
         alive = pop === nothing ? 120 : pop.population_alive, births = pop === nothing ? 0 : pop.births, deaths = pop === nothing ? 0 : pop.deaths,
         refused_work = tr.econ_trace.budget_uncashable, resource_rate = tr.econ_trace.extraction_rate,
         refused_birth = pop === nothing || pop.support === nothing ? 0 : pop.support.refused_capacity)
    end
end

function uw6_main(args = ARGS; steps::Integer = 120, name::String = "pop_gates_uw6", arms = UW6_ARMS)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1:2"), ":"))
    shard, out = get(opt, "--shard", "0"), get(opt, "--out", "results")
    haskey(opt, "--arms") && (arms = Symbol.(split(opt["--arms"], ",")))
    jobs = [(a, s) for s in lo:hi for a in arms]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw6_reading(jobs[i][2], jobs[i][1]; steps = steps)
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    open(joinpath(out, "$name.$shard.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((@sprintf("%.17g", v) for v in values(r)), ","))
        end
    end
    print(read(joinpath(out, "$name.$shard.csv"), String))   # the job log is the fallback when artifacts cannot be fetched
end

abspath(PROGRAM_FILE) == @__FILE__() && uw6_main()
