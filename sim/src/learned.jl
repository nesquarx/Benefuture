# Models learn effects from records (SG6, BACKPROPAGATION 8.209; probe P85). World model and glue only: the rules are the repo's
# (`subgroup_peel`, `group_verdict`, `unresolved_harm`, `clearance`, `det_mean`). Opt-in: `M3cParams(learned = LearnedParams(...))`; default `nothing`.
#
# World: beings carry recorded binary traits; a proposer's work on a leaf draws from `n_tech` recurring named techniques with a mean (the proposer's
# skill, as today), an unexplained individual spread `tech_sd`, and, for a share `p_mod` of techniques, a modifier `delta` on one trait.
# Records: the measured per-being change of each execution, kept per technique (u and h), a ring of `rec_cap` (the oldest are lost; counts and the
# pooled running sums are kept).
# Knowledge: the knowable plan is built from records only (`lw_known` never reads a technique's spec, which holds the true effect).
# Modes: `:truth` (the technique world, models see the true plan as today: the control), `:average` (the technique's recorded mean), `:group`
# (discovered groups with the harm clause; refused, under-measured and unresolved-harm groups are held out of the plan except the re-test share),
# `:distribution` (8.227: each row keeps its plan's planned magnitude; the plan is valued over the recorded outcomes per unit of magnitude,
# `certain_change`, so plan size and rare concentrated harm both count).

Base.@kwdef struct LearnedParams
    mode::Symbol = :average            # :truth | :average | :group | :distribution (8.227)
    n_traits::Int = 3                  # recorded binary traits per being
    trait_p::Float64 = 0.3             # prevalence (8.205: 0.25 to 0.55)
    n_tech::Int = 2                    # named techniques per (proposer, leaf)
    tech_sd::Float64 = 0.3             # unexplained individual spread, 0.3 σ_y with σ_y = 1 (CALIBRATION 3.12)
    p_mod::Float64 = 0.2               # share of techniques with a trait modifier (swept, no source)
    delta::Float64 = 0.3               # modifier size, 0.3 σ_y
    delta_sign::Float64 = 0.0          # 0: random sign per technique; +1 or -1: fixed
    n_start::Int = 20                  # records before a technique can be assessed (governed)
    rec_cap::Int = 2000                # records kept per technique (governed)
    retest::Float64 = 0.1              # share of held-out beings kept in (governed)
    hb::Float64 = 0.1                  # harm boundary of group_verdict (8.205 placeholder)
    z::Float64 = 2.0
    being_min::Int = 10                # records per being for unresolved_harm
    max_groups::Int = 4
    min_group::Int = 0                 # records per side a split needs (0: `n_start`); an ablation lever, 8.209
    prior_mean::Float64 = 0.2          # what a model expects of a technique with no record anywhere: the typical mean effect of real programmes, 0.1 to 0.3 σ_y (CALIBRATION 3.12); 0 would admit nothing and stall
    relabel::Int = 0                   # a pure rename after this many executions (0: never): counted, changes no id, sheds nothing (names are not ids, 8.210)
    variant::Int = 0                   # SG7 (8.210): a proposer replaces its technique by a variant (a new id whose history includes its parent) after this many executions (0: never)
    variant_makers::Vector{Int} = Int[] # proposers that make variants (empty: every proposer when `variant > 0`)
    variant_shift::Float64 = 0.0       # a variant's true mean = its parent's plus this size, random sign per variant (0: the cosmetic change, same effect, new id); it keeps the parent's trait modifier
    lineage::Symbol = :cold            # how a variant is priced before it has records of its own: :cold (the cold start, SG6) or :parent (its own records plus the latest `lineage_cap` of its ancestors')
    lineage_cap::Int = 400             # governed (placeholder, about twice the records a group needs to be found): ancestor records a variant is priced from
    parts::Int = 20                    # SG8 (8.214), the world: parts of a technique's observable composition (toy)
    variant_change::Float64 = 0.05     # the world: share of the parts a variant replaces
    variant_retrait::Bool = false      # the world: a variant moves its parent's harm to another trait group
    declare_parent::Bool = true        # the proposer declares a variant's parent (false: it hides it); read only by `lineage = :parent`
    fp_noise::Float64 = 0.05           # noise (8.214): each part of a technique's composition is misread with this probability when it is first observed
    match_min::Float64 = 0.25          # governed: an earlier id is an ancestor when the child's fingerprint resembles it at least this much
    lineage_weight::Symbol = :distance # under :fingerprint, an ancestor's records count by that resemblance (:distance) or whole (:whole, the control)
