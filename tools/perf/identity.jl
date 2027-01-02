# Identity harness for speed work: hashes every field of the unified coupled run's output, bit for bit.
# Run: julia --project=sim tools/perf/identity.jl [seeds=1,2,3] [steps=120]
# Compare the printed lines before and after a change; any difference is a regression.
ENV["BF_WORLD_ONLY"] = "1"
using BenefutureSim, SHA
include(joinpath(@__DIR__, "..", "..", "sim", "battery", "long_horizon.jl"))

# Canonical byte stream of a value: floats by bit pattern, containers in order (Dicts and Sets sorted
# by the bytes of their keys), structs field by field.
canon(io, x::Union{Float64,Float32,Float16}) = write(io, x)
canon(io, x::Union{Int8,Int16,Int32,Int64,Int128,UInt8,UInt16,UInt32,UInt64,UInt128,Bool,Char}) = write(io, x)
canon(io, x::Union{AbstractString,Symbol}) = (s = String(x); write(io, Int64(ncodeunits(s)), s))
canon(io, x::Union{Nothing,Missing}) = write(io, 0x00)
canon(io, x::Union{Function,Type,Module}) = canon(io, string(nameof(x)))
function canon(io, x::Union{AbstractArray,Tuple})
    write(io, UInt8('['), Int64(length(x)))
    x isa AbstractArray && foreach(d -> write(io, Int64(d)), size(x))
    for i in eachindex(x)
        x isa AbstractArray && !isassigned(x, i) ? write(io, 0xff) : canon(io, x[i])
    end
end
enc(x) = (b = IOBuffer(); canon(b, x); take!(b))
canon(io, x::AbstractDict) = (write(io, Int64(length(x))); foreach(p -> write(io, p[1], p[2]), sort!([(enc(k), enc(v)) for (k, v) in x]; by = first)))
canon(io, x::AbstractSet) = (write(io, Int64(length(x))); foreach(b -> write(io, b), sort!([enc(k) for k in x])))
function canon(io, x)
    T = typeof(x)
    canon(io, nameof(T))
    for i in 1:fieldcount(T)
        isdefined(x, i) ? canon(io, getfield(x, i)) : write(io, 0xfe)
    end
end
digest(x) = bytes2hex(sha256(enc(x)))[1:16]

function run_one(seed, arm; steps = 120, stress = :stressed)
    w = world(seed; pop = false, arm, stress, steps, decisions = steps)
    run_coupled(w.econ, w.gov; seed, unified = w.unified, continuous = true, coupled = true, epoch = 24, m5_decisions = steps)
end

if abspath(PROGRAM_FILE) == @__FILE__
    seeds = length(ARGS) >= 1 ? parse.(Int, split(ARGS[1], ",")) : [1, 2, 3]
    steps = length(ARGS) >= 2 ? parse(Int, ARGS[2]) : 120
    for seed in seeds, arm in (:bf, :status_quo)
        t = @elapsed tr = run_one(seed, arm; steps)
        println("seed=$seed arm=$arm ", digest(tr), "  ", join(("$f=$(digest(getfield(tr, f)))" for f in fieldnames(typeof(tr))), " "))
        println(stderr, "  t=$(round(t; digits = 2))s")
    end
end
