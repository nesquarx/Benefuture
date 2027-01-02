# P142 (8.295): a trial is funded while what it may bring is worth more than what it risks and what its money would do if the
# commons kept it. The undesired outcome: a fixed monthly cap funds the same trial whether or not the money is about to be needed.
@testset "P142 trials are weighed against what the commons keeps" begin
    B = BenefutureSim
    p, t = TrialParams(balance = true), ToyParams()
    fresh() = B.TrialRecord()
    past = B.trial_past(B.TrialRecord[], p)
    @test past.mean == 0 && past.sd ≈ p.start_sd && past.hurt == p.start_hurt && past.drawn == p.one_cap
    quiet = (claims = [0.0, 0.0, 0.0], months = 3, held = 1000.0, income = 100.0, worth = 1.0)
    ask(r = fresh(); standing = 0.5, past = past, people = 1000, commons = quiet, injury = 0.0, want = 20) =
        B.trial_balance(r, standing, past, p, t; want, cost = 1.0, people, unit = 1.43, injury, commons)
    @test ask().fund && ask().kept == p.one_cap                        # nothing claimed: the money is worth itself
    drain = (; quiet..., claims = [1000.0, 0.0, 1000.0], worth = 50.0)
    @test !ask(commons = drain).fund                                   # the same trial waits when its money is about to be needed
    @test ask(commons = (; drain..., held = 5000.0)).fund              # and goes on when the commons holds enough for both
    @test ask(commons = (; drain..., held = 1400.0)).kept < ask(commons = drain).kept
    @test !ask(injury = 300.0).fund                                    # the deeper the injury, the less is risked
    @test !ask(people = 120).fund                                      # too few would gain
    worse = fresh(); worse.n = 60; worse.harmed = 30
    @test ask(worse; injury = 30.0).risks > ask(injury = 30.0).risks   # its own record of harm counts
    @test ask(standing = 0.01).brings < ask().brings                   # a proposer whose ideas fail is believed less
    duds = [(r = fresh(); r.stage = 0; r.n = 100; r.sq = r.csq = 100.0; r) for _ in 1:40]
    @test B.trial_past(duds, p).sd < past.sd                           # a flood of nothing lowers what the next may bring
end
