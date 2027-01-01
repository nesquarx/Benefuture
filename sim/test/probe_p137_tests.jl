# P137 (laws made and repealed; L104, L106, 8.46, 8.287): how binding a law is in a domain is a governed threshold, tried in some
# places for a while and adopted by `escape_accept`. The module is `sim/src/laws.jl`, wired into nothing. Predictions were fixed in
# COORDINATION before the code ran on seeds 5201:5232; the review's own clock and its smaller share came from those, so they are
# judged here on fresh seeds. The undesired outcomes are two arms: no laws (nobody takes care) and laws never looked at again.
const P137_SEEDS = 5233:5264
p137_se(x) = std(x) / sqrt(length(x))

@testset "P137 what may be mandatory" begin
    @test may_mandate(3.0) && !may_mandate(0.5) && !may_mandate(0.2)
    @test_throws ArgumentError run_laws(1; p = LawParams(review = 0))
    a, b = run_laws(3), run_laws(3)
    @test a.gained == b.gained && a.log == b.log
end

@testset "P137 laws are made where they help and repealed when their hazard has gone" begin
    w = LawWorld()
    base = run_laws(1; w, arm = :none)
    @test base.gained == 0.0
    stand, lapse, left = ([run_laws(s; w, p = LawParams(; keep), arm) for s in P137_SEEDS] for (keep, arm) in ((true, :tried), (false, :tried), (true, :unreviewed)))
    share(rs) = [r.gained / r.known for r in rs]
    ends(rs, i, f) = mean(r.force[i] == f for r in rs)
    gone(rs) = mean(mean(r.force_at[300:360, 3] .== 3) for r in rs)           # the last five years, long after the hazard went
    @info "P137" stand = (mean(share(stand)), p137_se(share(stand))) lapse = (mean(share(lapse)), p137_se(share(lapse))) unreviewed = mean(share(left)) gone = (gone(stand), gone(lapse), gone(left)) repealed = (ends(stand, 3, 1), ends(lapse, 3, 1), ends(left, 3, 1))
    for rs in (stand, lapse)
        @test mean(share(rs)) - 3p137_se(share(rs)) > 0.6                     # (1)
        @test all(i -> ends(rs, i, 3) > 0.9, (1, 2, 4))                       # (3) serious hazards end mandatory, the late one too
        @test all(r -> all(!=(3), r.force_at[:, 5:8]), rs)                    # (5) never below freedom's boundary
    end
    @test ends(left, 3, 1) == 0 && ends(stand, 3, 1) < 0.3                    # (4) a dead law stays when nobody must show it still helps
    @test ends(lapse, 3, 1) > 0.8
end

@testset "P137 a small society cannot tell which laws help" begin
    w = LawWorld(people = 6)
    g = [(r = run_laws(s; w); r.gained / r.known) for s in P137_SEEDS]
    @info "P137 small" share = (mean(g), p137_se(g))
    @test mean(g) + 3p137_se(g) < 0.4
end
