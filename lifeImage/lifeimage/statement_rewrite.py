"""S1 (LI.127): statements that paste a registry class label are rewritten as one natural act of the same class, by Haiku runners.

Flow: `data/library/li119/s1_rewrite_queue.jsonl` (id, statement, lint failure) + the events file it came from (the class, from the notes) ->
`build_batches` (`data/batches/statement_rewrite.v1.s1.part<N>.jsonl`, at most 25 tasks each, header model "haiku") -> answers
`{rewritten, confidence in (0,1), class_kept: true}` -> `validate_rewrite_answer` (schema, `lint_statement`, the class's key nouns kept) ->
`ingest` writes a copy of the events file with only the accepted statements changed and the old one kept in `provenance.previous_statement`.
An answer that fails validation leaves its event's statement as it was (listed in the result), so the copy is never worse than its source.
The runner reads the statement, focus and class; the notes' rarity figures never reach it (they would only invite it to alter the class)."""
import json
import re
from pathlib import Path

from .canonical import canonical_json, content_hash
from .event_statement_lint import _CLASS_NOUN, lint_statement

ROOT = Path(__file__).resolve().parent.parent
TASK = "statement_rewrite"
VERSION = 1
MODEL = "haiku"
MAX_TASKS = 25
LI119 = ROOT / "data" / "library" / "li119"
QUEUE = LI119 / "s1_rewrite_queue.jsonl"
EVENTS_SRC = LI119 / "events_r1_r7_2026-12-11.jsonl"
EVENTS_OUT = LI119 / "events_r1_r7_2026-12-12.jsonl"
BATCH_DIR = ROOT / "data" / "batches"
PROMPTS = ROOT / "prompts"
EXTRA_KEYS = {"rewritten", "confidence", "class_kept"}
BASE_KEYS = {"task_id", "task_type", "input_hash", "variant", "model", "prompt_version", "verdict", "reason"}
MAX_WORDS = 60
STEM = 5  # key nouns match by their first STEM letters, so inflections ("accountant", "accountants") agree
_STOP = frozenset("a an and or of the in on for to at by with as from per x".split())
_GENERIC = frozenset("""professional professionals pros pro associate associates worker workers specialist specialists licensed commercial applied accredited
allied technical standard general senior other related services service""".split())
_CODE_RE = re.compile(r"(?:\b[A-Z]\s?x\s?)?OC\d+[A-Z]?\b")
_CODE_LEAK_RE = re.compile(r"(?:\b[A-Z]{1,2}\s?x\s?)?\bOC\d+[A-Z]?\b|\b[A-Z]x OC\d")
_AS_SPAN_RE = re.compile(r"\bas\s+an?\s+((?:[\w&'/,-]+\s+){0,7}?" + _CLASS_NOUN + r"\b|(?:[\w&'/,-]+\s+){0,7}?(?=\w+ing\b))", re.IGNORECASE)


def class_of(ev):
    """{label, code, source}: the registry class an event's prevalence figure counts, from the notes' source name (`... 2023 OC24 Business and
    administration professionals`); a source with no registry code names its class by the parenthesised topic, else by its whole name."""
    name = (ev["notes"].get("prevalence") or {}).get("source", {}).get("name") or ""
    m = _CODE_RE.search(name)
    if m:
        label = re.sub(r"\s*\([^)]*\)", "", name[m.end():])
    else:
        inner = re.search(r"\(([^)]*)\)", name)
        label = inner.group(1).split(",")[0] if inner else name
    label = label.strip(" ,-")
    return {"label": label or name, "code": m.group(0).replace(" ", "") if m else None, "source": name}


def _words(text):
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w not in _STOP and w not in _GENERIC and len(w) > 2]


