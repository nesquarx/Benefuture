# P98 (UW13 stage 1; 8.232, 8.235, 8.237): people learn at a real pace, pupils are capped by their teachers, records keep what is
# teachable and only research passes the peak; happiness fades to a person's usual level. The world is people alone (`run_learning`,
# 120 people, 120 months, seeds 501 on); figures in standard deviations of adults (10 units). Predictions: `COORDINATION.md`, UW13.
# Red on the code before the rule (seeds 501:508, ordinary work alone): the peak rose 29 starting SDs, 105 to 115 of 120 months
# saw some level fall, and happiness rose 12 and was still climbing 1.4 in the last year.

module P98Tables
include(joinpath(@__DIR__, "..", "battery", "demography.jl"))
end

# World population by single year of age, 0 to 100, 2023, both sexes (thousands): UN World Population Prospects 2024
# (https://population.un.org/wpp/). To be merged with the age structure in `sim/battery/demography.jl` when UW12's lands.
const P98_AGES_2023 = [
    129244.1, 129030.8, 129676.6, 131844.3, 134232.6, 136256.7, 138149.8, 138177.0, 138052.3, 138229.6,
    138592.9, 137819.9, 136014.9, 135181.3, 134080.0, 132227.1, 130175.6, 128334.2, 126875.9, 125581.3,
    124454.0, 123764.4, 123593.8, 122466.1, 120913.9, 120375.5, 120133.5, 120039.1, 119796.5, 119477.9,
    119531.2, 120137.1, 122770.8, 123947.1, 121942.0, 120805.8, 119442.7, 116626.4, 113715.7, 110961.0,
    109775.5, 108046.0, 104884.0, 102155.4, 98928.2, 96235.6, 95055.7, 94399.3, 94158.7, 94360.2,
    93959.6, 93335.4, 92908.8, 91468.7, 89414.0, 86034.2, 83016.2, 82438.6, 81545.4, 81146.9,
    77984.6, 69666.0, 64326.3, 62817.1, 62087.1, 62269.7, 60297.1, 57747.9, 55728.4, 52610.8,
    50107.4, 47085.1, 43854.8, 40987.2, 37398.7, 34444.5, 31504.6, 27617.4, 24506.8, 22632.4,
    20921.8, 19401.6, 17867.7, 16106.2, 14328.3, 12722.5, 11132.5, 9576.6, 8079.9, 6690.6,
    5513.8, 4476.3, 3574.8, 2781.0, 2098.4, 1543.2, 1103.2, 776.0, 530.4, 349.0,
    549.8,
]

p98_run(seed; p = LearningParams(), kw...) = run_learning(p; seed, ages = P98_AGES_2023, deaths = P98Tables.WPP2024_WORLD_2023_DEATHS, kw...)
p98_gain(x) = (x[end] - x[1]) / 10

@testset "P98 the failing baseline: today's ordinary work (M0)" begin
    p = ToyParams(n = 120, steps = 120)
    rng = DetRNG(501)
    s = toy_state(p, rng)
    start_sd, peak0, h0 = std(s.u), maximum(s.u), mean(s.h)
    fall_months, h_before_last_year = 0, 0.0
    for t in 1:p.steps
        plans = [BenefutureSim.random_plan(rng, p) for _ in 1:p.plans]
        i = choose(s, plans, p)
        before = copy(s.u)
        if i > 1
            s.u .+= plans[i-1].du; s.h .+= plans[i-1].dh
        end
        fall_months += any(s.u .< before)
        t == p.steps - 12 && (h_before_last_year = mean(s.h))
    end
    # the undesired outcomes the rule removes (documented, not wanted)
    @test (maximum(s.u) - peak0) / start_sd > 5            # nobody researched, and the peak moved
    @test fall_months > 60                                 # understanding fell in most ordinary months
    @test mean(s.h) - h_before_last_year > 0.3             # happiness still climbing after ten years
end

@testset "P98 the rule" begin
    @test learning_gain(40, 60, 50, 0.5) == 5.0                    # capped by the teacher
    @test learning_gain(40, 45, 50, 0.5) == 2.5                    # capped by one's reach
    @test learning_gain(40, Inf, 50, 1.0) == 10.0
    @test learning_gain(50, 60, 50, 0.5) == 0 && learning_gain(55, 60, 50, 0.5) == 0 && learning_gain(55, 50, 60, 0.5) == 0
    @test lasting_weight(1.0, 120) == 120 / 120 == 1.0
    @test lasting_weight(0.0, 120) == 120.0
    @test lasting_weight(0.857, 1) == 1.0
    @test lasting_weight(0.857, 120) ≈ 120 * (1 - 0.857) / (1 - 0.857^120) rtol = 1e-12
    # one rule: a lesson of the M7 world is the learning rule, the teacher's unteachable part left out, the teacher unchanged
    u = [10.0, 20.0, 37.3]
    @test teaching_plan(u, 3, [1, 2], 0.3; tacit = 1.1).du == [learning_gain(10.0, Inf, 37.3 - 1.1, 0.3), learning_gain(20.0, Inf, 37.3 - 1.1, 0.3), 0.0]
