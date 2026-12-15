"""LI.142: rarity derived from sourced figures composed by arithmetic, with every bridging assumption stated and logged (extends LI.139).

A branch's doctorates = total doctorates x the branch's share of doctoral students, assuming the average completion rate holds for the branch. A runner (`prompts/candidate_event_rarity.v3.md`, verdict `derived`)
proposes the derivation: figures by citation (`{id, ref}`, a registry figure id from its card), bridging assumptions (`{id, text, factor, low, high}`), and operations (`mul` or `div` over figures, assumptions and
earlier results). It never writes a figure, a share or a result: `evaluate` does the arithmetic from the cited figures' registry shares, so a number that is not a cited figure's or an assumption's stated factor cannot
enter. The row is tagged `approximated`; the composition and every assumption are in the notes line (`notes_line`, which `recompute_share` reads back); precedence is direct source > derivation > similarity estimate
(`rarity_approx.resolve`).

The claim, P(true share within x4) (LI.141b), is a log-normal error model: each cited figure carries the error its own confidence implies (once per use), each assumption the error of its band, in quadrature. Until a
back-test of derivations whose target rate is also sourced directly exists (`rarity_calibration_derive.json`, fitted by `rarity_approx.fit_calibration(..., tolerance=4)`), the model score stands, capped at
`rarity.approx.max_confidence`, and the approximated gate `bank.gate.rarity_approx` is the only gate: the notes line says the claim is uncalibrated.

Gaming notes. The exploits are an assumption that silently inflates (guard: the product of the assumption factors is within `rarity.derive.assumption_total_max`, each band within `rarity.derive.band_max_ratio`,
every assumption must be used and is written in the notes, and each pays its band in the claim), chaining many factors (guard: at most `rarity.derive.max_ops` operations, `max_figures` figures and
`max_assumptions` assumptions; every step adds error to the claim), a figure that is not sourced (guard: it must be a registry id, and the registry holds only sourced rates, never an approximation), a figure chosen for
its share (guard: the runner sees the card in id order and the arithmetic is fixed once chosen), a result or share the runner writes (guard: unknown keys are refused), and a digit hidden in an assumption's text to
smuggle a number (guard: text is digit-free)."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from . import rarity_approx as ra
from .governed import governed
from .validate import ValidationError

CALIBRATION_DERIVE = ra.LI139 / "rarity_calibration_derive.json"
OPS = ("mul", "div")
FOREIGN = re.compile(r"\d|%|https?:|www\.|percent|per cent", re.I)
_LINE = re.compile(r"derivation<<(.*?)>>")


def _bad(msg):
    raise ValidationError(f"rarity_derive: {msg}")


def figure_registry():
    """{id: figure} of everything a derivation may cite (`rarity_cards.registry`): the sourced rates the project holds (an approximation is never a figure), the planned tables' totals and the population groups.
    `share_pure` is the figure as the card shows it (a rate within its own population for a subgroup survey, so a derivation multiplies it by a population figure); `kind` and `measured_on` say which."""
    from . import rarity_cards as rc
    return {i: dict(c, share_pure=c["share"]) for i, c in rc.registry().items()}


def _line_ok(v, n=200):
    return isinstance(v, str) and bool(v.strip()) and "\n" not in v and len(v) <= n and not FOREIGN.search(v)


def _num(v):
    return not isinstance(v, bool) and isinstance(v, (int, float)) and v > 0


def validate_derivation(d, registry):
    """The derivation, or raises: exact keys, registry figures, bounded assumptions and chain, every name used, the result an operation's output."""
    if not isinstance(d, dict) or set(d) != {"figures", "assumptions", "ops", "result"}:
        _bad("a derivation is exactly {figures, assumptions, ops, result}: no share, value or figure of your own")
    figs, asm, ops = d["figures"], d["assumptions"], d["ops"]
    if not isinstance(figs, list) or not 1 <= len(figs) <= governed("rarity.derive.max_figures"):
        _bad(f"1 to {governed('rarity.derive.max_figures')} figures")
    if not isinstance(asm, list) or len(asm) > governed("rarity.derive.max_assumptions"):
        _bad(f"at most {governed('rarity.derive.max_assumptions')} assumptions")
    if not isinstance(ops, list) or not 1 <= len(ops) <= governed("rarity.derive.max_ops"):
        _bad(f"1 to {governed('rarity.derive.max_ops')} operations (a longer chain is a story with extra steps)")
    names, used = {}, set()
    for f in figs:
        if not isinstance(f, dict) or set(f) != {"id", "ref"} or not re.fullmatch(r"f\d", str(f["id"])) or f["id"] in names:
            _bad("a figure is exactly {id: f1.., ref}")
        if f["ref"] not in registry:
            _bad(f"figure {f['ref']!r} is not in the registry: cite a sourced class from the card")
        names[f["id"]] = "figure"
    prod = 1.0
    for a in asm:
        if not isinstance(a, dict) or set(a) != {"id", "text", "factor", "low", "high"} or not re.fullmatch(r"a\d", str(a["id"])) or a["id"] in names:
            _bad("an assumption is exactly {id: a1.., text, factor, low, high}")
        if not _line_ok(a["text"]):
            _bad("an assumption's text is one line in words, with no digit, percentage or url")
        f, lo, hi = a["factor"], a["low"], a["high"]
        if not (_num(f) and _num(lo) and _num(hi)) or not lo <= f <= hi or hi / lo > governed("rarity.derive.band_max_ratio"):
            _bad(f"an assumption's factor is within its band, and the band's high/low is at most rarity.derive.band_max_ratio {governed('rarity.derive.band_max_ratio')}")
        names[a["id"]] = "assumption"
        prod *= f
    tot = governed("rarity.derive.assumption_total_max")
    if not 1 / tot <= prod <= tot:
        _bad(f"the product of the assumption factors {prod:.3g} is outside x{tot:g}: assumptions may not silently inflate the result")
    outs = []
    for o in ops:
        if not isinstance(o, dict) or set(o) != {"op", "args", "out"} or o["op"] not in OPS or not isinstance(o["args"], list) or len(o["args"]) != 2:
            _bad(f"an operation is exactly {{op in {list(OPS)}, args: two names, out}}: the arithmetic is code's")
        for x in o["args"]:
            if x not in names:
                _bad(f"operation argument {x!r} is no figure, assumption or earlier result")
            used.add(x)
        if not re.fullmatch(r"v\d", str(o["out"])) or o["out"] in names:
            _bad("an operation's out is a new name v1..")
        names[o["out"]] = "result"
        outs.append(o["out"])
    if d["result"] not in outs:
        _bad("the result is an operation's out")
    unused = [n for n, k in names.items() if k != "result" and n not in used] + [o for o in outs[:-1] if o not in used and o != d["result"]]
    if unused:
        _bad(f"unused names {unused}: every figure and assumption is in the chain, so every one is in the notes and in the claim")
    return d


