# P105 alone: julia --project=sim sim/test/probe_p105.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p105_tests.jl"))
