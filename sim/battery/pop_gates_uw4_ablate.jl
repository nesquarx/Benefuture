# UW4 ablation at 120 steps; arms and predictions (A1 to A4) are in pop_gates_uw4.jl, registered before running.
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_uw4_ablate.jl --seeds 1:64 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates_uw4.jl"))
uw4_main(vcat(ARGS, ["--arms", "nobirth_nounits,on_nounits,nobirth_nocare,on_nocare"]); steps = 120, name = "pop_gates_uw4_ablate")
