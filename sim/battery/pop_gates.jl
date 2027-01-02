# UW1 (8.211): the living population in the composed :bf world, pop on against off, with ablations.
# Arms run on the same seeds (paired). Gates, margins, seed rule and predictions are fixed here before measuring.
#
# Gates for `pop = true` as the :bf default, on seeds 1:64, z = 2 (t-inflated), differences on - off:
#   floor_u, floor_h, median_u, median_h, peak_u: non-inferior, lower bound > -3.0
#   worst_drop (harm's peak): upper bound < +2.0
#   gov_acc: equivalent within 0.02
# All must hold; a pass is replicated on seeds 65:128 before the default changes. Smallest effects in an ablation:
# 1.0 for levels, 2.0 for worst_drop, 0.01 for gov_acc. The first 16 seeds are reported against 8.203.
#
# Predictions (before the first run):
#   on - off: at least one gate fails at 16 seeds (0.6); gov_acc equivalent at 64 (0.8); worst_drop median within 2.0 (0.75);
#             floor_h mean difference negative, between -4 and 0 (0.6).
#   inert (coupling on, every population process off): identical to off in every seed (0.7).
#   nobirth: floor_h difference from off within 1.0 (0.5); worst_drop median difference 0 (0.7).
#   nobase (no baseline levy): floor_h differs from on by less than 1.0 (0.6).
#   nodeath: every level within 1.0 of on (0.8).
# Added after the first 64-seed run (worst_drop on-off: median 0, se 4.4, paired correlation 0.02; nobirth-off 1.00):
#   pad: worst_drop paired correlation with off below 0.3 and se above 3 (0.85): adding one bystander re-rolls the
#        hazard lottery, so harm's-peak spread is lost pairing, not the population.
# Added before the run with the common-random-numbers fix (8.211; pad - off read corr 0.00, se 3.8, as predicted):
#   worst_drop on - off: paired correlation above 0.8 (0.75), se below 1.5 (0.7), upper bound below +2.0 (0.55);
#   every gate passes on seeds 1:64 (0.5); off arm bit-identical to the earlier runs (0.95).
#   noteach (no research, no lessons): floor_u gain over off goes to under 1.0 (0.9); floor_h rises over on by 1.0 (0.3).
#
#
# UW2 (8.213): the demography is now monthly (`demography.jl`). Fixed before any gate run on it (2026-12-22):
#   horizons: 120 steps (24-step epochs, 60 decisions, as above) and 1,200 steps (25-step epochs, 1,200 decisions, the
#     century spec of long_horizon.jl), here run by pop_gates_long.jl; arms off and on (the ablations stay available by --arms).
#   gates: the seven above with the same margins and z = 2, at both horizons; at 1,200 steps also headcount: the living at the
#     end within 0.5 to 2 times the 120 founders in every seed, read beside the floors (floors over the living rise when the
#     lowest die).
#   seeds: 1:64, a pass replicated on 65:128, at both horizons; no seeds added or dropped after reading.
#   `pop = true` becomes the :bf default only if every gate passes, and replicates, at both horizons.
#   Predictions: COORDINATION UW2 (headcount at 1,200 within 0.5-2x 0.7; 120-step gates pass 0.85; all pass at 1,200 0.35).
#
# UW3 (8.216, 8.217): births with no upfront escrow (`pop_support = :priced`, now the living population's demography). Fixed
# before any gate run on it (2026-12-23):
#   arms off and on (priced); `escrow` (the upfront escrow, same build) read beside them as the control, no gate.
#   horizons, gates, margins, z, seeds 1:64 and replication on 65:128: as UW2 above; headcount at 1,200 within 0.5 to 2
#     times the founders in every seed, read beside the floors. `pop = true` becomes the default only if all pass at both.
#   Metrics added: `refused_money` (births refused for the causer's lack of currency; structural, 0 in every seed), births,
#     refused_capacity, refused_choice; `gap_share` = unattributed shortfall (sum over settled stages of the negative part,
#     levels) over the expected outcome the support is drawn against (sum of predicted stage growth), the "support value";
#     its net reading `net_gap_share` = (shortfall - unattributed surplus) / expected; mildly imperfect world = the default
#     care, makeup and measurement noise. The 10% line is the smallest effect: the mean over seeds, z = 2, upper bound.
#   Predictions: COORDINATION UW3 (no money refusal 0.9; headcount 0.6; 120-step gates but perhaps peak 0.7; all at 1,200 0.3;
#     gap under 10% 0.5; default identical 0.97). Expected also: no causer refused for money under escrow's own control (no).
# Usage: julia --project=sim -t 4 sim/battery/pop_gates.jl --seeds 1:64 --shard 1 --out results [--arms off,on]
using BenefutureSim, Printf

