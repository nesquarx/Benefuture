"""Global culturally coherent name & city database with atomic shuffled deck popper."""
from __future__ import annotations

import functools
import hashlib
import json
import os
import random
import secrets
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = ROOT / "data" / "library" / "global_names_db.json"
DEFAULT_STATE_PATH = ROOT / "data" / "library" / "local_loop" / "global_names_queue_state.json"

BANNED_CLICHE_NAMES: frozenset[str] = frozenset({
    "Amara", "Elena", "Liam", "Priya", "Mateo", "Kenji",
    "Maya", "Aiden", "Lucas", "Elara", "Aria", "Marcus", "Sofia", "Ravi", "David",
    "Elias", "Vance", "Aris", "Thorne",
})


@functools.lru_cache(maxsize=4)
def load_name_db(path: Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Load and cache `global_names_db.json`."""
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8"))


def db_stats(path: Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Return summary counts of regions, given names, surnames, cities, and unique full names."""
    db = load_name_db(Path(path))
    regions = db.get("regions") or {}
    given = sum(len(r.get("given") or []) for r in regions.values())
    surnames = sum(len(r.get("surnames") or []) for r in regions.values())
    cities = sum(len(r.get("cities") or []) for r in regions.values())
    unique_pairs = sum(len(r.get("given") or []) * len(r.get("surnames") or []) for r in regions.values())
    return {
        "regions": sorted(regions),
        "region_count": len(regions),
        "given_names": given,
        "surnames": surnames,
        "cities": cities,
        "unique_full_pairs": unique_pairs,
        "banned_excluded": len(db.get("banned_cliche_names") or BANNED_CLICHE_NAMES),
    }


def _flat_entries(db: dict[str, Any]) -> dict[str, dict[str, Any]]:
    entries: dict[str, dict[str, Any]] = {}
    for region, block in (db.get("regions") or {}).items():
        surnames = block.get("surnames") or []
        cities = block.get("cities") or []
        for idx, g in enumerate(block.get("given") or []):
            name = str(g["name"])
            key = f"{region}:{name}"
            entries[key] = {
                "key": key,
                "given": name,
                "gender": str(g.get("gender") or "u"),
                "region": region,
                "idx": idx,
                "surnames": surnames,
                "cities": cities,
            }
    return entries


def _materialize_record(entry: dict[str, Any], round_num: int, extra_salt: int = 0) -> dict[str, Any]:
    surnames = entry["surnames"]
    cities = entry["cities"]
    h = int(hashlib.sha256(f"{entry['key']}:{round_num}:{extra_salt}".encode("utf-8")).hexdigest()[:8], 16)
    surname = surnames[(entry["idx"] + round_num * 17 + h) % len(surnames)] if surnames else ""
    city = cities[(entry["idx"] + round_num * 7 + (h >> 4)) % len(cities)] if cities else ""
    full_name = f"{entry['given']} {surname}".strip()
    return {
        "given": entry["given"],
        "surname": surname,
        "full_name": full_name,
        "gender": entry["gender"],
        "region": entry["region"],
        "city": city,
    }


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def pop_names(
    count: int = 1,
    *,
    region: str | None = None,
    gender: str | None = None,
    include_surname: bool = True,
    db_path: Path = DEFAULT_DB_PATH,
    state_path: Path = DEFAULT_STATE_PATH,
) -> list[dict[str, Any]]:
    """Pop `count` non-repeating names from a persistent shuffled deck of the global DB."""
    if count <= 0:
        return []
    db = load_name_db(Path(db_path))
    entries = _flat_entries(db)
    valid_regions = set(db.get("regions") or {})
    if region is not None and region not in valid_regions:
        raise ValueError(f"Unknown region {region!r}; expected one of {sorted(valid_regions)}")
    if gender is not None and gender not in ("f", "m", "u"):
        raise ValueError(f"Unknown gender {gender!r}; expected 'f', 'm', or 'u'")

    sp = Path(state_path)
    if sp.exists():
        st = json.loads(sp.read_text(encoding="utf-8"))
        remaining: list[str] = [k for k in (st.get("remaining") or []) if k in entries]
        round_num = int(st.get("round") or 0)
        popped_total = int(st.get("popped_total") or 0)
    else:
        remaining = []
        round_num = 0
        popped_total = 0

    def _refill() -> None:
        nonlocal round_num, remaining
        keys = list(entries)
        random.Random(secrets.randbits(64)).shuffle(keys)
        remaining.extend(keys)
        round_num += 1

    if not remaining:
        _refill()

    matching_pool = [
        k
        for k, e in entries.items()
        if (region is None or e["region"] == region) and (gender is None or e["gender"] == gender)
    ]
    if not matching_pool:
        raise ValueError(f"No entries matched filter region={region!r}, gender={gender!r}")

    out: list[dict[str, Any]] = []
    refills = 0
    while len(out) < count:
        picked_idx = None
        for idx, k in enumerate(remaining):
            e = entries[k]
            if (region is None or e["region"] == region) and (gender is None or e["gender"] == gender):
                picked_idx = idx
                break
        if picked_idx is None:
            if refills > 3:
                break
            _refill()
            refills += 1
            continue
        k = remaining.pop(picked_idx)
        rec = _materialize_record(entries[k], round_num)
        if not include_surname:
            rec["full_name"] = rec["given"]
        out.append(rec)
        popped_total += 1

    _atomic_write_json(
        sp,
        {
            "round": round_num,
            "popped_total": popped_total,
            "remaining_count": len(remaining),
            "remaining": remaining,
        },
    )
    return out


def pick_deterministic(
    task_id: str,
    *,
    salt: str = "",
    region: str | None = None,
    gender: str | None = None,
    db_path: Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Statelessly pick a culturally coherent name + city across the full global DB."""
    db = load_name_db(Path(db_path))
    entries = _flat_entries(db)
    keys = [
        k
        for k in sorted(entries)
        if (region is None or entries[k]["region"] == region)
        and (gender is None or entries[k]["gender"] == gender)
    ]
    if not keys:
        raise ValueError(f"No entries matched filter region={region!r}, gender={gender!r}")
    h = int(hashlib.sha256(f"{task_id}:{salt}".encode("utf-8")).hexdigest()[:12], 16)
    chosen = entries[keys[h % len(keys)]]
    round_hint = (h >> 16) % 97
    return _materialize_record(chosen, round_hint, extra_salt=h % 31)
