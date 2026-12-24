#!/usr/bin/env python3
"""UW1 (8.211): paired differences and gates from pop_gates shard CSVs. Usage: pop_gates_report.py FILE..."""
import csv, math, sys

def inflate(df):
    z = 2.0  # Cornish-Fisher expansion of Student's t at the normal 2-sigma quantile
    return 1 + (z * z + 1) / (4 * df) + (5 * z**4 + 16 * z * z + 3) / (96 * df * df)

def stats(d):
    n = len(d); m = sum(d) / n
    se = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1) / n)
    s = sorted(d); med = (s[(n - 1) // 2] + s[n // 2]) / 2
    return m, se, m - 2 * inflate(n - 1) * se, m + 2 * inflate(n - 1) * se, med

rows = {}
for f in sys.argv[1:]:
    for r in csv.DictReader(open(f)):
        rows[(r["arm"], int(r["seed"]))] = {k: float(v) for k, v in r.items() if k not in ("arm", "seed")}
arms = sorted({a for a, _ in rows})
seeds = sorted({s for _, s in rows})
keys = ["floor_u", "floor_h", "median_u", "median_h", "peak_u", "worst_drop", "gov_acc"]
for label, sel in (("first16", seeds[:16]), ("all", seeds)):
    for a, b in [(a, "off") for a in arms if a != "off"] + [(a, "on") for a in arms if a not in ("off", "on")]:
        ss = [s for s in sel if (a, s) in rows and (b, s) in rows]
        same = sum(all(rows[a, s][k] == rows[b, s][k] for k in keys) for s in ss)
        if "alive" in rows[a, ss[0]]:
            n = [rows[a, s]["alive"] for s in ss]
            print(f"\n{label}: headcount at the end, arm {a}: min {min(n):.0f} max {max(n):.0f} mean {sum(n)/len(n):.1f}; within 60..240 in {sum(60 <= x <= 240 for x in n)}/{len(n)} seeds")
        if "refused_money" in rows[a, ss[0]]:
            for k in ("refused_money", "refused_capacity", "refused_choice", "gap_share", "net_gap_share", "support", "causer_paid", "conduct_gain", "conduct_loss", "earned"):
                x = [rows[a, s][k] for s in ss]
                print(f"  {a} {k:16s} mean {sum(x)/len(x):10.4f} max {max(x):10.4f}" + (f" upper {stats(x)[3]:.4f}" if k == "gap_share" else ""))
        print(f"\n{label}: {a} - {b}  n={len(ss)} identical={same} births={sum(rows[a,s]['births'] for s in ss)/len(ss):.2f} deaths={sum(rows[a,s]['deaths'] for s in ss)/len(ss):.2f}")
        for k in keys:
            m, se, lo, hi, med = stats([rows[a, s][k] - rows[b, s][k] for s in ss])
            x = [rows[a, s][k] for s in ss]; y = [rows[b, s][k] for s in ss]
            mx, my = sum(x) / len(x), sum(y) / len(y)
            den = math.sqrt(sum((v - mx) ** 2 for v in x) * sum((v - my) ** 2 for v in y))
            corr = sum((u - mx) * (v - my) for u, v in zip(x, y)) / den if den > 0 else float("nan")
            gate = hi < 2 if k == "worst_drop" else (lo > -0.02 and hi < 0.02) if k == "gov_acc" else lo > -3
            print(f"  {k:10s} mean {m:+9.4f} se {se:8.4f} [{lo:+9.4f}, {hi:+9.4f}] med {med:+8.4f} corr {corr:5.2f} {'pass' if gate else 'FAIL'}")
