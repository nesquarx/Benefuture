# P143 alone (new domains form in the living world): julia -t 1 --project=sim sim/test/probe_p143.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p143_tests.jl"))
