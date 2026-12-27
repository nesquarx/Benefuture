# P106 alone: julia --project=sim sim/test/probe_p106.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p106_tests.jl"))
