# P112 (UW16 stage 2h; 8.251, 8.255, 8.259, 8.260): harm averted, paid by whoever would have answered for it. The module is
# `sim/src/averted.jl`, wired into nothing. One signed balance a domain; `commons[d]` is what the commons has spent in domain `d`.
# Red on the code before it: nobody who averts another's hazard is paid, and a found staging costs nothing; and, with debt kept
# beside the balance, an averter who owed spent the reward and a traced accomplice was paid in full.

const P112 = BenefutureSim.AvertedParams()

p112_solvent(n = 1) = BenefutureSim.Account(n; balance = 1000.0)
p112_broke(n = 1) = BenefutureSim.Account(n; balance = -1.0e6)

"One hazard of chance `c` and harm `h`, first recorded at the first step; returns the claim, both accounts and the commons."
function p112_one(; c = 0.4, h = 100.0, resp = p112_solvent(), avr = p112_solvent(), staged = false, kw...)
    commons = zeros(length(resp.balance))
    claim = BenefutureSim.avert!(avr, resp, commons; domain = 1, chances = [c], harms = [h], known = 1, p = P112, kw...)
    out = BenefutureSim.examine!(claim, avr, resp, commons; staged, p = P112)
    (claim = claim, out = out, avr = avr, resp = resp, commons = commons)
end

p112_wealth(a) = a.balance[1]

@testset "P112 (1) the averter of a real hazard is paid in full whether or not the responsible can pay" begin
    expected = P112.share * 0.4 * 100.0
    for resp in (p112_solvent(), p112_broke(), BenefutureSim.Account(1; balance = 7.0))
        before = p112_wealth(resp)
        r = p112_one(; resp)
        @test r.avr.balance[1] - 1000.0 ≈ expected
        @test before - p112_wealth(r.resp) ≈ expected      # the responsible pays or owes all of it
        @test before - p112_wealth(r.resp) < 100.0          # less than the harm would have cost it
        @test r.commons[1] >= 0
    end
    r = p112_one(; resp = BenefutureSim.Account(1; balance = 7.0))
    @test r.claim.collected == 7.0 && r.claim.advance ≈ expected - 7.0 && r.resp.balance[1] ≈ 7.0 - expected
    # the advanced part is held until the causes are examined
    commons = zeros(1); a = p112_solvent(); b = p112_broke()
    c = BenefutureSim.avert!(a, b, commons; domain = 1, chances = [0.4], harms = [100.0], known = 1, p = P112, credence = 0.25)
    @test c.upfront ≈ 0.25 * expected && c.held ≈ 0.75 * expected && a.balance[1] ≈ 1000.0 + 0.25 * expected
end

@testset "P112 (a) a reward lowers what the averter owes before it can be spent, traced or not" begin
    for staged in (false, true), owes in (1.0e6, 25.0), resp in (p112_solvent(), p112_broke())
        avr = BenefutureSim.Account(1; balance = -owes)
        p112_one(; resp, avr, staged)
        @test BenefutureSim.spendable(avr) == 0.0
    end
    r = p112_one(; avr = BenefutureSim.Account(1; balance = -25.0))
    @test r.avr.balance[1] ≈ -5.0                                  # the reward of 20 is added to what it owes
    r = p112_one(; avr = BenefutureSim.Account(1; balance = -5.0))
    @test BenefutureSim.spendable(r.avr) ≈ 15.0                    # only what is over can be spent
end

@testset "P112 a responsible that owes pays nothing now: obligations already there come first" begin
    r = p112_one(; resp = BenefutureSim.Account(1; balance = -40.0))
    @test r.claim.collected == 0.0 && r.resp.balance[1] ≈ -60.0 && r.claim.advance ≈ 20.0
end

