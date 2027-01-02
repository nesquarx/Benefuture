# P134 alone (UW17 plan splitting, living): julia -t 2 --project=sim sim/test/probe_p134.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p134_tests.jl"))
