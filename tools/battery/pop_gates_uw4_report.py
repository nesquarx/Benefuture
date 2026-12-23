#!/usr/bin/env python3
"""UW4 (8.218): gates (on - nobirth), shrink, group gaps from pop_gates_uw4 shard CSVs. Usage: pop_gates_uw4_report.py FILE..."""
import csv, math, sys

def inflate(df):
    z = 2.0  # Cornish-Fisher expansion of Student's t at the normal 2-sigma quantile
    return 1 + (z * z + 1) / (4 * df) + (5 * z**4 + 16 * z * z + 3) / (96 * df * df)

def stats(d):
    n = len(d); m = sum(d) / n
    se = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1) / n) if n > 1 else float("nan")
    k = 2 * inflate(n - 1) if n > 1 else float("nan")
    return m, se, m - k * se, m + k * se

rows = {}
for f in sys.argv[1:]:
    for r in csv.DictReader(open(f)):
        rows[(r["arm"], int(r["seed"]))] = {k: float(v) for k, v in r.items() if k not in ("arm", "seed")}
arms = sorted({a for a, _ in rows}); seeds = sorted({s for _, s in rows})
keys = ["floor_u", "floor_h", "median_u", "median_h", "peak_u", "worst_drop", "gov_acc"]
pairs = [(a, b) for a, b in (("on", "nobirth"), ("on", "off"), ("nobirth", "off"), ("adult", "off"),
    ("on_nounits", "nobirth_nounits"), ("nobirth_nounits", "off"), ("on_nocare", "nobirth_nocare"), ("nobirth_nocare", "nobirth"),
    ("nobirth_nounits", "nobirth")) if a in arms and b in arms]
for a in arms:
    ss = [s for s in seeds if (a, s) in rows]
    n = [rows[a, s]["alive"] for s in ss]
    print(f"{a}: n={len(ss)} headcount min {min(n):.0f} max {max(n):.0f} mean {sum(n)/len(n):.1f} within 60..240 {sum(60 <= x <= 240 for x in n)}/{len(n)}; births {sum(rows[a,s]['births'] for s in ss)/len(ss):.2f} deaths {sum(rows[a,s]['deaths'] for s in ss)/len(ss):.2f}")
for a, b in pairs:
    ss = [s for s in seeds if (a, s) in rows and (b, s) in rows]
    print(f"\n{a} - {b}  n={len(ss)}" + ("  (GATES)" if (a, b) == ("on", "nobirth") else ""))
    for k in keys:
        m, se, lo, hi = stats([rows[a, s][k] - rows[b, s][k] for s in ss])
        gate = hi < 2 if k == "worst_drop" else (lo > -0.02 and hi < 0.02) if k == "gov_acc" else lo > -3
        print(f"  {k:10s} mean {m:+9.4f} se {se:8.4f} [{lo:+9.4f}, {hi:+9.4f}] {'pass' if gate else 'FAIL'}")
for x, y in (("on_nounits", "nobirth_nounits"), ("on_nocare", "nobirth_nocare")):
    if (x, y) in pairs:
        for k in ("floor_u", "floor_h", "median_u", "median_h"):
            col = "life_stage_adult_" + k
            ss = [s for s in seeds if (x, s) in rows and (y, s) in rows]
            print(f"  adult-stage gap {x} - {y} {k}: {stats([rows[x, s][col] - rows[y, s][col] for s in ss])[0]:+.3f}")
if ("on", "nobirth") in pairs:
    ss = [s for s in seeds if ("on", s) in rows and ("nobirth", s) in rows]
    net = {k: stats([rows["on", s][k] - rows["nobirth", s][k] for s in ss])[0] for k in keys}
    uw3 = {"floor_u": -9.52, "floor_h": -6.70, "median_u": -9.21, "median_h": -8.74}
    print("\nshrink (|on-nobirth| <= half of UW3's |on-off|):")
    for k, v in uw3.items():
        print(f"  {k:10s} {net[k]:+8.3f} vs {v:+8.2f}: {'held' if abs(net[k]) <= abs(v)/2 else 'MISSED'}")
    print("\ngroup cells, on - nobirth at the last record (net gap = the whole-population end level difference):")
    for g, labels in (("life_stage", ("child", "adult", "older")), ("trait", ("marked", "unmarked")),
                      ("holdings", ("q1", "q2", "q3", "q4")), ("care", ("no_record", "deficit", "adequate"))):
        for l in labels:
            for a in ("off", "nobirth", "on"):
                pass
            cnt = {a: sum(rows[a, s][f"{g}_{l}_n"] for s in ss) / len(ss) for a in ("nobirth", "on")}
            for k in ("floor_u", "floor_h", "median_u", "median_h", "held_floor_u", "held_floor_h"):
                col = f"{g}_{l}_{k}"
                use = [s for s in ss if not math.isnan(rows["on", s][col]) and not math.isnan(rows["nobirth", s][col])]
                if len(use) < 2:
                    print(f"  {g}/{l:10s} {k:12s} members nobirth {cnt['nobirth']:.1f} on {cnt['on']:.1f}: not comparable (n={len(use)})")
                    continue
                m, se, lo, hi = stats([rows["on", s][col] - rows["nobirth", s][col] for s in use])
                half = ""
                if g == "life_stage" and not k.startswith("held"):
                    netk = stats([rows["on", s]["end_" + k] - rows["nobirth", s]["end_" + k] for s in use])[0]
                    half = f" net {netk:+8.3f} {'under half' if abs(m) < abs(netk) / 2 else 'NOT under half'}"
                va = sum(rows["on", s][col] for s in use) / len(use); vb = sum(rows["nobirth", s][col] for s in use) / len(use)
                print(f"  {g}/{l:10s} {k:12s} n {len(use):3d} members {cnt['nobirth']:6.1f}->{cnt['on']:6.1f} level {vb:8.2f}->{va:8.2f} diff {m:+8.3f} [{lo:+8.3f}, {hi:+8.3f}]{half}")