def _value(d, registry):
    v = {f["id"]: registry[f["ref"]]["share_pure"] for f in d["figures"]}
    v.update({a["id"]: float(a["factor"]) for a in d["assumptions"]})
    for o in d["ops"]:
        x, y = (v[a] for a in o["args"])
        v[o["out"]] = x * y if o["op"] == "mul" else x / y
    return v[d["result"]]


def _sigma_of_conf(c):
    """Log-sd of a figure whose claim P(within x2) is `c` (log-normal): the inverse of erf(ln2 / (sigma sqrt2)) = c."""
    c = min(max(c, 1e-6), 0.999999)
    lo, hi = 0.0, 6.0
    for _ in range(80):  # y = erfinv(c) by bisection (erf rises)
        m = (lo + hi) / 2
        lo, hi = (m, hi) if math.erf(m) < c else (lo, m)
    y = (lo + hi) / 2
    return math.log(2) / (y * math.sqrt(2))


def evaluate(d, registry, calibration=None):
    """The derivation's result: {method, share_pure, interval, sigma, model_score, model_score_x4, confidence, confidence_x4, calibration_x4, derivation}, all computed here from the cited figures."""
    validate_derivation(d, registry)
    share = _value(d, registry)
    if not 0 < share <= 1:
        _bad(f"the derived share {share} is not in (0, 1]")
    zb = governed("rarity.approx.band_z")
    uses = {}
    for o in d["ops"]:
        for a in o["args"]:
            uses[a] = uses.get(a, 0) + 1
    var = 0.0
    for f in d["figures"]:
        c = (registry[f["ref"]].get("provenance") or {}).get("confidence") or governed("rarity.fit.other")
        var += uses.get(f["id"], 1) * _sigma_of_conf(c) ** 2
    for a in d["assumptions"]:
        var += (math.log(a["high"] / a["low"]) / (2 * zb)) ** 2
    sigma = math.sqrt(var)
    s2 = round(math.erf(math.log(2) / (sigma * math.sqrt(2))), 4)
    s4 = round(math.erf(math.log(governed("rarity.approx.tolerance")) / (sigma * math.sqrt(2))), 4)
    cal = (ra.load_calibration(CALIBRATION_DERIVE) if calibration is None else calibration)
    conf4 = ra.apply_calibration(s4, cal) if cal.get("calibrated") else round(min(s4, governed("rarity.approx.uncalibrated_cap")), 4)  # no derivation back-test yet: capped under the approximated gate (LI.139, LI.142)
    conf2 = round(min(s2, governed("rarity.approx.max_confidence")), 4)
    half = zb * sigma
    full = {"figures": [dict(f, share=registry[f["ref"]]["share_pure"], label=" ".join(registry[f["ref"]]["label"].split())) for f in d["figures"]], "assumptions": d["assumptions"], "ops": d["ops"], "result": d["result"]}
    return {"method": "derivation", "share_pure": ra._g(share), "interval": [ra._g(share * math.exp(-half)), ra._g(min(1.0, share * math.exp(half)))], "sigma": round(sigma, 4), "model_score": s2,
            "model_score_x4": s4, "confidence": conf2, "confidence_x4": conf4, "calibration": cal["version"] if cal.get("calibrated") else "uncalibrated (LI.142 interim)",
            "calibration_x4": cal["version"] if cal.get("calibrated") else "v0-uncalibrated-derive", "derivation": full}


