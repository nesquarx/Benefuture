# P116 alone (UW16 step 3.4): julia -t 1 --project=sim sim/test/probe_p116.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p116_tests.jl"))
