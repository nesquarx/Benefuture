# P143 (UW26, 8.296): the living world holds domains its network does not know; they form from the work no known domain covers, by the
# rule `M3c` has had from the start. The undesired outcome is the living world as it was: every act for ever in the four domains it
# began with. What they do to the world is measured in `sim/battery/uw26_domains.jl`.
const P143_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P143_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end
function p143_run(arm; kw...)
    w = Base.invokelatest(P143_LH.world, 6001; arm, steps = 48, decisions = 24, kw...)
    w, run_coupled(w.econ, w.gov; seed = 6001, epoch = 24, coupled = true, m5_decisions = 24, continuous = true, unified = w.unified).econ_trace
end

@testset "P143 domains the network does not know form in the living world" begin
    w0, fixed = p143_run(:bf)
    @test isempty(fixed.formations) && maximum(fixed.stop_leaf) <= 4                   # the world as it was
    for arm in (:bf, :status_quo)
        w, e = p143_run(arm; unknown_domains = 2)
        @test sort([f.nearest_leaf for f in e.formations]) == [5, 6] && !any(f.reused for f in e.formations)   # each once, none a copy of a known one
        first_at = Dict(f.leaf => f.step for f in e.formations)
        @test all(l <= 4 || s >= first_at[l] for (l, s) in zip(e.stop_leaf, e.chosen_step))                    # no act filed under a domain before it is known
        @test all(f.eligible_step == 0 || f.eligible_step > f.step for f in e.formations)                      # it mints nothing until its record qualifies
    end
    w2, _ = (Base.invokelatest(P143_LH.world, 6001; arm = :bf, steps = 48, decisions = 24, unknown_domains = 2), nothing)
    @test all(w2.econ.agents[a].skills[1:4] == w0.econ.agents[a].skills for a in eachindex(w0.econ.agents))      # the four known domains' skills untouched
    @test w2.econ.guardians == [1, 2, 3, 4, 0, 0]                                                             # nobody guards what nobody knows
end
