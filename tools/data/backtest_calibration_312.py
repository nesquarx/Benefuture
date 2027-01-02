"""Reproducible back-test for docs/CALIBRATION.md §3.12 (prior_mean = 0.2, p_mod = 0.2).

Verifies:
  1. Claim A (prior_mean = 0.2 sigma_y, untried-technique cold-start prior in sim/src/learned.jl):
     Leave-one-registry-out (LORO) error, bias, RMSE, and optimism share across held-out
     standardized effect-size registries (large-scale RCTs and government-scale trials).
  2. Claim B (p_mod = 0.2, share of techniques with a real binary trait modifier):
     Power-and-false-positive deconvolution (p_obs = p_mod * power + (1 - p_mod) * alpha)
     and Bayes PPV for corroboration across verified subgroup/HTE audit tables.

Usage:
  /usr/bin/python3 tools/data/backtest_calibration_312.py
"""
from __future__ import annotations

import math
import statistics
import sys

# ---------------------------------------------------------------------------
# Verified primary tables (Claim A: central tendency of standardized effects in sigma_y)
# Marks follow docs/CALIBRATION.md §0: (abs), (text), (derived).
# ---------------------------------------------------------------------------
PRIOR_MEAN_REGISTRIES = [
    {
        "id": "LFI19",
        "source": "Lortie-Forgues & Inglis 2019 (EEF/NCEE K-12 RCTs)",
        "doi": "10.3102/0013189X19832850",
        "n_units": "141 RCTs (1,222,024 students)",
        "metric": "mean",
        "effect_sd": 0.06,
        "mark": "(abs)",
        "regime": "large_scale_rct",
    },
    {
        "id": "EY22_learn",
        "source": "Evans & Yuan 2022 (LMIC education: learning)",
        "doi": "10.3102/01623737221079646",
        "n_units": "234 studies (RCT subset)",
        "metric": "median",
        "effect_sd": 0.10,
        "mark": "(abs)",
        "regime": "international_rct",
    },
    {
        "id": "EY22_access",
        "source": "Evans & Yuan 2022 (LMIC education: access)",
        "doi": "10.3102/01623737221079646",
        "n_units": "234 studies (RCT subset)",
        "metric": "median",
        "effect_sd": 0.07,
        "mark": "(abs)",
        "regime": "international_rct",
    },
    {
        "id": "KRA20",
        "source": "Kraft 2020 (K-12 education RCTs, standardized achievement)",
        "doi": "10.3102/0013189X20912798",
        "n_units": "747 RCTs (1,942 effects)",
        "metric": "median",
        "effect_sd": 0.10,
        "mark": "(text/secondary)",
        "regime": "field_rct",
    },
    {
        "id": "DL22_scale",
        "source": "DellaVigna & Linos 2022 (US Nudge Units at scale)",
        "doi": "10.3982/ECTA18709",
        "n_units": "126 RCTs (23M individuals)",
        "metric": "mean",
        # Derived from verified (abs): +1.4 pp = +8.0% over control => baseline p0 = 0.014/0.080 = 0.175
        # sigma_y = sqrt(p0 * (1 - p0)) = 0.37997 => Cohen's d = 0.014 / 0.37997 = 0.0368
        "effect_sd": round(0.014 / math.sqrt((0.014 / 0.080) * (1.0 - 0.014 / 0.080)), 4),
        "mark": "(derived from abs)",
        "regime": "gov_scale_rct",
    },
    {
        "id": "DS08_98",
        "source": "Djebbari & Smith 2008 (PROGRESA consumption, 1998)",
        "doi": "10.1016/j.jeconom.2008.05.012",
        "n_units": "household panel, 1998 wave",
        "metric": "mean",
        # Existing §3.12 (text): 4.8 / 144 pesos
        "effect_sd": round(4.8 / 144.0, 4),
        "mark": "(derived from §3.12 text)",
        "regime": "social_transfer_rct",
    },
    {
        "id": "DS08_99",
        "source": "Djebbari & Smith 2008 (PROGRESA consumption, 1999)",
        "doi": "10.1016/j.jeconom.2008.05.012",
        "n_units": "household panel, 1999 wave",
        "metric": "mean",
        # Existing §3.12 (text): 15.8 / 126 pesos
        "effect_sd": round(15.8 / 126.0, 4),
        "mark": "(derived from §3.12 text)",
        "regime": "social_transfer_rct",
    },
]

