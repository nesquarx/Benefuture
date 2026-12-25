# 8.245 (P101; UW13 stage 2): realistic learning in the living world. In the composed `:bf` world with its people, nobody living
# loses understanding in any month, the peak falls only with its holder, and ten years do not lift adults by more than about
# one standard deviation. Before, understanding rose and fell with every action's noise and side effects.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P101_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P101_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

function p101_run(seed)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P101_LH.world, args...; k...), seed;
                          arm = :bf, steps = 120, decisions = 60, pop = true)
    run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified).econ_trace
end

@timed_testset "Probe: nobody loses understanding in the living world, and ten years of gain stay human (8.245, P101)" begin
    for seed in 1:2
        e = p101_run(seed)
        lv = e.pop.levels
        sd = lv[1].sd_u                                     # adults' spread at the start
        gain(f) = (getfield(lv[end], f) - getfield(lv[1], f)) / sd
        months = count(r -> r.fallen > 0, lv)
        causes = unique(f.cause for f in e.peak_falls)
        @info "P101" seed months_with_a_loss = months floor = gain(:floor_u) median = gain(:median_u) peak = gain(:peak_u) causes
        @test months == 0                                   # nobody living loses understanding in any month
        @test all(==(:death), causes)                       # the peak falls only with its holder
        @test maximum(gain(f) for f in (:floor_u, :median_u, :peak_u)) < 10      # no adult gains 10 SD in ten years
        @test 0.2 < gain(:floor_u) && gain(:peak_u) < 1.0   # and people do learn
    end
end
