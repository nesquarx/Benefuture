# CPU vs Apple M1 Pro Metal GPU parity check on REAL `:bf` and `:real_sq` battery workloads (seeds 3501:3504).
# Run: BF_WORLD_ONLY=1 /Users/arko.sen/.local/bin/julia113 --project=sim/gpu -O0 -t 1 sim/gpu/test_real_sq_gpu_parity.jl
using Test, Random, Statistics, Printf
using BenefutureSim
include(joinpath(@__DIR__, "BenefutureGPU.jl"))
using .BenefutureGPU

const RSQ_GPU = Module()
Base.eval(RSQ_GPU, :(include(p) = Base.include(@__MODULE__, p)))
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(RSQ_GPU, normpath(joinpath(@__DIR__, "..", "battery", "real_sq_comparison.jl")))
end

function max_rel_abs_err(got, ref)
    m = 0.0
    @inbounds for i in eachindex(ref)
        e = abs(Float64(got[i]) - Float64(ref[i]))
        r = max(1.0, abs(Float64(ref[i])))
        m = max(m, e / r)
    end
    m
end

@testset "REAL-SQ CPU vs GPU Parity (seeds 3501:3504)" begin
    @test metal_available()
    @test gpu_available()
    ka = KACPUBackend()
    mtl = MetalGPUBackend()
    seeds = 3501:3504
    steps, decs, epoch = 120, 24, 24

    # Collect real trace arrays from :bf and :real_sq across seeds 3501:3504
    bal_bf, rel_bf, du_bf, dh_bf = Float64[], Float64[], Float64[], Float64[]
    bal_sq, rel_sq, du_sq, dh_sq = Float64[], Float64[], Float64[], Float64[]
    lvl_bf, rch_bf, src_bf, shr_bf = Float64[], Float64[], Float64[], Float64[]
    lvl_sq, rch_sq, src_sq, shr_sq = Float64[], Float64[], Float64[], Float64[]
    p_ref = nothing

    for s in seeds
        w_bf = Base.invokelatest(RSQ_GPU.world, s; arm = :bf, stress = :stressed, steps = steps, decisions = decs, pop = true)
        w_sq = Base.invokelatest(RSQ_GPU.real_sq_world, s; steps = steps, decisions = decs, stress = :stressed)
        p_ref === nothing && (p_ref = w_bf.econ.toy)
        tr_bf = run_coupled(w_bf.econ, w_bf.gov; seed = s, epoch = epoch, coupled = true, m5_decisions = decs, continuous = true, unified = w_bf.unified)
        tr_sq = run_coupled(w_sq.econ, w_sq.gov; seed = s, epoch = epoch, coupled = true, m5_decisions = decs, continuous = true, unified = false)
        eb, es = tr_bf.econ_trace, tr_sq.econ_trace

        append!(bal_bf, vec(eb.balance))
        append!(rel_bf, repeat(vec(sum(eb.relevance_leaf; dims = 2)), outer = div(length(eb.balance), size(eb.balance, 1)))[1:length(eb.balance)])
        append!(bal_sq, vec(es.balance))
        append!(rel_sq, repeat(vec(sum(es.relevance_leaf; dims = 2)), outer = div(length(es.balance), size(es.balance, 1)))[1:length(es.balance)])

        # Centered being_u / being_h deltas relative to initial adult baseline (50.0)
        append!(du_bf, (eb.being_u .- 50.0) ./ 10.0)
        append!(dh_bf, (eb.being_h .- 50.0) ./ 10.0)
        append!(du_sq, (es.being_u .- 50.0) ./ 10.0)
        append!(dh_sq, (es.being_h .- 50.0) ./ 10.0)

        # Learning gain inputs derived from real living being_u levels
        nb = min(length(eb.being_u), length(es.being_u))
        m_bf, m_sq = maximum(eb.being_u), maximum(es.being_u)
        append!(lvl_bf, eb.being_u[1:nb]); append!(rch_bf, fill(m_bf + 10.0, nb)); append!(src_bf, fill(m_bf, nb)); append!(shr_bf, fill(0.15, nb))
        append!(lvl_sq, es.being_u[1:nb]); append!(rch_sq, fill(m_sq + 10.0, nb)); append!(src_sq, fill(m_sq, nb)); append!(shr_sq, fill(0.15, nb))
    end

    # Overflow parity on real balances
    ov_bf_cpu = batch_overflow(bal_bf, fill(500.0, length(bal_bf)), fill(1.0, length(bal_bf)), rel_bf)
    ov_bf_ka  = batch_overflow(bal_bf, fill(500.0, length(bal_bf)), fill(1.0, length(bal_bf)), rel_bf; backend = ka)
    ov_bf_mtl = batch_overflow(bal_bf, fill(500.0, length(bal_bf)), fill(1.0, length(bal_bf)), rel_bf; backend = mtl)
    @test maximum(abs.(ov_bf_ka .- ov_bf_cpu)) == 0.0
    @test max_rel_abs_err(ov_bf_mtl, ov_bf_cpu) <= 2e-5

    # Learning gain parity on real living being_u
    lg_bf_cpu = batch_learning_gain(lvl_bf, rch_bf, src_bf, shr_bf)
    lg_bf_ka  = batch_learning_gain(lvl_bf, rch_bf, src_bf, shr_bf; backend = ka)
    lg_bf_mtl = batch_learning_gain(lvl_bf, rch_bf, src_bf, shr_bf; backend = mtl)
    lg_sq_cpu = batch_learning_gain(lvl_sq, rch_sq, src_sq, shr_sq)
    lg_sq_mtl = batch_learning_gain(lvl_sq, rch_sq, src_sq, shr_sq; backend = mtl)
    @test maximum(abs.(lg_bf_ka .- lg_bf_cpu)) == 0.0
    @test max_rel_abs_err(lg_bf_mtl, lg_bf_cpu) <= 2e-5
    @test max_rel_abs_err(lg_sq_mtl, lg_sq_cpu) <= 2e-5

    # Being value parity on real :bf and :real_sq final being distributions
    bv_bf_cpu = batch_being_values(du_bf, dh_bf, p_ref)
    bv_bf_ka  = batch_being_values(du_bf, dh_bf, p_ref; backend = ka)
    bv_bf_mtl = batch_being_values(du_bf, dh_bf, p_ref; backend = mtl)
    bv_sq_cpu = batch_being_values(du_sq, dh_sq, p_ref)
    bv_sq_ka  = batch_being_values(du_sq, dh_sq, p_ref; backend = ka)
    bv_sq_mtl = batch_being_values(du_sq, dh_sq, p_ref; backend = mtl)
    @test maximum(abs.(bv_bf_ka .- bv_bf_cpu)) <= 1e-12
    @test maximum(abs.(bv_sq_ka .- bv_sq_cpu)) <= 1e-12
    @test max_rel_abs_err(bv_bf_mtl, bv_bf_cpu) <= 2e-5
    @test max_rel_abs_err(bv_sq_mtl, bv_sq_cpu) <= 2e-5

    # Confirm CPU and GPU agree on :bf vs :real_sq ordering & mean values
    mean_bf_cpu, mean_bf_mtl = mean(bv_bf_cpu), mean(bv_bf_mtl)
    mean_sq_cpu, mean_sq_mtl = mean(bv_sq_cpu), mean(bv_sq_mtl)
    diff_cpu = mean_bf_cpu - mean_sq_cpu
    diff_mtl = mean_bf_mtl - mean_sq_mtl
    @test sign(diff_cpu) == sign(diff_mtl) || (abs(diff_cpu) < 1e-4 && abs(diff_mtl) < 1e-4)

    println("\n=== CPU vs Apple M1 Pro Metal GPU Parity on Real :bf vs :real_sq Traces (seeds 3501:3504) ===")
    println(@sprintf("  overflow     (:bf, N=%d)     KACPU err=%.3e | Metal err=%.3e", length(bal_bf), maximum(abs.(ov_bf_ka .- ov_bf_cpu)), max_rel_abs_err(ov_bf_mtl, ov_bf_cpu)))
    println(@sprintf("  learning_gain(:bf, N=%d)     KACPU err=%.3e | Metal err=%.3e", length(lvl_bf), maximum(abs.(lg_bf_ka .- lg_bf_cpu)), max_rel_abs_err(lg_bf_mtl, lg_bf_cpu)))
    println(@sprintf("  learning_gain(:sq, N=%d)     Metal err=%.3e", length(lvl_sq), max_rel_abs_err(lg_sq_mtl, lg_sq_cpu)))
    println(@sprintf("  being_value  (:bf, N=%d)     KACPU err=%.3e | Metal err=%.3e | mean CPU=%.6f GPU=%.6f", length(du_bf), maximum(abs.(bv_bf_ka .- bv_bf_cpu)), max_rel_abs_err(bv_bf_mtl, bv_bf_cpu), mean_bf_cpu, mean_bf_mtl))
    println(@sprintf("  being_value  (:sq, N=%d)     KACPU err=%.3e | Metal err=%.3e | mean CPU=%.6f GPU=%.6f", length(du_sq), maximum(abs.(bv_sq_ka .- bv_sq_cpu)), max_rel_abs_err(bv_sq_mtl, bv_sq_cpu), mean_sq_cpu, mean_sq_mtl))
    println(@sprintf("  bf - sq mean being_value:    CPU=%+.6f | GPU=%+.6f | Δ=%.3e", diff_cpu, diff_mtl, abs(diff_cpu - diff_mtl)))
end
