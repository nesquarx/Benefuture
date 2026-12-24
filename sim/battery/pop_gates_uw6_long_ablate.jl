# UW6 ablation, registered after the 1,200-step reading, before running: two predictions missed (headcount within 0.5 to 2
# times in every seed: 84% of seeds under the new rules, 100% under the old; levels against `pop` off still failing: they
# pass). Arms (pop_gates_uw6.jl), one fix at a time on the old rules, seeds 1:64 paired: `on_draw`, `on_extract`, `on_admit`,
# `on_dead`, `off_draw`, `off_extract`. Predictions: admission alone does not break headcount (0.55); the draw rule alone
# turns the level gates against `off` to passing (0.5); neither does it alone, extraction alone does (0.4).
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_uw6_long_ablate.jl --seeds 1:64 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates_uw6.jl"))
uw6_main(; steps = 1200, name = "pop_gates_uw6_long_ablate", arms = [:on_draw, :on_extract, :on_admit, :on_dead, :off_draw, :off_extract])
