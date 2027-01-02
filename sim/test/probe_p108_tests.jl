# P108 (UW16 stage 1; 8.63, 8.235, 8.237 S1, 8.250): the body. Hunger from a shortfall of food adds to the chance of death by depth
# and length, age takes understanding, unused learning fades, and no record is lowered. The module is `sim/src/body.jl`, wired into
# nothing yet. Predictions were fixed in COORDINATION (UW16 stage 1) before the code; a miss is `@test_broken` with its figure.
# Red on the code before it (the same outcomes with no body): ten months with no food killed nobody beyond the life table, people
# aged 60 to 80 lost no understanding, and unused learning stayed whole.

# The world's deaths and ages, as P98 holds them; read from its files so P108 runs alone without running P98.
isdefined(@__MODULE__, :P98Tables) || @eval module P98Tables
include(joinpath(@__DIR__, "..", "battery", "demography.jl"))
end
isdefined(@__MODULE__, :P98_AGES_2023) || @eval const P98_AGES_2023 = let t = read(joinpath(@__DIR__, "probe_p98_tests.jl"), String)
    body = split(split(t, "const P98_AGES_2023 = [")[2], ']')[1]
    [parse(Float64, strip(x)) for x in split(body, ',') if !isempty(strip(x))]
end


const P108_BODY = BenefutureSim.BodyParams()
const P108_QUIET = BenefutureSim.BodyParams(intake_σ = 0.0, frail_σ = 0.0, age_σ = 0.0)

"`n` ages drawn from the world's, in years."
function p108_ages(n, seed)
    rng = BenefutureSim.det_rng(seed, :p108_ages)
    total = BenefutureSim.det_sum(P98_AGES_2023)
    map(1:n) do _
        x, c, k = rand(rng) * total, 0.0, 0
        while k < length(P98_AGES_2023) - 1 && x >= c + P98_AGES_2023[k+1]
            c += P98_AGES_2023[k+1]; k += 1
        end
        k + rand(rng)
    end
end

"Each being's chance of dying of hunger over `months` at `shortfall`, and the body state after."
function p108_hunger(years, shortfall, months; p = P108_BODY, seed = 1)
    n = length(years)
    s = BenefutureSim.BodyState(n, p; seed)
    alive_chance = ones(n)
    z = zeros(n)
    for _ in 1:months
        r = BenefutureSim.body_step!(s, p; years, u = fill(60.0, n), tacit = z, shortfall = fill(shortfall, n), gained = z, use = ones(n))
        alive_chance .*= 1.0 .- r.risk
    end
    1.0 .- alive_chance
end

"Share of `years` who die of hunger (expected)."
p108_share(years, shortfall, months; kw...) = BenefutureSim.det_mean(p108_hunger(years, shortfall, months; kw...))

"People alone for ten years; `body` takes ageing and forgetting from them each month (adults use a share `use` of their learning)."
function p108_learn(seed; body = true, p = P108_BODY, use = 0.5, kw...)
    s_body = Ref{Union{Nothing,BenefutureSim.BodyState}}(nothing)
    taken = Dict(:ageing => 0.0, :forgetting => 0.0)
    monthly(s, du, t, fell!) = begin
        body || return
        n = length(s.u)
        s_body[] === nothing && (s_body[] = BenefutureSim.BodyState(n, p; seed))
        r = BenefutureSim.body_step!(s_body[], p; years = s.age ./ 12, u = s.u, tacit = s.tacit, shortfall = zeros(n), gained = max.(du, 0.0),
                         use = [s.age[b] < 18 * 12 ? 1.0 : use for b in 1:n], alive = s.alive)
        for b in 1:n
            s.alive[b] || continue
            r.ageing[b] > 0 && (fell!(b, r.ageing[b], :ageing); taken[:ageing] += r.ageing[b])
            r.forgetting[b] > 0 && (fell!(b, r.forgetting[b], :forgetting); taken[:forgetting] += r.forgetting[b])
            s.u[b] -= r.ageing[b] + r.forgetting[b]
            s.tacit[b] -= r.tacit_ageing[b]
        end
    end
    out = run_learning(LearningParams(); seed, ages = P98_AGES_2023, deaths = P98Tables.WPP2024_WORLD_2023_DEATHS, monthly, kw...)
    (out, taken)
end

p108_gain(x) = (x[end] - x[1]) / 10

