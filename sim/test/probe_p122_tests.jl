# 8.240 (P122; UW16 stage 5): like-for-like status quo shares world physics and start-up pace with :bf when pop = true.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P122_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P122_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

@timed_testset "Probe: like-for-like status quo world parity (8.240, P122)" begin
    w_bf = Base.invokelatest((s; k...) -> Base.invokelatest(P122_LH.world, s; k...), 2501; arm = :bf, steps = 120, decisions = 12, pop = true)
    w_sq = Base.invokelatest((s; k...) -> Base.invokelatest(P122_LH.world, s; k...), 2501; arm = :status_quo, steps = 120, decisions = 12, pop = true)
    # parameter groups are compared field by field (two equal ones are still two objects)
    same_val(a, b) = typeof(a) == typeof(b) && a isa Union{DisasterParams,LearnedParams} ?
        all(g -> isequal(getfield(a, g), getfield(b, g)), fieldnames(typeof(a))) : (a == b)
    for f in fieldnames(M3cParams)
        f in P122_LH.ECON_MECHANISM_FIELDS && continue
        @test same_val(getfield(w_bf.econ, f), getfield(w_sq.econ, f))
    end
    @test w_sq.econ.pop_coupling && w_sq.econ.actor_person && w_sq.econ.actor_skill && w_sq.econ.own_work
    @test w_sq.econ.happiness_bottom && w_sq.econ.work_time && w_sq.econ.roster_all
    @test w_sq.econ.g_screen == :entity && w_sq.econ.legacy_funder
    @test w_bf.econ.accuracy_rule == :decay && w_sq.econ.accuracy_rule == :window
    @test w_bf.econ.advap && !w_sq.econ.advap
    @test w_bf.econ.currencies_apart && !w_sq.econ.currencies_apart
    @test w_bf.econ.predict_thresholds && !w_sq.econ.predict_thresholds
    @test w_bf.unified !== false && w_sq.unified === false

    # Two paired seeds run cleanly and show start-up parity (no 1-plan/month handicap)
    for s in 2501:2502
        wb = Base.invokelatest((x; k...) -> Base.invokelatest(P122_LH.world, x; k...), s; arm = :bf, steps = 120, decisions = 12, pop = true)
        ws = Base.invokelatest((x; k...) -> Base.invokelatest(P122_LH.world, x; k...), s; arm = :status_quo, steps = 120, decisions = 12, pop = true)
        tb = run_coupled(wb.econ, wb.gov; seed = s, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = wb.unified)
        ts = run_coupled(ws.econ, ws.gov; seed = s, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = ws.unified)
        a24_b = count(<=(24), tb.econ_trace.exec_step)
        a24_s = count(<=(24), ts.econ_trace.exec_step)
        @test a24_b > 0 && a24_s > 0
        @test 0.5 <= a24_b / a24_s <= 2.0
    end
end
