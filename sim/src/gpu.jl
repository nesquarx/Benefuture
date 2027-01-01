# Cross-backend CPU / GPU compute layer (GPU1).
# Pure stdlib: zero GPU package dependencies in `sim/Project.toml` (Linux CI unaffected).
# Optional GPU extension lives in `sim/gpu/BenefutureGPU.jl` (KernelAbstractions.jl + Metal.jl / CUDA.jl)
# and registers itself via `register_gpu_backend!`.

"""
    ComputeBackend

Abstract supertype for Benefuture vectorized compute backends (`CPUSerialBackend`,
`CPUThreadedBackend`, `KACPUBackend`, `MetalGPUBackend`, etc.).
"""
abstract type ComputeBackend end

"""Default single-threaded CPU backend calling the Lean `BenefutureReference` oracle."""
struct CPUSerialBackend <: ComputeBackend end

"""Multi-threaded CPU backend over `Threads.@threads` calling the Lean `BenefutureReference` oracle."""
struct CPUThreadedBackend <: ComputeBackend end

const ACTIVE_GPU_BACKEND = Ref{Any}(nothing)

"""Register an active GPU backend (called by `sim/gpu/BenefutureGPU.jl` on load)."""
function register_gpu_backend!(b::ComputeBackend)
    ACTIVE_GPU_BACKEND[] = b
    return b
end

"""Return `true` if a functional GPU backend has been registered."""
gpu_available()::Bool = ACTIVE_GPU_BACKEND[] !== nothing

"""Return metadata describing the CPU and (optional) registered GPU compute backend."""
function backend_info()
    gb = ACTIVE_GPU_BACKEND[]
    (cpu_threads = Threads.nthreads(),
     gpu_available = gb !== nothing,
     gpu_backend = gb === nothing ? :none : Symbol(nameof(typeof(gb))),
     os = Sys.KERNEL,
     arch = Sys.ARCH)
end

"""
    batch_learning_gain(levels, reaches, sources, shares; backend = CPUSerialBackend())

Vectorized `learning_gain` across matching-length vectors. Dispatches to CPU or registered GPU backend.
"""
function batch_learning_gain(levels::AbstractVector{<:Real}, reaches::AbstractVector{<:Real},
                             sources::AbstractVector{<:Real}, shares::AbstractVector{<:Real};
                             backend::ComputeBackend = CPUSerialBackend())
    _batch_learning_gain(backend, levels, reaches, sources, shares)
end

function _batch_learning_gain(::CPUSerialBackend, levels, reaches, sources, shares)
    n = length(levels)
    (length(reaches) == n && length(sources) == n && length(shares) == n) ||
        error("batch_learning_gain: input lengths must match")
    out = Vector{Float64}(undef, n)
    @inbounds for i in 1:n
        out[i] = learning_gain(levels[i], reaches[i], sources[i], shares[i])
    end
    out
end

function _batch_learning_gain(::CPUThreadedBackend, levels, reaches, sources, shares)
    n = length(levels)
    (length(reaches) == n && length(sources) == n && length(shares) == n) ||
        error("batch_learning_gain: input lengths must match")
    out = Vector{Float64}(undef, n)
    Threads.@threads for i in 1:n
        @inbounds out[i] = learning_gain(levels[i], reaches[i], sources[i], shares[i])
    end
    out
end

"""
    batch_overflow(balances, bases, factors, totals; backend = CPUSerialBackend())

Vectorized `overflow(b, accumulation_threshold(base, factor, total))` across matching-length vectors.
"""
function batch_overflow(balances::AbstractVector{<:Real}, bases::AbstractVector{<:Real},
                        factors::AbstractVector{<:Real}, totals::AbstractVector{<:Real};
                        backend::ComputeBackend = CPUSerialBackend())
    _batch_overflow(backend, balances, bases, factors, totals)
end

function _batch_overflow(::CPUSerialBackend, balances, bases, factors, totals)
    n = length(balances)
    (length(bases) == n && length(factors) == n && length(totals) == n) ||
        error("batch_overflow: input lengths must match")
    out = Vector{Float64}(undef, n)
    @inbounds for i in 1:n
        out[i] = overflow(balances[i], accumulation_threshold(bases[i], factors[i], totals[i]))
    end
    out
