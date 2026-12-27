# P115 alone (UW16 step 3.3): julia -t 1 --project=sim sim/test/probe_p115.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p115_tests.jl"))
