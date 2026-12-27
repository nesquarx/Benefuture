# P100 alone (UW12b, 8.238): julia --project=sim sim/test/probe_p100.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p100_tests.jl"))