end

struct TechSpec
    trait::Int                         # 0: no modifier
    delta::Float64
    shift::Float64                     # a variant's change of the mean against its parent's (0 for an original technique)
end
TechSpec(trait::Integer, delta::Real) = TechSpec(trait, delta, 0.0)

mutable struct TechRecords
    idx::Vector{Int}                   # being index (1-based)
    u::Vector{Float64}
    h::Vector{Float64}
    total::Int                         # records ever kept, including the dropped
    m::Vector{Float64}                 # planned magnitude of each row's plan (8.227; 1 where not given)
end
TechRecords(idx, u, h, total) = TechRecords(idx, u, h, total, ones(length(u)))

mutable struct LearnedWorld
    p::LearnedParams
    seed::Int
    tcols::Vector{Vector{Float64}}     # trait columns, grown lazily per being
    spec::Dict{NTuple{4,Int},TechSpec}  # by id: (proposer, leaf, technique, variant generation)
    gen::Dict{NTuple{3,Int},Int}       # current variant generation of a technique (its id changes only with a real change)
    parent::Dict{NTuple{4,Int},NTuple{4,Int}}   # lineage: a variant's id -> its parent's
    renamed::Dict{NTuple{3,Int},Int}   # pure renames made so far (diagnostics: a rename changes no id)
    execs::Dict{NTuple{4,Int},Int}
    comp::Dict{NTuple{4,Int},Vector{Int}}           # a technique's true composition (SG8)
    print::Dict{NTuple{4,Int},Vector{Int}}          # its observed fingerprint: the composition as read, with noise
    order::Dict{NTuple{4,Int},Int}                  # the order in which ids were first observed (history: only an earlier id can be an ancestor)
    ancestors::Dict{NTuple{4,Int},Vector{Tuple{NTuple{4,Int},Float64}}}   # per id, found from fingerprints: (ancestor, resemblance), most resembling and latest first
    rec::Dict{NTuple{4,Int},TechRecords}
    pool_a::Dict{NTuple{2,Int},NTuple{3,Float64}}   # (proposer, leaf): n, sum u, sum h (all records ever)
    pool_l::Dict{Int,NTuple{3,Float64}}             # leaf
    cache::Dict{NTuple{4,Int},Any}
    rng_pick::Any
    rng_retest::Any
    diag::Dict{Symbol,Int}
    actor::Dict{Int,Vector{Float64}}   # per proposer, diagnostics only (read the true spec, never a decision): [executions, executions of a harmful-modifier technique, holder touches, sum of realised u on those holders, sum of min(0, u) there, renames]
end

