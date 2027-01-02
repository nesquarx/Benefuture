#!/usr/bin/env python3
"""LI.146 joint Step 1 + Step 3 MLX LoRA SFT dataset builder & trainer.

Trains `mlx-community/Qwen3-4B-4bit` ONLY on `neon_bank_li146_v1.jsonl` (strictly disjoint
from `paragraphs_dev.jsonl` and sealed `paragraphs_test.jsonl`). Produces chat JSONL files
(`train.jsonl`, `valid.jsonl`) under gitignored `data/library/li146/lora_data/` and runs
`python -m mlx_lm lora --mask-prompt` writing adapters to gitignored `lora_adapters/li146_v1/`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import subprocess
import sys
from pathlib import Path
from typing import Any

from lifeimage import li146_extractor as ext
from lifeimage import li146_prestep as prestep
from lifeimage import li146_step1_parse as step1

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BANK = ROOT / "data/library/li146/neon_bank_li146_v1.jsonl"
DEFAULT_DEV = ROOT / "data/library/li146/paragraphs_dev.jsonl"
DEFAULT_GRAPH = ext.DEFAULT_GRAPH_PATH
DEFAULT_DATA_DIR = ROOT / "data/library/li146/lora_data"
DEFAULT_ADAPTER_DIR = ROOT / "data/library/li146/lora_adapters/li146_v1"
DEFAULT_MODEL = ext.DEFAULT_MODEL


def guard_no_dev_or_test_overlap(rows: list[dict[str, Any]], dev_path: Path = DEFAULT_DEV) -> None:
    step1.guard_not_sealed_test(dev_path)
    if not dev_path.exists():
        return
    dev_ids = {
        str(json.loads(x)["id"])
        for x in dev_path.read_text(encoding="utf-8").splitlines()
        if x.strip()
    }
    overlap = sorted({str(r.get("id") or "") for r in rows} & dev_ids)
    if overlap:
        raise ValueError(f"Training bank overlap with dev set forbidden: {overlap[:5]}")


def default_bank_paths(bank_dir: Path | None = None) -> list[Path]:
    d = bank_dir or (ROOT / "data/library/li146")
    out: list[Path] = []
    if (d / "neon_bank_li146_v1.jsonl").exists():
        out.append(d / "neon_bank_li146_v1.jsonl")
    out.extend(sorted(d.glob("samples_*.jsonl")))
    return out


def build_step1_sft_example(row: dict[str, Any]) -> dict[str, Any]:
    entity_kind = str(row.get("entity_kind") or "person").strip().lower()
    is_org = entity_kind == "organisation"
    default_focus = "the focus organisation" if is_org else "the focus person"
    focus_label = "Focus organisation" if is_org else "Focus person"
    focus = str(row.get("focus") or default_focus).strip()
    text = str(row.get("text") or "").strip()
    ann = prestep.annotate_paragraph(text, focus, entity_kind=entity_kind)
    user_content = f"{focus_label}: {focus}\n{prestep.format_prestep_context(ann)}\n\nParagraph:\n{text}"

    acts_out = []
    confs: list[float] = []
    for a in row.get("acts") or []:
        conf = round(max(0.01, min(0.99, float(a.get("confidence", 0.85) or 0.85))), 3)
        confs.append(conf)
        out_text = str(a.get("outcome_text") or "")
        out_str = str(a.get("outcome_strength") or "").strip().lower()
        if out_str not in ("strong", "weak") or not out_text.strip():
            out_str = ""
        # Match step1.build_step1_schema() property order: `span` BEFORE `verb`.
        acts_out.append({
            "span": str(a.get("span") or ""),
            "verb": str(a.get("verb") or ""),
            "actor": str(a.get("actor") or "focus"),
            "status": str(a.get("status") or "occurred"),
            "agency": str(a.get("agency") or "participant"),
            "outcome_text": out_text,
            "outcome_strength": out_str,
            "no_leaf_fits": bool(a.get("no_leaf_fits", False)),
            "life_stage": str(a.get("life_stage") or "unspecified"),
            "confidence": conf,
        })
    overall_conf = row.get("overall_confidence")
    if overall_conf is None:
        overall_conf = round(sum(confs) / len(confs), 3) if confs else 0.85
    else:
        overall_conf = round(max(0.01, min(0.99, float(overall_conf))), 3)
    target = {
        "life_stage": str(row.get("life_stage") or "unspecified"),
        "overall_confidence": overall_conf,
        "acts": acts_out,
    }
    return {
        "task": "step1",
        "id": str(row.get("id") or ""),
        "messages": [
            {"role": "system", "content": step1.STEP1_SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
            {"role": "assistant", "content": json.dumps(target, ensure_ascii=False)},
        ],
    }


def build_step3_sft_example(
    act: dict[str, Any],
    para_text: str,
    candidates: list[dict[str, Any]],
    nodes_by_id: dict[str, dict[str, Any]],
    *,
    parents_by_id: dict[str, list[str]] | None = None,
    top_k: int = 25,
    random_inject_pos: bool = False,
) -> dict[str, Any]:
    rels = act.get("relations") or {}
    cands = [dict(c) for c in candidates[:top_k]]
    present = {str(c["id"]) for c in cands}

    # Ensure every gold domain ID for this act appears inside `cands` (keeping len <= top_k).
    gold_ids = list(dict.fromkeys(d for r in ext.RELATIONS for d in (rels.get(r) or []) if d in nodes_by_id))
    for gid in gold_ids:
        if gid in present:
            continue
        n = nodes_by_id[gid]
        entry = {
            "id": gid,
            "label": str(n.get("label") or gid).strip(),
            "level": str(n.get("level") or ("coarse" if gid.startswith("c.") else "fine")),
            "description": str(n.get("description") or "")[:180].strip(),
            "parents": (parents_by_id or {}).get(gid, [])[:3],
        }
        if len(cands) < top_k:
            if random_inject_pos and cands:
                pos = int(hashlib.sha256(f"{act.get('span','')}|{gid}".encode("utf-8")).hexdigest()[:8], 16) % (len(cands) + 1)
                cands.insert(pos, entry)
            else:
                cands.append(entry)
            present.add(gid)
        else:
            non_gold_idxs = [i for i in range(len(cands)) if cands[i]["id"] not in gold_ids]
            if not non_gold_idxs:
                break
            if random_inject_pos:
                pos = non_gold_idxs[int(hashlib.sha256(f"{act.get('span','')}|{gid}".encode("utf-8")).hexdigest()[:8], 16) % len(non_gold_idxs)]
            else:
                pos = non_gold_idxs[-1]
            present.discard(cands[pos]["id"])
            cands[pos] = entry
            present.add(gid)

    id_to_idx = {str(c["id"]): i for i, c in enumerate(cands)}
    target_rels: dict[str, list[int]] = {}
    weights: list[float] = []
    confs: list[float] = []
    dw = act.get("domain_weights") or {}
    dc = act.get("domain_confidences") or {}
    for r in ext.RELATIONS:
        cap = ext._REL_CAPS[r]
        idxs = [id_to_idx[d] for d in (rels.get(r) or []) if d in id_to_idx][:cap]
        target_rels[r] = idxs
        for d in (rels.get(r) or [])[:cap]:
            if d in dw:
                weights.append(float(dw[d]))
            if d in dc:
                confs.append(float(dc[d]))

    out_text = str(act.get("outcome_text") or "").strip()
    out_strength = act.get("outcome_strength")
    if not out_text or not target_rels["outcome"]:
        target_rels["outcome"] = []
        out_strength = None
    elif out_strength not in ("strong", "weak"):
        out_strength = "weak"

    target = {
        "form": target_rels["form"],
        "content": target_rels["content"],
        "outcome": target_rels["outcome"],
        "setting": target_rels["setting"],
        "weight": round(sum(weights) / len(weights), 2) if weights else 0.8,
        "confidence": round(sum(confs) / len(confs), 2) if confs else 0.85,
        "outcome_strength": out_strength,
        "no_leaf_fits": bool(act.get("no_leaf_fits", False)),
    }
    sent = ext.enclosing_sentence_for_span(para_text, str(act.get("span") or ""))
    user_msg = ext._format_step3_user(act, cands, sentence=sent)
    return {
        "task": "step3",
        "messages": [
            {"role": "system", "content": ext._STEP3_SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
            {"role": "assistant", "content": json.dumps(target, ensure_ascii=False)},
        ],
    }


def _filter_not_domains(candidates: list[dict[str, Any]], not_domains: frozenset[str], top_k: int) -> list[dict[str, Any]]:
    if not not_domains:
        return candidates[:top_k]
    return [c for c in candidates if str(c.get("id") or "") not in not_domains][:top_k]


def _source_multiplier(filename: str, source_weights: dict[str, int] | None) -> int:
    if not source_weights:
        return 1
    low = filename.lower()
    best = 1
    for key, mult in source_weights.items():
        if key.lower() in low and int(mult) > best:
            best = int(mult)
    return max(1, best)


def _has_any_selected_domain(ex3: dict[str, Any]) -> bool:
    try:
        tgt = json.loads(ex3["messages"][2]["content"])
    except Exception:
        return False
    return any(tgt.get(r) for r in ext.RELATIONS)


def build_lora_dataset(
    bank_paths: Path | list[Path] | None = None,
    data_dir: Path = DEFAULT_DATA_DIR,
    *,
    dev_path: Path = DEFAULT_DEV,
    graph_path: Path = DEFAULT_GRAPH,
    top_k: int = 25,
    valid_share: float = 0.10,
    filter_credentials: bool = True,
    shuffle_seed: int | None = 42,
    drop_empty_step3: bool = False,
    step1_repeat: int = 1,
    source_weights: dict[str, int] | None = None,
    random_inject_pos: bool = False,
    train_source_include: list[str] | None = None,
    shortlister: Any | None = None,
    task: str = "both",
) -> dict[str, Any]:
    if task not in ("both", "step1", "step3"):
        raise ValueError(f"Invalid task {task!r}; expected 'both', 'step1', or 'step3'")
    if bank_paths is None:
        paths = default_bank_paths()
    else:
        paths = [bank_paths] if isinstance(bank_paths, Path) else list(bank_paths)
    rows: list[tuple[dict[str, Any], str]] = []
    seen_ids: set[str] = set()
    for bp in paths:
        step1.guard_not_sealed_test(bp)
        if not bp.exists():
            continue
        for line in bp.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            rid = str(r.get("id") or "")
            if rid and rid in seen_ids:
                continue
            if rid:
                seen_ids.add(rid)
            rows.append((r, bp.name))
    step1.guard_not_sealed_test(dev_path)
    guard_no_dev_or_test_overlap([r for r, _ in rows], dev_path)

    not_domains: frozenset[str] = frozenset()
    if filter_credentials:
        from lifeimage import li146_credential_attach as attach

        not_domains = attach.credential_context()[0]

    if task in ("both", "step3"):
        if shortlister is None:
            graph = step1.load_domain_graph(graph_path)
            sl = ext.GraniteShortlister(graph)
        else:
            sl = shortlister
    else:
        sl = None

    train_ex: list[dict[str, Any]] = []
    valid_ex: list[dict[str, Any]] = []
    n_s1 = n_s3 = n_s3_dropped = n_s1_train = n_s3_train = n_s1_valid = n_s3_valid = 0
    s1_rep = max(1, int(step1_repeat))
    inc = [s.lower() for s in (train_source_include or []) if s]

    for row, fname in rows:
        para_text = str(row.get("text") or "")
        # Hash normalized paragraph text (not row id) so paired multi-subject rows stay in the same split.
        norm_text = " ".join(para_text.split()).lower() or str(row["id"])
        bucket = int(hashlib.sha256(norm_text.encode("utf-8")).hexdigest()[:8], 16) / float(0xFFFFFFFF)
        is_valid = bucket < valid_share

        if not is_valid and inc and not any(tok in fname.lower() for tok in inc):
            continue

        mult = 1 if is_valid else _source_multiplier(fname, source_weights)

        if task in ("both", "step1"):
            ex1 = build_step1_sft_example(row)
            msg1 = {"messages": ex1["messages"]}
            if is_valid:
                valid_ex.append(msg1)
                n_s1_valid += 1
            else:
                for _ in range(mult * s1_rep):
                    train_ex.append(msg1)
                    n_s1_train += 1
            n_s1 += 1

        if task in ("both", "step3") and sl is not None:
            fetch_k = top_k + 8 if not_domains else top_k
            for act in row.get("acts") or []:
                if act.get("actor") != "focus":
                    continue
                raw_cands = sl.shortlist(str(act.get("span") or ""), verb=str(act.get("verb") or ""), top_k=fetch_k)
                cands = _filter_not_domains(raw_cands, not_domains, top_k)
                ex3 = build_step3_sft_example(
                    act,
                    para_text,
                    cands,
                    sl.nodes_by_id,
                    parents_by_id=sl.parents_by_id,
                    top_k=top_k,
                    random_inject_pos=random_inject_pos,
                )
                if drop_empty_step3 and not _has_any_selected_domain(ex3):
                    n_s3_dropped += 1
                    continue
                msg3 = {"messages": ex3["messages"]}
                if is_valid:
                    valid_ex.append(msg3)
                    n_s3_valid += 1
                else:
                    for _ in range(mult):
                        train_ex.append(msg3)
                        n_s3_train += 1
                n_s3 += 1

    if shuffle_seed is not None:
        rng = random.Random(int(shuffle_seed))
        rng.shuffle(train_ex)

    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "train.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in train_ex) + ("\n" if train_ex else ""), encoding="utf-8")
    (data_dir / "valid.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in valid_ex) + ("\n" if valid_ex else ""), encoding="utf-8")
    return {
        "data_dir": str(data_dir),
        "bank_files": len(paths),
        "bank_rows": len(rows),
        "step1_examples": n_s1,
        "step3_examples": n_s3,
        "step3_dropped_empty": n_s3_dropped,
        "train_examples": len(train_ex),
        "train_step1": n_s1_train,
        "train_step3": n_s3_train,
        "valid_examples": len(valid_ex),
        "valid_step1": n_s1_valid,
        "valid_step3": n_s3_valid,
        "shuffle_seed": shuffle_seed,
        "drop_empty_step3": drop_empty_step3,
        "step1_repeat": s1_rep,
        "source_weights": source_weights,
        "random_inject_pos": random_inject_pos,
        "train_source_include": train_source_include,
        "task": task,
        "credential_not_domains_filtered": len(not_domains),
    }


def _parse_source_weights(raw: str | None) -> dict[str, int] | None:
    if not raw or not raw.strip():
        return None
    out: dict[str, int] = {}
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        k, v = part.split("=", 1)
        out[k.strip()] = int(v.strip())
    return out or None


def run_mlx_lora(
    data_dir: Path = DEFAULT_DATA_DIR,
    adapter_dir: Path = DEFAULT_ADAPTER_DIR,
    *,
    model_name: str = DEFAULT_MODEL,
    iters: int = 400,
    lr: float = 2e-5,
    num_layers: int = 16,
    grad_accum: int = 4,
    max_seq_length: int = 3072,
    steps_per_eval: int = 100,
    val_batches: int = 25,
    save_every: int = 400,
    resume_adapter_file: Path | None = None,
    optimizer: str = "adam",
    seed: int = 0,
    lora_rank: int = 8,
    lora_dropout: float = 0.0,
    lora_scale: float = 20.0,
    cosine_decay: bool = False,
    warmup_steps: int = 20,
) -> int:
    adapter_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, "-m", "mlx_lm", "lora",
        "--model", model_name,
        "--train",
        "--data", str(data_dir),
        "--mask-prompt",
        "--optimizer", str(optimizer),
        "--seed", str(seed),
        "--batch-size", "1",
        "--grad-accumulation-steps", str(grad_accum),
        "--iters", str(iters),
        "--learning-rate", str(lr),
        "--num-layers", str(num_layers),
        "--max-seq-length", str(max_seq_length),
        "--grad-checkpoint",
        "--steps-per-report", "20",
        "--steps-per-eval", str(steps_per_eval),
        "--val-batches", str(val_batches),
        "--save-every", str(save_every),
        "--adapter-path", str(adapter_dir),
    ]
    if resume_adapter_file is not None:
        cmd.extend(["--resume-adapter-file", str(resume_adapter_file)])
    if cosine_decay or lora_rank != 8 or lora_dropout > 0.0:
        cfg_lines = [
            "lora_parameters:",
            f"  rank: {int(lora_rank)}",
            f"  dropout: {float(lora_dropout)}",
            f"  scale: {float(lora_scale)}",
        ]
        if cosine_decay:
            warmup = max(0, min(int(warmup_steps), max(0, iters // 4)))
            cfg_lines.extend([
                "lr_schedule:",
                "  name: cosine_decay",
                f"  warmup: {warmup}",
                f"  arguments: [{lr}, {int(iters)}, {round(lr * 0.1, 10)}]",
            ])
        cfg_path = adapter_dir / "lora_config.yaml"
        cfg_path.write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")
        cmd.extend(["-c", str(cfg_path)])
    print("[LORA] Running:", " ".join(cmd), flush=True)
    res = subprocess.run(cmd, check=False)
    return int(res.returncode)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bank", type=Path, action="append", default=[], help="One or more verified training bank JSONL files (default: all active bank files)")
    ap.add_argument("--dev", type=Path, default=DEFAULT_DEV)
    ap.add_argument("--graph", type=Path, default=DEFAULT_GRAPH)
    ap.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    ap.add_argument("--adapter-dir", type=Path, default=DEFAULT_ADAPTER_DIR)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--top-k", type=int, default=25)
    ap.add_argument("--iters", type=int, default=400)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--num-layers", type=int, default=16)
    ap.add_argument("--max-seq-length", type=int, default=3072)
    ap.add_argument("--steps-per-eval", type=int, default=100)
    ap.add_argument("--val-batches", type=int, default=25)
    ap.add_argument("--save-every", type=int, default=400)
    ap.add_argument("--resume-adapter-file", type=Path, default=None)
    ap.add_argument("--optimizer", default="adam", choices=["adam", "adamw", "muon", "sgd", "adafactor"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--lora-rank", type=int, default=8)
    ap.add_argument("--lora-dropout", type=float, default=0.0)
    ap.add_argument("--cosine-decay", action="store_true")
    ap.add_argument("--shuffle-seed", type=int, default=42)
    ap.add_argument("--drop-empty-step3", action="store_true")
    ap.add_argument("--step1-repeat", type=int, default=1)
    ap.add_argument("--source-weights", default=None, help="Comma-separated substring=multiplier pairs for train_ex (e.g. neon=3,claude-cloud=3)")
    ap.add_argument("--train-source-include", action="append", default=[], help="Restrict train_ex to files matching substring(s) while keeping canonical full-bank valid split")
    ap.add_argument("--random-inject-pos", action="store_true")
    ap.add_argument("--task", default="both", choices=["both", "step1", "step3"], help="Build only Step 1, only Step 3, or both")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--train", action="store_true")
    args = ap.parse_args(argv)

    banks = list(args.bank) if args.bank else default_bank_paths()
    if args.build or not (args.data_dir / "train.jsonl").exists():
        rep = build_lora_dataset(
            banks,
            args.data_dir,
            dev_path=args.dev,
            graph_path=args.graph,
            top_k=args.top_k,
            shuffle_seed=args.shuffle_seed,
            drop_empty_step3=args.drop_empty_step3,
            step1_repeat=args.step1_repeat,
            source_weights=_parse_source_weights(args.source_weights),
            random_inject_pos=args.random_inject_pos,
            train_source_include=list(args.train_source_include) or None,
            task=args.task,
        )
        print(json.dumps(rep, indent=2), flush=True)
    if args.train:
        rc = run_mlx_lora(
            args.data_dir,
            args.adapter_dir,
            model_name=args.model,
            iters=args.iters,
            lr=args.lr,
            num_layers=args.num_layers,
            max_seq_length=args.max_seq_length,
            steps_per_eval=args.steps_per_eval,
            val_batches=args.val_batches,
            save_every=args.save_every,
            resume_adapter_file=args.resume_adapter_file,
            optimizer=args.optimizer,
            seed=args.seed,
            lora_rank=args.lora_rank,
            lora_dropout=args.lora_dropout,
            cosine_decay=args.cosine_decay,
        )
        return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
