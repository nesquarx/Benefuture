# UW17 step 8 (P131): debatable escape, shadow governance candidate, and mid-run fork/merge under actor_person = true.
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P131_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P131_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

p131_with(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

@timed_testset "Probe: escape, shadow candidate, and fork/merge under actor_person (UW17 step 8, P131)" begin
    # 1. Debatable escape on :bf unified (pop = true, relative_bar = false)
    w_esc = Base.invokelatest(P131_LH.world, 3201; arm = :bf, pop = true, steps = 72, decisions = 12, relative_bar = false)
    e_esc = p131_with(w_esc.econ, (escape = true, escape_start = 24, escape_steps = 40, escape_epoch = 10, escape_share = 0.5))
    tr_esc1 = run_coupled(e_esc, w_esc.gov; seed = 3201, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w_esc.unified)
    tr_esc2 = run_coupled(e_esc, w_esc.gov; seed = 3201, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w_esc.unified)
    @test tr_esc1.econ_trace.escape.tried == true
    @test all(isfinite, tr_esc1.econ_trace.escape.means)
    @test all(isfinite, tr_esc1.econ_trace.escape.ses)
    @test tr_esc1.econ_trace.escape.adopted == tr_esc2.econ_trace.escape.adopted
    @test tr_esc1.econ_trace.balance == tr_esc2.econ_trace.balance

    # 2. Shadow governance candidate on :bf unified (pop = true)
    w_sh = Base.invokelatest(P131_LH.world, 3201; arm = :bf, pop = true, steps = 72, decisions = 12)
    tr_sh1 = run_coupled(w_sh.econ, w_sh.gov; seed = 3201, epoch = 24, coupled = true, m5_decisions = 12,
                         continuous = true, unified = w_sh.unified, shadow = true, candidate_threshold = 0.85)
    tr_sh2 = run_coupled(w_sh.econ, w_sh.gov; seed = 3201, epoch = 24, coupled = true, m5_decisions = 12,
                         continuous = true, unified = w_sh.unified, shadow = true, candidate_threshold = 0.85)
    @test isfinite(tr_sh1.gov_acc)
    @test length(tr_sh1.adopted_candidate) > 0
    @test tr_sh1.gov_acc == tr_sh2.gov_acc
    @test tr_sh1.adopted_candidate == tr_sh2.adopted_candidate

    # 3. Mid-run fork & merge under actor_person = true (fork_bind = true)
    w_fm = Base.invokelatest(P131_LH.world, 3201; arm = :bf, pop = true, steps = 72, decisions = 12)
    na = length(w_fm.econ.agents)
    # Pick a guaranteed-live founder actor (slot 1) and a dormant trailing slot (na)
    e_fm = p131_with(w_fm.econ, (forks = [(20, 1, na, 0.4)], merges = [(50, na, 1)], fork_bind = true))
    tr_fm1 = run_coupled(e_fm, w_fm.gov; seed = 3201, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w_fm.unified)
    tr_fm2 = run_coupled(e_fm, w_fm.gov; seed = 3201, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w_fm.unified)
    ef = tr_fm1.econ_trace
    @test ef.fork_whitewash_linked + ef.fork_whitewash_admitted == 1
    @test ef.actor_person.phantom == 0
    @test ef.actor_person.acts_unpersoned == 0
    @test ef.base_share[na] == 0.0
    @test ef.base_share[1] > 0.0
    @test isfinite(tr_fm1.gov_acc)
    @test ef.pop.levels[end].floor_u |> isfinite
    @test ef.balance == tr_fm2.econ_trace.balance
    @test ef.base_share == tr_fm2.econ_trace.base_share
end
