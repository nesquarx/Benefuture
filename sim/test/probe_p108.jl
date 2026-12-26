# P108 alone (UW16 stage 1): julia --project=sim sim/test/probe_p108.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p108_tests.jl"))
