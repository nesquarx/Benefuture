# P93 alone (UW10, 8.227): julia --project=sim sim/test/probe_p93.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p93_tests.jl"))
