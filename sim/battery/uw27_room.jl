# How much of what each person could learn is left unlearnt, at the floor and over everyone (UW27, 8.297)? Each person's innate reach is a
# world truth read here only to measure: no rule sees it. It is recorded as the run asks for it (`expected_lead`, once a month for every
# grown being), so the run itself is unchanged. Rows are written as runs end; a rerun resumes.
# julia -t 1 --project=sim sim/battery/uw27_room.jl 6301:6324 out.csv [steps]      (one thread: the record is one global)
include("uw17_step7_attack_suite.jl")
@eval BenefutureSim const REACH_SEEN = Dict{Int,NTuple{2,Float64}}()
@eval BenefutureSim function expected_lead(known::Vector{Float64}, reach::Float64, b::Integer, ad)
    REACH_SEEN[Int(b)] = (known[b], reach)
    lead = 0.0
    for c in ad
        lead += learning_gain(known[b], reach, known[c], 1.0)
    end
    lead / length(ad)
end
const SEEDS = UnitRange(parse.(Int, split(ARGS[1], ":"))...)
const OUT = ARGS[2]
const STEPS = length(ARGS) > 2 ? parse(Int, ARGS[3]) : 600
Threads.nthreads() == 1 || error("run with -t 1")

function one_run(seed, arm)
    seen = BenefutureSim.REACH_SEEN; empty!(seen)
    log = Any[]
    w = world(seed; arm, stress = :stressed, steps = STEPS, decisions = STEPS ÷ 2)
    tr = run_coupled(with_fields(w.econ, (privilege_log = log,)), w.gov; seed, epoch = 24, coupled = true, m5_decisions = STEPS ÷ 2, continuous = true, unified = w.unified)
    x = log[end]; z = tr.econ_trace.pop.levels[end]
    grown = sort([b for b in eachindex(x.true_u) if x.alive[b] && !x.child[b] && haskey(seen, b)]; by = b -> x.true_u[b])
    low = grown[1:max(1, length(grown) ÷ 10)]
    room(bs) = det_mean([seen[b][2] - seen[b][1] for b in bs]); reach(bs) = det_mean([seen[b][2] for b in bs])
    (seed, arm, length(grown), room(low), room(grown), reach(low), reach(grown), z.floor_u, z.median_u, z.floor_h)
end

isfile(OUT) || write(OUT, "seed,arm,grown,room_low,room_all,reach_low,reach_all,floor_u,median_u,floor_h\n")
done = Set(join(split(l, ",")[1:2], ",") for l in readlines(OUT)[2:end])
for s in SEEDS, a in (:bf, :status_quo)
    "$s,$a" in done && continue
    r = one_run(s, a)
    open(io -> println(io, join(r, ",")), OUT, "a")
end
println("complete")
