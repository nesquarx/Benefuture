# Optional GPU backend for BenefutureSim using KernelAbstractions.jl + Metal.jl (Apple Silicon).
# Same backend-agnostic `@kernel` code runs on `CPU()` (Float64 exact reference check),
# `MetalBackend()` (Float32 on Apple M1/M2/M3/M4 GPU), or `CUDABackend()` (Float64/Float32 on NVIDIA).
module BenefutureGPU

using BenefutureSim
using KernelAbstractions
using Metal

export KACPUBackend, MetalGPUBackend, metal_available

"""KernelAbstractions CPU backend (`Float64`), matching Lean `BenefutureReference`."""
struct KACPUBackend <: BenefutureSim.ComputeBackend end

"""Apple Silicon Metal GPU backend (`Float32` via `KernelAbstractions` + `Metal.jl`)."""
struct MetalGPUBackend <: BenefutureSim.ComputeBackend end

metal_available()::Bool = Metal.functional()

@inline function _being_value_scalar(du_raw::T, dh_raw::T, th::T, lasting::T,
                                     w_pass::T, α::T, β::T, λ::T, κ_harm::T, q_harm::T,
                                     qp::T, qm::T) where {T<:AbstractFloat}
    z = zero(T)
    o = one(T)
    two = T(2)
    u = lasting * du_raw / th
    h = dh_raw / th
    if u == z && h == z
        return z
    end
    # Single passing-harm tier: crossSum = 0, phiMinus = 0 -> haWt = 1 + w_pass * loss^q_harm
    loss = (u < z ? -u : z) + (h < z ? -h : z)
    ha_wt = loss > z ? (o + w_pass * (loss ^ q_harm)) : o

    # Positive & negative branches of Sy_signed([(u, α, ha_wt), (h, β, α * ha_wt), (0, γ, γ)], λ, 2, qp, qm)
    pu = u > z ? (α * (u ^ qp)) : z
    ph = h > z ? (β * (h ^ qp)) : z
    pcross = (u > z && h > z) ? (α * β * ((u * h) ^ qp)) : z
    phi_p = (pu + ph) + two * sqrt(pcross)

    nu = u < z ? (ha_wt * ((-u) ^ qm)) : z
    nh = h < z ? ((α * ha_wt) * ((-h) ^ qm)) : z
    ncross = (u < z && h < z) ? (ha_wt * (α * ha_wt) * (((-u) * (-h)) ^ qm)) : z
    phi_m = (nu + nh) + two * sqrt(ncross)

    denom = phi_p + phi_m
    return denom == z ? z : (phi_p - phi_m - λ * ((phi_p * phi_m) / denom))
end

@kernel function learning_gain_kernel!(out, @Const(levels), @Const(reaches), @Const(sources), @Const(shares))
    i = @index(Global)
    @inbounds begin
        lvl = levels[i]
        src = sources[i]
        rch = reaches[i]
        sh = shares[i]
        cap = src < rch ? src : rch
        out[i] = cap > lvl ? sh * (cap - lvl) : zero(lvl)
    end
end

@kernel function overflow_kernel!(out, @Const(balances), @Const(bases), @Const(factors), @Const(totals))
    i = @index(Global)
    @inbounds begin
        z = zero(balances[i])
        rel = totals[i] > z ? totals[i] : z
        thr = bases[i] + factors[i] * rel
        diff = balances[i] - thr
        out[i] = diff > z ? diff : z
    end
end

@kernel function being_value_kernel!(out, @Const(du), @Const(dh),
                                     th, lasting, w_pass, α, β, λ, κ_harm, q_harm, qp, qm)
    i = @index(Global)
    @inbounds out[i] = _being_value_scalar(du[i], dh[i], th, lasting, w_pass, α, β, λ, κ_harm, q_harm, qp, qm)
end

@kernel function plan_values_kernel!(out, @Const(du_mat), @Const(dh_mat), n_beings::Int,
                                     th, lasting, w_pass, α, β, λ, κ_harm, q_harm, qp, qm)
    j = @index(Global)
    z = zero(th)
    total = z
    @inbounds for b in 1:n_beings
        total += _being_value_scalar(du_mat[b, j], dh_mat[b, j], th, lasting, w_pass, α, β, λ, κ_harm, q_harm, qp, qm)
    end
    @inbounds out[j] = total
end

