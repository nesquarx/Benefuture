# Benefuture Simulation Parsimony Scan (2026-12-29)

Read-only audit across `sim/src/` (`m3c.jl`, `m5.jl`, `coupled.jl`, `unified.jl`, `learning.jl`, `body.jl`, `supply.jl`, `disasters.jl`, `fractal.jl`, `economy.jl`, `averted.jl`, `identity.jl`, `learned.jl`) and `sim/battery/long_horizon.jl`, cross-checked against `spec/Bf_Pseudocode.txt`, `sim/README.md`, and `BenefutureReference/Export.lean`.

*(Intentional progressive complexity — `:brier` vs `:murphy`, `:window` vs `:decay`, `:pooled` vs `:entity`, exact vs sampled Shapley, and standalone stage modules `run_learning`/`run_disasters`/`run_supply`/`run_fractal` — is explicitly excluded from Bucket 1.)*

## Actionable Tasks (Queued in `COORDINATION.md`)

| Task | Scope | Findings Covered | Goal |
|---|---|---|---|
| **PAR1** | Identity, delegation, calibration & earnings | §1.1–1.4 | Merge or wrap as explicit progressive/competing options |
| **PAR2** | Reserves, governance loops & legacy `_run_m3c` branches | §1.5–1.8 | Retire superseded paths, isolate standalone loops, share helpers |
| **PAR3** | Implicit `UW16` thresholds (`work_time`, `happiness_bottom`, `learning.jl`) | §2A | Lift into `WorkTimeParams` / `LearningParams`, remove duplicate `24.0`, document |
| **PAR4** | Implicit thresholds in `m3c.jl`, `m5.jl`, `coupled.jl`, `supply.jl`, `identity.jl` | §2B–2C | Declare as struct fields with bit-exact defaults, document in `sim/README.md` |
| **PAR5** | Crutches (`work_time`, `happiness_bottom`, `coupled.jl` margins, `propose_w`) | §3.1–3.4 | **done (`8.264`, 2026-12-29)**: dispositions recorded in `docs/BACKPROPAGATION.md` |
| **PAR6** | Fractal settlement routing, 64-cluster cap & toy scaffolding | §3.5–3.6 | Fix `randperm(rng, 64)`, fix domain-crossing purse dump, audit/parameterize scaffolds |

---

## 1. Redundant Disparate Mechanisms with the Same Underlying Principles

1. **Duplicate Actor Income/Return EMAs (`wt_credit_ema` vs `inc_ema`)** — **Medium**
   - `sim/src/m3c.jl:1596-1598, 4018-4020, 5743-5756` (`wt_credit_ema`, `wt_global_ema`, α = 0.25/0.05, refusal decay ×0.9) vs `sim/src/m3c.jl:1636, 5471-5476` (`inc_ema`, α = `1/eos_window`).
   - Both track an actor's rolling net earnings/returns inside `_run_m3c`, using unrelated formulas, different bases (`credit_pos - credit_neg` vs `sum(balance) + overflow + dead_to_commons`), and separate decay schedules.
   - **Action:** Unify onto a single per-actor earnings/return estimator (or derive expected return directly from the existing decayed ledger/record).

2. **Three Separate Identity-Binding / Sybil-Gating Paths (`M3c` `bind!`, `M5` `tn_bind!`, `IdentityLayer` `identity_confidence`)** — **High**
   - `sim/src/m3c.jl:2193-2214` (cluster quorum via `binding_admits` / `binding_admits_weighted`), `sim/src/m5.jl:369-407` (duplicated attestation/quorum logic inside `run_m5`), and `sim/src/identity.jl:1-213` (continuous `identity_confidence`, `record_floor`, `work_conf`, `sustenance` wired via `unified.jl:267-279`).
   - All three implement TN identity binding (`L18`/`L132`), and in the composed `:bf` world (`long_horizon.jl:84, 148`) **both** `m3c.jl`'s `bind_weighted` and `identity.jl`'s `IdentityLayer` run simultaneously on overlapping agent slots.
   - **Action:** Consolidate `m3c.jl` and `m5.jl` attestation helpers into a single shared binding interface, and reconcile discrete quorum binding vs continuous entry-point confidence.

3. **Duplicate Liquid-Democracy Delegation & Vote-Reputation Loops (`coupled.jl` vs `m5.jl`)** — **Medium**
   - `sim/src/coupled.jl:277-287, 309-333` re-implements voting weight, `audited_out`, `accumulate_capped` delegation, and `vote_reputation` updates inline rather than delegating to `m5.jl:463-528, 667-671`.
   - Furthermore, `coupled.jl:315-318` calls `voting_weight` (additive) instead of `voting_weight_sy` (L13 synergy), diverging from `m5.jl:470-476` when `weight_synergy = true`.
   - **Action:** Route `coupled.jl`'s adoption vote through a shared helper with `m5.jl` (keeping `voting_weight_sy` parity).

