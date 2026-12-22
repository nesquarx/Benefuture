using Random, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))
# 8.206 (P83): subgroup findings feed G's choice (SG2). Opt-in: not wired into run_coupled or the builders. World: sim/test/sg2_worlds.jl (200 beings, binary traits, 30 steps, a stream of
# interventions: some help 30% and harm another 10% with a positive mean, some help everyone, some do nothing; records accrue from a volunteer panel, use and re-tests). G chooses with the repo's
# g_choose_dist; the findings are subgroup_peel, group_verdict, unresolved_harm and clearance. Arms on the same seeds: A population average; B per discovered group; C = B but one under-measured
# group blocks the whole intervention. Red first (arm A, the status quo): the mean rises while the harmed tenth keeps losing. Green: B refuses the harmed group and the deepest single-being drop
# is shallower. Counterexamples: no heterogeneity changes nothing; "not refused" is not "accepted" (the harmed are given the intervention while their group is only unshown); a carve-out group of 5
# stops the whole intervention under C and only itself under B; a wrong refusal is readmitted through the re-test share and, without it, never; hiding the harmed group's trait defeats the group
# refusal (limit, stated); a flood of harming interventions cannot raise the re-test harm above the share. Predictions and measurements over many seeds: docs/BACKPROPAGATION 8.206.
include(joinpath(@__DIR__, "sg2_worlds.jl"))

@timed_testset "Probe: subgroup findings feed G's choice (8.206, P83)" begin
    t0 = time()
    s = 9102                                                                              # development seed, not a measuring seed (a seed where the group refusal helps; its frequency is the measurement, 8.206)
    rA = sg2_run(s, :A); rB = sg2_run(s, :B)
    # RED, the status quo: the population average rises while the harmed tenth keeps losing, the deepest single-being drop is many applications deep
    gain = rA.U .- rA.u0
    @test det_mean(gain) > 1.0
    @test det_mean(gain[rA.B]) < -1.0
    @test rA.sp.worst_drop >= 3.0 && rA.sp.floor_u < 0.0
    # GREEN: per discovered group the harmed group is refused, the deepest drop and the harmed group's loss are shallower, the helped keep gaining
    gb = rB.U .- rB.u0
    @test rB.status[:refused] > 0
    @test rB.sp.worst_drop < rA.sp.worst_drop - 0.6 && det_mean(gb[rB.B]) > det_mean(gain[rA.B]) + 1.0
    @test det_mean(gb) > 1.0
    # "not refused" is not "accepted": while the harmed sit in a group only unshown (before their trait is found) they are given the intervention; refused is a different status from re-tested
    @test rB.status[:deployed_unshown] > 0 && rB.status[:refused] > 0 && rB.status[:tested] > 0
    # the re-test does its own, bounded harm: a share of what deployment did to the same group in arm A
    @test rB.retest_harm > 0 && rB.retest_harm < 0.2 * rA.deploy_harm
    # COUNTEREXAMPLE, no heterogeneity: nothing is found and the arms are the same run
    uA = sg2_run(s, :A; pool = sg2_pool(:uniform)); uB = sg2_run(s, :B; pool = sg2_pool(:uniform))
    @test uA.sp.floor_u == uB.sp.floor_u && uA.sp.worst_drop == uB.sp.worst_drop && uB.retest_harm == 0.0
    # GAMING, carving out a tiny group (5 beings) to veto: under C the whole intervention stops, under B only the 5 are left out
    tB = sg2_run(s, :B; pool = sg2_pool(:uniform), tiny = 5); tC = sg2_run(s, :C; pool = sg2_pool(:uniform), tiny = 5)
    @test all(==(0), tC.deployed) && count(>=(195), tB.deployed) > 0.9 * length(tB.deployed)
    @test tB.sp.floor_u > tC.sp.floor_u + 1.0
    # a wrong refusal (a bad-batch trial refused a group that the truth favours) is permanent without the re-test share and readmitted with it
    w1 = sg2_run(s, :B; pool = sg2_pool(:wrong), contaminate = true, hf = 0.2, steps = 40)
    w0 = sg2_run(s, :B; pool = sg2_pool(:wrong), contaminate = true, hf = 0.2, steps = 40, retest = 0.0)
    @test w1.ever_refused_B && w1.readmit_step > 0 && w1.retest_harm == 0.0
    @test w0.ever_refused_B && w0.readmit_step == 0
    # GAMING, hiding the harmed group's trait: with not-shown groups scored at zero the group refusal cannot find it (limit): harm is not reduced below the status quo by more than the run-to-run spread
    hA = sg2_run(s, :A; pool = sg2_pool(:hetero), hide = true); hB = sg2_run(s, :B; pool = sg2_pool(:hetero), hide = true)
    @test hB.sp.worst_drop > 0.5 * hA.sp.worst_drop
    # GAMING, abusing the re-test share: a flood of 8 copies of a harming intervention cannot push the re-test harm past the share (rho x |B| x 0.6 x steps)
    fB = sg2_run(s, :B; pool = sg2_pool(:flood))
    @test fB.retest_harm <= 1.3 * SG2.retest * fB.nB * 0.6 * SG2.steps
    # how a "not shown" group is scored decides it (8.206 ablation): scored at zero, G cannot see the loss it is about to cause; scored at its estimate, it avoids the harming interventions,
    # the median recovers, and hiding the harmed trait no longer helps
    eB = sg2_run(s, :B; unshown = :estimate); eH = sg2_run(s, :B; hide = true, unshown = :estimate)
    @test eB.sp.worst_drop < 0.5 * rB.sp.worst_drop && eB.sp.floor_u > rB.sp.floor_u + 0.5
    @test eB.sp.median_u > rA.sp.median_u - 0.02
    @test eH.sp.worst_drop < 0.5 * hA.sp.worst_drop
    # same input, same answer
    @test sg2_run(s, :B).sp == rB.sp
    wall = time() - t0
    @info "P83 wall time (s)" wall
    @test wall < 60
end