function LearnedWorld(p::LearnedParams, seed::Integer)
    check(p.mode in (:truth, :average, :group, :distribution), "learned mode is :truth, :average, :group or :distribution")
    check(p.n_traits >= 1 && p.n_tech >= 1 && 0 <= p.trait_p <= 1 && 0 <= p.p_mod <= 1 && p.tech_sd >= 0 && p.n_start >= 2 && p.rec_cap >= p.n_start &&
          0 <= p.retest <= 1 && p.max_groups >= 1 && p.being_min >= 2 && p.relabel >= 0 &&
          p.variant >= 0 && (isempty(p.variant_makers) || p.variant > 0) && p.lineage in (:cold, :parent, :fingerprint) && p.lineage_cap >= 1 && p.lineage_weight in (:distance, :whole) && 0 <= p.fp_noise <= 1 && 0 < p.match_min <= 1 &&
          p.parts >= 1 && 0 <= p.variant_change <= 1 && (!p.variant_retrait || p.n_traits >= 2) && isfinite(p.variant_shift) && p.variant_shift >= 0, "valid learned parameters")
    LearnedWorld(p, Int(seed), [Float64[] for _ in 1:p.n_traits], Dict{NTuple{4,Int},TechSpec}(), Dict{NTuple{3,Int},Int}(), Dict{NTuple{4,Int},NTuple{4,Int}}(), Dict{NTuple{3,Int},Int}(), Dict{NTuple{4,Int},Int}(), Dict{NTuple{4,Int},Vector{Int}}(), Dict{NTuple{4,Int},Vector{Int}}(), Dict{NTuple{4,Int},Int}(), Dict{NTuple{4,Int},Vector{Tuple{NTuple{4,Int},Float64}}}(),
                 Dict{NTuple{4,Int},TechRecords}(), Dict{NTuple{2,Int},NTuple{3,Float64}}(), Dict{Int,NTuple{3,Float64}}(), Dict{NTuple{4,Int},Any}(),
                 det_rng(seed, :lw_pick), det_rng(seed, :lw_retest), Dict{Symbol,Int}(), Dict{Int,Vector{Float64}}())
end

lw_count!(L::LearnedWorld, k::Symbol, n::Integer = 1) = (L.diag[k] = get(L.diag, k, 0) + n; nothing)

"traits of the first `n` beings as `n x n_traits` 0/1 (each being's traits come from its own stream, so beings that arrive later get theirs without a hook)"
function lw_traits!(L::LearnedWorld, n::Integer)
    have = length(L.tcols[1])
    for b in have+1:n
        r = det_rng(L.seed, :lw_trait, b)
        for j in 1:L.p.n_traits
            push!(L.tcols[j], rand(r) < L.p.trait_p ? 1.0 : 0.0)
        end
    end
    nothing
end
lw_trait(L::LearnedWorld, j::Integer, n::Integer) = (lw_traits!(L, n); L.tcols[j][1:n])
function lw_trait_rows(L::LearnedWorld, idx::AbstractVector{<:Integer})
    isempty(idx) || lw_traits!(L, maximum(idx))
    T = zeros(length(idx), L.p.n_traits)
    for (i, b) in enumerate(idx), j in 1:L.p.n_traits
        T[i, j] = L.tcols[j][b]
    end
    T
end

"the technique's true spec (the world's, never read by `lw_known`); a variant keeps its parent's modifier and moves the mean by `variant_shift`, sign drawn per variant from its own stream"
function lw_spec!(L::LearnedWorld, a::Integer, l::Integer, k::Integer, g::Integer = 1)
    get!(L.spec, (a, l, k, g)) do
        if g > 1
            par = lw_spec!(L, a, l, k, g - 1)
            sh = L.p.variant_shift == 0 ? 0.0 : (rand(det_rng(L.seed, :lw_variant, a, l, k, g)) < 0.5 ? -1.0 : 1.0) * L.p.variant_shift
            tr = par.trait
            if L.p.variant_retrait && tr > 0
                j = rand(det_rng(L.seed, :lw_retrait, a, l, k, g), 1:L.p.n_traits-1)
                tr = j >= par.trait ? j + 1 : j
            end
            TechSpec(tr, par.delta, par.shift + sh)
        else
            r = det_rng(L.seed, :lw_spec, a, l, k)
            u, tr, sg = rand(r), rand(r, 1:L.p.n_traits), rand(r)
            u < L.p.p_mod ? TechSpec(tr, (L.p.delta_sign == 0 ? (sg < 0.5 ? -1.0 : 1.0) : L.p.delta_sign) * L.p.delta) : TechSpec(0, 0.0)
        end
    end
end