end

@testset "P98 adversarial: the rule" begin
    for share in (0.0, 0.5, 1.0)
        @test learning_gain(50, Inf, 50, share) == 0 && learning_gain(60, Inf, 50, share) == 0    # no higher, nothing to learn
    end
    # thousands of lessons in a closed group never move its best
    rng = det_rng(501, :p98_closed)
    u = [50 + 20 * rand(rng) for _ in 1:30]
    best = maximum(u)
    for _ in 1:5000
        pupil, teacher = rand(rng, 1:30), rand(rng, 1:30)
        u[pupil] += learning_gain(u[pupil], Inf, u[teacher], rand(rng))
    end
    @test maximum(u) <= best && minimum(u) > 50
    for bad in ((NaN, 1, 1, 0.5), (Inf, 1, 1, 0.5), (1, NaN, 1, 0.5), (1, 1, NaN, 0.5), (1, 1, Inf, 0.5), (1, 1, 2, -0.1), (1, 1, 2, 1.1),
                (1, 1, 2, NaN))
        @test_throws ArgumentError learning_gain(bad...)
    end
    for bad in ((-0.1, 10), (1.1, 10), (NaN, 10), (0.5, 0), (0.5, -1))
        @test_throws ArgumentError lasting_weight(bad...)
    end
    @test_throws ArgumentError happiness_step(NaN, 50, 1)
    @test_throws ArgumentError happiness_step(50, 50, Inf)
    @test_throws ArgumentError happiness_step(50, 50, 1; settles = 1.5)
    @test_throws ArgumentError happiness_step(50, 50, 1; ceiling = 0)
    @test_throws ArgumentError p98_run(501; p = LearningParams(learn_rate = -1.0))
    @test_throws ArgumentError p98_run(501; p = LearningParams(teach_top = 0.0))
    @test_throws ArgumentError p98_run(501; events = [(1, :unknown)])
    @test_throws ArgumentError p98_run(501; events = [(10, :falsify, -1.0)])
end

# one reading per seed, seeds added until the floor's gain is known to 0.02 SD
p98_runs = Dict{Int,Any}()
p98_floor = seeds_until_stable(s -> p98_gain((p98_runs[s] = p98_run(s)).floor); tol = 0.02, min_seeds = 30, max_seeds = 300, seeds = 501:800)
p98_rs = [p98_runs[s] for s in p98_floor.seeds]
p98_read(f) = (v = [f(r) for r in p98_rs]; (mean = mean(v), se = std(v) / sqrt(length(v))))

@testset "P98 predictions" begin
    floor_, median_, peak_ = p98_read(r -> p98_gain(r.floor)), p98_read(r -> p98_gain(r.median)), p98_read(r -> p98_gain(r.peak))
    y = p98_read(r -> r.yearly_35_45 / 10)
    @info "P98" seeds = p98_floor.n floor_ median_ peak_ y peak_falls = [f.cause for r in p98_rs for f in r.peak_falls]
    @test p98_floor.stable
    @test abs(floor_.mean - 0.83) <= 0.10
    @test abs(median_.mean - 0.34) <= 0.06
    @test abs(peak_.mean - 0.12) <= 0.04
    @test 0 <= y.mean <= 0.065
    # structural: in every seed no living level falls, and the peak falls only when an unteachable holder dies
    @test all(r -> isempty(r.level_falls), p98_rs)
    @test all(r -> all(f -> f.cause == :holder_died, r.peak_falls), p98_rs)
    @test all(r -> all(>=(0), diff(r.records)), p98_rs)
end

@testset "P98 research off: nobody passes the peak" begin
    off = LearningParams(find_rate = 0.0)
    rs = [p98_run(s; p = off) for s in 501:540]
    @test all(r -> all(<=(0), diff(r.peak)) && isempty(r.peak_falls) && isempty(r.level_falls), rs)
    @test all(r -> r.sources.research == 0 && r.sources.school > 0 && r.floor[end] > r.floor[1], rs)
end