# Academic-journal published reference (NOT at-scale baseline; reported separately for bias context)
DL22_ACADEMIC_REF = {
    "id": "DL22_acad",
    "source": "DellaVigna & Linos 2022 (published academic nudge meta-analyses)",
    "doi": "10.3982/ECTA18709",
    # +8.7 pp = +33.4% over control => baseline p0 = 0.087/0.334 = 0.2605, sigma_y = 0.4389
    "effect_sd": round(0.087 / math.sqrt((0.087 / 0.334) * (1.0 - 0.087 / 0.334)), 4),
    "mark": "(derived from abs)",
}

# ---------------------------------------------------------------------------
# Verified primary tables (Claim B: subgroup/interaction audit rates)
# ---------------------------------------------------------------------------
SUBGROUP_AUDITS = [
    {
        "id": "WAL16_topics",
        "source": "Wallach et al. 2016 (Cochrane sex-treatment topics)",
        "doi": "10.1136/bmj.i5826",
        "k": 8,
        "n": 109,
        "scope": "single_trait_meta",
        "alpha": 0.05,
        "power_lo": 0.29,  # Brookes et al. 2004 single-trial benchmark
        "power_hi": 0.60,  # pooled Cochrane review upper bound (assumed)
        "mark": "(abs)",
    },
    {
        "id": "SUN12_claims",
        "source": "Sun et al. 2012 (RCTs: significant interaction / claimed)",
        "doi": "10.1136/bmj.e1553",
        "k": 6,
        "n": 64,
        "scope": "single_trial_claims",
        "alpha": 0.05,
        "power_lo": 0.29,
        "power_hi": 0.50,
        "mark": "(abs/text)",
    },
    {
        "id": "SUN12_trials",
        "source": "Sun et al. 2012 (RCTs: significant interaction / all subgroup RCTs)",
        "doi": "10.1136/bmj.e1553",
        "k": 6,
        "n": 207,
        "scope": "single_trial_all",
        "alpha": 0.05,
        "power_lo": 0.29,
        "power_hi": 0.50,
        "mark": "(derived from abs/text)",
    },
    {
        "id": "SCH19_ipdma",
        "source": "Schuit, Li & Ioannidis 2019 (IPDMA, any covariate, primary outcome)",
        "doi": "10.1093/ije/dyy239",
        "k": 102,
        "n": 279,
        "scope": "multi_covariate_ipdma",
        "alpha": 0.05,
        "alpha_fam_m4": 1.0 - (1.0 - 0.05) ** 4,  # 4 covariate tests per synthesis
        "power_lo": 0.50,
        "power_hi": 0.70,
        "mark": "(abs)",
    },
    {
        "id": "OCO20_multilab",
        "source": "Olsson-Collentine et al. 2020 (pre-registered multi-lab direct repl.)",
        "doi": "10.1037/bul0000294",
        "k": 20,  # 68 - 48 non-significant
        "n": 68,
        "scope": "multilab_heterogeneity",
        "alpha": 0.05,
        "power_lo": 0.43,  # exact mean power to detect small heterogeneity reported in (abs)
        "power_hi": 0.43,
        "mark": "(abs)",
    },
    {
        "id": "WAL17_corrob",
        "source": "Wallach et al. 2017 (corroboration attempts of significant claims)",
        "doi": "10.1001/jamainternmed.2016.9125",
        "k": 0,
        "n": 5,
        "scope": "corroboration_ppv",
        "alpha": 0.05,
        "power_lo": 0.29,
        "power_hi": 0.29,
        "mark": "(abs)",
    },
]

# Context audits (no interaction p-value count in abstract, cited for reporting hygiene)
CONTEXT_AUDITS = [
    ("Assmann et al. 2000", "10.1016/S0140-6736(00)02039-0", "50 trials; 66% report subgroups, most without interaction test"),
    ("Wang et al. 2007", "10.1056/NEJMsr077003", "97 NEJM trials; 59 (61%) report subgroups"),
    ("Kasenda et al. 2014", "10.1136/bmj.g4539", "894 protocols; 252 (28.2%) plan subgroups, 34.5% plan interaction test"),
    ("Brookes et al. 2004", "10.1016/j.jclinepi.2003.08.009", "80% main-effect power => 29% interaction-test power"),
]


def deconvolve(p_obs: float, alpha: float, power: float) -> float:
    """Invert p_obs = p_mod * power + (1 - p_mod) * alpha, clamped to [0, 1]."""
    assert power > alpha
    return max(0.0, min(1.0, (p_obs - alpha) / (power - alpha)))


def bayes_ppv(p_mod: float, alpha: float, power: float) -> float:
    num = p_mod * power
    den = num + (1.0 - p_mod) * alpha
    return num / den if den > 0 else 0.0


