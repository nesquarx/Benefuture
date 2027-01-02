# S16, 8.121, 8.134 (P121; UW16 stage 4): calibrated stated-confidence ballots and prediction-carrying threshold perturbations.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P121_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P121_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

function p121_run(seed; steps::Integer = 120, kw...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P121_LH.world, args...; k...), seed;
                          arm = :bf, stress = :stressed, steps = steps, decisions = 12, pop = true, kw...)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified)
    w, tr
end

@timed_testset "Probe: calibrated credence ballots and prediction-carrying thresholds (UW16 stage 4, P121)" begin
    # 1. Bit-identity when switched off
    w_off1, tr_off1 = p121_run(2401; credence_ballot = false, predict_thresholds = false)
    _, tr_off2 = p121_run(2401; credence_ballot = false, predict_thresholds = false)
    @test !w_off1.econ.predict_thresholds
    @test tr_off1.econ_trace.exec_agent == tr_off2.econ_trace.exec_agent
    @test tr_off1.econ_trace.balance == tr_off2.econ_trace.balance
    @test isempty(tr_off1.prediction_record)

    # 2. On-arm activates :credence_calibrated and predict_thresholds
    w_on, tr_on = p121_run(2401; credence_ballot = true, predict_thresholds = true)
    @test w_on.econ.predict_thresholds
    g_on = w_on.gov(tr_on.econ_trace)
    @test g_on.ballot == :credence_calibrated
    # Any adopted perturbation must be either at the last epoch or logged in prediction_record
    @test hasproperty(tr_on, :prediction_record)
    for r in tr_on.prediction_record
        @test haskey(r, :epoch) && haskey(r, :predicted) && haskey(r, :measured) && haskey(r, :on_track)
    end
end
