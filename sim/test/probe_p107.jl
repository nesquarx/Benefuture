# P107 alone: julia --project=sim sim/test/probe_p107.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p107_tests.jl"))
