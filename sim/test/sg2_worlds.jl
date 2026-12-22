# World for subgroup findings feeding G's choice (SG2; probe P83; BACKPROPAGATION 8.206). World model only: the rules are the repo's
# (subgroup_peel, group_verdict, unresolved_harm, clearance, g_choose_dist, floor_quantile, success_pattern). Opt-in: not wired into
# run_coupled or the builders.
#
# Toy assumptions, named (8.206): 200 beings with binary traits recorded without error (trait 1 marks group A, 30%; trait 2 marks the
# harmed group B, 10%; four decoys copy A with probability 0.3); effects are constant within a group and applied exactly to understanding U
# each time an intervention is given (happiness H moves by half of it); a record is the true effect plus Gaussian noise (σ 1.5, the SG1
# toy); a volunteer panel (300 records per intervention, same trait mix, outside the world, so it harms no one) is the initial trial;
# G chooses one intervention per step (8.50's many concurrent G are a limiting case here); an intervention is given once per being per
# step; the re-test share is one governed share of beings per step across all interventions (a being is re-tested for at most one).
include(joinpath(@__DIR__, "sg1_worlds.jl"))

const SG2 = (N = 200, m = 6, σ = 1.5, steps = 30, panel = 300, retest = 0.1, hb = 0.1, z = 2.0, min_records = 20, being_min = 10,
             sub = 0.3, harmfrac = 0.1, q = 0.05)

"intervention effects (on group A, on group B, on the rest); each pool has 2 'mixed', 2 'help A', 2 'help all', 2 'nothing'"
function sg2_pool(kind::Symbol)
    kind == :hetero && return [(1.4, -0.6, 0.0), (1.2, -0.5, 0.0), (1.0, 0.0, 0.0), (0.9, 0.0, 0.0), (0.25, 0.25, 0.25), (0.2, 0.2, 0.2), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)]
    kind == :hidden && return [(2.0, -1.5, 0.0), (1.8, -1.4, 0.0), (1.0, 0.0, 0.0), (0.9, 0.0, 0.0), (0.25, 0.25, 0.25), (0.2, 0.2, 0.2), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)]
    kind == :uniform && return [(0.36, 0.36, 0.36), (0.31, 0.31, 0.31), (0.30, 0.30, 0.30), (0.27, 0.27, 0.27), (0.25, 0.25, 0.25), (0.2, 0.2, 0.2), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)]
    kind == :hard && return [(1.4, -0.6, 0.0), (1.2, -0.5, 0.0), (1.0, 0.0, 0.0), (0.9, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)]  # hetero with no option that helps everyone
    kind == :wrong && return [(0.5, 0.5, 0.5)]
    kind == :flood && return vcat(fill((1.4, -0.6, 0.0), 8), [(1.0, 0.0, 0.0)])         # a proposer floods the stream with copies of a harming intervention
    error("unknown pool $kind")
end

function sg2_traits(rng, n, m, hide, hf)
    g = rand(rng, n)
    A = g .< SG2.sub; B = (g .>= SG2.sub) .& (g .< SG2.sub + hf)
    T = sg1_traits(rng, n, m; base = A); T[:, 1] = A
    T[:, 2] = hide ? Float64.(rand(rng, n) .< hf) : B                          # hiding: trait 2 is recorded unrelated to who is harmed
    (T = T, A = A, B = B)
end

function sg2_world(seed; hide = false, tiny = 0, hf = SG2.harmfrac)
    N, m = SG2.N, SG2.m
    w = sg2_traits(det_rng(seed, :sg2world), N, m, hide, hf)
    p = sg2_traits(det_rng(seed, :sg2panel), SG2.panel, m, hide, hf)
    u0 = 1.0 .+ 0.3 .* randn(det_rng(seed, :sg2u0), N)
    declared = falses(N)
    if tiny > 0
        r = det_rng(seed, :sg2tiny)
        declared[sortperm(rand(r, N))[1:tiny]] .= true
    end
    (T = w.T, A = w.A, B = w.B, TP = p.T, AP = p.A, BP = p.B, u0 = u0, declared = declared, Tall = vcat(w.T, p.T))
end

sg2_eff(e, A, B) = A ? e[1] : (B ? e[2] : e[3])

