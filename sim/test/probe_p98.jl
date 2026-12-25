# P98 alone (UW13 stage 1, 8.232, 8.235): julia --project=sim sim/test/probe_p98.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p98_tests.jl"))
