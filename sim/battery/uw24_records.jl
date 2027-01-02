# Does Benefuture's lead stand when models know only what was recorded (8.294)? Both arms of the living world, each with plans
# priced from their true effect (`none`, the default until 8.294), from the true effect in the technique world (`truth`, the control), from
# the recorded mean (`average`) and from the recorded outcomes (`distribution`). Rows are written as runs end; a rerun resumes.
# julia -t 4 --project=sim sim/battery/uw24_records.jl 5601:5664 out.csv [steps] [modes, by comma]
include("uw17_step7_attack_suite.jl")
const SEEDS = UnitRange(parse.(Int, split(ARGS[1], ":"))...)
const OUT = ARGS[2]
const STEPS = length(ARGS) > 2 ? parse(Int, ARGS[3]) : 120
const MODES = length(ARGS) > 3 ? Symbol.(split(ARGS[4], ",")) : [:none, :truth, :average, :distribution]

function one_run(seed, arm, mode)
    w = world(seed; arm, stress = :stressed, steps = STEPS, decisions = STEPS ÷ 2)
    econ = with_fields(w.econ, (learned = mode == :none ? nothing : LearnedParams(mode = mode, tech_sd = 1.0),))
    tr = run_coupled(econ, w.gov; seed, epoch = 24, coupled = true, m5_decisions = STEPS ÷ 2, continuous = true, unified = w.unified)
    e = tr.econ_trace; z = e.pop.levels[end]; z0 = e.pop.levels[1]
    (seed, arm, mode, acts_done(e), z.floor_u, z.median_u, z.peak_u, z.floor_h, z.median_h, z0.floor_u, z0.median_u, z0.peak_u, z.fallen, z.fall_max,
     maximum(tr.worst_drop))
end

isfile(OUT) || write(OUT, "seed,arm,mode,acts,floor_u,median_u,peak_u,floor_h,median_h,floor0,median0,peak0,fallen,fall_max,harm_peak\n")
done = Set(join(split(l, ",")[1:3], ",") for l in readlines(OUT)[2:end])
todo = [(s, a, m) for s in SEEDS for a in (:bf, :status_quo) for m in MODES if "$s,$a,$m" ∉ done]
const LK = ReentrantLock()
Threads.@threads :dynamic for (s, a, m) in todo
    r = one_run(s, a, m)
    lock(LK) do
        open(io -> println(io, join(r, ",")), OUT, "a")
    end
end
println("complete")
