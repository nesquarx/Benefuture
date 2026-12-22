# P84 alone (SG4, 8.208): julia --project=sim sim/test/probe_p84.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p84_tests.jl"))
