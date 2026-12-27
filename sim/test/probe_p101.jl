# P101 alone: julia --project=sim sim/test/probe_p101.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p101_tests.jl"))
