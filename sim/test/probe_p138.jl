# P138 alone (laws made and repealed): julia -t 1 --project=sim sim/test/probe_p138.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p138_tests.jl"))
