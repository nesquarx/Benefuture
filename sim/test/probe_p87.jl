# P87 alone (SG7, 8.210): julia --project=sim sim/test/probe_p87.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p87_tests.jl"))
