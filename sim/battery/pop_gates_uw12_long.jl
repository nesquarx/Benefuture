# UW12's 1,200-step arms (headcount) on GitHub's runners, seeds 501:524. See `pop_gates_uw12.jl`.
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_uw12_long.jl --seeds 501:524 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates_uw12.jl"))

abspath(PROGRAM_FILE) == @__FILE__() && uw12_shard(ARGS, "pop_gates_uw12_long", UW12_LONG, 1200)
