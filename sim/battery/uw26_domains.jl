# New domains in the living world (UW26, 8.296): both arms with and without two domains the network does not know at the start. Do they
# form, qualify, copy a known one, and what does the world gain or lose? Rows are written as runs end; a rerun resumes.
# julia -t 4 --project=sim sim/battery/uw26_domains.jl 6101:6132 out.csv [steps] [numbers of unknown domains, by comma]
include("uw17_step7_attack_suite.jl")
const SEEDS = UnitRange(parse.(Int, split(ARGS[1], ":"))...)
const OUT = ARGS[2]
const STEPS = length(ARGS) > 2 ? parse(Int, ARGS[3]) : 120
const KINDS = length(ARGS) > 3 ? parse.(Int, split(ARGS[4], ",")) : [0, 2]

function one_run(seed, arm, unknown)
    w = world(seed; arm, stress = :stressed, steps = STEPS, decisions = STEPS ÷ 2, unknown_domains = unknown)
    tr = run_coupled(w.econ, w.gov; seed, epoch = 24, coupled = true, m5_decisions = STEPS ÷ 2, continuous = true, unified = w.unified)
    e = tr.econ_trace; z = e.pop.levels[end]; z0 = e.pop.levels[1]; f = e.formations
    found = length(unique(x.nearest_leaf for x in f if x.nearest_leaf > 4))
    (seed, arm, unknown, acts_done(e), z.floor_u, z.median_u, z.peak_u, z.floor_h, z.median_h, z0.floor_u, z0.median_u, z.fallen, maximum(tr.worst_drop),
     length(f), found, length(f) - found, count(x -> x.eligible_step > 0, f), isempty(f) ? 0 : maximum(x.step for x in f), count(>(4), e.true_leaf), length(e.true_leaf))
end

isfile(OUT) || write(OUT, "seed,arm,unknown,acts,floor_u,median_u,peak_u,floor_h,median_h,floor0,median0,fallen,harm_peak,formed,found,copies,qualified,last_formed,acts_new,acts_logged\n")
done = Set(join(split(l, ",")[1:3], ",") for l in readlines(OUT)[2:end])
todo = [(s, a, k) for s in SEEDS for a in (:bf, :status_quo) for k in KINDS if "$s,$a,$k" ∉ done]
const LK = ReentrantLock()
Threads.@threads :dynamic for (s, a, k) in todo
    r = one_run(s, a, k)
    lock(LK) do
        open(io -> println(io, join(r, ",")), OUT, "a")
    end
end
println("complete")
