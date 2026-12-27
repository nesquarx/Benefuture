# P109 alone: julia --project=sim sim/test/probe_p109.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p109_tests.jl"))
