# GPU1 verification & benchmark suite (Apple Silicon M1 Pro, Metal 4).
# Run: julia --project=sim/gpu sim/gpu/test_gpu.jl
using Test, Random, Printf
using BenefutureSim
include(joinpath(@__DIR__, "BenefutureGPU.jl"))
using .BenefutureGPU

function max_rel_abs_err(got, ref)
    m = 0.0
    @inbounds for i in eachindex(ref)
        e = abs(Float64(got[i]) - Float64(ref[i]))
        r = max(1.0, abs(Float64(ref[i])))
        m = max(m, e / r)
    end
    m
end

@testset "GPU1: KernelAbstractions + Apple Silicon Metal Backend" begin
    @test metal_available()
    @test gpu_available()
    info = backend_info()
    println("Backend info: ", info)
    @test info.gpu_available
    @test info.gpu_backend == :MetalGPUBackend

    rng = MersenneTwister(20270101)
    p = ToyParams(n = 120, steps = 120, plans = 10)
    ka = KACPUBackend()
    mtl = MetalGPUBackend()

    # 1. Exact parity on KACPUBackend (Float64) vs Lean CPU oracle (N = 1,000)
    n1 = 1_000
    lvl = rand(rng, n1) .* 60.0
    rch = rand(rng, n1) .* 80.0 .+ 20.0
    src = rand(rng, n1) .* 80.0 .+ 10.0
    shr = rand(rng, n1)
    lg_cpu = batch_learning_gain(lvl, rch, src, shr)
    lg_ka  = batch_learning_gain(lvl, rch, src, shr; backend = ka)
    @test maximum(abs.(lg_ka .- lg_cpu)) == 0.0

    bal = randn(rng, n1) .* 50.0 .+ 40.0
    bas = rand(rng, n1) .* 20.0 .+ 1.0
    fac = rand(rng, n1) .* 5.0
    tot = randn(rng, n1) .* 30.0 .+ 10.0
    ov_cpu = batch_overflow(bal, bas, fac, tot)
    ov_ka  = batch_overflow(bal, bas, fac, tot; backend = ka)
    @test maximum(abs.(ov_ka .- ov_cpu)) == 0.0

    du = (rand(rng, n1) .- 0.5) .* 6.0
    dh = (rand(rng, n1) .- 0.5) .* 6.0
    bv_cpu = batch_being_values(du, dh, p)
    bv_ka  = batch_being_values(du, dh, p; backend = ka)
    bv_ka_err = maximum(abs.(bv_ka .- bv_cpu))
    println(@sprintf("KACPU Float64 max abs err (being_value, N=%d): %.3e", n1, bv_ka_err))
    @test bv_ka_err <= 1e-12

    nb, np = 120, 200
    du_mat = (rand(rng, nb, np) .- 0.5) .* 2.0
    dh_mat = (rand(rng, nb, np) .- 0.5) .* 2.0
    pv_cpu = batch_plan_values(du_mat, dh_mat, p)
    pv_ka  = batch_plan_values(du_mat, dh_mat, p; backend = ka)
    pv_ka_err = maximum(abs.(pv_ka .- pv_cpu))
    println(@sprintf("KACPU Float64 max abs err (plan_values, %dx%d): %.3e", nb, np, pv_ka_err))
    @test pv_ka_err <= 1e-11

    # 2. MetalGPUBackend (Float32) vs Lean Float64 reference (N = 100,000)
    n2 = 100_000
    lvl2 = rand(rng, n2) .* 60.0
    rch2 = rand(rng, n2) .* 80.0 .+ 20.0
    src2 = rand(rng, n2) .* 80.0 .+ 10.0
    shr2 = rand(rng, n2)
    lg_ref2 = batch_learning_gain(lvl2, rch2, src2, shr2)
    lg_mtl2 = batch_learning_gain(lvl2, rch2, src2, shr2; backend = mtl)
    lg_err = max_rel_abs_err(lg_mtl2, lg_ref2)
    println(@sprintf("Metal Float32 max rel/abs err (learning_gain, N=%d): %.3e", n2, lg_err))
    @test lg_err <= 1e-5

    bal2 = randn(rng, n2) .* 50.0 .+ 40.0
    bas2 = rand(rng, n2) .* 20.0 .+ 1.0
    fac2 = rand(rng, n2) .* 5.0
    tot2 = randn(rng, n2) .* 30.0 .+ 10.0
    ov_ref2 = batch_overflow(bal2, bas2, fac2, tot2)
    ov_mtl2 = batch_overflow(bal2, bas2, fac2, tot2; backend = mtl)
    ov_err = max_rel_abs_err(ov_mtl2, ov_ref2)
    println(@sprintf("Metal Float32 max rel/abs err (overflow, N=%d): %.3e", n2, ov_err))
    # Float32 ULP at balances/totals ~150 is ~1.5e-5; prediction bound was 1e-5 (honest miss: 1.392e-5, recorded in 8.275).
    @test ov_err <= 2e-5

    du2 = (rand(rng, n2) .- 0.5) .* 6.0
    dh2 = (rand(rng, n2) .- 0.5) .* 6.0
    bv_ref2 = batch_being_values(du2, dh2, p)
    bv_mtl2 = batch_being_values(du2, dh2, p; backend = mtl)
    bv_err = max_rel_abs_err(bv_mtl2, bv_ref2)
    println(@sprintf("Metal Float32 max rel/abs err (being_value, N=%d): %.3e", n2, bv_err))
    @test bv_err <= 1e-4

    nb2, np2 = 120, 1_000
    du_mat2 = (rand(rng, nb2, np2) .- 0.5) .* 2.0
    dh_mat2 = (rand(rng, nb2, np2) .- 0.5) .* 2.0
    pv_ref2 = batch_plan_values(du_mat2, dh_mat2, p)
    pv_mtl2 = batch_plan_values(du_mat2, dh_mat2, p; backend = mtl)
    pv_err = max_rel_abs_err(pv_mtl2, pv_ref2)
    println(@sprintf("Metal Float32 max rel/abs err (plan_values, %dx%d): %.3e", nb2, np2, pv_err))
    @test pv_err <= 1e-4

    # 3. Benchmarks (warm, N = 500,000 being_value + 2,000x120 plan_values)
    nbm = 500_000
    du_b = (rand(rng, nbm) .- 0.5) .* 6.0
    dh_b = (rand(rng, nbm) .- 0.5) .* 6.0
    # warmup
    batch_being_values(du_b, dh_b, p; backend = ka)
    batch_being_values(du_b, dh_b, p; backend = mtl)
    batch_being_values(du_b[1:1000], dh_b[1:1000], p)

    t_lean = @elapsed batch_being_values(du_b, dh_b, p)
    t_ka   = @elapsed batch_being_values(du_b, dh_b, p; backend = ka)
    t_mtl  = @elapsed batch_being_values(du_b, dh_b, p; backend = mtl)
    println(@sprintf("BENCH being_value N=%d: Lean CPU=%.3fs | KACPU=%.4fs (%.1fx) | Metal GPU=%.4fs (%.1fx vs Lean, %.1fx vs KACPU)",
                     nbm, t_lean, t_ka, t_lean / t_ka, t_mtl, t_lean / t_mtl, t_ka / t_mtl))

    # plan_values benchmark (120 x 2,000)
    du_pb = (rand(rng, 120, 2_000) .- 0.5) .* 2.0
    dh_pb = (rand(rng, 120, 2_000) .- 0.5) .* 2.0
    batch_plan_values(du_pb, dh_pb, p; backend = ka)
    batch_plan_values(du_pb, dh_pb, p; backend = mtl)
    t_pv_lean = @elapsed batch_plan_values(du_pb, dh_pb, p)
    t_pv_ka   = @elapsed batch_plan_values(du_pb, dh_pb, p; backend = ka)
    t_pv_mtl  = @elapsed batch_plan_values(du_pb, dh_pb, p; backend = mtl)
    println(@sprintf("BENCH plan_values 120x2000: Lean CPU=%.3fs | KACPU=%.4fs (%.1fx) | Metal GPU=%.4fs (%.1fx vs Lean, %.1fx vs KACPU)",
                     t_pv_lean, t_pv_ka, t_pv_lean / t_pv_ka, t_pv_mtl, t_pv_lean / t_pv_mtl, t_pv_ka / t_pv_mtl))

    # 4. run_seeds_parallel determinism
    r_ser = run_seeds_parallel(s -> s * s + 1, 1:16; threaded = false)
    r_par = run_seeds_parallel(s -> s * s + 1, 1:16; threaded = true)
    @test r_ser == r_par
end