4. **Duplicate Reputation/Record Decay & Calibration Paths** — **Medium**
   - **Calibration:** `m5.jl:617` (`cal_k`: OLS slope `Σab/Σa²` over `cal_rec`, prior `0.5` below 5) vs `m3c.jl:1767` (`judge_case!`: `2 * credence_accuracy`, prior `1.0` below 3, 40-entry ring `m3c.jl:1816`). Both implement `LqCfdBfDm` (`L115`) ballot calibration via `cfd_ballot_weight`.
   - **Liability/Reputation Decay:** `m3c.jl:3612` (`enf_liab .*= 0.98; judge_rep .*= 0.98`) uses a hardcoded geometric decay completely separate from `reputation_decay` / `λpos`/`λneg` (`L101`).
   - **Action:** Reuse `credence_accuracy` (or one canonical calibration rule) and `reputation_decay` for judicial/enforcer records.

5. **Duplicate Reserve / Commons-Insurance Sizing (`ra_commons_reserve` vs `LivingSupply` `ra_surplus` + `pop_birth_buffer`)** — **Medium**
   - `sim/src/m3c.jl:3757-3761, 5060-5068, 5395-5398` (`ra_domain` EMA + `ra_commons_reserve` + `commons_reserve[]`) runs alongside `sim/src/supply.jl:654-787` (`LivingSupply` / `ra_surplus`) and `m3c.jl:2938` (`care_held[]` via `pop_birth_buffer`).
   - `dormant_flags` (`long_horizon.jl:66`) still enables `ra_domain = true, ra_reserve_horizon = 12.0` alongside `pop_supply`.
   - **Action:** Retire `ra_commons_reserve` / `commons_reserve[]` when `pop_supply` is active, or unify both under `ra_surplus`.

6. **Duplicate SigThGv Adaptation & Governance Loops (`m3c.jl` internal `p.govern` vs `coupled.jl` vs `unified.jl`/`fractal.jl`)** — **Low–Medium**
   - `m3c.jl:5762-5796` (inline M4 perturbation loop), `coupled.jl:207-382` (epoch-level governance loop), and `unified.jl:315-367` + `fractal.jl:106-237` (scoped `bar_off[]` and `purses`/`commons` settlement).
   - **Action:** Keep `m3c.jl`'s inline `p.govern` strictly standalone M4 and ensure `unified.jl`/`coupled.jl` do not maintain parallel mutation channels.

7. **Duplicate Population Teaching/Research & Support Paths Inside `m3c.jl`** — **Low**
   - `m3c.jl:3152-3214` carries both `pop_learning` and retired `!learn` blocks; `m3c.jl:2942-2973, 3106-3148, 3254-3298` carries both `:priced` support and superseded `:escrow` + `pop_birth_baseline` paths.
   - **Action:** Archive/extract legacy `:escrow` and `!learn` branches once backward-compat tests are archived.

8. **Duplicate Harm-Averted / Justice Restraint Logic (`averted.jl` vs `m3c.jl`)** — **Low**
   - `sim/src/averted.jl:127-138` (`averted_justice`) duplicates `rehabilitate_restraint` + `ceil(Int, term / share - 1e-9)` in `sim/src/m3c.jl:1901-1903`.
   - **Action:** Share one helper when `averted.jl` is wired into `m3c.jl`.

---

## 2. Implicit Thresholds and Parameters That Need to Be Declared and Governed

### A. Recent UW16 Additions (`work_time`, `happiness_bottom`, `learning.jl`) — **High**
- `work_time` (`sim/src/m3c.jl:3044, 4016-4035, 5743-5756`): `0.5` (dependant weight), `0.25` (foregone learning weight), `3.0` (EB prior), `0.65` (margin cutoff), `3.0` (logistic slope), `[0.05, 0.95]` clamp, `50.0` (proposal scaling denominator), EMA rates `0.25`/`0.05`/`0.25`/`0.9`, and `use` tiers `0.90`/`0.70`/`0.15` (bypassing `BodyParams.use`).
- `happiness_shortage` / `happiness_step` / `happiness_weight` (`sim/src/learning.jl:38, 46, 65`; `sim/src/m3c.jl:2899`): `bottom = 24.0` (duplicated verbatim in `m3c.jl:2899`), `rate = 0.04`, `drop = 8.4`, `ceiling = 7.0`, max weight `1.5` — not fields on `LearningParams` or `M3cParams`.
- **Action:** Lift into `WorkTimeParams` / `LearningParams` and list in `sim/README.md`.

