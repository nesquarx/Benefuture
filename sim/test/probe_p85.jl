# P85 alone (SG6, 8.209): julia --project=sim sim/test/probe_p85.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p85_tests.jl"))