@testset "P108 fed and with ageing and forgetting off, nothing happens, bit for bit" begin
    off = BenefutureSim.BodyParams(ageing = false, forgetting = false)
    for seed in 1:4
        a, _ = p108_learn(seed; body = false)
        b, _ = p108_learn(seed; p = off)
        @test a.floor == b.floor && a.median == b.median && a.peak == b.peak && a.alive == b.alive && a.state.u == b.state.u
    end
    for q in P98Tables.WPP2024_WORLD_2023_DEATHS ./ BenefutureSim.det_sum(P98Tables.WPP2024_WORLD_2023_DEATHS)
        @test BenefutureSim.death_chance(q, 0.0) === q
    end
    @test all(==(0.0), p108_hunger(p108_ages(2000, 1), 0.0, 120))
    @test BenefutureSim.body_weight(1.0, 1.0, P108_BODY) === 1.0
end

@testset "P108 (1) the extra chance rises with depth and length; one short month adds under 0.1%" begin
    for years in (0.5, 3.0, 30.0, 55.0, 80.0)
        grid = [p108_share([years], d, m; p = P108_QUIET) for d in 0.0:0.1:1.0, m in 1:24]
        @test all(diff(grid; dims = 1) .>= 0) && all(diff(grid; dims = 2) .>= 0)
        @test grid[end, end] > grid[1, 1]
    end
    month = p108_hunger(p108_ages(4000, 2), 1.0, 1)
    @test maximum(month) < 0.001
    # counterexample: a mild shortfall never kills, however long
    @test p108_share([30.0, 80.0], 1 - (1 - P108_BODY.sens * P108_BODY.onset), 240; p = P108_QUIET) == 0.0
    # outcome: ten months with no food kills (the code before it killed nobody)
    @test p108_share(p108_ages(4000, 3), 1.0, 10) > 0.5
    # fed again, the body recovers
    w = 0.65
    for _ in 1:12
        w = BenefutureSim.body_weight(w, 1.0, P108_BODY)
    end
    @test w > 0.999
end

@testset "P108 (2) back-test: the Dutch Hunger Winter, held out" begin
    # official rations 500 to 900 kcal (midpoint 700) against 2,100, December 1944 to May 1945; about 20,000 of 4.3 million died
    share = p108_share(p108_ages(20_000, 4), 1 - 700 / 2100, 6)
    observed = 20_000 / 4.3e6
    @info "P108 (2) Dutch Hunger Winter" share observed ratio = share / observed
    @test_broken observed / 2 <= share <= 2 * observed
end

@testset "P108 (3) ten months at 40% of basics" begin
    ages = p108_ages(120, 1049)
    food_first = p108_share(ages, BenefutureSim.food_shortfall(0.4), 10)
    on_food = p108_share(ages, 1 - 0.4, 10)
    @info "P108 (3) seed 1049's people, share dying over ten months" food_first on_food
    @test food_first < 0.05
    @test on_food > 0.10
    @test BenefutureSim.food_shortfall(0.4) == 0.0
    @test BenefutureSim.food_shortfall(0.15) ≈ 0.5
end

@testset "P108 (4) back-test: ageing from 60 to 80 against the Seattle Longitudinal Study, held out" begin
    lost = BenefutureSim.det_sum(BenefutureSim.ageing_loss(60 + (m - 0.5) / 12, P108_QUIET) for m in 1:240)
    # Schaie 1996, Table 5.1, 7-year longitudinal changes from 60, interpolated to 80, in SD (T points / 10)
    seattle = (educational_aptitude = 0.59, intellectual_ability = 0.84)
    @info "P108 (4) SD lost from 60 to 80" lost seattle
    @test lost ≈ 0.313 atol = 0.002
    @test_broken abs(lost - seattle.educational_aptitude) <= 0.2
    @test_broken abs(lost - seattle.intellectual_ability) <= 0.2
    @test BenefutureSim.ageing_loss(40.0, P108_QUIET) == 0.0
    @test BenefutureSim.ageing_loss(80.0, P108_QUIET) > BenefutureSim.ageing_loss(65.0, P108_QUIET) > 0
end

@testset "P108 forgetting: use holds, disuse fades to the held third, relearning reaches the record" begin
    p = P108_QUIET
    run(use) = begin
        s = BenefutureSim.BodyState(1, p; seed = 1)
        u = [60.0]
        for m in 1:240
            m == 1 && (u[1] += 6.0)     # this month's learning is in `u` when the body is stepped
            r = BenefutureSim.body_step!(s, p; years = [30.0], u, tacit = [0.0], shortfall = [0.0], gained = [m == 1 ? 6.0 : 0.0], use = [use])
            u .-= r.forgetting
        end
        u[1]
    end
    @test run(1.0) ≈ 66.0
    @test run(0.0) ≈ 60.0 + 6.0 / 3 atol = 0.01      # two thirds of the new learning gone, a third held
    one_year = run(0.0)
    @test run(0.5) > one_year
    # what was lost is taught back up to the record
    @test BenefutureSim.learning_gain(run(0.0), Inf, 66.0, 1.0) ≈ 66.0 - run(0.0)