function _bv_params(::Type{T}, p::ToyParams) where {T<:AbstractFloat}
    bp = BenefutureSim.bootstrap_params()
    gp = p.gp
    w_pass = T(BenefutureSim.HARM_SCHEDULE[4])
    (T(p.th), T(p.lasting), w_pass, T(gp.α), T(gp.β), T(gp.λ), T(bp[10]), T(bp[11]), T(gp.qp), T(gp.qm))
end

# --- KACPUBackend (Float64) ---
function BenefutureSim._batch_learning_gain(::KACPUBackend, levels, reaches, sources, shares)
    n = length(levels)
    out = Vector{Float64}(undef, n)
    be = CPU()
    learning_gain_kernel!(be, 256)(out, Float64.(levels), Float64.(reaches), Float64.(sources), Float64.(shares); ndrange = n)
    KernelAbstractions.synchronize(be)
    out
end

function BenefutureSim._batch_overflow(::KACPUBackend, balances, bases, factors, totals)
    n = length(balances)
    out = Vector{Float64}(undef, n)
    be = CPU()
    overflow_kernel!(be, 256)(out, Float64.(balances), Float64.(bases), Float64.(factors), Float64.(totals); ndrange = n)
    KernelAbstractions.synchronize(be)
    out
end

function BenefutureSim._batch_being_values(::KACPUBackend, du, dh, p::ToyParams)
    n = length(du)
    out = Vector{Float64}(undef, n)
    ps = _bv_params(Float64, p)
    be = CPU()
    being_value_kernel!(be, 256)(out, Float64.(du), Float64.(dh), ps...; ndrange = n)
    KernelAbstractions.synchronize(be)
    out
end

function BenefutureSim._batch_plan_values(::KACPUBackend, du_mat, dh_mat, p::ToyParams)
    nb, np = size(du_mat)
    out = Vector{Float64}(undef, np)
    ps = _bv_params(Float64, p)
    be = CPU()
    plan_values_kernel!(be, 64)(out, Float64.(du_mat), Float64.(dh_mat), nb, ps...; ndrange = np)
    KernelAbstractions.synchronize(be)
    out
end

# --- MetalGPUBackend (Float32 on Apple Silicon GPU) ---
function BenefutureSim._batch_learning_gain(::MetalGPUBackend, levels, reaches, sources, shares)
    n = length(levels)
    be = MetalBackend()
    d_out = MtlArray{Float32}(undef, n)
    learning_gain_kernel!(be, 256)(d_out, MtlArray(Float32.(levels)), MtlArray(Float32.(reaches)),
                                   MtlArray(Float32.(sources)), MtlArray(Float32.(shares)); ndrange = n)
    KernelAbstractions.synchronize(be)
    Array(d_out)
end

function BenefutureSim._batch_overflow(::MetalGPUBackend, balances, bases, factors, totals)
    n = length(balances)
    be = MetalBackend()
    d_out = MtlArray{Float32}(undef, n)
    overflow_kernel!(be, 256)(d_out, MtlArray(Float32.(balances)), MtlArray(Float32.(bases)),
                              MtlArray(Float32.(factors)), MtlArray(Float32.(totals)); ndrange = n)
    KernelAbstractions.synchronize(be)
    Array(d_out)
end

function BenefutureSim._batch_being_values(::MetalGPUBackend, du, dh, p::ToyParams)
    n = length(du)
    be = MetalBackend()
    d_out = MtlArray{Float32}(undef, n)
    ps = _bv_params(Float32, p)
    being_value_kernel!(be, 256)(d_out, MtlArray(Float32.(du)), MtlArray(Float32.(dh)), ps...; ndrange = n)
    KernelAbstractions.synchronize(be)
    Array(d_out)
end

function BenefutureSim._batch_plan_values(::MetalGPUBackend, du_mat, dh_mat, p::ToyParams)
    nb, np = size(du_mat)
    be = MetalBackend()
    d_out = MtlArray{Float32}(undef, np)
    ps = _bv_params(Float32, p)
    plan_values_kernel!(be, 64)(d_out, MtlArray(Float32.(du_mat)), MtlArray(Float32.(dh_mat)), nb, ps...; ndrange = np)
    KernelAbstractions.synchronize(be)
    Array(d_out)
end

function __init__()
    if Metal.functional()
        BenefutureSim.register_gpu_backend!(MetalGPUBackend())
    end
end

end # module BenefutureGPU
