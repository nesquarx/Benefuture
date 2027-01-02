# P103 alone: julia --project=sim sim/test/probe_p103.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p103_tests.jl"))
