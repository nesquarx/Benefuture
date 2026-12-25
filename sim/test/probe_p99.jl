# P99 alone (UW14, 8.234): julia --project=sim sim/test/probe_p99.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p99_tests.jl"))
