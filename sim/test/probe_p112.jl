# P112 alone (UW16 stage 2h): julia -t 1 --project=sim sim/test/probe_p112.jl
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "probe_p112_tests.jl"))
