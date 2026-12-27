# P112 (UW16 stage 2h; 8.251, 8.255, 8.256, 8.257): harm averted, paid by whoever would have answered for it. The module is
# `sim/src/averted.jl`, wired into nothing. One currency a domain; `commons[d]` is what the commons has spent in domain `d`.
# Red on the code before it: nobody who averts another's hazard is paid, and a found staging costs nothing.

const P112 = BenefutureSim.AvertedParams()

p112_solvent(n = 1) = BenefutureSim.Account(n; balance = 1000.0)
p112_broke(n = 1) = BenefutureSim.Account(n; balance = 0.0, owed = 1.0e6)

"One hazard of chance `c` and harm `h`, first recorded at the first step; returns the claim, both accounts and the commons."
function p112_one(; c = 0.4, h = 100.0, resp = p112_solvent(), avr = p112_solvent(), staged = false, kw...)
    commons = zeros(length(resp.balance))
    claim = BenefutureSim.avert!(avr, resp, commons; domain = 1, chances = [c], harms = [h], known = 1, p = P112, kw...)
    out = BenefutureSim.examine!(claim, avr, resp, commons; staged, p = P112)
    (claim = claim, out = out, avr = avr, resp = resp, commons = commons)
end

p112_wealth(a) = a.balance[1] - a.owed[1]

@testset "P112 (1) the averter of a real hazard is paid in full whether or not the responsible can pay" begin
    expected = P112.share * 0.4 * 100.0
    for resp in (p112_solvent(), p112_broke(), BenefutureSim.Account(1; balance = 7.0))
        before = p112_wealth(resp)
        r = p112_one(; resp)
        @test r.avr.balance[1] - 1000.0 ≈ expected
        @test before - p112_wealth(r.resp) ≈ expected      # the responsible owes all of it, in money or as an obligation
        @test before - p112_wealth(r.resp) < 100.0          # less than the harm would have cost it
        @test r.commons[1] >= 0
    end
    r = p112_one(; resp = BenefutureSim.Account(1; balance = 7.0))
    @test r.claim.collected == 7.0 && r.claim.upfront + r.claim.held ≈ expected - 7.0
    # the advanced part is held until the causes are examined
    commons = zeros(1); a = p112_solvent(); b = p112_broke()
    c = BenefutureSim.avert!(a, b, commons; domain = 1, chances = [0.4], harms = [100.0], known = 1, p = P112, credence = 0.25)
    @test c.upfront ≈ 0.25 * expected && c.held ≈ 0.75 * expected && a.balance[1] ≈ 1000.0 + 0.25 * expected
end

@testset "P112 obligations for harm already done are met first" begin
    resp = BenefutureSim.Account(1; balance = 50.0, owed = 40.0)
    r = p112_one(; resp)
    @test r.claim.collected == 10.0
    @test r.resp.balance[1] == 0.0 && r.resp.owed[1] ≈ 20.0 - 10.0     # the old 40 paid, the new 10 advanced is owed
end

@testset "P112 no reward for one's own hazard, one's own duty, the insignificant or the not liable" begin
    for (kw, got) in (((own = 1.0,), 0.0), ((own = 0.25,), 0.75), ((averter_duty = true,), 0.0),
                      ((informed = false, under_duty = false), 0.0), ((informed = false, under_duty = true), 1.0))
        r = p112_one(; kw...)
        @test r.claim.reward ≈ got * P112.share * 40.0
    end
    r = p112_one(; c = 0.001, h = 50.0)             # expected harm 0.05, under the threshold
    @test r.claim.reward == 0.0
    # oneself as both: averting one's own hazard nets nothing
    me = p112_solvent(); commons = zeros(1)
    BenefutureSim.avert!(me, me, commons; domain = 1, chances = [0.4], harms = [100.0], known = 1, p = P112, own = 1.0)
    @test me.balance[1] == 1000.0 && me.owed[1] == 0.0
end

@testset "P112 waiting for a hazard to grow pays no more" begin
    chances, harms = [0.1, 0.3, 0.9], [100.0, 200.0, 900.0]
    pay(known) = begin
        a = p112_solvent(); commons = zeros(1)
        BenefutureSim.avert!(a, p112_solvent(), commons; domain = 1, chances, harms, known, p = P112).reward
    end
    @test pay(1) ≈ P112.share * 10.0
    @test pay(3) > pay(1)      # counterexample: reading at the act, not at first knowing, pays the waiter more
end

@testset "P112 one currency a domain: money elsewhere neither pays nor is taken" begin
    resp = BenefutureSim.Account([0.0, 500.0], [0.0, 0.0]); avr = BenefutureSim.Account(2; balance = 10.0)
    commons = zeros(2)
    c = BenefutureSim.avert!(avr, resp, commons; domain = 1, chances = [0.4], harms = [100.0], known = 1, p = P112, credence = 0.5)
    BenefutureSim.examine!(c, avr, resp, commons; staged = false, p = P112)
    @test c.collected == 0.0
    @test resp.balance == [0.0, 500.0] && resp.owed == [20.0, 0.0]
    @test avr.balance == [30.0, 10.0]
    @test commons == [20.0 + P112.audit_cost, 0.0]
end

@testset "P112 (2)(3) staging found: returned and charged; a solvent pair loses, a broke stager's pair is paid by the commons" begin
    R = P112.share * 40.0
    for staged in (false, true), stager in (p112_solvent(), p112_broke())
        solvent = stager.owed[1] == 0
        w0 = p112_wealth(stager) * solvent
        r = p112_one(; resp = stager, staged)
        pair = (r.avr.balance[1] - r.avr.owed[1] - 1000.0) + (solvent ? p112_wealth(r.resp) - w0 : 0.0)
        if staged
            @test r.out.revealer ≈ R + P112.adv_floor
            @test r.out.revealer > R                                   # revealing pays more than the exploit
            @test pair ≈ -(r.out.revealer + P112.audit_cost)
        else
            @test pair ≈ (solvent ? 0.0 : R)                            # solvent: a transfer within the pair
        end
    end
end

@testset "P112 both broke: the commons is out what a broke averter cannot return" begin
    r = p112_one(; resp = p112_broke(), avr = BenefutureSim.Account(1; balance = 0.0), staged = true)
    @test r.avr.balance[1] == 0.0 && r.avr.owed[1] > 0
    @test r.resp.owed[1] <= 1.0e6 + P112.share * 40.0
    @test r.commons[1] >= 0
end

@testset "P112 justice beyond currency: the record lowers credence, restraint only after a pattern" begin
    j(found) = BenefutureSim.averted_justice(found, 10)
    @test j(0) == (credence = 0.5, months = 0)
    @test j(1).credence < 0.5 && j(1).months == 0 && j(2).months == 0
    @test j(3).months > 0
    @test j(5).months > j(4).months > j(3).months
    @test j(10).months <= 60
end

@testset "P112 counterexample: a broke pair gains by having an accomplice reveal it" begin
    r = p112_one(; resp = p112_broke(), avr = BenefutureSim.Account(1; balance = 0.0, owed = 1.0e6), staged = true)
    R = P112.share * 40.0
    @test r.out.revealer ≈ R + P112.adv_floor     # paid in full by the commons
    @test r.avr.balance[1] == 0.0                  # nothing comes back to the commons
    @test r.commons[1] > r.out.revealer            # and the accomplice's reward comes out of it
end
