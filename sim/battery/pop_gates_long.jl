# UW2 (8.213): pop_gates.jl at 1,200 steps; gates, margins and seed rule are fixed there.
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_long.jl --seeds 1:64 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates.jl"))
pop_main(; steps = 1200, name = "pop_gates_long")
