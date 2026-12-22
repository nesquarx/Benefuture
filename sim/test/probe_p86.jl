# P86 alone (SG7, 8.210): julia --project=sim sim/test/probe_p86.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p86_tests.jl"))
