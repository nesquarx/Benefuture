# UW16 step 3.0 (speed): the whole result of a living-world run, digested bit for bit, with its wall time. Run on the build before
# and after a change that must not move any result, then `diff` the digest lines.
# Usage: julia -t 2 --project=sim sim/battery/uw16q_identity.jl [seeds] [agent counts]
include(joinpath(@__DIR__, "pop_gates.jl"))
using Printf, SHA

feed!(c, x::Union{Float64,Float32}) = SHA.update!(c, reinterpret(UInt8, [Float64(x)]))
feed!(c, x::Union{Integer,Bool,Symbol,AbstractString,Char,Nothing}) = SHA.update!(c, Vector{UInt8}(codeunits(string(x, ";"))))
feed!(c, x::Union{Function,Type,Module,Ptr,Base.ReentrantLock}) = nothing
feed!(c, x::Union{AbstractArray,Tuple}) = (feed!(c, length(x)); foreach(v -> feed!(c, v), x))
feed!(c, x::AbstractDict) = (k = sort!(collect(keys(x)); by = repr, alg = MergeSort); feed!(c, length(k)); foreach(i -> (feed!(c, repr(i)); feed!(c, x[i])), k))
feed!(c, x::AbstractSet) = foreach(v -> feed!(c, v), sort!(collect(x); by = repr, alg = MergeSort))
function feed!(c, x)
    for f in 1:fieldcount(typeof(x))
        isdefined(x, f) ? feed!(c, getfield(x, f)) : feed!(c, :undef)
    end
end
digest(x) = (c = SHA.SHA2_256_CTX(); feed!(c, x); bytes2hex(SHA.digest!(c))[1:16])

function identity_run(seed, na)
    h = POP_HORIZONS[120]
    four = get(ENV, "BF_FOUR_DOMAINS", "1") == "1" ? (;) : (; four_domains = false)
    get(ENV, "BF_ACTOR_PERSON", "1") == "1" || (four = merge(four, (actor_person = false,)))
    get(ENV, "BF_ACTOR_SKILL", "1") == "1" || (four = merge(four, (actor_skill = false,)))
    get(ENV, "BF_OWN_WORK", "1") == "1" || (four = merge(four, (own_work = false,)))
    get(ENV, "BF_EVERYONE", "1") == "1" || (four = merge(four, (everyone = false,)))
    w = world(seed; arm = :bf, stress = :stressed, steps = 120, decisions = h.decisions, pop = true, n_agents = na, four...)
    t = @elapsed tr = run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions,
                                  continuous = true, unified = w.unified)
    tr, t
end

seeds = length(ARGS) >= 1 ? (:)(parse.(Int, split(ARGS[1], ":"))...) : 1501:1502
counts = length(ARGS) >= 2 ? parse.(Int, split(ARGS[2], ",")) : [12, 24, 48, 120]
identity_run(first(seeds), 12)   # compiles
for na in counts, s in seeds
    tr, t = identity_run(s, na)
    e = tr.econ_trace
    for k in keys(tr)
        k === :econ_trace || println("D na=", na, " seed=", s, " ", k, " ", digest(tr[k]))
    end
    for k in keys(e)
        println("D na=", na, " seed=", s, " econ.", k, " ", digest(e[k]))
    end
    @printf("T na=%d seed=%d %.2f s births=%d\n", na, s, t, e.pop.births)
    flush(stdout)
end
