#!/usr/bin/env python3
"""Build a harmonious, sector-contiguous, axis-faithful coarse angle layout (`layout_harmonious_v2.json`).

Non-destructive: reads `layout_seriation_v1.json`, `bf_domain_graph_v1_clean.json`, and cached
Granite-r2 embeddings (or deterministic lexical similarity if cache is absent), and writes
`lifeImage/data/coarse/layout_harmonious_v2.json` alongside quantitative before/after metrics:
- Sector angular coherence (circular resultant length `R` and split-run count across the 16 `s.*` sectors)
- Mean adjacent-pair semantic similarity across the 247 `c.*` coarse domains
- Worst cross-sector jumps before vs after

LI.80 cardinal axes (preserved):
  East  (  0°) = Abstract   -> s.science, s.learning, s.meaning
  North ( 90°) = Personal   -> s.social, s.family, s.transitions, s.self_care, s.home
  West  (180°) = Tangible   -> s.nature, s.leisure, s.mobility, s.technology
  South (270°) = Public     -> s.work, s.consumption, s.public, s.harm
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_V1 = ROOT / "data/coarse/layout_seriation_v1.json"
DEFAULT_GRAPH = ROOT / "data/library/li146/bf_domain_graph_v1_clean.json"
DEFAULT_OUT = ROOT / "data/coarse/layout_harmonious_v2.json"
DEFAULT_EMB_DIR = ROOT / "data/library/li144/emb_cache"
DEFAULT_COMEM = ROOT / "data/coarse/comembership_v0.jsonl"

# Harmonious 16-sector circular order (counter-clockwise starting at East = 0°)
SECTOR_ORDER: tuple[str, ...] = (
    # East (~0° Abstract)
    "s.science",
    "s.meaning",
    "s.learning",
    # North (~90° Personal)
    "s.social",
    "s.family",
    "s.transitions",
    "s.self_care",
    "s.home",
    # West (~180° Tangible)
    "s.nature",
    "s.leisure",
    "s.mobility",
    "s.technology",
    # South (~270° Public / Enterprise / Civic)
    "s.work",
    "s.consumption",
    "s.public",
    "s.harm",
)


def _circular_stats(angs: list[float]) -> tuple[float, float]:
    if not angs:
        return 0.0, 0.0
    sx = sum(math.cos(math.radians(a)) for a in angs) / len(angs)
    sy = sum(math.sin(math.radians(a)) for a in angs) / len(angs)
    return math.degrees(math.atan2(sy, sx)) % 360.0, math.hypot(sx, sy)


def _sector_split_runs(order: list[str], primary_sector: dict[str, str]) -> int:
    if not order:
        return 0
    runs = 0
    prev = primary_sector.get(order[-1])
    for cid in order:
        cur = primary_sector.get(cid)
        if cur != prev:
            runs += 1
            prev = cur
    # 16 contiguous sectors -> exactly 16 transitions -> 0 extra split runs!
    n_secs = len({primary_sector.get(c) for c in order if primary_sector.get(c)})
    return max(0, runs - n_secs)


def _load_coarse_embeddings(graph: dict[str, Any], cids: list[str]) -> np.ndarray:
    """Load Granite-r2 embeddings for coarse domains from local cache, or fall back to bag-of-words TF vectors."""
    nodes = graph["nodes"]
    idx_by_id = {n["id"]: i for i, n in enumerate(nodes)}
    # Try matching cached .npz generated for this exact graph size
    if DEFAULT_EMB_DIR.exists():
        for npz in sorted(DEFAULT_EMB_DIR.glob("li146_docs_ibm_granite_*.npz"), key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                vecs = np.load(npz)["vecs"]
                if vecs.shape[0] == len(nodes):
                    sub = np.stack([vecs[idx_by_id[c]] for c in cids]).astype(np.float32)
                    norms = np.linalg.norm(sub, axis=1, keepdims=True)
                    norms[norms == 0] = 1.0
                    return sub / norms
            except Exception:
                continue
    # Deterministic lexical fallback (CI-safe, zero network)
    vocab: dict[str, int] = {}
    docs = []
    for c in cids:
        n = nodes[idx_by_id[c]]
        txt = f"{n.get('label','')} {n.get('description','')}".lower()
        toks = [t for t in "".join(ch if ch.isalnum() else " " for ch in txt).split() if len(t) >= 3]
        docs.append(toks)
        for t in toks:
            vocab.setdefault(t, len(vocab))
    mat = np.zeros((len(cids), max(1, len(vocab))), dtype=np.float32)
    for i, toks in enumerate(docs):
        for t in toks:
            mat[i, vocab[t]] += 1.0
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return mat / norms


def _load_comembership(path: Path = DEFAULT_COMEM) -> dict[tuple[str, str], float]:
    out: dict[tuple[str, str], float] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        a, b = str(r.get("a") or ""), str(r.get("b") or "")
        w = float(r.get("p") or r.get("weight") or 0.0)
        if a and b and w > 0:
            key = (a, b) if a < b else (b, a)
            out[key] = max(out.get(key, 0.0), min(1.0, w))
    return out


def _assign_sectors(graph: dict[str, Any], cids: list[str]) -> tuple[dict[str, str], dict[str, set[str]]]:
    """Return `(primary_sector[cid], all_sectors[cid])` for each coarse domain."""
    valid_secs = set(SECTOR_ORDER)
    edges_by_c: dict[str, list[tuple[float, str]]] = defaultdict(list)
    for e in graph["edges"]:
        if e.get("rel") == "upstream" and e.get("source") in cids and e.get("target") in valid_secs:
            edges_by_c[e["source"]].append((float(e.get("weight") or 1.0), e["target"]))
    primary: dict[str, str] = {}
    all_secs: dict[str, set[str]] = {}
    for cid in cids:
        ups = sorted(edges_by_c.get(cid, []), key=lambda x: (-x[0], x[1]))
        if ups:
            primary[cid] = ups[0][1]
            all_secs[cid] = {s for _, s in ups}
        else:
            primary[cid] = "s.social"
            all_secs[cid] = {"s.social"}
    return primary, all_secs


def _order_sector_2opt(
    members: list[str],
    sim_mat: np.ndarray,
    id_to_idx: dict[str, int],
    comem: dict[tuple[str, str], float],
    prev_sec: str,
    next_sec: str,
    all_secs: dict[str, set[str]],
    bridge_bonus: float = 0.25,
) -> list[str]:
    """Deterministic 2-opt open-path seriation inside one sector with neighbour-sector boundary pull."""
    if len(members) <= 2:
        return sorted(members)

    def _pair_score(a: str, b: str) -> float:
        i, j = id_to_idx[a], id_to_idx[b]
        k = (a, b) if a < b else (b, a)
        return float(sim_mat[i, j]) + 0.35 * comem.get(k, 0.0)

    def _path_score(seq: list[str]) -> float:
        s = sum(_pair_score(seq[k], seq[k + 1]) for k in range(len(seq) - 1))
        # Boundary bridge pull: reward items linked to prev_sec near the start and next_sec near the end
        n = len(seq)
        for idx, cid in enumerate(seq):
            secs = all_secs.get(cid, ())
            frac = idx / max(1, n - 1)
            if prev_sec in secs:
                s += bridge_bonus * (1.0 - frac)
            if next_sec in secs:
                s += bridge_bonus * frac
        return s

    # Start deterministically by greedy nearest-neighbour seeded with strongest prev_sec bridge (or lexicographically first)
    start_cand = sorted(
        members,
        key=lambda c: (0 if prev_sec in all_secs.get(c, ()) else 1, c),
    )[0]
    remaining = set(members) - {start_cand}
    seq = [start_cand]
    while remaining:
        last = seq[-1]
        nxt = max(sorted(remaining), key=lambda c: _pair_score(last, c))
        seq.append(nxt)
        remaining.remove(nxt)

    best_score = _path_score(seq)
    improved = True
    passes = 0
    while improved and passes < 25:
        improved = False
        passes += 1
        for i in range(len(seq)):
            for j in range(i + 2, len(seq)):
                cand = seq[:i] + list(reversed(seq[i:j + 1])) + seq[j + 1:]
                sc = _path_score(cand)
                if sc > best_score + 1e-9:
                    seq = cand
                    best_score = sc
                    improved = True
    return seq


def _measure(
    order: list[str],
    angles: dict[str, float],
    primary: dict[str, str],
    sim_mat: np.ndarray,
    id_to_idx: dict[str, int],
) -> dict[str, Any]:
    sec_angs: dict[str, list[float]] = defaultdict(list)
    for cid in order:
        sec_angs[primary[cid]].append(angles[cid])
    r_vals = {}
    for sid in SECTOR_ORDER:
        mean_a, r_len = _circular_stats(sec_angs.get(sid, []))
        r_vals[sid] = {"mean_deg": round(mean_a, 2), "R": round(r_len, 3), "n": len(sec_angs.get(sid, []))}
    mean_r = sum(v["R"] for v in r_vals.values()) / max(1, len(r_vals))
    adj_sims = [
        float(sim_mat[id_to_idx[order[i]], id_to_idx[order[(i + 1) % len(order)]]])
        for i in range(len(order))
    ]
    same_sec_adj = sum(
        1 for i in range(len(order))
        if primary[order[i]] == primary[order[(i + 1) % len(order)]]
    )
    return {
        "mean_sector_R": round(mean_r, 4),
        "split_sector_runs": _sector_split_runs(order, primary),
        "same_sector_adjacent_frac": round(same_sec_adj / max(1, len(order)), 4),
        "mean_adjacent_sim": round(sum(adj_sims) / max(1, len(adj_sims)), 4),
        "sectors": r_vals,
    }


def build_harmonious_layout(
    *,
    v1_path: Path = DEFAULT_V1,
    graph_path: Path = DEFAULT_GRAPH,
) -> dict[str, Any]:
    v1 = json.loads(v1_path.read_text(encoding="utf-8"))
    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    cids = sorted(v1["order"])
    id_to_idx = {c: i for i, c in enumerate(cids)}
    vecs = _load_coarse_embeddings(graph, cids)
    sim_mat = vecs @ vecs.T
    comem = _load_comembership()
    primary, all_secs = _assign_sectors(graph, cids)

    by_sec: dict[str, list[str]] = defaultdict(list)
    for c in cids:
        by_sec[primary[c]].append(c)

    # Order within each sector and place proportionally across 360°, centering East (0°) on s.science!
    new_order: list[str] = []
    sector_arcs: dict[str, dict[str, float]] = {}
    sector_angles: dict[str, float] = {}
    total_n = len(cids)
    # Shift start angle so s.science is centered at ~0° (East = Abstract)
    sci_width = 360.0 * len(by_sec.get("s.science", [])) / max(1, total_n)
    cursor = (-sci_width / 2.0) % 360.0
    angles_v2: dict[str, float] = {}

    for si, sid in enumerate(SECTOR_ORDER):
        prev_sec = SECTOR_ORDER[(si - 1) % len(SECTOR_ORDER)]
        next_sec = SECTOR_ORDER[(si + 1) % len(SECTOR_ORDER)]
        members = _order_sector_2opt(by_sec.get(sid, []), sim_mat, id_to_idx, comem, prev_sec, next_sec, all_secs)
        span = 360.0 * len(members) / max(1, total_n)
        start = cursor
        for k, cid in enumerate(members):
            ang = (start + span * (k + 0.5) / max(1, len(members))) % 360.0
            angles_v2[cid] = round(ang, 4)
            new_order.append(cid)
        end = start + span
        sector_arcs[sid] = {"start": round(start % 360.0, 2), "end": round(end % 360.0, 2), "width": round(span, 2)}
        sector_angles[sid] = round((start + span / 2.0) % 360.0, 2)
        cursor = end

    # Sort order cleanly by angle in [0, 360)
    new_order_sorted = sorted(new_order, key=lambda c: angles_v2[c])

    v1_order_sorted = sorted(cids, key=lambda c: v1["angles"][c])
    m_v1 = _measure(v1_order_sorted, v1["angles"], primary, sim_mat, id_to_idx)
    m_v2 = _measure(new_order_sorted, angles_v2, primary, sim_mat, id_to_idx)

    return {
        "orientation": "v2_harmonious",
        "ruling": "LI.80+harmonious_v2",
        "source": "Sector-contiguous 2-opt Granite+co-membership seriation faithful to LI.80 (E=0° abstract, N=90° personal, W=180° tangible, S=270° public/work)",
        "sector_order": list(SECTOR_ORDER),
        "sector_arcs": sector_arcs,
        "sector_angles": sector_angles,
        "primary_sector": primary,
        "order": new_order_sorted,
        "angles": {k: angles_v2[k] for k in sorted(angles_v2)},
        "metrics": {
            "v1_seriation": m_v1,
            "v2_harmonious": m_v2,
            "delta": {
                "mean_sector_R": round(m_v2["mean_sector_R"] - m_v1["mean_sector_R"], 4),
                "split_sector_runs": m_v2["split_sector_runs"] - m_v1["split_sector_runs"],
                "same_sector_adjacent_frac": round(m_v2["same_sector_adjacent_frac"] - m_v1["same_sector_adjacent_frac"], 4),
                "mean_adjacent_sim": round(m_v2["mean_adjacent_sim"] - m_v1["mean_adjacent_sim"], 4),
            },
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--v1", type=Path, default=DEFAULT_V1)
    ap.add_argument("--graph", type=Path, default=DEFAULT_GRAPH)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)

    out = build_harmonious_layout(v1_path=args.v1, graph_path=args.graph)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out["metrics"]["delta"], indent=2))
    print("v1:", {k: out["metrics"]["v1_seriation"][k] for k in ("mean_sector_R", "split_sector_runs", "same_sector_adjacent_frac", "mean_adjacent_sim")})
    print("v2:", {k: out["metrics"]["v2_harmonious"][k] for k in ("mean_sector_R", "split_sector_runs", "same_sector_adjacent_frac", "mean_adjacent_sim")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
