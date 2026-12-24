# P94 (UW11, 8.228): privilege by measured prevalence (8.220). The smallest world: 120 beings observed over 20 windows, each window
# an event or not; each being has its own propensity (one being's records are not independent). A planted circumstance A raises the
# rate 1.5 times; B is a copy of A misread 15% of the time, with no effect of its own; C is a coin with no effect. A proxy costs
# power, since only the beings where A and B differ tell them apart (at 80 beings A is found in 25 of 40 seeds, not 37).

using BenefutureSim: det_rng

function p94_world(seed; beings = 120, windows = 20, base = 0.3, factor = 1.5, spread = 0.15)
    rng = det_rng(seed, :p94)
    ev, C, id = Float64[], Vector{NTuple{3,Bool}}(), Int[]
    for g in 1:beings
        a = rand(rng) < 0.4
        b = rand(rng) < 0.15 ? !a : a
        c = rand(rng) < 0.5
        own = base + spread * (2 * rand(rng) - 1)
        for _ in 1:windows
            push!(ev, rand(rng) < (a ? factor : 1.0) * own ? 1.0 : 0.0)
            push!(C, (a, b, c)); push!(id, g)
        end
    end
    ev, [C[i][j] for i in eachindex(C), j in 1:3], id
end

@testset "P94 privilege by prevalence" begin
    seeds = 1:40
    naive_b = naive_c = found_a = found_b = found_c = 0
    for s in seeds
        ev, C, id = p94_world(s)
        # the failing baseline on the existing rules: a split of the records as independent prices the copy B and the coin C
        naive_b += subgroup_find(ev, reshape(C[:, 2], :, 1); min_group = 20).found
        ev0, C0, _ = p94_world(s; factor = 1.0, spread = 0.25)
        naive_c += subgroup_find(ev0, reshape(C0[:, 3], :, 1); min_group = 20).found
        r = privilege(ev, C, id; tries = 3)
        found_a += r[1].counted && r[1].log_ratio > 0
        found_b += r[2].counted
        r0 = privilege(p94_world(s; factor = 1.0, spread = 0.25)...; tries = 3)
        found_c += r0[3].counted
    end
    @info "P94" naive_b naive_c found_a found_b found_c
    @test naive_b >= 10                              # the undesired outcome the rule must remove: the copy gets a privilege of its own
    @test found_a >= 32                              # acceptance: the planted circumstance
    @test found_b <= 4 && found_c <= 2               # counterexample: the copy and the coin are not privileges

    ev, C, id = p94_world(1; beings = 200)
    r = privilege(ev, C, id; tries = 3)
    @test isapprox(r[1].log_ratio, log(1.5); atol = 0.2)
    @test isapprox(r[1].log_ratio, log(r[1].with) - log(r[1].without); atol = 1e-12)
    # a circumstance copied exactly by another leaves nothing to compare: confounded, never priced
    twin = privilege(ev, C[:, [1, 1]], id; tries = 2)
    @test all(x -> !x.counted && x.matched == 0, twin)
    # permuting the planted group's label flips the sign and nothing else
    flip = privilege(ev, hcat(.!C[:, 1], C[:, 2:3]), id; tries = 3)
    @test isapprox(flip[1].log_ratio, -r[1].log_ratio; atol = 1e-12)
    # beings whose counts the circumstances cannot explain are the anomalies
    ev2 = copy(ev); ev2[id .== 7] .= 1.0
    z = surprise(ev2, C, id)
    @test z[7].z > 3 && count(x -> abs(x.z) > 3, z) <= 6
end

# The measurement-only log on a real economy: the run is bit-identical with it, one entry per step, and the reading runs on it.
@testset "P94 privilege log: measurement only" begin
    world(; log = nothing, kw...) = M3cParams(ToyParams(n = 30, steps = 36, plans = 4),
        [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:4], [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
        init_steps = 2, privilege_log = log, kw...)
    for kw in ((;), (pop_coupling = true, pop_support = :priced, pop_birth_window = 12, pop_lifespan = 60))
        log = Any[]
        a, b = run_m3c(world(; kw...); seed = 3), run_m3c(world(; log, kw...); seed = 3)
        @test all(k -> isequal(getfield(a, k), getfield(b, k)), (:floor_u, :floor_h, :median_u, :median_h, :peak_u, :worst_drop, :balance, :being_u))
        @test length(log) == 36 && length(log[end].u) >= 30
        obs = privilege_observations(log; window = 12)
        @test length(obs.beings) == length(obs.events.u_rise) == length(obs.du) && maximum(obs.windows) == 3
        r = privilege_reading(obs, log[end].true_u, log[end].true_h; min_beings = 5)
        @test :trait in r.names && all(x -> 0 <= x.matched <= 1, r.readings)
    end
end
