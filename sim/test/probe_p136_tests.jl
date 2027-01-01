# P136 (8.284): how far ahead a lasting change is valued (`horizon`, governed) does not change what an act physically uses.

const P136_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P136_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

@testset "P136 a longer horizon makes no act cheaper to perform" begin
    w = Base.invokelatest(P136_LH.world, 4551; arm = :bf, steps = 120, decisions = 60)
    function per_head(horizon)       # what each head reached costs, on average
        lp = typeof(w.econ.pop_learning)(; (f => f === :horizon ? horizon : getfield(w.econ.pop_learning, f) for f in fieldnames(typeof(w.econ.pop_learning)))...)
        econ = M3cParams((f === :pop_learning ? lp : getfield(w.econ, f) for f in fieldnames(M3cParams))...)
        e = run_coupled(econ, w.gov; seed = 4551, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified).econ_trace
        mean(e.costs ./ max.(1, e.touched))
    end
    ten, forty = per_head(120), per_head(480)
    println("price a head: ", ten, " at 120 months, ", forty, " at 480")
    @test ten > 0
    @test forty > 0.9ten          # before: 0.3 to 0.4 of it; dearer is right, for more is done with the same resources
end
