# P83 alone (SG2, 8.206): julia --project=sim sim/test/probe_p83.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p83_tests.jl"))
