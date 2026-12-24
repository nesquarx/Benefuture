using BenefutureSim, JSON, Test, Random, Statistics
const VECTORS = joinpath(@__DIR__, "..", "..", "spec", "vectors")
vectors(name) = JSON.parsefile(joinpath(VECTORS, name * ".json"))
include("legacy.jl")
include("probe_timing.jl")
include("test_helpers.jl")
@timed_testset "Probe (heavy): composed dormant flags: per-domain gate lets supply flow, lagging domain degraded loudly (8.176, P63)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    isdefined(@__MODULE__, :composed_gate_world) || include(joinpath(@__DIR__, "test_helpers.jl"))
    # Claim kinds: the per-domain gate's outcomes are structural (every seed); the earlier all-domains gate's stall is a regime, a proportion with its interval over 12 seeds
    # (Linux CI and Mac differ on single seeds: seed 2 converges late at step 63 on Mac, and a stalled seed can sit at 0.9008 against the bar 0.9, so "a model below the bar
    # at the end" is not structural). Measured on Linux, Mac: 10 of 12 stall under `:all`, 9 of those 10 end with a domain below the bar, all 12 flow under `:domain`.
    seeds = 1:12
    stalls = 0; below = 0
    for seed in seeds
        old = composed_gate_world(seed; layers = true, converge_gate = :all).econ_trace
        new = composed_gate_world(seed; layers = true).econ_trace
        stalled = length(old.supply) == 0 && !old.converged
        stalls += stalled; below += stalled && minimum(old.acc_trace[end]) < minimum(old.leaf_bars)
        @test new.converged && length(new.supply) > 0                                     # supply flows, in every seed (structural), stalled under :all or not
        @test any(k -> occursin("domain economy start", k), keys(new.degraded))           # the lagging domain is logged loudly
        @test new.degraded[first(filter(k -> occursin("domain economy start", k), collect(keys(new.degraded))))].count > 0
        seed <= 3 && @test (cn = composed_gate_world(seed; layers = false).econ_trace; cn.converged && length(cn.supply) > 0)   # not the layers
    end
    @info "P63 heavy: all-domains gate stalls" stalls = stalls below_bar = below of = length(seeds)
    # 8.225 (restated; fixed before measuring): the all-domains gate stalls in a majority of seeds 81:128 (interval lower bound above 0.5, z = 3).
    fresh_stalls = count(81:128) do seed
        old = composed_gate_world(seed; layers = true, converge_gate = :all).econ_trace
        length(old.supply) == 0 && !old.converged
    end
    pst = proportion_interval(fresh_stalls, 48; z = 3.0)
    @info "UW8 all-domains gate stalls, seeds 81:128" stalls = fresh_stalls of = 48 lo = pst.lo hi = pst.hi
    @test pst.lo > 0.5
end