"""
    lw_fingerprint(L, key) -> (trait, delta, shift)

WORLD TRUTH (the technique's effect): read by diagnostics and tests only, never by a model; what models compare is `lw_print`, what can be observed.

The id of a technique is a subpattern of what it is, its spec (author, 2026-12-22: location and history only disambiguate otherwise identical things). The records' key adds the origin
(proposer, leaf, technique, variant generation) as that tie-break, which the world needs whenever two specs coincide (every plain technique is `(0, 0, 0)`); two techniques with different
specs are distinct by the fingerprint alone. A pure rename touches neither; a cosmetic variant has its parent's fingerprint and is told apart by history (its lineage); a real change moves the fingerprint.
"""
lw_fingerprint(L::LearnedWorld, key::NTuple{4,Int}) = (sp = lw_spec!(L, key[1], key[2], key[3], key[4]); (sp.trait, sp.delta, sp.shift))

"""
    lw_parts!(L, key)

The world's composition of a technique (SG8): `parts` tokens of a vocabulary so large that independent techniques share none. A variant replaces `variant_change` of its parent's parts.
"""
function lw_parts!(L::LearnedWorld, key::NTuple{4,Int})
    get!(L.comp, key) do
        a, l, k, g = key
        r = det_rng(L.seed, :lw_parts, a, l, k, g)
        g == 1 && return [rand(r, 1:2^40) for _ in 1:L.p.parts]
        c = copy(lw_parts!(L, (a, l, k, g - 1)))
        done = falses(length(c)); left = round(Int, L.p.variant_change * length(c))
        while left > 0
            i = rand(r, 1:length(c))
            done[i] && continue
            done[i] = true; c[i] = rand(r, 1:2^40); left -= 1
        end
        c
    end
end

"an id is observed: its place in history (only earlier ids can be its ancestors)"
lw_seen!(L::LearnedWorld, key::NTuple{4,Int}) = get!(L.order, key, length(L.order) + 1)

"""
    lw_print(L, key)

The fingerprint models compare (8.214): the technique's composition as observed when it is performed, each part misread with probability `fp_noise` on the id's own stream. It never
reads the technique's effect (`lw_spec!`).
"""
function lw_print(L::LearnedWorld, key::NTuple{4,Int})
    get!(L.print, key) do
        r = det_rng(L.seed, :lw_fpnoise, key[1], key[2], key[3], key[4])
        [begin miss = rand(r) < L.p.fp_noise; other = rand(r, 1:2^40); miss ? other : c end for c in lw_parts!(L, key)]
    end
end

"the degree to which one fingerprint is contained in another: the repo's fuzzy subsethood over the parts, each part weighing 1 (1 for itself)"
function lw_resemblance(child::Vector{Int}, anc::Vector{Int})
    parts = union(child, anc)
    subsethood(Float64[t in child for t in parts], Float64[t in anc for t in parts], ones(length(parts)))
end

"the ancestors of an id, found from fingerprints alone: the ids observed before it that it resembles at least `match_min`, most resembling first, then latest (computed once)"
function lw_ancestors(L::LearnedWorld, key::NTuple{4,Int})
    get!(L.ancestors, key) do
        at = lw_seen!(L, key); mine = lw_print(L, key)
        found = Tuple{NTuple{4,Int},Float64}[]
        for (k, o) in L.order
            o < at || continue
            theirs = lw_print(L, k)
            any(in(theirs), mine) || continue
            w = lw_resemblance(mine, theirs)
            w >= L.p.match_min && push!(found, (k, w))
        end
        sort!(found; by = x -> (-x[2], -L.order[x[1]]))
    end
end

"the proposer's diagnostic row (see `LearnedWorld.actor`)"
lw_actor(L::LearnedWorld, a::Integer) = get!(() -> zeros(6), L.actor, Int(a))

