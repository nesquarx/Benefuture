# P140 (an appeal against a finding of deceit; 8.291): a finding stands only if, of up to `appeals` further examinations, one
# establishes it again. Two smallest worlds of six agents: in one nobody deceives, readers are quick to report (half a standard
# error) and an examination wrongly establishes a lie one time in ten, so that wrong findings are common enough to count; in the
# other one agent overstates all along. The undesired outcomes are arms: no appeal, and a single further examination.
using Base.ScopedValues: with
function p140_run(seed; appeals, liar, steps = 100)
    p = M3cParams(ToyParams(n = 60, steps = steps, plans = 8), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:6],
                  [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, advap = true,
                  deceit = [liar ? 0.5 : 0.0; zeros(5)], vigilance = 0.3, adv_z = liar ? 1.0 : 0.5, p_false_trace = 0.1, appeals)
    log = Any[]
    tr = with(() -> run_m3c(p; seed), BenefutureSim.CHARGE_LOG => log)
    d = [c for c in log if c.kind == :deception]
    (liar = count(c -> c.truth > 0, d), clean = count(c -> c.truth == 0, d), appealed = tr.advap_appeals, cleared = tr.advap_cleared)
end
function p140_all(k; liar, seeds = liar ? (1:8) : (1:16))
    out = Vector{Any}(undef, length(seeds))
    Threads.@threads :dynamic for i in eachindex(seeds)
        out[i] = p140_run(seeds[i]; appeals = k, liar)
    end
    (; (f => sum(getfield(r, f) for r in out) for f in (:liar, :clean, :appealed, :cleared))...)
end

@testset "P140 an appeal clears people who did not deceive" begin
    none, one, rule = (p140_all(k; liar = false) for k in (0, 1, 7))
    @info "P140 nobody deceives" none one rule
    @test none.clean >= 20 && none.appealed == 0                     # the undesired outcome: people who did not deceive are charged
    @test all(r -> r.appealed == r.cleared + r.clean, (one, rule))   # every finding is appealed and ends cleared or standing
    @test one.clean < 0.3 * none.clean                               # cleared is settled: the same records are not examined again
    @test one.clean <= rule.clean < 0.8 * none.clean                 # seven chances to be found again clear half, at one in ten
    @test rule.cleared > 0
end

@testset "P140 a liar is not freed by appealing, unless one examination decides" begin
    none, one, rule = (p140_all(k; liar = true) for k in (0, 1, 7))
    @info "P140 one deceives" none one rule
    @test none.liar >= 20
    @test one.cleared > 0.3 * one.appealed                           # traced half the time, so half go free
    @test rule.cleared < 0.05 * rule.appealed
    @test rule.liar > 0.9 * none.liar
end

@testset "P140 what seven examinations leave standing is the arithmetic of the two rates" begin
    # Someone honest, wrongly found one time in a hundred (the living world's figure), is cleared 93 times in a hundred.
    @test 0.5^7 < 0.01 && 0.99^7 > 0.93
    # Appealing does not pay a liar: what it saves on average (the chance of escape times the charge, about 175 in the living
    # world) is less than the examinations it pays for when it fails; at five it would pay.
    expected(k) = sum(j * 0.5^j for j in 1:k)
    @test 0.5^7 * 175 < expected(7)
    @test 0.5^5 * 175 > expected(5)
end