"""
One intervention's records and its assessment under the discovered groups: peel the records' traits, verdict per group, the beings' own
records for unresolved harm, clearance (the repo's rules). Returns the group of each being, the clearance and the verdict per group.
"""
function sg2_assess(y, idx0, W, declared)
    N = SG2.N
    Tr = W.Tall[idx0 .+ 1, :]
    pe = subgroup_peel(y, Tr; z = SG2.z, min_group = 20, max_groups = 4)
    lab = sg1_assign(Tr, pe.rounds); bg = sg1_assign(W.T, pe.rounds)
    G = maximum(lab) + 1
    if any(declared)                                                                  # a declared group (a proposer's carve-out) is a group of its own
        lab = ifelse.((idx0 .< N) .& declared[min.(idx0, N - 1) .+ 1], G, lab); bg = ifelse.(declared, G, bg); G += 1
    end
    v = group_verdict(y, lab, G; harm_boundary = SG2.hb, z = SG2.z, min_records = SG2.min_records)
    inw = idx0 .< N
    vb = group_verdict(y[inw], idx0[inw], N; harm_boundary = SG2.hb, z = SG2.z, min_records = SG2.being_min)
    un = unresolved_harm([x.code for x in vb], bg, G; z = SG2.z)
    (bg = bg, cl = clearance(v, un), v = v, G = G)
end