"the technique a proposer's work on a leaf uses now: its id (proposer, leaf, technique, variant generation). A rename changes no id; a variant is a new id with the old one as its parent"
function lw_pick!(L::LearnedWorld, a::Integer, l::Integer)
    k = rand(L.rng_pick, 1:L.p.n_tech)
    g = get(L.gen, (a, l, k), 1)
    n = get(L.execs, (a, l, k, g), 0)
    if L.p.relabel > 0 && n >= L.p.relabel * (1 + get(L.renamed, (a, l, k), 0))
        L.renamed[(a, l, k)] = get(L.renamed, (a, l, k), 0) + 1; lw_count!(L, :relabelled)    # a pure rename: the id, and so the records, stay
    end
    if L.p.variant > 0 && (isempty(L.p.variant_makers) || a in L.p.variant_makers) && n >= L.p.variant
        L.p.declare_parent && (L.parent[(a, l, k, g + 1)] = (a, l, k, g))
        g += 1; L.gen[(a, l, k)] = g; lw_count!(L, :variants); lw_actor(L, a)[6] += 1
    end
    L.p.lineage == :fingerprint && lw_seen!(L, (a, l, k, g))
    (a, l, k, g)
end

"the planned magnitude of a plan (8.227): the mean of `|du|` and `|dh|` over its touched beings, a declared dose with no sign; 0 if it touches no one"
function lw_size(plan::ToyPlan)
    bs = findall(touched(plan))
    isempty(bs) ? 0.0 : det_mean([0.5 * (abs(plan.du[b]) + abs(plan.dh[b])) for b in bs])
end

"the true plan of a technique: mean `μ`, spread `tech_sd` on the touched beings, plus the modifier on the trait holders"
function lw_plan(L::LearnedWorld, rng, μ::Real, t::ToyParams, key::NTuple{4,Int})
    sp = lw_spec!(L, key[1], key[2], key[3], key[4])
    tt = ToyParams(n = t.n, steps = t.steps, plans = t.plans, q = t.q, th = t.th, touch = t.touch, shift = t.shift, spread = L.p.tech_sd, gp = t.gp)
    pl = plan_with_mean(rng, μ + sp.shift, tt)
    sp.trait == 0 && return pl
    m = touched(pl); tr = lw_trait(L, sp.trait, t.n)
    ToyPlan(pl.du .+ m .* sp.delta .* tr, pl.dh .+ m .* sp.delta .* tr)
end

"apply found splits to rows of traits: 0 the remainder, r the group of round r (negative round: the trait = 0 side); the same as the test helper `sg1_assign`"
function lw_assign(T::AbstractMatrix, rounds)
    lab = zeros(Int, size(T, 1))
    for (r, tj) in enumerate(rounds)
        tj == 0 && break
        j = abs(tj)
        for i in eachindex(lab)
            lab[i] == 0 && ((T[i, j] > 0.5) == (tj > 0)) && (lab[i] = r)
        end
    end
    lab
end

"record the measured per-being change of one execution (touched beings `mask`; `up` is the upstream carry-over inside `seen`, subtracted by its recorded value)"
function lw_record!(L::LearnedWorld, key::NTuple{4,Int}, mask, seen::ToyPlan, up::Union{Nothing,ToyPlan}; size::Union{Nothing,Real} = nothing, degrade = (m, s, r) -> nothing)
    bs = findall(mask)
    isempty(bs) && return
    check(size !== nothing || L.p.mode != :distribution, "a distribution record needs the plan's planned magnitude")
    r = get!(() -> TechRecords(Int[], Float64[], Float64[], 0), L.rec, key)
    su = sh = 0.0
    for b in bs
        yu = seen.du[b] - (up === nothing ? 0.0 : up.du[b]); yh = seen.dh[b] - (up === nothing ? 0.0 : up.dh[b])
        push!(r.idx, b); push!(r.u, yu); push!(r.h, yh); push!(r.m, size === nothing ? 1.0 : Float64(size)); su += yu; sh += yh
    end
    r.total += length(bs)
    if length(r.u) > L.p.rec_cap + max(1, L.p.rec_cap ÷ 4)      # trim to the cap; the oldest rows are lost (counts and pooled sums stay)
        drop = length(r.u) - L.p.rec_cap
        deleteat!(r.idx, 1:drop); deleteat!(r.u, 1:drop); deleteat!(r.h, 1:drop); deleteat!(r.m, 1:drop)
        L.p.mode == :distribution && degrade("technique record distribution", "the latest rec_cap rows", "older rows, a rare tail among them, are dropped beyond rec_cap $(L.p.rec_cap)")
        lw_count!(L, :dropped, drop)
    end
    pa = get(L.pool_a, (key[1], key[2]), (0.0, 0.0, 0.0)); L.pool_a[(key[1], key[2])] = (pa[1] + length(bs), pa[2] + su, pa[3] + sh)
    pl = get(L.pool_l, key[2], (0.0, 0.0, 0.0)); L.pool_l[key[2]] = (pl[1] + length(bs), pl[2] + su, pl[3] + sh)
    L.execs[key] = get(L.execs, key, 0) + 1
    delete!(L.cache, key)
    nothing
