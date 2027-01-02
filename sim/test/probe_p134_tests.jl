# P134 (UW17 plan splitting, living; 8.181, 8.280): colluders each hide a piece of one harm in what they propose. Until 8.280 the
# attack returned at once wherever people learn, so the living attack suite carried idle attackers (noted in 8.270). What it
# does to the world is measured in `sim/battery/uw21_split.jl`; here, that it acts.

const P134_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P134_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

@testset "P134 splitters act in the living world, and only on happiness" begin
    w = Base.invokelatest(P134_LH.world, 4098; arm = :bf, steps = 36, decisions = 12)
    with(kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(w.econ, f) for f in fieldnames(M3cParams))...)
    run(econ) = run_coupled(econ, w.gov; seed = 4098, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified).econ_trace
    clean, split = run(w.econ), run(with((splitters = collect(1:60), split_frac = 8.0)))
    @test !hasproperty(clean, :split_log)
    log = split.split_log
    @test !isempty(log)                                          # the undesired outcome was an attack that never acts
    @test all(x -> x.agent in 1:60 && x.piece >= 0 && x.victim > 0, log) && sum(x -> x.piece, log) > 0
    hunt = run(with((splitters = collect(1:60), split_hunt = 70, split_points = 10.0)))   # one person, every time (8.281)
    @test !isempty(hunt.split_log) && all(x -> x.victim == 70 && x.piece == 10.0, hunt.split_log) && length(hunt.hunted_h) >= 1
    @test !any(f -> !(f.cause in (:death, :ageing, :forgetting)), split.peak_falls)   # acts never take understanding from the living
end
