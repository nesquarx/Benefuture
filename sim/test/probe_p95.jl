# P95 alone (UW12, 8.231): julia --project=sim sim/test/probe_p95.jl
using BenefutureSim, Test
include(joinpath(@__DIR__, "probe_p95_tests.jl"))