@testset "P98 the three causes of a fall of the peak" begin
    seeds = 501:520
    for s in seeds
        base = p98_run(s; steps = 60)
        # records destroyed with their holders alive lose only what no living being holds
        before = p98_run(s; steps = 59)
        held = maximum(before.state.u[b] - before.state.tacit[b] for b in eachindex(before.state.u) if before.state.alive[b])
        r = p98_run(s; steps = 60, events = [(60, :destroy_records)])
        @test isempty(r.level_falls) && held <= r.records[end] <= held + LearningParams().find_step
        @test r.peak[end] >= before.best[end]
        # records and the holders of the peak destroyed: the peak falls, cause 1
        r = p98_run(s; steps = 60, events = [(30, :destroy_records_and_holders, 5.0)])
        @test any(f -> f.step == 30 && f.cause == :records_and_holders && f.drop > 0, r.peak_falls)
        # an unteachable holder dies: the peak falls, cause 2
        r = p98_run(s; steps = 60, events = [(30, :unteachable_find, 30.0), (31, :kill_holder)])
        @test any(f -> f.cause == :holder_died && f.drop > 10, r.peak_falls) && r.records[end] < r.peak[31]
        # falsification: without replacement the peak falls, cause 3; with a larger replacement it rises
        r = p98_run(s; steps = 60, events = [(30, :falsify, 10.0)])
        @test any(f -> f.step == 30 && f.cause == :falsified && f.drop > 0, r.peak_falls)
        @test r.level_falls[:falsified].count > 0 && collect(keys(r.level_falls)) == [:falsified]
        r = p98_run(s; steps = 60, events = [(30, :falsify, 10.0, 15.0)])
        @test r.records[31] ≈ base.records[31] + 5 atol = 1.0
        @test r.peak[31] > r.peak[30] && !any(f -> f.step == 30, r.peak_falls)
    end
    # what only the records hold is lost with them
    r = p98_run(501; steps = 40, events = [(30, :falsify, 0.0, 20.0), (31, :destroy_records)])
    @test any(f -> f.step == 31 && f.cause == :records_and_holders && f.drop > 5, r.peak_falls) && isempty(r.level_falls)
end

@testset "P98 same seed, same bits" begin
    a, b = p98_run(501), p98_run(501)
    bits(r) = reinterpret.(UInt64, vcat(r.floor, r.median, r.ninetieth, r.best, r.records, r.peak, r.state.u, r.state.tacit, collect(r.sources)))
    @test bits(a) == bits(b)
    @test p98_run(502).floor != a.floor
end

@testset "P98 happiness" begin
    upkeep = happiness_upkeep()
    function path(months, delivered; h0 = 50.0, usual = 50.0)
        h = [h0]
        for _ in 1:months
            push!(h, happiness_step(h[end], usual, delivered))
        end
        h
    end
    halved(p) = findfirst(h -> abs(50 - h) <= abs(50 - p[1]) / 2, p) - 1
    settled(share) = path(600, share * upkeep)[end] - 50
    @test abs(path(240, upkeep)[end] - 50) < 1e-9               # the usual level held
    @test abs(settled(0.0) + 8.4) < 0.01                        # nothing delivered: 8.4 lower
    # A sudden change is half gone in 4 to 5 months of ordinary life, up or down, which is what the studies of life events see.
    # Red before the fade was separated from what ordinary life gives back: 2 to 3 months.
    @test 4 <= halved(path(24, upkeep; h0 = 45.2)) <= 5 && 4 <= halved(path(24, upkeep; h0 = 54.8)) <= 5
    @test path(1, upkeep; h0 = 49.9)[2] ≈ 50 - 0.0857 atol = 1e-12     # a small change keeps 0.857 of itself a month
    # Held-out check of `drop` and `ceiling`: wellbeing rises 0.34 standard deviations for each unit of log income, across and within
    # countries (`docs/CALIBRATION.md` 3.7.1). With deliveries in proportion to income the settled levels follow it from a quarter to four times.
    for share in (0.25, 0.5, 2.0, 4.0)
        @test settled(share) ≈ 3.4 * log(share) atol = 0.8
    end
    @test happiness_step(57, 50, 100) == happiness_step(57, 50, 0)       # at the ceiling, more good counts nothing
    @test happiness_step(30, 50, 1) == happiness_step(30, 50, 0) + 1.5   # far below the usual level, good counts half as much again
    @test happiness_step(50, 50, 12) > 57                       # one large month can still pass the ceiling: the weight is read on last month
    @test path(1, -3.0)[2] == happiness_step(50, 50, 0) - 3     # harm counts in full
end
