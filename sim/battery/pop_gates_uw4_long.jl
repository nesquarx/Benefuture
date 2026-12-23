# UW4 (8.218): pop_gates_uw4.jl at 1,200 steps; gates, margins and seed rule are fixed there.
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_uw4_long.jl --seeds 1:64 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates_uw4.jl"))
uw4_main(; steps = 1200, name = "pop_gates_uw4_long")
