# P88 alone (UW2, 8.213): julia --project=sim sim/test/probe_p88.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p88_tests.jl"))