def combine(tasks, answers, calibration=None):
    """The derived result of one event from its variants' validated `derived` answers (all variants must derive, else None); the figures are cross-checked with the registry (a card share that differs is refused),
    the point is the geometric mean of the variants' shares, and the spread between variants widens the sigma (a single variant carries `rarity.approx.single_spread`)."""
    reg = figure_registry()
    shares, res, event = [], [], None
    for t, a in zip(tasks, answers):
        event = event or t["input"]["event_id"]
        if a["verdict"] != "derived":
            return None
        card = {x["id"]: x for x in t["input"]["anchors"]}
        for f in a["derivation"]["figures"]:
            if f["ref"] in reg and abs(reg[f["ref"]]["share_pure"] - card[f["ref"]]["share"]) > 1e-9 * reg[f["ref"]]["share_pure"]:
                _bad(f"the card's share for {f['ref']} differs from the registry's")
        r = evaluate(a["derivation"], {**{k: {"share_pure": v["share"], "label": v["label"], "provenance": {}} for k, v in card.items()}, **reg}, calibration)
        res.append(r)
    if len(res) < governed("rarity.approx.min_variants"):
        return None
    logs = [math.log(r["share_pure"]) for r in res]
    spread = ra._sd(logs)
    spread = governed("rarity.approx.single_spread") if spread is None else spread
    point = math.exp(sum(logs) / len(logs))
    sigma = math.sqrt(sum(r["sigma"] ** 2 for r in res) / len(res) + spread ** 2)
    cal = res[0]
    s4 = round(math.erf(math.log(governed("rarity.approx.tolerance")) / (sigma * math.sqrt(2))), 4)
    c4 = ra.load_calibration(CALIBRATION_DERIVE) if calibration is None else calibration
    conf4 = ra.apply_calibration(s4, c4) if c4.get("calibrated") else round(min(s4, governed("rarity.approx.uncalibrated_cap")), 4)
    half = governed("rarity.approx.band_z") * sigma
    return dict(cal, event_id=event, share_pure=ra._g(point), sigma=round(sigma, 4), interval=[ra._g(point * math.exp(-half)), ra._g(min(1.0, point * math.exp(half)))], model_score_x4=s4, confidence_x4=conf4,
                variants=len(res), derivations=[r["derivation"] for r in res], derivation=res[0]["derivation"])


# ---- the notes line -------------------------------------------------------------------------------------------------
def _clean(text):
    return " ".join(re.sub(r"[|{}<>]", " ", str(text)).split())


def notes_line(r):
    """The derivation in one line for the entry's notes: the figures (id, registry id, label, share), every assumption with its factor and band, the operations, the share, interval and claim. The JSON the
    arithmetic reads back is inside `derivation<<...>>`; `recompute_share` computes the share from it alone."""
    d = r["derivation"]
    figs = " ; ".join(f"{{{f['id']} | {f['ref']} | {_clean(f['label'])} | share {f['share']:.8g}}}" for f in d["figures"])
    asm = " ; ".join(f"{{{a['id']} | {_clean(a['text'])} | x{a['factor']:g} [{a['low']:g}-{a['high']:g}]}}" for a in d["assumptions"]) or "none"
    ops = " ; ".join(f"{o['out']} = {o['args'][0]} {'x' if o['op'] == 'mul' else '/'} {o['args'][1]}" for o in d["ops"])
    return (f"Derived rarity (LI.142), not sourced: share {r['share_pure']:.6g}; figures: {figs}; assumptions (each bridges the figures, none sourced): {asm}; operations: {ops}; result {d['result']}; "
            f"interval {r['interval'][0]:.3g}-{r['interval'][1]:.3g}; P(within x4) {r['confidence_x4']:.2f} from model score {r['model_score_x4']:.2f} (calibration {r['calibration_x4']}); "
            f"derivation<<{json.dumps(d, sort_keys=True, separators=(',', ':'))}>>")


def recompute_share(line):
    """The share the line's own derivation gives, from the figure shares and assumption factors written in it."""
    m = _LINE.search(line)
    if not m:
        _bad("the notes line carries no derivation")
    d = json.loads(m.group(1))
    reg = {f["ref"]: {"share_pure": f["share"], "label": f["label"], "provenance": {}} for f in d["figures"]}
    return _value({k: d[k] for k in ("figures", "assumptions", "ops", "result")}, reg)


def line_figure_ids(line):
    m = _LINE.search(line)
    return sorted({f["ref"] for f in json.loads(m.group(1))["figures"]}) if m else []