### B. `sim/src/m3c.jl` Core Economy, RA, Restraint & Population — **High**
- `ra_domain` EMA `0.9`/`0.1` (`L4772, 5395-5398`), warm-up `step > 10` (`L5402-5403`), `min_scale = 0.25` (`L5423`, overriding `economy.jl:871`'s `0.1`), `max(0.5, cf)` (`L5427`), reserve cap `0.4 * cap_now[]` (`L3760`).
- `propose_w` `* 1.25`/`* 0.8`/floor `0.05` (`L3636, 3985`).
- Judicial `0.98` decay (`L3612`), log-odds clamp `[-10.0, 10.0]` (`L1763`), min records `< 3` and clamp `[0.0, 2.0]` (`L1767`), ring cap `40` (`L1816`).
- Population/birth/care literals (`0.02 * total_solv` levy cap, `baseline_refine` `0.5`/`3.0`, `n >= 3` min stages, birth prediction `0.9`/`0.5`/`0.75`, care clamps `[0, 1.5]`/`[0, 2.0]`, close-escrow noise `0.1`, legacy research `0.4`/`0.5`/`0.1`).
- Misc: `leg_th` drift `0.003`/floor `0.5` (`L4789`), `major_fallback` `0.35` (`L5059`), `offshore_adaptive` `0.7`/`1.15` (`L5349`), AdvAp retention `40 * p.adv_window` (`L5655`), `copies` `0.2`/`4 * p.adv_min_records` (`L1049`), overstatement clamp `[-0.9, 9.0]` (`L2274, 2354`), `measure_art_work!` hardcoded tables (`L1652-1666`).

### C. `m5.jl`, `coupled.jl`, `supply.jl`, `identity.jl`, `long_horizon.jl` — **Medium**
- `m5.jl`: credence cap `10.0`, `< 5`, prior `0.5`, clamp `[0.0, 2.0]` (`L616-617`); `culture_di_n` hardcoded payoff table (`L410-653`); copier noise `0.01 * caps[i, k]` (`L533`); co-error check `n % 10 == 0`, `>= 5`, `< 10` (`L690-706`).
- `coupled.jl`: incumbent margin `-0.5` (`L269`), fallback mean `1.0` / SE `0.1` (`L293-295`), `prior_signal` `-2.0`/`1.0`/`0.0` (`L342-348`).
- `supply.jl`: `UNMET_QUAD = 11.0`, `UNMET_LIN = 0.5` (`L6-7`, module constants), `living_birth_admits` `buffer = 2.1` (`L785`).
- `identity.jl`: newcomer signal noise `0.5 * randn(rng)` (`L181`).
- `long_horizon.jl`: `BF_JUDGES`, `dormant_flags`, `morality_flags`, `privacy_flags`, `newborn_flags`, `roster` adversary shares (`2/12`, `1/12`, `2/12`).

---

## 3. Crutch / Patch Mechanisms Not Matching Any Wiki / Pseudocode / Lean Rule

1. **`work_time` Logistic Labor-Supply Model (`sim/src/m3c.jl:3992-4045, 5743-5756`)** — **High**
   - `L83`/`L86` price time inside `resource_cost`, whereas `work_time` bolts on an ad-hoc logistic participation rule, proposal rescaler, and 3-tier `use` step function.
   - **Action:** Either formalize through `resource_cost` + agent utility, or tag explicitly as a temporary world-side proxy in `sim/README.md`.

2. **`happiness_shortage` / `happiness_bottom` Hard Floor Patch (`sim/src/learning.jl:65-72`, `sim/src/m3c.jl:2896-2903`)** — **Medium**
   - No Lean rule; leaves `ra_surplus` using unbounded `unmet_harm` while beings feel bounded `happiness_shortage`, and duplicates `24.0` in `m3c.jl:2899`.
   - **Action:** Reconcile `unmet_harm` and `happiness_shortage` into one consistent bounded loss rule.

3. **`coupled.jl` Hardcoded `-0.5` Floor Margin & Synthetic `prior_signal` (`sim/src/coupled.jl:269, 293-295, 342-348`)** — **Medium**
   - Glue crutches without spec/Lean basis.
   - **Action:** Replace with proper `select_candidate` / `t_inflation` checks and explicit predicted outcomes.

4. **Arbitrary `propose_w` Multiplicative Throttling (`sim/src/m3c.jl:3636, 3985`)** — **Medium**
   - Simulation-only crutch overlapping with `work_time`'s refusal decay.
   - **Action:** Scope as world-side scaffolding and do not stack with `work_time` refusal decay.

5. **Fractal Settlement Currency Routing (`m3c.jl:5813`) & 64-Cluster Cap (`fractal.jl:52`)** — **Medium**
   - `m3c.jl:5813` dumps single-currency fractal purses into `balance[a, argmax(agent_focus[a])]` (breaking `currencies_apart` domain isolation) and rescales `reinvested`; `fractal.jl:52` hardcodes `randperm(rng, 64)`.
   - **Action:** Use `randperm(rng, n)` in `fractal.jl:52` and route fractal settlements through domain-matched currencies or StandCoin.

6. **Leftover Diagnostic Hooks & Toy Scaffolding** — **Low**
   - `POP_DIAG`, `QUOTE_LOG`, `MIX_LOG`, `leg_th` `0.003` drift, `major_fallback` `0.35`, `judge_rec` 40-entry cap, `measure_art_work!` and `culture_di_n` hardcoded tables.
   - **Action:** Remove `POP_DIAG` once UW5 diagnosis closes; parameterize art/culture tables; replace ad-hoc decays/caps with governed Lean rules.
