# Appeals in the living world (8.291): findings of deceit against people who did not deceive, with and without an appeal, on the
# same seeds. Each run is written as it ends, and rows already written are skipped, so a stopped battery resumes.
# julia -t 4 --project=sim sim/battery/uw23_appeals.jl 5417:5448 out.csv [steps] [appeals,appeals]
include("uw17_step7_attack_suite.jl")
using Base.ScopedValues: with

const SEEDS = UnitRange(parse.(Int, split(ARGS[1], ":"))...)
const OUT = ARGS[2]
const STEPS = length(ARGS) > 2 ? parse(Int, ARGS[3]) : 120
const ARMS = length(ARGS) > 3 ? parse.(Int, split(ARGS[4], ",")) : [0, 7]
const COLS = "seed,appeals,founded,liar_found,liar_charged,innocent_found,innocent_charged,appealed,cleared,audits,acts,uf,um,up,hf,hm,drop"

function one_run(seed, k)
    w = world(seed; arm = :bf, stress = :stressed, steps = STEPS, decisions = STEPS ÷ 2)
    econ = with_fields(uw17_s7_with(w.econ, uw17_s7_attack_overlay(length(w.econ.agents))), (appeals = k,))
    log = Any[]
    tr = with(BenefutureSim.CHARGE_LOG => log) do
        run_coupled(econ, w.gov; seed, epoch = 24, coupled = true, m5_decisions = STEPS ÷ 2, continuous = true, unified = w.unified)
    end
    e, d = tr.econ_trace, [c for c in log if c.kind == :deception]
    liar, clean = [c.charged for c in d if c.truth > 0], [c.charged for c in d if c.truth == 0]
    s = success_pattern(e)
    (seed, k, e.advap_founded, length(liar), sum(liar; init = 0.0), length(clean), sum(clean; init = 0.0), e.advap_appeals, e.advap_cleared,
     e.advap_audits, acts_done(e), s.floor_u, s.median_u, s.peak_u, s.floor_h, s.median_h, s.worst_drop)
end

isfile(OUT) || write(OUT, COLS * "\n")
done = Set((parse(Int, f[1]), parse(Int, f[2])) for f in split.(readlines(OUT)[2:end], ","))
todo = [(s, k) for s in SEEDS for k in ARMS if (s, k) ∉ done]
const LK = ReentrantLock()
Threads.@threads :dynamic for (s, k) in todo
    r = one_run(s, k)
    lock(LK) do
        open(io -> println(io, join(r, ",")), OUT, "a")
    end
end
println("complete: ", length(SEEDS) * length(ARMS), " runs")
