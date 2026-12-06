"""python3 tools/agency_compare.py [sets] [--arms v9,v10] [--judge v1]: two blind arms (default v9 vs v10, the second compared to the first) vs the judge (v1 files, or v2 with --judge v2, LI.104) over w02-w05: self-agreement, agreement with the judge (mean over reading pairs), paired difference with plain and type-clustered SE."""
import json, math, sys, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lifeimage.agency_mix import mix_overlap, mix_or_single
S = Path("/home/user/Benefuture/lifeImage/data/library/statements")
import argparse
ap = argparse.ArgumentParser()
ap.add_argument("sets", nargs="*", default=["w02", "w03", "w04", "w05"])
ap.add_argument("--arms", default="v9,v10")
ap.add_argument("--judge", default="v1", choices=["v1", "v2"])
args = ap.parse_args()
sets = args.sets
ARMS = args.arms.split(",")
assert len(ARMS) == 2, "--arms takes two comma-separated blind versions, e.g. v10,v11"
A0, A1 = ARMS
JT = "" if args.judge == "v1" else ".v2"
MIX = {}  # (arm or judge reading key, id) -> agency_mix (LI.105; absent = a single relation of weight 1); scoring by the heaviest agency is unchanged
def rd(p, key=None):
    if not p.exists(): return None
    rows = json.loads(p.read_text())["rows"]
    for r in rows: MIX[(key, r["id"])] = mix_or_single(r["got"], r.get("got_mix"))
    return {r["id"]: r["got"] for r in rows}
def judge(w, rep):
    p = S / (f"{w}.judge{JT}.json" if rep == 1 else f"{w}.judge{JT}.rep2.json")
    if not p.exists(): return None
    d = json.loads(p.read_text())
    for k, v in d.items(): MIX[(f"judge{rep}", k)] = mix_or_single(v["agency"], v.get("agency_mix"))
    return {k: v["agency"] for k, v in d.items()}
A = {A0: [{}, {}], A1: [{}, {}]}; J = [{}, {}]; label = {}; typ = {}
for w in sets:
    for v in ARMS:
        for tag in ("", ".rep2"):
            r = rd(S / f"{w}.agency_check.{v}{tag}.json", f"{v}{tag or '.rep1'}")
            if r is None: print("missing", w, v, tag or "rep1"); continue
            A[v][1 if tag else 0].update(r)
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
ids = sorted(set(R[A0][0]) & set(R[A0][1]) & set(R[A1][0]) & set(R[A1][1]) & set(J[0]) & set(J[1]))
n = len(ids); print("n", n)
def agree(a, b): return sum(a[i] == b[i] for i in ids) / n
print("self: judge %s %.3f %s %.3f %s %.3f" % (args.judge, agree(*J), A0, agree(*R[A0]), A1, agree(*R[A1])))
def score(arm, i):  # mean agreement with the judge over the 2x2 reading pairs
    return sum(R[arm][a][i] == J[b][i] for a in (0, 1) for b in (0, 1)) / 4
for arm in ARMS:
    print(arm, "vs judge %.3f  vs label %.3f" % (sum(score(arm, i) for i in ids) / n, sum((R[arm][0][i] == label[i]) + (R[arm][1][i] == label[i]) for i in ids) / 2 / n))
d = [score(A1, i) - score(A0, i) for i in ids]
m = sum(d) / n
se = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1) / n)
cl = collections.defaultdict(list)
for i, x in zip(ids, d): cl[typ[i]].append(x)
G = len(cl)
sec = math.sqrt(G / (G - 1) * sum((sum(v) - m * len(v)) ** 2 for v in cl.values())) / n
print("%s - %s = %.3f  se %.3f (z %.2f)  clustered se %.3f over %d types (z %.2f)" % (A1, A0, m, se, m / se if se else 0, sec, G, m / sec if sec else 0))
print("judge vs label %.3f" % (sum((J[0][i] == label[i]) + (J[1][i] == label[i]) for i in ids) / 2 / n))
by = collections.defaultdict(lambda: [0, 0.0, 0.0])
for i in ids:
    k = J[0][i] if J[0][i] == J[1][i] else "judge split"
    by[k][0] += 1; by[k][1] += score(A0, i); by[k][2] += score(A1, i)
for k, (c, a, b) in sorted(by.items(), key=lambda x: -x[1][0]):
    print(f"  judge {k:12s} n {c:3d}  {A0} {a / c:.2f}  {A1} {b / c:.2f}")
conf = collections.Counter((J[0][i], R[A1][0][i]) for i in ids if J[0][i] != R[A1][0][i])
print(A1, "rep1 misses (judge, arm):", conf.most_common(6))
def mix_score(arm, i):  # mean mix_overlap with the judge over the 2x2 reading pairs (1 = the same mix, 0 = no relation in common)
    return sum(mix_overlap(MIX[(f"{arm}{'.rep2' if a else '.rep1'}", i)], MIX[(f"judge{b + 1}", i)]) for a in (0, 1) for b in (0, 1)) / 4
for arm in ARMS:
    print(arm, "mix_overlap with judge %.3f" % (sum(mix_score(arm, i) for i in ids) / n))
dm = [mix_score(A1, i) - mix_score(A0, i) for i in ids]
mm = sum(dm) / n
sem = math.sqrt(sum((x - mm) ** 2 for x in dm) / (n - 1) / n)
print("%s - %s mix_overlap = %.3f  se %.3f (z %.2f)" % (A1, A0, mm, sem, mm / sem if sem else 0))
