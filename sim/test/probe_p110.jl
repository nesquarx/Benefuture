# P110 alone: julia --project=sim sim/test/probe_p110.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p110_tests.jl"))
