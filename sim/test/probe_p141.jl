# P141 alone (work teaches by one rule, however its plan is drawn): julia -t 4 --project=sim sim/test/probe_p141.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p141_tests.jl"))
