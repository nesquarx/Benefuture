# UW5 (8.221): why births lower adults' floors and medians (8.219, unverified). Diagnosis only; no rule or default changes.
# Measurement design, committed before any measuring run (2026-12-23):
#   Metric: the adults' cell of the life-stage groups (maturity to 65) at the last record, floor and median of understanding
#     and happiness, 120 steps, mixed start in every arm. No birth matures within 120 steps, so the cell holds the same
#     founders in every arm. The gap of an arm is arm - `nobirth`, paired by seed.
#   Routes (each a name in `BenefutureSim.POP_DIAG`, off for newcomers only, i.e. beings born during the run):
#     plan    actions leave newcomers untouched (their cost, resource draw, measured value and screened effect go with it)
#     cost    newcomers are touched but cost and draw nothing (a part of `plan`)
#     screen  G screens plans on the founders alone
#     teach   newcomers take no lesson places
#     support no care units drawn and nothing minted for newcomers
#     care    no stage settlement, care price or care record for newcomers
#     hazard  hazards, side effects and dumped harm miss newcomers
#     gov     the floors and per-being levels governance and the unified world read hold founders only
#   Arms: `nobirth`, `on` (all routes), `x_<r>` (`on` with route r off), `o_<r>` (`on` with only route r left on: the others
#     of the seven off), `x_all` (all seven off), `x_cost`.
#   Identity check (the placebo: births that exist and touch nothing): in `x_all` every adults' cell at every record equals
#     `nobirth`'s, bit for bit. If not, a route is missing or pairing is lost, and the residual is reported.
#   Accounted: |mean gap of `x_all`| <= 1.0 on each of the four statistics. A route carries more than half of a statistic when
#     turning it off removes more than half the `on` gap (mean, `x_<r>`) and the mean gap of `o_<r>` is more than half too.
#   Seeds: 8 first (1:8, local), then 1:64 for `on`, `nobirth`, `x_all` and every route whose |x_<r> - on| or |o_<r>| is at
#     least 1.0 on some statistic at 8 seeds; z = 2 (t-inflated). No seeds added or dropped after reading.
#   Seen before this commit: one smoke seed (1) of `nobirth`, `on`, `x_all`, used to make `x_all` identical to `nobirth`.
#   Predictions: COORDINATION UW5 (not reworded here).
# Usage: julia --project=sim -t 2 sim/battery/pop_gates_uw5.jl --seeds 1:8 --shard 1 --out results [--arms a,b]
include(joinpath(@__DIR__, "pop_gates_uw4.jl"))
using Base.ScopedValues: with

const UW5_ROUTES = (:plan, :screen, :teach, :support, :care, :hazard, :gov)
const UW5_ARMS = vcat([:nobirth, :on, :x_all, :x_cost], [Symbol(:x_, r) for r in UW5_ROUTES], [Symbol(:o_, r) for r in UW5_ROUTES])

uw5_off(arm) = arm === :x_all ? collect(UW5_ROUTES) : startswith(string(arm), "x_") ? [Symbol(string(arm)[3:end])] :
               startswith(string(arm), "o_") ? Symbol[r for r in UW5_ROUTES if r !== Symbol(string(arm)[3:end])] : Symbol[]

# Returns the reading and the adults' cell at every record (for the identity check).
function uw5_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    on, over = UW4_ARMS[arm === :nobirth ? :nobirth : :on]
    h = POP_HORIZONS[steps]
    with(BenefutureSim.POP_DIAG => uw5_off(arm)) do
        w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = on)
        tr = run_coupled(with_fields(w.econ, over), w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true, unified = w.unified)
        pop = tr.pop
        cell(rows, l) = only(filter(r -> r.grouping == :life_stage && r.group == l, rows))
        path = [(c = cell(g, :adult); (c.n, c.floor_u, c.floor_h, c.median_u, c.median_h)) for g in pop.groups]
        a, o = cell(pop.groups[end], :adult), cell(pop.groups[end], :older)
        ((floor_u = a.floor_u, floor_h = a.floor_h, median_u = a.median_u, median_h = a.median_h, n = a.n,
          old_floor_u = o.floor_u, old_floor_h = o.floor_h, births = pop.births, lessons = pop.lessons), path)
    end
end

function uw5_main(args = ARGS; steps::Integer = 120, name::String = "pop_gates_uw5")
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1:8"), ":"))
    shard, out = get(opt, "--shard", "0"), get(opt, "--out", "results")
    arms = Symbol.(split(get(opt, "--arms", join(UW5_ARMS, ",")), ","))
    jobs = [(a, s) for s in lo:hi for a in arms]
    rows, paths = Vector{Any}(undef, length(jobs)), Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed (rows[i], paths[i]) = uw5_reading(jobs[i][2], jobs[i][1]; steps = steps)
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    open(joinpath(out, "$name.$shard.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","), ",identical_to_nobirth")
        for (i, (j, r)) in enumerate(zip(jobs, rows))
            k = findfirst(==((:nobirth, j[2])), jobs)
            same = k === nothing ? "" : string(isequal(paths[i], paths[k]))
            println(io, j[1], ",", j[2], ",", join((@sprintf("%.17g", v) for v in values(r)), ","), ",", same)
        end
    end
    print(read(joinpath(out, "$name.$shard.csv"), String))   # the job log is the fallback when artifacts cannot be fetched
end

abspath(PROGRAM_FILE) == @__FILE__() && uw5_main()