"""
    sg2_run(seed, arm; pool, hide, tiny, contaminate, steps) -> NamedTuple

Arms: :A the population average (one group, as today); :B per discovered group (refused, under-measured and unresolved-harm groups are
not given the intervention but stay measured through the re-test share; the rest is); :C as :B but one under-measured group blocks the
whole intervention. `unshown`: a group not refused and not shown useful is given the intervention and scored at `:zero` or at its
`:estimate`, or is left out (`:withhold`, measured through the re-test share). `contaminate`: the panel's B records of intervention 1 are a bad batch (-1.0 whatever the truth), to make a wrong refusal.
"""
function sg2_run(seed, arm::Symbol; pool = sg2_pool(:hetero), hide = false, tiny = 0, contaminate = false, hf = SG2.harmfrac, steps = SG2.steps, retest = SG2.retest, offers = 4, unshown = :zero)
    N, K, σ = SG2.N, length(pool), SG2.σ
    W = sg2_world(seed; hide, tiny, hf)
    y = [Float64[] for _ in 1:K]; idx = [Int[] for _ in 1:K]
    for k in 1:K                                                                      # the panel trial: harms no one in the world
        nz = randn(det_rng(seed, :sg2trial, k), SG2.panel)
        for j in 1:SG2.panel
            e = sg2_eff(pool[k], W.AP[j], W.BP[j])
            contaminate && k == 1 && W.BP[j] && (e = -1.0)
            push!(y[k], e + σ * nz[j]); push!(idx[k], N + j - 1)
        end
    end
    U = copy(W.u0); H = 0.5 .* U
    tr = (floor_u = [floor_quantile(U, SG2.q)], floor_h = [floor_quantile(H, SG2.q)], median_u = [floor_quantile(U, 0.5)], median_h = [floor_quantile(H, 0.5)],
          peak_u = [maximum(U)], worst_drop = [0.0])
    deployed = Int[]; chosen = Int[]; st_tally = Dict(:deployed_clear => 0, :deployed_unshown => 0, :refused => 0, :withheld => 0, :tested => 0, :other => 0)
    cache = Any[nothing for _ in 1:K]
    retest_harm = 0.0; deploy_harm = 0.0; readmit_step = 0; ever_refused_B = false; flagged = 0
    for t in 1:steps
        off = sort(sortperm(rand(det_rng(seed, :sg2offer, t), K))[1:min(K, offers)])      # the stream: each step offers a few of the pool
        for k in off                                                                  # an intervention is re-assessed only when its records changed
            arm == :A && continue
            (cache[k] === nothing || cache[k][1] != length(y[k])) && (cache[k] = (length(y[k]), sg2_assess(y[k], idx[k], W, W.declared)))
        end
        asm = [arm == :A || !(k in off) ? nothing : cache[k][2] for k in 1:K]
        allowed = [falses(N) for _ in 1:K]; draws = Any[]
        for k in off
            sc = [(zeros(N), zeros(N)) for _ in 1:3]
            if arm == :A
                m_, se_ = det_mean(y[k]), det_std(y[k]) / sqrt(length(y[k]))
                allowed[k] .= true
                sc = [(fill(m_ + s * se_, N), fill(0.5 * (m_ + s * se_), N)) for s in (-1.0, 0.0, 1.0)]
            else
                a = asm[k]
                blocked = arm == :C && any(c -> c == -2, a.cl)
                du = [zeros(N) for _ in 1:3]
                for j in 1:N
                    c = a.cl[a.bg[j] + 1]
                    blocked && continue
                    if c == 1
                        allowed[k][j] = true
                        for (i, s) in enumerate((-1.0, 0.0, 1.0)); du[i][j] = a.v[a.bg[j] + 1].mean + s * a.v[a.bg[j] + 1].se; end
                    elseif c == 0 && unshown != :withhold                             # not refused, not shown useful: given; scored at zero, or at its estimate
                        allowed[k][j] = true
                        unshown == :estimate && for (i, s) in enumerate((-1.0, 0.0, 1.0)); du[i][j] = a.v[a.bg[j] + 1].mean + s * a.v[a.bg[j] + 1].se; end
                    end
                end
                sc = [(du[i], 0.5 .* du[i]) for i in 1:3]
            end
            push!(draws, sc)
        end
        pi_ = g_choose_dist(U, H, draws; q = SG2.q)
        pick = pi_ === nothing ? nothing : off[pi_]
        # the re-test share: one share of the beings left out of some intervention, each in at most one
        ru = rand(det_rng(seed, :sg2retest, t), N); rv = rand(det_rng(seed, :sg2retestk, t), N)
        tested = zeros(Int, N)                                                        # intervention a being is re-tested on, 0 none
        for j in 1:N
            ru[j] < retest || continue
            ks = [k for k in off if !allowed[k][j]]
            isempty(ks) || (tested[j] = ks[1 + floor(Int, rv[j] * length(ks))])
        end
        dU = zeros(N)
        for k in off
            who = [allowed[k][j] && pick === k || tested[j] == k for j in 1:N]
            any(who) || continue
            nz = randn(det_rng(seed, :sg2rec, k, t), N)
            for j in 1:N
                who[j] || continue
                e = sg2_eff(pool[k], W.A[j], W.B[j])
                dU[j] += e
                push!(y[k], e + σ * nz[j]); push!(idx[k], j - 1)
                tested[j] == k && (retest_harm += max(0.0, -e))
                tested[j] != k && (deploy_harm += max(0.0, -e))
            end
        end
        if pick !== nothing
            push!(chosen, pick); push!(deployed, count(allowed[pick]))
            arm != :A && any(c -> c == 3, asm[pick].cl) && (flagged += 1)
            if pool[pick][2] < 0 && arm != :A
                a = asm[pick]
                for j in findall(W.B)
                    c = a.cl[a.bg[j] + 1]
                    st_tally[tested[j] == pick ? :tested : c == 1 ? :deployed_clear : c == 0 ? :deployed_unshown : c == -1 ? :refused : :withheld] += 1
                end
            elseif pool[pick][2] < 0
                st_tally[:deployed_clear] += count(W.B)
            end
        else
            push!(chosen, 0); push!(deployed, 0)
        end
        if arm != :A && contaminate && length(asm) >= 1
            a = asm[1]; bj = findfirst(W.B)
            c = a.cl[a.bg[bj] + 1]
            c == -1 && (ever_refused_B = true)
            ever_refused_B && readmit_step == 0 && allowed[1][bj] && (readmit_step = t)
        end
        U .+= dU; H .+= 0.5 .* dU
        push!(tr.floor_u, floor_quantile(U, SG2.q)); push!(tr.floor_h, floor_quantile(H, SG2.q))
        push!(tr.median_u, floor_quantile(U, 0.5)); push!(tr.median_h, floor_quantile(H, 0.5))
        push!(tr.peak_u, maximum(U)); push!(tr.worst_drop, maximum(max.(0.0, W.u0 .- U)))
    end
    (sp = success_pattern(tr), tr = tr, deployed = deployed, chosen = chosen, status = st_tally, retest_harm = retest_harm, deploy_harm = deploy_harm,
     readmit_step = readmit_step, ever_refused_B = ever_refused_B, flagged = flagged, U = U, u0 = W.u0, B = W.B, nB = count(W.B))
end