end

"""
    lw_audit!(L, a, key, mask, done)

Diagnostics only (reads the true spec; no decision reads it): what one execution did to the holders of its technique's modifier trait, by proposer.
"""
function lw_audit!(L::LearnedWorld, a::Integer, key::NTuple{4,Int}, mask::AbstractVector{Bool}, done::ToyPlan)
    row = lw_actor(L, a); row[1] += 1
    sp = lw_spec!(L, key[1], key[2], key[3], key[4])
    (sp.trait == 0 || sp.delta >= 0) && return
    hold = mask .& (lw_trait(L, sp.trait, length(mask)) .> 0.5)
    row[2] += 1; row[3] += count(hold)
    for b in findall(hold)
        row[4] += done.du[b]; row[5] += min(0.0, done.du[b])
    end
    nothing
end

"""
    lw_recs(L, key)

The records a technique is priced from: its own, and at most `lineage_cap` of its ancestors' (the latest of each), else nothing. `:parent` follows the declared chain and takes records whole
(SG7). `:fingerprint` finds the ancestors from fingerprints (`lw_ancestors`) and, under `lineage_weight = :distance`, counts an ancestor's records by the child's resemblance to it: of the
latest rows, an evenly spaced share equal to the degree (the group rules count records, so a weight is a share of them).
"""
function lw_recs(L::LearnedWorld, key::NTuple{4,Int})
    own = get(L.rec, key, nothing)
    L.p.lineage == :cold && return own
    found = Tuple{NTuple{4,Int},Float64}[]
    if L.p.lineage == :fingerprint
        found = lw_ancestors(L, key)
    else
        k = key
        while haskey(L.parent, k)
            k = L.parent[k]; push!(found, (k, 1.0))
        end
    end
    isempty(found) && return own
    room = L.p.lineage_cap
    part = Tuple{Int,TechRecords}[]
    for (i, (k, w)) in enumerate(found)
        room > 0 || break
        r = get(L.rec, k, nothing)
        r === nothing && continue
        window = min(room, length(r.u)); room -= window
        take = L.p.lineage_weight == :whole || L.p.lineage == :parent ? window : round(Int, w * window)
        take == 0 && continue
        at = length(r.u) - window
        js = [at + 1 + (j * window) ÷ take for j in 0:take-1]
        push!(part, (L.p.lineage == :fingerprint ? L.order[k] : -i, TechRecords(r.idx[js], r.u[js], r.h[js], r.total, r.m[js])))
    end
    isempty(part) && return own
    idx, u, h, m = Int[], Float64[], Float64[], Float64[]
    for (_, r) in sort!(part; by = first); append!(idx, r.idx); append!(u, r.u); append!(h, r.h); append!(m, r.m); end      # oldest first
    if own !== nothing; append!(idx, own.idx); append!(u, own.u); append!(h, own.h); append!(m, own.m); end
    TechRecords(idx, u, h, length(u), m)
end

