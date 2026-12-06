"""LI.105 `agency_mix`: one event carries both a production and a participation relation with different weights
(`[{agency, weight, scope}]`: weights above 0 summing to 1, scope a short phrase naming what is produced or joined). `layers.agency` (and the
judge's `agency`) stays the heaviest entry's agency, ties going to the earlier of `BLIND_AGENCY` (producer first). What the weight measures is
provisional (the person's production share of the recorded event, the rest participation in the larger production), pending the author."""
TOL = 1e-6


def heaviest(mix):
    """The agency of the heaviest entry; a tie (within TOL) goes to the earlier agency of `BLIND_AGENCY`."""
    from .validate import BLIND_AGENCY
    top = max(m["weight"] for m in mix)
    return min((m["agency"] for m in mix if m["weight"] >= top - TOL), key=BLIND_AGENCY.index)


def validate_agency_mix(mix, agency, name="event"):
    """Raises `ValidationError` unless `mix` is 1-3 distinct {agency, weight, scope} entries summing to 1 whose heaviest agency is `agency`."""
    from .validate import BLIND_AGENCY, ValidationError
    if not isinstance(mix, list) or not 1 <= len(mix) <= 3:
        raise ValidationError(f"{name}: agency_mix is a list of 1 to 3 entries {{agency, weight, scope}}")
    seen = set()
    for m in mix:
        if not isinstance(m, dict) or set(m) != {"agency", "weight", "scope"}:
            raise ValidationError(f"{name}: each agency_mix entry is exactly {{agency, weight, scope}}")
        if m["agency"] not in BLIND_AGENCY:
            raise ValidationError(f"{name}: agency_mix agency must be one of {list(BLIND_AGENCY)}, not {m['agency']!r}")
        w = m["weight"]
        if isinstance(w, bool) or not isinstance(w, (int, float)) or not w > 0 or w > 1:
            raise ValidationError(f"{name}: agency_mix weight must be a number above 0 and at most 1, not {w!r}")
        if not isinstance(m["scope"], str) or not m["scope"].strip() or "\n" in m["scope"]:
            raise ValidationError(f"{name}: agency_mix scope is a short non-empty phrase naming what is produced or joined")
        key = (m["agency"], m["scope"].strip().lower())
        if key in seen:
            raise ValidationError(f"{name}: agency_mix entries must be distinct in agency and scope")
        seen.add(key)
    if abs(sum(m["weight"] for m in mix) - 1) > TOL:
        raise ValidationError(f"{name}: agency_mix weights must sum to 1, not {sum(m['weight'] for m in mix)}")
    if heaviest(mix) != agency:
        raise ValidationError(f"{name}: agency {agency!r} is not the heaviest agency_mix entry's ({heaviest(mix)!r}; ties go to producer first)")
    return mix


def by_agency(mix):
    out = {}
    for m in mix:
        out[m["agency"]] = out.get(m["agency"], 0) + m["weight"]
    return out


def mix_overlap(a, b):
    """Sum over agencies of the smaller summed weight: 1 for the same mix, 0 for disjoint agencies."""
    x, y = by_agency(a), by_agency(b)
    return sum(min(x[k], y[k]) for k in x if k in y)


def mix_or_single(agency, mix=None):
    """A reading's mix, or the single-relation mix its agency stands for."""
    return mix if mix else [{"agency": agency, "weight": 1, "scope": "the event"}]


WEIGHT_BASES = ("causal", "production_share")  # the author's reading (LI.105): the person's causal contribution where the statement gives grounds, else their production share


def validate_weight_basis(basis, name="event"):
    from .validate import ValidationError
    if not isinstance(basis, str) or basis not in WEIGHT_BASES:
        raise ValidationError(f"{name}: weight_basis must be one of {list(WEIGHT_BASES)}, not {basis!r}")
    return basis
