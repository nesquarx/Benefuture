# P142 alone (trials weighed against what the commons keeps): julia -t 4 --project=sim sim/test/probe_p142.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p142_tests.jl"))
