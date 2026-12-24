# UW6 at 1,200 steps (design and seed rule in pop_gates_uw6.jl). Arms: the new rules and the old, `off`, `nobirth`, `on`, and
# `on_careonly`.
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_uw6_long.jl --seeds 1:64 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates_uw6.jl"))
uw6_main(; steps = 1200, name = "pop_gates_uw6_long", arms = [:off, :nobirth, :on, :off_old, :nobirth_old, :on_old, :on_careonly])
