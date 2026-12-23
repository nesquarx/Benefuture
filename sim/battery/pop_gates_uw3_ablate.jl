# UW3 (8.217): why the priced living population lowers floors and medians at 120 steps (8.211's gates; seeds 1:64 on less off
# floor_u -9.5, floor_h -6.7, medians -9.2 and -8.7, against -2.2, -1.3, -2.3, -2.1 under the escrow at UW2). Paired arms, fixed
# with their predictions before running:
#   escrow (bit-identical to UW2's on): reproduces UW2 within the same build (0.9).
#   nobirth (priced, no births): floors and medians within 3.0 of off (0.6), so the births, not the pricing path, carry the fall.
#   units0 (dependents draw no physical care units): differs from on by under 1.0 (0.7).
#   nocare (every causer adequate, no innate makeup): floors within 1.0 of on (0.7).
#   nobb (no baseline levels bought): floors lower than on (0.6).
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_uw3_ablate.jl --seeds 1:64 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates.jl"))
push!(POP_ARMS, :units0 => (true, (pop_support_units = 0.0,)), :nocare => (true, (pop_care_σ = 0.0, pop_makeup_σ = 0.0)),
      :nobb => (true, (pop_birth_baseline = false,)))
pop_main(vcat(ARGS, ["--arms", "off,on,escrow,nobirth,units0,nocare,nobb"]); name = "pop_gates_uw3_ablate")
