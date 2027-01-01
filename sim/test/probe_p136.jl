# P136 alone (the horizon apart from the draw): julia --project=sim sim/test/probe_p136.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p136_tests.jl"))
