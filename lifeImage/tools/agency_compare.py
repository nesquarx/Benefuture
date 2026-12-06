"""python3 tools/agency_compare.py [sets]: v9 vs v10 vs judge over w02-w05: self-agreement, agreement with the judge (mean over reading pairs), paired difference with plain and type-clustered SE."""
import json, math, sys, collections
from pathlib import Path
S = Path("/home/user/Benefuture/lifeImage/data/library/statements")
sets = sys.argv[1:] or ["w02", "w03", "w04", "w05"]
def rd(p):
    return {r["id"]: r["got"] for r in json.loads(p.read_text())["rows"]} if p.exists() else None
def judge(w, rep):
    p = S / (f"{w}.judge.json" if rep == 1 else f"{w}.judge.rep2.json")
    return {k: v["agency"] for k, v in json.loads(p.read_text()).items()} if p.exists() else None
A = {"v9": [{}, {}], "v10": [{}, {}]}; J = [{}, {}]; label = {}; typ = {}
for w in sets:
    for v in (9, 10):
        for tag in ("", ".rep2"):
            r = rd(S / f"{w}.agency_check.v{v}{tag}.json")
            if r is None: print("missing", w, v, tag or "rep1"); continue
            A[f"v{v}"][1 if tag else 0].update(r)
    for i in (1, 2):
        j = judge(w, i)
        if j is None: print("missing judge", w, i)
        else: J[i - 1].update(j)
    tr = json.loads((S / f"{w}.truth.json").read_text())
    label.update(tr)
    for l in (S / f"{w}.jsonl").read_text().splitlines():
        r = json.loads(l); typ[r["id"]] = r["input"]["event"]["name"]
def merge(lst):  # list of per-set dicts, two readings per set -> [rep1 dict, rep2 dict]
    out = [{}, {}]
    for k, d in enumerate(lst): out[k % 2].update(d)
    return out
R = A
ids = sorted(set(R["v9"][0]) & set(R["v9"][1]) & set(R["v10"][0]) & set(R["v10"][1]) & set(J[0]) & set(J[1]))
n = len(ids); print("n", n)
def agree(a, b): return sum(a[i] == b[i] for i in ids) / n
print("self: judge %.3f v9 %.3f v10 %.3f" % (agree(*J), agree(*R["v9"]), agree(*R["v10"])))
def score(arm, i):  # mean agreement with the judge over the 2x2 reading pairs
    return sum(R[arm][a][i] == J[b][i] for a in (0, 1) for b in (0, 1)) / 4
for arm in ("v9", "v10"):
    print(arm, "vs judge %.3f  vs label %.3f" % (sum(score(arm, i) for i in ids) / n, sum((R[arm][0][i] == label[i]) + (R[arm][1][i] == label[i]) for i in ids) / 2 / n))
d = [score("v10", i) - score("v9", i) for i in ids]
m = sum(d) / n
se = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1) / n)
cl = collections.defaultdict(list)
for i, x in zip(ids, d): cl[typ[i]].append(x)
G = len(cl)
sec = math.sqrt(G / (G - 1) * sum((sum(v) - m * len(v)) ** 2 for v in cl.values())) / n
print("v10 - v9 = %.3f  se %.3f (z %.2f)  clustered se %.3f over %d types (z %.2f)" % (m, se, m / se if se else 0, sec, G, m / sec if sec else 0))
print("judge vs label %.3f" % (sum((J[0][i] == label[i]) + (J[1][i] == label[i]) for i in ids) / 2 / n))
by = collections.defaultdict(lambda: [0, 0.0, 0.0])
for i in ids:
    k = J[0][i] if J[0][i] == J[1][i] else "judge split"
    by[k][0] += 1; by[k][1] += score("v9", i); by[k][2] += score("v10", i)
for k, (c, a, b) in sorted(by.items(), key=lambda x: -x[1][0]):
    print(f"  judge {k:12s} n {c:3d}  v9 {a / c:.2f}  v10 {b / c:.2f}")
conf = collections.Counter((J[0][i], R["v10"][0][i]) for i in ids if J[0][i] != R["v10"][0][i])
print("v10 rep1 misses (judge, v10):", conf.most_common(6))
