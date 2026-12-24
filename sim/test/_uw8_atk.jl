using BenefutureSim, JSON, Test, Random, Statistics
const VECTORS = joinpath(@__DIR__, "..", "..", "spec", "vectors")
vectors(name) = JSON.parsefile(joinpath(VECTORS, name * ".json"))
include("legacy.jl")
@testset "m6_attacks_tests.jl" begin include("m6_attacks_tests.jl") end
