# P86 alone (UW1, 8.211): julia --project=sim sim/test/probe_p86.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p86_tests.jl"))
