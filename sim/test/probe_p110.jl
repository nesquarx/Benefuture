# P110 alone (UW16 stage 2b): julia --project=sim sim/test/probe_p110.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p110_tests.jl"))
