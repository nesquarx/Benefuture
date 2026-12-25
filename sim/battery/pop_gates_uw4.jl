# UW4 (8.218): the living population with a mixed-age start (founders below maturity on the newborn path) and floors by
# privilege group. Measurement design, committed before any measuring run (2026-12-23):
#   Arms (paired seeds): `off` (no living population), `nobirth` (living, mixed start, no births), `on` (living, mixed
#     start, priced births), and at 120 steps `adult` (UW3's start: founders adults, priced births), the check of the shrink.
#   Gates: the seven of 8.211 on `on - nobirth`: floors and medians of understanding and happiness and the peak of
#     understanding non-inferior within 3.0 (lower bound > -3.0); harm's peak upper bound < +2.0; governance accuracy
#     equivalent within 0.02; z = 2 (t-inflated). At 1,200 steps also headcount within 0.5 to 2 times the 120 founders in
#     every seed of `on`, read beside the floors. There is no happiness peak (8.218). `on - off` is reported, not gated.
#   Groups (reported, never gates; [P]): life stage, recorded trait, supporter's holdings quarter, logged care, floor and
#     median of understanding and happiness at the last record, from the gates' readings. `group` cell differences are
#     `on - nobirth` over seeds where both arms have members.
#   Seeds 1:64, a pass replicated on 65:128 before any default changes; no seeds added or dropped after reading.
#   Predictions (COORDINATION UW4, registered before code): (P1) 120-step medians and floors of both pass (0.45);
#     (P2) the 120-step fall shrinks by at least half: |on - nobirth| <= half of UW3's |on - off| for floor_u (-9.52),
#     floor_h (-6.70), median_u (-9.21), median_h (-8.74) (0.75); (P3) peak_u still fails at 120 (0.6); (P4) within each
#     life stage present in both arms the gap is under half the net gap, for floors and medians of both (0.7);
#     (P5) 1,200-step floors still fail (0.65); (P6) default identical (0.97).
#   A missed prediction is ablated to a cause or reported unverified.
# Ablation (registered 2026-12-23 after the 120-step reading, before running; seeds 1:64, z = 2; arms paired with the
# main run's `off`, `nobirth`, `on`): P2 (shrink) and P4 (within-stage gap) missed.
#   A1 care units: dependants draw none. The floor_u and median_u gap `on - nobirth` falls under half its value (0.35).
#   A2 `nobirth_nounits - off` recovers at least a third of the mixed start's own fall (`nobirth - off` floor_u) (0.5).
#   A3 no care deficit or makeup: `nobirth_nocare - nobirth` and the `on - nobirth` gap each move by under 1.0 (0.8).
#   A4 the adult life stage's floor_u gap (the adults births do not compose) falls under half with no care units (0.35).
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_uw4.jl --seeds 1:64 --shard 1 --out results [--arms off,nobirth,on,adult]
include(joinpath(@__DIR__, "pop_gates.jl"))

const UW4_ARMS = Dict(:off => (false, (;)), :nobirth => (true, (pop_p_birth = 0.0, pop_birth_per_being = 0.0)),
                      :on => (true, (;)), :adult => (true, (pop_mixed_start = false,)),
                      :nobirth_nounits => (true, (pop_p_birth = 0.0, pop_birth_per_being = 0.0, pop_support_units = 0.0)),
                      :on_nounits => (true, (pop_support_units = 0.0,)),
                      :nobirth_nocare => (true, (pop_p_birth = 0.0, pop_birth_per_being = 0.0, pop_care_σ = 0.0, pop_makeup_σ = 0.0)),
                      :on_nocare => (true, (pop_care_σ = 0.0, pop_makeup_σ = 0.0)))
const UW4_GROUPS = (life_stage = (:child, :adult, :older), trait = (:marked, :unmarked), holdings = (:q1, :q2, :q3, :q4),
                    care = (:no_record, :deficit, :adequate))
const UW4_STATS = (:n, :floor_u, :floor_h, :median_u, :median_h, :held_floor_u, :held_floor_h)

function uw4_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    on, over = UW4_ARMS[arm]
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = on)
    tr = run_coupled(with_fields(w.econ, over), w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true, unified = w.unified)
    sp, pop = tr.success, tr.pop
    last_ = pop === nothing ? nothing : pop.groups[end]
    groups = NamedTuple{Tuple(Symbol(g, :_, l, :_, k) for g in keys(UW4_GROUPS) for l in UW4_GROUPS[g] for k in UW4_STATS)}(
        Tuple(last_ === nothing ? NaN :
              (rs = filter(r -> r.grouping == g && r.group == l, last_); isempty(rs) ? (k === :n ? 0.0 : NaN) : Float64(getfield(only(rs), k)))
              for g in keys(UW4_GROUPS) for l in UW4_GROUPS[g] for k in UW4_STATS))
    (floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, growth_peak_u = sp.peak_u,
     peak_falls = length(tr.econ_trace.peak_falls), peak_fall_sum = sum((f.drop for f in tr.econ_trace.peak_falls); init = 0.0),
     worst_drop = sp.worst_drop, gov_acc = tr.gov_acc,
     alive = pop === nothing ? 120 : pop.population_alive, births = pop === nothing ? 0 : pop.births, deaths = pop === nothing ? 0 : pop.deaths,
     degraded = length(tr.degraded), end_floor_u = tr.floor_u[end], end_floor_h = tr.floor_h[end], end_median_u = tr.median_u[end],
     end_median_h = tr.median_h[end], groups...)
end

function uw4_main(args = ARGS; steps::Integer = 120, name::String = "pop_gates_uw4")
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1:2"), ":"))
    shard, out = get(opt, "--shard", "0"), get(opt, "--out", "results")
    arms = Symbol.(split(get(opt, "--arms", steps == 120 ? "off,nobirth,on,adult" : "off,nobirth,on"), ","))
    jobs = [(a, s) for s in lo:hi for a in arms]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw4_reading(jobs[i][2], jobs[i][1]; steps = steps)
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

abspath(PROGRAM_FILE) == @__FILE__() && uw4_main()
