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
# Usage: julia --project=sim -t 4 sim/battery/pop_gates.jl --seeds 1:64 --shard 1 --out results
using BenefutureSim, Printf

ENV["BF_WORLD_ONLY"] = "1"
include(joinpath(@__DIR__, "long_horizon.jl"))

const POP_ARMS = [
    :off => (false, (;)),
    :on => (true, (;)),
    :inert => (true, (pop_p_birth = 0.0, pop_lifespan = 0, pop_p_research = 0.0, pop_lessons = 0, pop_birth_baseline = false)),
    :nobirth => (true, (pop_p_birth = 0.0,)),
    :nobase => (true, (pop_birth_baseline = false,)),
    :nodeath => (true, (pop_lifespan = 0,)),
    :noteach => (true, (pop_p_research = 0.0, pop_lessons = 0)),
    # pad: inert plus one bystander admitted at step 1, so only the length of the per-being draws changes.
    :pad => (true, (pop_p_birth = 0.0, pop_lifespan = 0, pop_p_research = 0.0, pop_lessons = 0, pop_birth_baseline = false,
                    pop_accession = [(1, [60.0], [60.0])])),
]

with_fields(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

function pop_reading(seed::Integer, arm::Symbol)
    on, over = Dict(POP_ARMS)[arm]
    w = world(seed; arm = :bf, stress = :stressed, steps = 120, decisions = 60, pop = on)
    tr = run_coupled(with_fields(w.econ, over), w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp = tr.success
    pop = tr.pop
    (floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, peak_u = sp.peak_u,
     worst_drop = sp.worst_drop, gov_acc = tr.gov_acc,
     births = pop === nothing ? 0 : pop.births, admitted = pop === nothing ? 0 : pop.accessions_admitted, deaths = pop === nothing ? 0 : pop.deaths, degraded = length(tr.degraded))
end

function pop_main(args = ARGS)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1:2"), ":"))
    shard, out = get(opt, "--shard", "0"), get(opt, "--out", "results")
    jobs = [(a, s) for s in lo:hi for (a, _) in POP_ARMS]
    rows = Vector{Any}(undef, length(jobs))
    Threads.@threads :dynamic for i in eachindex(jobs)
        rows[i] = pop_reading(jobs[i][2], jobs[i][1])
    end
    mkpath(out)
    open(joinpath(out, "pop_gates.$shard.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((@sprintf("%.17g", v) for v in values(r)), ","))
        end
    end
    # Echo to the job log, the fallback when artifacts cannot be fetched.
    print(read(joinpath(out, "pop_gates.$shard.csv"), String))
end

abspath(PROGRAM_FILE) == @__FILE__() && pop_main()