"cold start: the technique's own records and the proposer's pooled records on the leaf (else the leaf's, else `prior_mean`), weight `n_start`"
function lw_fallback(L::LearnedWorld, key::NTuple{4,Int})
    r = get(L.rec, key, nothing)
    n = r === nothing ? 0 : length(r.u)
    pa = get(L.pool_a, (key[1], key[2]), (0.0, 0.0, 0.0)); pl = get(L.pool_l, key[2], (0.0, 0.0, 0.0))
    m0u, m0h = pa[1] > 0 ? (pa[2] / pa[1], pa[3] / pa[1]) : pl[1] > 0 ? (pl[2] / pl[1], pl[3] / pl[1]) : (L.p.prior_mean, L.p.prior_mean)
    k = L.p.n_start
    su = n == 0 ? 0.0 : sum(r.u); sh = n == 0 ? 0.0 : sum(r.h)
    ((su + k * m0u) / (n + k), (sh + k * m0h) / (n + k))
end

"groups of a technique's records under the repo's rules (cached until its records change)"
function lw_assess!(L::LearnedWorld, key::NTuple{4,Int})
    r = lw_recs(L, key)
    c = get(L.cache, key, nothing)
    c !== nothing && return c
    p = L.p
    T = lw_trait_rows(L, r.idx)
    pe = subgroup_peel(r.u, T; z = p.z, min_group = p.min_group == 0 ? p.n_start : p.min_group, max_groups = p.max_groups)
    lab = lw_assign(T, pe.rounds); G = maximum(lab) + 1
    v = group_verdict(r.u, lab, G; harm_boundary = p.hb, z = p.z, min_records = p.n_start)
    vh = group_verdict(r.h, lab, G; harm_boundary = p.hb, z = p.z, min_records = p.n_start)
    ub = sort(unique(r.idx)); pos = Dict(b => i - 1 for (i, b) in enumerate(ub))
    vb = group_verdict(r.u, [pos[b] for b in r.idx], length(ub); harm_boundary = p.hb, z = p.z, min_records = p.being_min)
    bg = lw_assign(lw_trait_rows(L, ub), pe.rounds)
    un = unresolved_harm([x.code for x in vb], bg, G; z = p.z)
    cl = clearance(v, un)
    out = (cl = cl, mu = [x.mean for x in v], mh = [x.mean for x in vh], n = [x.n for x in v], rounds = pe.rounds, G = G,
           flagged = count(x -> x.flagged > 0, un), measured = sum(x.measured for x in un))
    L.cache[key] = out
end

"""
    lw_known(L, key, mask; degrade) -> (known, held, kind)

What a model can know of a technique's plan before it runs, from records only (never `L.spec`). `known` is the plan at the recorded mean (`:average`) or
at each discovered group's recorded mean (`:group`); `held` marks touched beings held out of the plan (`:group`: refused, under-measured and unresolved-harm
groups, but the re-test share). `kind` is `:start` for a cold start (fewer than `n_start` records: logged through `degrade`), `:average` or `:group`.
"""
function lw_known(L::LearnedWorld, key::NTuple{4,Int}, mask::AbstractVector{Bool}, degrade = (m, s, r) -> nothing;
                  size::Real = 1.0, t::Union{Nothing,ToyParams} = nothing)
    n = length(mask); p = L.p
    r = lw_recs(L, key)
    nrec = r === nothing ? 0 : length(r.u)
    if nrec < p.n_start
        degrade("technique records", "proposer or leaf mean, shrunk by count", "fewer than $(p.n_start) records")
        mu, mh = lw_fallback(L, key)
        lw_count!(L, :start)
        return (ToyPlan(mask .* mu, mask .* mh), falses(n), :start)
    end
    if p.mode == :distribution
        check(t !== nothing, "a distribution prediction needs the world's value parameters")
        c = certain_change(r.u, r.h, r.m, size, t)
        lw_count!(L, :distribution)
        return (ToyPlan(mask .* c.du, mask .* c.dh), falses(n), :distribution)
    end
    if p.mode == :average
        lw_count!(L, :average)
        return (ToyPlan(mask .* det_mean(r.u), mask .* det_mean(r.h)), falses(n), :average)
    end
    a = lw_assess!(L, key)
    bs = findall(mask)
    lab = isempty(bs) ? Int[] : lw_assign(lw_trait_rows(L, bs), a.rounds)
    du, dh = zeros(n), zeros(n); held = falses(n)
    for (i, b) in enumerate(bs)
        g = lab[i] + 1
        du[b] = a.mu[g]; dh[b] = a.mh[g]
        if a.cl[g] == -1 || a.cl[g] == -2 || a.cl[g] == 3
            rand(L.rng_retest) < p.retest ? lw_count!(L, :retested) : (held[b] = true; du[b] = 0.0; dh[b] = 0.0)
        end
    end
    lw_count!(L, :assessed); lw_count!(L, :touched, length(bs)); lw_count!(L, :held, count(held))
    a.G > 1 && lw_count!(L, :with_groups)
    (ToyPlan(du, dh), held, :group)
