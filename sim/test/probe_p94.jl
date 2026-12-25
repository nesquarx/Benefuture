# P94 alone (UW11, 8.228): julia --project=sim sim/test/probe_p94.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p94_tests.jl"))