@testset "P112 no reward for one's own hazard, one's own duty, the insignificant or the not liable" begin
    for (kw, got) in (((own = 1.0,), 0.0), ((own = 0.25,), 0.75), ((averter_duty = true,), 0.0),
                      ((informed = false, under_duty = false), 0.0), ((informed = false, under_duty = true), 1.0))
        r = p112_one(; kw...)
        @test r.claim.reward ≈ got * P112.share * 40.0
    end
    r = p112_one(; c = 0.001, h = 50.0)             # expected harm 0.05, under the threshold
    @test r.claim.reward == 0.0
    me = p112_solvent(); commons = zeros(1)
    BenefutureSim.avert!(me, me, commons; domain = 1, chances = [0.4], harms = [100.0], known = 1, p = P112, own = 1.0)
    @test me.balance[1] == 1000.0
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
    resp = BenefutureSim.Account([0.0, 500.0]); avr = BenefutureSim.Account(2; balance = 10.0)
    commons = zeros(2)
    c = BenefutureSim.avert!(avr, resp, commons; domain = 1, chances = [0.4], harms = [100.0], known = 1, p = P112, credence = 0.5)
    BenefutureSim.examine!(c, avr, resp, commons; staged = false, p = P112)
    @test c.collected == 0.0
    @test resp.balance == [-20.0, 500.0]
    @test avr.balance == [30.0, 10.0]
    @test commons == [20.0 + P112.audit_cost, 0.0]
end

@testset "P112 (2)(3) staging found: returned and charged; a solvent pair loses, a broke stager's pair is paid by the commons" begin
    R = P112.share * 40.0
    for staged in (false, true), stager in (p112_solvent(), p112_broke())
        solvent = stager.balance[1] > 0
        w0 = p112_wealth(stager)
        r = p112_one(; resp = stager, staged)
        pair = (r.avr.balance[1] - 1000.0) + (solvent ? p112_wealth(r.resp) - w0 : 0.0)
        if staged
            @test r.out.revealer ≈ R + P112.adv_floor
            @test r.out.revealer > R                                   # revealing pays more than the exploit
            @test pair ≈ -(r.out.revealer + P112.audit_cost)
        else
            @test pair ≈ (solvent ? 0.0 : R)                            # solvent: a transfer within the pair
        end
    end
end

@testset "P112 a revealer that took part pays its own share, when traced" begin
    R = P112.share * 40.0; full = R + P112.adv_floor
    ring(; kw...) = begin
        resp, avr, acc, commons = p112_broke(), p112_broke(), p112_solvent(), zeros(1)
        c = BenefutureSim.avert!(avr, resp, commons; domain = 1, chances = [0.4], harms = [100.0], known = 1, p = P112)
        out = BenefutureSim.examine!(c, avr, resp, commons; staged = true, p = P112, revealer = acc, kw...)
        (out = out, acc = acc.balance[1] - 1000.0, commons = commons[1])
    end
    @test ring(revealer_part = 1 / 3, part_traced = true).acc ≈ 2 / 3 * full
    @test ring(revealer_part = 1.0, part_traced = true).acc == 0.0
    # counterexample: untraced it is paid like any revealer, and a broke pair returns nothing: the commons pays
    r = ring(revealer_part = 1 / 3, part_traced = false)
    @test r.acc ≈ full && r.commons > full
end

@testset "P112 both broke: nothing comes back, and nothing can be spent by the pair" begin
    r = p112_one(; resp = p112_broke(), avr = p112_broke(), staged = true)
    @test BenefutureSim.spendable(r.avr) == 0.0 && r.avr.balance[1] < -1.0e6
    @test r.commons[1] > 0
end

@testset "P112 justice beyond currency: the record lowers credence, restraint only after a pattern" begin
    j(found) = BenefutureSim.averted_justice(found, 10)
    @test j(0) == (credence = 0.5, months = 0)
    @test j(1).credence < 0.5 && j(1).months == 0 && j(2).months == 0
    @test j(3).months > 0
    @test j(5).months > j(4).months > j(3).months
    @test j(10).months <= 60
end
