# P118 alone (UW16 step 3.5b): julia -t 1 --project=sim sim/test/probe_p118.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p118_tests.jl"))