def main() -> int:
    print("=== CLAIM A: prior_mean (0.2 sigma_y) held-out registry back-test ===")
    vals = [r["effect_sd"] for r in PRIOR_MEAN_REGISTRIES]
    for r in PRIOR_MEAN_REGISTRIES:
        print(f"  {r['id']:<12} {r['effect_sd']:.4f} sigma_y  [{r['metric']:<6}]  {r['mark']:<25}  {r['source']}")
    print(f"  (ref, acad)  {DL22_ACADEMIC_REF['effect_sd']:.4f} sigma_y  [mean  ]  {DL22_ACADEMIC_REF['mark']:<25}  {DL22_ACADEMIC_REF['source']}")

    mean_v = statistics.mean(vals)
    med_v = statistics.median(vals)
    in_band = sum(0.04 <= v <= 0.12 for v in vals)
    over_020 = sum(0.20 > v for v in vals)
    print(f"\nRegistry summary (N={len(vals)}): mean={mean_v:.4f}, median={med_v:.4f}, min={min(vals):.4f}, max={max(vals):.4f}")
    print(f"  In [0.04, 0.12]: {in_band}/{len(vals)} ({100*in_band/len(vals):.1f}%)")
    print(f"  Strictly below 0.20: {over_020}/{len(vals)} ({100*over_020/len(vals):.1f}%)")

    print("\nCandidate prior_mean evaluation (bias = candidate - observed, RMSE):")
    for c in (0.05, 0.10, 0.15, 0.20, 0.30):
        bias = statistics.mean(c - v for v in vals)
        rmse = math.sqrt(statistics.mean((c - v) ** 2 for v in vals))
        over = sum(c > v for v in vals)
        print(f"  prior={c:.2f}: bias={bias:+.4f}, RMSE={rmse:.4f}, overestimated={over}/{len(vals)}")

    # Leave-one-registry-out empirical mean predictor
    loro_errs = []
    for i in range(len(vals)):
        train = [vals[j] for j in range(len(vals)) if j != i]
        loro_errs.append(statistics.mean(train) - vals[i])
    loro_rmse = math.sqrt(statistics.mean(e ** 2 for e in loro_errs))
    print(f"  LORO empirical mean: RMSE={loro_rmse:.4f} (vs prior=0.20 RMSE={math.sqrt(statistics.mean((0.20-v)**2 for v in vals)):.4f})")

    print("\n=== CLAIM B: p_mod (0.2) power-deconvolved subgroup audit back-test ===")
    for a in SUBGROUP_AUDITS:
        p_obs = a["k"] / a["n"]
        if a["scope"] == "corroboration_ppv":
            print(f"  {a['id']:<15} {a['k']:>3}/{a['n']:<3} ({100*p_obs:5.1f}%)  [corroboration PPV check]  {a['mark']}")
            continue
        p_lo = deconvolve(p_obs, a["alpha"], a["power_hi"])
        p_hi = deconvolve(p_obs, a["alpha"], a["power_lo"])
        extra = ""
        if "alpha_fam_m4" in a:
            af = a["alpha_fam_m4"]
            fl = deconvolve(p_obs, af, a["power_hi"])
            fh = deconvolve(p_obs, af, a["power_lo"])
            extra = f" | m=4 fam(alpha={af:.3f}): [{fl:.3f}, {fh:.3f}]"
        print(f"  {a['id']:<15} {a['k']:>3}/{a['n']:<3} ({100*p_obs:5.1f}%)  alpha=0.05 p_mod in [{p_lo:.3f}, {p_hi:.3f}]{extra}  {a['mark']}")

    print("\nPredicted observed significant rate & single-trial PPV (alpha=0.05, power=0.29 [BRO04]):")
    for pm in (0.00, 0.05, 0.10, 0.20, 0.40):
        p_obs_pred = pm * 0.29 + (1.0 - pm) * 0.05
        ppv = bayes_ppv(pm, 0.05, 0.29)
        print(f"  p_mod={pm:.2f}: pred p_obs={100*p_obs_pred:5.1f}%  (WAL16 err={100*(p_obs_pred-8/109):+5.1f} pp, SUN12_trials err={100*(p_obs_pred-6/207):+5.1f} pp)  PPV={100*ppv:5.1f}%")

    # Sanity assertions
    assert all(math.isfinite(v) and v > 0 for v in vals)
    assert math.isfinite(loro_rmse)
    print("\nALL ASSERTIONS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