end

"""
    lw_make(L, rng, a, l, μ, t, degrade, shape) -> (plan, known, key)

A proposer's work: pick a technique, draw its true plan, and (modes `:average`, `:group`, `:distribution`) build the knowable plan from records, holding out beings
(the true plan is zeroed there). In `:truth` the knowable plan is `nothing` (the model sees the plan, as before).
`shape` is the world's rule for what work does to people (what each can learn from the actor); every plan passes it, whoever drew it (8.294).
"""
function lw_make(L::LearnedWorld, rng, a::Integer, l::Integer, μ::Real, t::ToyParams, degrade = (m, s, r) -> nothing, shape = identity)
    key = lw_pick!(L, a, l)
    plan = shape(lw_plan(L, rng, μ, t, key))
    L.p.mode == :truth && return (plan, nothing, key)
    known, held, _ = lw_known(L, key, touched(plan), degrade; size = lw_size(plan), t)
    if any(held)
        plan = ToyPlan(plan.du .* .!held, plan.dh .* .!held)
    end
    (plan, known, key)
end

"post-run report (reads the true specs: diagnostics only, never a decision): records per technique, and how often the first discovered group is the modifier's trait"
function lw_report(L::LearnedWorld)
    ns = [length(r.u) for r in values(L.rec)]
    tot = [r.total for r in values(L.rec)]
    mods = 0; found = 0; assessed_mod = 0; false_found = 0; assessed_plain = 0
    for (key, r) in L.rec
        sp = lw_spec!(L, key[1], key[2], key[3], key[4])
        length(r.u) >= L.p.n_start || continue
        L.p.mode == :group || continue
        a = lw_assess!(L, key)
        first = a.rounds[1]
        if sp.trait > 0
            assessed_mod += 1
            any(x -> abs(x) == sp.trait, a.rounds) && (found += 1)
        else
            assessed_plain += 1
            first != 0 && (false_found += 1)
        end
    end
    details = L.p.mode == :group ? [(key = key, n = length(r.u), total = r.total, trait = lw_spec!(L, key[1], key[2], key[3], key[4]).trait, delta = lw_spec!(L, key[1], key[2], key[3], key[4]).delta,
                                     holders = lw_spec!(L, key[1], key[2], key[3], key[4]).trait == 0 ? 0 : count(i -> lw_trait_rows(L, [i])[1, lw_spec!(L, key[1], key[2], key[3], key[4]).trait] > 0.5, r.idx),
                                     rounds = length(r.u) >= L.p.n_start ? lw_assess!(L, key).rounds : Int[], cl = length(r.u) >= L.p.n_start ? lw_assess!(L, key).cl : Int[],
                                     execs = get(L.execs, key, 0)) for (key, r) in L.rec] : []
    (techniques = length(ns), details = details, records_mean = isempty(ns) ? 0.0 : det_mean(ns), records_max = isempty(ns) ? 0 : maximum(ns), total_mean = isempty(tot) ? 0.0 : det_mean(tot),
     assessable = count(>=(L.p.n_start), ns), with_modifier_assessed = assessed_mod, modifier_found = found, plain_assessed = assessed_plain, false_found = false_found,
     diag = copy(L.diag), actors = Dict(a => copy(v) for (a, v) in L.actor))
end