def key_nouns(label, failure, statement=""):
    """The class's own nouns, in order: the content words of its label, of the label spans the linter quoted in the failure (the doubled-verb quote
    is a verb, not a label), and of the statement's own `as a ...` span (up to its class noun, else its first -ing word)."""
    quoted = " ".join(q for part in (failure or "").split(";") if "doubled_verb" not in part for q in re.findall(r"'([^']*)'", part))
    spans = " ".join(m.group(1) for m in _AS_SPAN_RE.finditer(statement or ""))
    return list(dict.fromkeys(_words(label) + _words(quoted) + _words(spans)))


def task_input(q, ev):
    """What the runner reads: the statement, the failure, the focus, the class, the typical age and cadence. Never the rarity figures or intent."""
    n = ev["notes"]
    fr = n.get("frequency") or {}
    age = (n.get("typical_age") or {}).get("value")
    cls = class_of(ev)
    return {"id": q["id"], "statement": ev["statement"], "failure": q["failure"], "focus": ev["focus"], "class": cls, "age": age,
            "cadence": {"per": fr.get("per"), "typical": fr.get("typical")} if fr else None, "key_nouns": key_nouns(cls["label"], q["failure"], ev["statement"])}


def read_jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def build_batches(queue, events, max_tasks=MAX_TASKS, model=MODEL, prompts_dir=PROMPTS):
    """{part: [header line, task lines...]} of at most `max_tasks` tasks each, in queue order (each line a JSON string)."""
    by_id = {e["id"]: e for e in events}
    prefix = (Path(prompts_dir) / f"{TASK}.v{VERSION}.md").read_text(encoding="utf-8").rstrip("\n")
    header = json.dumps({"kind": "header", "task_type": TASK, "model": model, "prompt_version": VERSION, "prefix": prefix}, sort_keys=True, ensure_ascii=False)
    lines = []
    for q in queue:
        inp = task_input(q, by_id[q["id"]])
        h = content_hash(inp)
        lines.append(canonical_json({"kind": "task", "task_id": f"{h[:16]}-v0", "task_type": TASK, "prompt_version": VERSION, "input_hash": h,
                                     "variant": 0, "k": 1, "input": inp, "allowed_verdicts": ["rewritten"]}))
    return {p // max_tasks: [header] + lines[p:p + max_tasks] for p in range(0, len(lines), max_tasks)}


def write_batches(batches, out_dir=BATCH_DIR, name="s1"):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for p, lines in sorted(batches.items()):
        path = out / f"{TASK}.v{VERSION}.{name}.part{p}.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        paths.append(path)
    return paths


def _stem(w):
    return w[:STEM]


def validate_rewrite_answer(answer, task):
    """Raises ValidationError unless the answer is a rewrite that lints clean and keeps the class: the keys are the base keys plus `rewritten`,
    `confidence` and `class_kept`; the verdict is `rewritten`; `rewritten` is one changed line of at most 60 words that passes
    `lint_statement` for the task's focus and carries no registry code; `confidence` is strictly between 0 and 1; `class_kept` is true; and at
    least one of the task's key nouns survives (by its first five letters)."""
    from .validate import ValidationError
    extra = set(answer) - BASE_KEYS - EXTRA_KEYS
    missing = EXTRA_KEYS - set(answer)
    if extra:
        raise ValidationError(f"unexpected keys {sorted(extra)}: a statement_rewrite answer adds only {sorted(EXTRA_KEYS)}")
    if missing:
        raise ValidationError(f"missing keys {sorted(missing)}: confidence, rewritten and class_kept are required")
    if answer.get("verdict") != "rewritten":
        raise ValidationError(f"verdict must be 'rewritten', not {answer.get('verdict')!r}")
    s, inp = answer["rewritten"], task["input"]
    if not isinstance(s, str) or not s.strip() or "\n" in s or "\r" in s:
        raise ValidationError("`rewritten` is one non-empty line")
    if len(s.split()) > MAX_WORDS:
        raise ValidationError(f"`rewritten` has {len(s.split())} words, at most {MAX_WORDS}")
    c = answer["confidence"]
    if isinstance(c, bool) or not isinstance(c, (int, float)) or not 0 < c < 1:
        raise ValidationError(f"confidence must be a number strictly between 0 and 1, not {c!r}")
    if answer["class_kept"] is not True:
        raise ValidationError(f"class_kept must be true, not {answer['class_kept']!r}: a rewrite that cannot keep the class is not used")
    if _CODE_LEAK_RE.search(s):
        raise ValidationError("`rewritten` leaks a registry code")
    errs = lint_statement(s, inp["focus"])
    if errs:
        raise ValidationError("lint: " + "; ".join(f"{e['code']} ({e['message']})" for e in errs))
    if s.strip() == inp["statement"].strip():
        raise ValidationError("`rewritten` is unchanged from the statement")
    have = {_stem(w) for w in re.findall(r"[a-z]+", s.lower())}
    kept = [n for n in inp["key_nouns"] if _stem(n) in have]
    if inp["key_nouns"] and not kept:
        raise ValidationError(f"class not kept: none of the class nouns {inp['key_nouns']} appears in `rewritten`")
    return answer


def point_constant(module_path, name, filename):
    """Re-point `NAME = LI119 / "<file>"` in a module's source to `filename`; raises when the constant is not there."""
    p = Path(module_path)
    s = p.read_text(encoding="utf-8")
    new, n = re.subn(rf'^({name} = LI119 / )"[^"]+"', rf'\1"{filename}"', s, flags=re.M)
    if n != 1:
        raise ValueError(f"{name} is not a single `{name} = LI119 / \"...\"` line in {p}")
    p.write_text(new, encoding="utf-8")


def ingest(batch_paths, answer_paths, src=EVENTS_SRC, dst=EVENTS_OUT):
    """Write `dst`, a copy of `src` in which each event with a valid rewrite answer has its statement replaced (the old one kept in
    `provenance.previous_statement`), nothing else changed. Returns {"changed": [ids], "rejected": {id: [errors]}, "missing": [ids]}.
    Every batch task is judged by the generic validator and `validate_rewrite_answer`; the highest-confidence valid answer of an event wins."""
    from .validate import ValidationError, validate_answer
    tasks, header = {}, None
    for bp in batch_paths:
        lines = Path(bp).read_text(encoding="utf-8").splitlines()
        header = json.loads(lines[0])
        for l in lines[1:]:
            t = json.loads(l)
            tasks[t["task_id"]] = t
    best, rejected = {}, {}
    for ap in answer_paths:
        for n, l in enumerate(Path(ap).read_text(encoding="utf-8").splitlines(), 1):
            if not l.strip():
                continue
            where = f"{Path(ap).name}:{n}"
            try:
                a = json.loads(l)
                t = tasks[a["task_id"]]
                where = t["input"]["id"]
                validate_answer(a)
                for f in ("task_type", "input_hash", "variant", "prompt_version"):
                    if a[f] != t[f]:
                        raise ValidationError(f"{f} differs from the task's")
                if a["model"] != header["model"]:
                    raise ValidationError(f"model {a['model']!r} differs from the batch's {header['model']!r}")
                validate_rewrite_answer(a, t)
            except (ValueError, KeyError, ValidationError) as e:
                rejected.setdefault(where, []).append(str(e))
                continue
            eid = t["input"]["id"]
            if eid not in best or a["confidence"] > best[eid]["confidence"]:
                best[eid] = a
    for eid in best:
        rejected.pop(eid, None)
    out, changed = [], []
    for ev in read_jsonl(src):
        a = best.get(ev["id"])
        if a:
            ev = dict(ev, statement=a["rewritten"].strip(), provenance={**ev.get("provenance", {}), "previous_statement": ev["statement"]})
            changed.append(ev["id"])
        out.append(ev)
    Path(dst).write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in out), encoding="utf-8")
    ids = {t["input"]["id"] for t in tasks.values()}
    return {"changed": changed, "rejected": rejected, "missing": sorted(ids - set(best) - set(rejected))}