end

@testset "P108 ageing takes the unteachable part pro rata; records never fall by it; the peak falls only by a holder" begin
    for seed in 1:8
        base, _ = p108_learn(seed; body = false)
        with, taken = p108_learn(seed)
        @test issorted(with.records)
        @test taken[:ageing] > 0 && taken[:forgetting] > 0
        @test all(f.cause in (:holder_died, :ageing) for f in with.peak_falls)
        @test haskey(with.level_falls, :ageing) && haskey(with.level_falls, :forgetting)
        @test !haskey(with.level_falls, :unexplained)
    end
    # a find that cannot be taught, held by someone old, is lowered by age and so is the peak
    s = BenefutureSim.BodyState(1, P108_QUIET; seed = 1)
    r = BenefutureSim.body_step!(s, P108_QUIET; years = [80.0], u = [80.0], tacit = [20.0], shortfall = [0.0], gained = [0.0], use = [1.0])
    @test r.tacit_ageing[1] ≈ r.ageing[1] / 4
    @test r.ageing[1] > 0
end

@testset "P108 hunger in the first year leaves lasting harm, once" begin
    s = BenefutureSim.BodyState(2, P108_QUIET; seed = 1)
    total = zeros(2)
    for _ in 1:8
        r = BenefutureSim.body_step!(s, P108_QUIET; years = [0.5, 30.0], u = [0.0, 60.0], tacit = zeros(2), shortfall = fill(0.6, 2),
                         gained = zeros(2), use = ones(2))
        total .+= r.lasting
    end
    @test total == [P108_QUIET.infant_harm, 0.0]
end

@testset "P108 (5) ten years of learning with ageing and forgetting" begin
    base = [p108_learn(seed; body = false)[1] for seed in 1:64]
    with = [p108_learn(seed)[1] for seed in 1:64]
    floor_b, floor_w = p108_gain.(getfield.(base, :floor)), p108_gain.(getfield.(with, :floor))
    med_b, med_w = p108_gain.(getfield.(base, :median)), p108_gain.(getfield.(with, :median))
    less = med_b .- med_w
    se(x) = std(x) / sqrt(length(x))
    @info "P108 (5) gains in SD, 64 seeds" floor = (mean(floor_b), mean(floor_w)) median = (mean(med_b), mean(med_w)) median_less = (mean(less), se(less))
    @test mean(floor_w) - 2se(floor_w) > 0
    @test mean(med_w) - 2se(med_w) > 0
    @test 0.05 <= mean(less) <= 0.15                       # missed (0.21) until what is used settles (8.273)
end

# UW18 (8.273): red before it, 12 years of school lost 20 of 52 levels in the four years after.
@testset "P108 schooling settles; what is never used fades as before" begin
    function life(school, after, use; gain = 52.0)
        s, u = BenefutureSim.BodyState(1, P108_QUIET; seed = 1), 0.0
        step!(g, w) = (u += g; r = BenefutureSim.body_step!(s, P108_QUIET; years = [20.0], u = [u], tacit = [0.0], shortfall = [0.0], gained = [g], use = [w]); u -= r.forgetting[1])
        foreach(_ -> step!(gain / (12 * school), 1.0), 1:12school)
        top = u
        foreach(_ -> step!(0.0, use), 1:12after)
        top - u
    end
    @test life(12, 4, 0.15) < 5.0                          # under half a standard deviation
    @test life(12, 40, 0.0) - life(12, 6, 0.0) < 0.2       # the decline ends within about six years (Bahrick 1984)
    @test life(12, 4, 0.0) < life(2, 4, 0.0)               # longer training keeps more (the same)
    s = BenefutureSim.BodyState(1, P108_QUIET; seed = 1)   # one lesson, never used: two thirds left after a year, half after two (Custers)
    u = 30.0; left = Float64[]
    for m in 1:24
        r = BenefutureSim.body_step!(s, P108_QUIET; years = [20.0], u = [u], tacit = [0.0], shortfall = [0.0], gained = [m == 1 ? 30.0 : 0.0], use = [0.0])
        u -= r.forgetting[1]; push!(left, u / 30)
    end
    @test 0.64 < left[13 - 1] < 0.70 && 0.47 < left[24] < 0.53
end
