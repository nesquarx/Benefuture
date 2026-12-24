# UW12's 120-step arms on GitHub's runners (`battery.yml`; the name keeps the results as artifacts). Design and predictions:
# `uw12_population.jl`, seeds 501:532. The long-rehearsal arm and the timing were measured on one machine and are not repeated.
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_uw12.jl --seeds 501:532 --shard 1 --out results
include(joinpath(@__DIR__, "uw12_population.jl"))

function uw12_shard(args, name, arms, steps)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(opt["--seeds"], ":"))
    shard, out = opt["--shard"], opt["--out"]
    mkpath(out); mkpath(joinpath(@__DIR__, "state"))
    uw12_batch([(a, s) for s in lo:hi for a in arms], joinpath(out, "$name.$shard.csv"), "$name.$shard"; steps = steps)
end

abspath(PROGRAM_FILE) == @__FILE__() && uw12_shard(ARGS, "pop_gates_uw12", (:nobirth, :births, :deadseen, :buffer0), 120)
