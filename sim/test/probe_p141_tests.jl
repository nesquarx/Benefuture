# P141 (work teaches by one rule, however its plan is drawn; 8.294): where models predict from records (`learned`), plans come
# from techniques. They must reach people by the rule every other plan follows: work never takes understanding away, and lifts
# nobody beyond what they can learn from its actor (8.235, 8.261). The undesired outcome: understanding lost to work.
module P141_LH end
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P141_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

@testset "P141 work drawn from techniques teaches like any other work" begin
    modes = (:none, :truth, :average, :distribution)
    out = Vector{Any}(undef, 4)
    Threads.@threads :dynamic for i in 1:4
        w = Base.invokelatest(P141_LH.world, 1; arm = :bf, stress = :stressed, steps = 24, decisions = 12)
        e = w.econ
        m = modes[i]
        q = M3cParams((f == :learned ? (m == :none ? nothing : LearnedParams(mode = m, tech_sd = 1.0)) : getfield(e, f) for f in fieldnames(M3cParams))...)
        tr = BenefutureSim.run_coupled(q, w.gov; seed = 1, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified)
        z = tr.econ_trace.pop.levels
        out[i] = (fall = maximum(l.fall_max for l in z), rise = z[end].median_u - z[1].median_u, peak = z[end].peak_u - z[1].peak_u)
    end
    @info "P141" out
    base = out[1]
    @test base.rise > 0
    for r in out[2:4]
        @test r.fall <= base.fall + 0.1        # levels (10 to a standard deviation): work takes nothing away
        @test 0 < r.rise < 3 * base.rise       # and teaches at the pace of work, not at a technique's raw figure
    end
end