ENV["BF_WORLD_ONLY"] = "1"
include(joinpath(@__DIR__, "long_horizon.jl"))

const POP_ARMS = [
    :off => (false, (;)),
    :on => (true, (;)),
    :escrow => (true, (pop_support = :escrow, pop_mixed_start = false)),
    :inert => (true, (pop_p_birth = 0.0, pop_birth_per_being = 0.0, pop_life_table = Float64[], pop_p_research = 0.0, pop_lessons = 0, pop_birth_baseline = false)),
    :nobirth => (true, (pop_p_birth = 0.0, pop_birth_per_being = 0.0)),
    :nobase => (true, (pop_birth_baseline = false,)),
    :nodeath => (true, (pop_life_table = Float64[],)),
    :noteach => (true, (pop_p_research = 0.0, pop_lessons = 0)),
    # pad: inert plus one bystander admitted at step 1, so only the length of the per-being draws changes.
    :pad => (true, (pop_p_birth = 0.0, pop_birth_per_being = 0.0, pop_life_table = Float64[], pop_p_research = 0.0, pop_lessons = 0, pop_birth_baseline = false,
                    pop_accession = [(1, [60.0], [60.0])])),
]

with_fields(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

# Every act carried out: `exec_step` logs only the act G chose in the legacy phase, not the others the legacy funder pays for (8.273).
acts_done(e) = length(e.exec_step) + max(0, e.legacy_executed - e.init_executed)

const POP_HORIZONS = Dict(120 => (epoch = 24, decisions = 60), 1200 => (epoch = 25, decisions = 1200))

# The UW3 readings (zeros with no living population or under the escrow).
function uw3_reading(pop)
    x = pop === nothing ? nothing : pop.support
    share(v) = x === nothing || x.expected <= 0 ? 0.0 : v / x.expected
    (refused_money = pop === nothing ? 0 : pop.refused_money, refused_capacity = x === nothing ? 0 : x.refused_capacity,
     refused_choice = x === nothing ? 0 : x.refused_choice, gap_share = share(x === nothing ? 0.0 : x.gap),
     net_gap_share = share(x === nothing ? 0.0 : x.gap - x.surplus_unattributed), support = x === nothing ? 0.0 : x.support,
     causer_paid = x === nothing ? 0.0 : x.causer_paid, conduct_gain = x === nothing ? 0.0 : x.conduct_gain,
     conduct_loss = x === nothing ? 0.0 : x.conduct_loss, earned = x === nothing ? 0.0 : x.earned)
end

function pop_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    on, over = Dict(POP_ARMS)[arm]
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = on)
    tr = run_coupled(with_fields(w.econ, over), w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true, unified = w.unified)
    sp = tr.success
    pop = tr.pop
    (floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, growth_peak_u = sp.peak_u,
     peak_falls = length(tr.econ_trace.peak_falls), peak_fall_sum = sum((f.drop for f in tr.econ_trace.peak_falls); init = 0.0),
     worst_drop = sp.worst_drop, gov_acc = tr.gov_acc,
     alive = pop === nothing ? 120 : pop.population_alive, births = pop === nothing ? 0 : pop.births,
     uw3_reading(pop)...,  admitted = pop === nothing ? 0 : pop.accessions_admitted, deaths = pop === nothing ? 0 : pop.deaths, degraded = length(tr.degraded))
end

function pop_main(args = ARGS; steps::Integer = 120, name::String = "pop_gates")
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1:2"), ":"))
    shard, out = get(opt, "--shard", "0"), get(opt, "--out", "results")
    arms = Symbol.(split(get(opt, "--arms", "off,on"), ","))
    jobs = [(a, s) for s in lo:hi for a in arms]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = pop_reading(jobs[i][2], jobs[i][1]; steps = steps)
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")   # progress in the job log
        println(join((jobs[i][1], jobs[i][2], values(rows[i])...), ","))
        flush(stdout)
    end
    mkpath(out)
    open(joinpath(out, "$name.$shard.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((@sprintf("%.17g", v) for v in values(r)), ","))
        end
    end
    # Echo to the job log, the fallback when artifacts cannot be fetched.
    print(read(joinpath(out, "$name.$shard.csv"), String))
end

abspath(PROGRAM_FILE) == @__FILE__() && pop_main()
