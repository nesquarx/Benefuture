# 8.253 item 2, 8.261 (P119; UW16 step 3.6): time has a price, people choose whether to work, and BodyParams.use follows actual work/time.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P119_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P119_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

function p119_run(seed; kw...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P119_LH.world, args...; k...), seed;
                          arm = :bf, stress = :stressed, steps = 120, decisions = 12, pop = true, kw...)
    run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified).econ_trace
end

@timed_testset "Probe: time has a price and use follows work (8.253, 8.261, P119)" begin
    # 1. Bit-identity when switched off (two identical off calls match exactly)
    e_off1 = p119_run(2201; work_time = false)
    e_off2 = p119_run(2201; work_time = false)
    @test e_off1.exec_agent == e_off2.exec_agent
    @test e_off1.balance == e_off2.balance
    @test !hasproperty(e_off1, :work_time)

    # 2. Cheaper time -> strictly more work and acts than dearer time
    e_cheap = p119_run(2201; work_time = true, time_rate = 0.5)
    e_dear  = p119_run(2201; work_time = true, time_rate = 2.0)
    @test e_cheap.work_time.worker_share > e_dear.work_time.worker_share
    acts(e) = length(e.exec_agent) + e.legacy_executed - e.init_executed   # the log leaves out most of the legacy funder's acts (8.273)
    @test acts(e_cheap) > acts(e_dear)

    # 3. Dependent children lower work share; working adults have higher use and forget less per month
    e_on = p119_run(2201; work_time = true, time_rate = 1.0)
    wt = e_on.work_time
    @test wt.dep_months > 0 && wt.nodep_months > 0
    @test wt.dep_work_share < wt.nodep_work_share
    @test wt.use_working > wt.use_idle
    @test wt.forgot_working < wt.forgot_idle

    # 4. Population-scaling invariance: doubling n_pop keeps mean acts per grown person within +-25% (4 seeds)
    apg_120s, apg_240s = Float64[], Float64[]
    for s in 2201:2204
        e1 = s == 2201 ? e_on : p119_run(s; work_time = true, time_rate = 1.0, n_pop = 120)
        e2 = p119_run(s; work_time = true, time_rate = 1.0, n_pop = 240)
        push!(apg_120s, length(e1.exec_agent) / max(1, count(>(0), e1.actor_person.person)))
        push!(apg_240s, length(e2.exec_agent) / max(1, count(>(0), e2.actor_person.person)))
    end
    m120, m240 = sum(apg_120s) / length(apg_120s), sum(apg_240s) / length(apg_240s)
    println("P119 scaling (2201:2204): apg_120=", round(m120; digits=3), " apg_240=", round(m240; digits=3),
            " rel=", round((m240 - m120) / m120; digits=4))
    @test abs(m240 - m120) / m120 <= 0.25
end