end

function _batch_overflow(::CPUThreadedBackend, balances, bases, factors, totals)
    n = length(balances)
    (length(bases) == n && length(factors) == n && length(totals) == n) ||
        error("batch_overflow: input lengths must match")
    out = Vector{Float64}(undef, n)
    Threads.@threads for i in 1:n
        @inbounds out[i] = overflow(balances[i], accumulation_threshold(bases[i], factors[i], totals[i]))
    end
    out
end

"""
    batch_being_values(du, dh, p::ToyParams; backend = CPUSerialBackend())

Vectorized `being_value(lasting * du / th, dh / th, p)` across matching-length vectors.
"""
function batch_being_values(du::AbstractVector{<:Real}, dh::AbstractVector{<:Real}, p::ToyParams;
                            backend::ComputeBackend = CPUSerialBackend())
    _batch_being_values(backend, du, dh, p)
end

function _batch_being_values(::CPUSerialBackend, du, dh, p::ToyParams)
    n = length(du)
    length(dh) == n || error("batch_being_values: input lengths must match")
    out = Vector{Float64}(undef, n)
    th = Float64(p.th); lasting = Float64(p.lasting)
    @inbounds for i in 1:n
        u = lasting * Float64(du[i]) / th
        h = Float64(dh[i]) / th
        out[i] = (u == 0.0 && h == 0.0) ? 0.0 : being_value(u, h, p)
    end
    out
end

function _batch_being_values(::CPUThreadedBackend, du, dh, p::ToyParams)
    n = length(du)
    length(dh) == n || error("batch_being_values: input lengths must match")
    out = Vector{Float64}(undef, n)
    th = Float64(p.th); lasting = Float64(p.lasting)
    Threads.@threads for i in 1:n
        @inbounds begin
            u = lasting * Float64(du[i]) / th
            h = Float64(dh[i]) / th
            out[i] = (u == 0.0 && h == 0.0) ? 0.0 : being_value(u, h, p)
        end
    end
    out
end

"""
    batch_plan_values(du_mat, dh_mat, p::ToyParams; backend = CPUSerialBackend())

Vectorized `plan_value` across `n_plans` columns of `n_beings × n_plans` matrices.
"""
function batch_plan_values(du_mat::AbstractMatrix{<:Real}, dh_mat::AbstractMatrix{<:Real}, p::ToyParams;
                           backend::ComputeBackend = CPUSerialBackend())
    _batch_plan_values(backend, du_mat, dh_mat, p)
end

function _batch_plan_values(::CPUSerialBackend, du_mat, dh_mat, p::ToyParams)
    size(du_mat) == size(dh_mat) || error("batch_plan_values: matrix sizes must match")
    np = size(du_mat, 2)
    out = Vector{Float64}(undef, np)
    @inbounds for j in 1:np
        out[j] = plan_value(ToyPlan(Vector{Float64}(@view du_mat[:, j]), Vector{Float64}(@view dh_mat[:, j])), p)
    end
    out
end

function _batch_plan_values(::CPUThreadedBackend, du_mat, dh_mat, p::ToyParams)
    size(du_mat) == size(dh_mat) || error("batch_plan_values: matrix sizes must match")
    np = size(du_mat, 2)
    out = Vector{Float64}(undef, np)
    Threads.@threads for j in 1:np
        @inbounds out[j] = plan_value(ToyPlan(Vector{Float64}(@view du_mat[:, j]), Vector{Float64}(@view dh_mat[:, j])), p)
    end
    out
end

"""
    run_seeds_parallel(f, seeds; threaded = Threads.nthreads() > 1)

Run `f(seed)` deterministically across `seeds`, preserving exact input seed order in the output vector.
"""
function run_seeds_parallel(f, seeds; threaded::Bool = Threads.nthreads() > 1)
    sv = collect(seeds)
    isempty(sv) && return Any[]
    if threaded && length(sv) > 1
        r1 = f(sv[1])
        out = Vector{typeof(r1)}(undef, length(sv))
        out[1] = r1
        Threads.@threads for i in 2:length(sv)
            @inbounds out[i] = f(sv[i])
        end
        return out
    else
        return [f(s) for s in sv]
    end
end
