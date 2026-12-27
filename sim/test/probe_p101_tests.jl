# 8.238 (P101; UW13 stage 2): realistic learning in the living world. In the composed `:bf` world with its people, and with
# ageing and forgetting set aside (they are P109's), nobody living loses understanding in any month, the peak falls only
# with its holder, and ten years do not lift adults by more than about one standard deviation. Before, understanding rose and
# fell with every action's noise and side effects.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P101_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P101_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

p101_bodiless(p::M3cParams) = M3cParams((f == :pop_body ? nothing : getfield(p, f) for f in fieldnames(M3cParams))...)

function p101_run(seed)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P101_LH.world, args...; k...), seed;
                          arm = :bf, steps = 120, decisions = 60, pop = true)
    run_coupled(p101_bodiless(w.econ), w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified).econ_trace
end

@timed_testset "Probe: no act takes understanding from anyone in the living world, and ten years of gain stay human (8.238, P101)" begin
    for seed in 1:2
        e = p101_run(seed)
        lv = e.pop.levels
        sd = lv[1].sd_u                                     # adults' spread at the start
        gain(f) = (getfield(lv[end], f) - getfield(lv[1], f)) / sd
        months = count(r -> r.fallen > 0, lv)
        causes = unique(f.cause for f in e.peak_falls)
        @info "P101" seed months_with_a_loss = months floor = gain(:floor_u) median = gain(:median_u) peak = gain(:peak_u) causes
        @test months == 0                                   # nobody living loses understanding in any month
        @test all(==(:death), causes)                       # the peak falls only with its holder
        @test maximum(gain(f) for f in (:floor_u, :median_u, :peak_u)) < 10      # no adult gains 10 SD in ten years
        @test 0.2 < gain(:floor_u) && gain(:peak_u) < 1.0   # and people do learn
        b = e.pop.support                                   # only resources may bar a birth (8.232)
        @test e.pop.births == b.proposed - b.refused_capacity
    end
end

# Freedom's gate, the first stage of a proposer's own G (L136; 8.238). Nothing in the living world can yet injure or kill, so
# what it refuses is shown on crafted proposals: a lasting loss to others that the plan's gains do not outweigh.
@timed_testset "Probe: freedom's gate refuses a lasting harm that is not necessary and passes ordinary plans (8.238, P101)" begin
    lp = LearningParams()
    t = ToyParams(n = 10, lasting = lasting_weight(lp.settles, lp.horizon))
    s = ToyState(fill(50.0, 10), fill(50.0, 10))
    plan(du, dh) = ToyPlan([du; zeros(10 - length(du))], [dh; zeros(10 - length(dh))])
    harmful = plan([-3.0], [0.0, 40.0, 40.0, 40.0, 40.0])   # one being loses 0.3 SD for good; others are merely cheered
    ordinary = plan([0.05, 0.05], [0.4, 0.4])
    dip = plan([0.5, 0.5], [-5.0])                          # a passing dip of happiness, outweighed or not
    necessary = plan([-1.1; fill(30.0, 9)], [0.0])          # a lasting loss that raises value by far more than it hurts
    @test BenefutureSim.plan_value(harmful, t) <= -BenefutureSim.plan_value(plan([-3.0], [0.0]), t)   # not necessary
    @test !freedom_ok(harmful, t, lp)
    @test freedom_ok(ordinary, t, lp) && freedom_ok(dip, t, lp) && freedom_ok(necessary, t, lp)
    # The gate comes first in G: a plan G would take by value alone is left when the gate refuses it.
    good = plan([0.2, 0.2], [0.2, 0.2])
    @test BenefutureSim.choose(s, [good], t) == 2
    @test BenefutureSim.choose(s, [good], t; fr_ok = [false]) == 1
    # Passing harm is never refused by itself; a lasting one above a 1 in 10 chance is (3.1).
    @test fr_permissible(0.0, 0.0, 0.0, 1.0, 0.0; confidence = 1.0) && !fr_permissible(0.0, 0.0, 1.0, 0.0, 0.0; confidence = 0.2)
end
