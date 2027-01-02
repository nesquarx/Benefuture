# P111 alone (UW16 stage 2x): julia --project=sim sim/test/probe_p111.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p111_tests.jl"))
