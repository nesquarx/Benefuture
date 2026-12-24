# UW5, after the 64-seed routes (committed before running, 2026-12-23; exploratory, design and metric in pop_gates_uw5.jl).
# The route runs say: of `plan`, the resource draw carries the effect and the currency price does not (`o_noprice`,
# `o_nodraw`), and `support` (care units, the same physical stock) carries a further share. Arms:
#   x_draw       births, newcomers' share of each action draws no resources
#   x_resources  births, newcomers draw no resources at all (actions and care units)
#   o_resources  only the two resource draws on
# Predictions (before running): `x_resources` removes more than half the `x_pair` gap on all four statistics (0.7) and leaves
# under 1.0 (0.5); `o_resources` alone is more than half of it on all four (0.75); `x_draw` alone removes under half (0.6).
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_uw5_resources.jl --seeds 1:64 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates_uw5.jl"))
uw5_main(vcat(ARGS, ["--arms", "nobirth,x_pair,x_draw,x_resources,o_resources"]); steps = 120, name = "pop_gates_uw5_resources")
