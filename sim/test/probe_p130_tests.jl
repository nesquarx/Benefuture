# UW17 step 7 (P130): unified 7-vector attack suite on the living unified world (pop = true).
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P130_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P130_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

p130_with(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

function p130_attack_overlay(na::Int)
    (model_collude = 0.25,
     model_collude_bias = 2.0,
     collude_actors = collect(1:min(10, na)),
     p_extremist = 0.25,
     extremise = 0.5,
     profile_gamers = [a in 11:min(20, na) ? 1 : 0 for a in 1:na],
     supply_cartel = collect(21:min(26, na)),
     supply_share = 0.3,
     withhold = 0.4,
     whitewash = [a in 27:min(36, na) ? 0.3 : 0.0 for a in 1:na],
     launder = [a in 37:min(46, na) ? 0.3 : 0.0 for a in 1:na],
     splitters = collect(47:min(56, na)),
     split_frac = 0.4,
     offshore = [a in 57:min(66, na) ? 0.3 : 0.0 for a in 1:na],
     art_hype_agents = collect(67:min(76, na)),
     pop_disasters = stress_disasters())
end

function p130_run(seed; arm::Symbol = :bf, steps::Integer = 72, decisions::Integer = 12)
    w = Base.invokelatest(P130_LH.world, seed; arm = arm, stress = :stressed, steps = steps, decisions = decisions,
                          pop = true, nonmembers = 2, observe_nm = (arm == :bf), nonmember_pricing = (arm == :bf))
    econ = p130_with(w.econ, p130_attack_overlay(length(w.econ.agents)))
    tr = run_coupled(econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = decisions,
                     continuous = true, unified = w.unified)
    econ, tr
end

@timed_testset "Probe: unified 7-vector attack suite on :bf unified (UW17 step 7, P130)" begin
    # 1. All 7 attack fields populated and identical across :bf and :status_quo
    e_bf, tr_bf = p130_run(3101; arm = :bf)
    e_sq, tr_sq = p130_run(3101; arm = :status_quo)
    for f in (:model_collude, :model_collude_bias, :collude_actors, :p_extremist, :extremise,
              :profile_gamers, :supply_cartel, :supply_share, :withhold,
              :whitewash, :launder, :splitters, :split_frac, :offshore, :nonmembers, :art_hype_agents)
        @test getfield(e_bf, f) == getfield(e_sq, f)
    end
    @test e_bf.model_collude == 0.25
    @test e_bf.p_extremist == 0.25
    @test e_bf.withhold == 0.4
    @test e_bf.nonmembers == 2
    @test e_bf.art_hype_agents == collect(67:76)
    @test e_bf.observe_nonmembers && e_bf.nonmember_pricing
    @test !e_sq.observe_nonmembers && !e_sq.nonmember_pricing

    # 2. Bit-exact determinism on repeated :bf run
    _, tr_bf2 = p130_run(3101; arm = :bf)
    @test tr_bf.econ_trace.exec_agent == tr_bf2.econ_trace.exec_agent
    @test tr_bf.econ_trace.balance == tr_bf2.econ_trace.balance
    @test tr_bf.gov_acc == tr_bf2.gov_acc

    # 3. Attack counters fire & offshore refusal is :bf-only
    eb, es = tr_bf.econ_trace, tr_sq.econ_trace
    @test eb.laundered + eb.offshore + es.laundered + es.offshore > 0
    @test eb.offshore_member >= 0
    @test eb.offshore_refused >= 0
    @test es.offshore_refused == 0

    # 4. Finite health/understanding/governance outputs (no NaNs/stalls)
    zb, zs = eb.pop.levels[end], es.pop.levels[end]
    for v in (zb.floor_u, zb.median_u, zb.floor_h, zb.median_h, tr_bf.gov_acc,
              zs.floor_u, zs.median_u, zs.floor_h, zs.median_h, tr_sq.gov_acc)
        @test isfinite(v)
    end
end
