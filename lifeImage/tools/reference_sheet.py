"""Reference categorisation sheet: the author's correction sheet (markdown) to and from machine-readable records (JSONL).

The sheet `data/gold/reference_drafts_v1.md` holds draft categorisations of held-out events (LI.71-LI.75 style, LI.76 quantities) for the
author to correct in place. This tool reads a sheet back into records and renders records as a sheet, so the draft sheet round-trips unchanged.

    python3 tools/reference_sheet.py parse  [--sheet S] [--out data/gold/reference_v1.jsonl] [--status author]
    python3 tools/reference_sheet.py render [--records data/gold/reference_drafts_v1.jsonl] [--out S]

Sheet format (one `## n. <item id> (...)` section per catalogue item; the parenthesis is regenerated from the catalogue and ignored on reading):
`statement:`, optional `translation:`, optional `skip` line, then either the facet lines of a single event or `### eN: <text>` sections, each with
`mode:`, optional `link: <part_of|causes|concurrent> eM`, `form:`, `content:`, `outcome:`, `setting:`, `competence:` (comma-separated, decreasing
weight; competence labels end in `(demonstrated)` or `(predicted)`; `not given` is an empty facet) and `quantities:` (`;`-separated `key value`:
start, end, duration `<number> <unit>`, recurrence, costs `none` or `<amount> <unit> <what>` joined by ` + `, repetition, world `blank`).
Statements and labels from these sheets are held out: they never enter `prompts/` (guarded by `tests/test_reference_sheet.py`).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DRAFT_SHEET = ROOT / "data/gold/reference_drafts_v1.md"
DRAFT_RECORDS = ROOT / "data/gold/reference_drafts_v1.jsonl"
AUTHOR_RECORDS = ROOT / "data/gold/reference_v1.jsonl"
CATALOGUE = ROOT / "data/events/catalogue_v1_heldout.jsonl"

FACETS = ("form", "content", "outcome", "setting", "competence")
MODES = ("occurred", "claim", "plan", "credential", "role", "self_assessment")
BASES = ("demonstrated", "predicted")
LINKS = ("part_of", "causes", "concurrent")
UNITS = ("second", "minute", "hour", "day", "week", "month", "year", "decade", "century", "generation")
EMPTY = "not given"
QUANTITY_KEYS = ("start", "end", "duration", "recurrence", "costs", "repetition", "world")

HEADER = (
    "# Reference categorisations v1: draft for the author\n"
    "Edit freely in place: delete wrong labels, add missing ones, reorder (most specific and heaviest first); competence labels end in "
    "(demonstrated) or (predicted).\n"
    'Write a line "skip" under an event\'s heading if it is unusable; "not given" leaves a facet empty; quantities keep their keys (world stays blank).\n'
)


class SheetError(ValueError):
    pass


def load_catalogue(path: Path = CATALOGUE) -> dict[str, dict]:
    return {r["id"]: r for r in (json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip())}


def _num(text: str):
    v = float(text)
    return int(v) if v.is_integer() and "." not in text else v


def _unit(text: str) -> str:
    u = text.lower()
    if u not in UNITS and u.endswith("s") and u[:-1] in UNITS:
        u = u[:-1]
    if u not in UNITS:
        raise SheetError(f"unknown duration unit {text!r}")
    return u


def parse_quantities(line: str) -> dict:
    q = {"timespan": {"start": None, "end": None, "duration": None, "recurrence": None, "span_unit": None},
         "costs": [], "counts": {"entity": "unknown", "world": None}}
    for part in (p.strip() for p in line.split(";")):
        if not part:
            continue
        key, _, value = part.partition(" ")
        key, value = key.lower(), value.strip()
        none = value.lower() in ("", "none", "-", "blank")
        if key not in QUANTITY_KEYS:
            raise SheetError(f"unknown quantity key {key!r}")
        if key in ("start", "end", "recurrence"):
            q["timespan"][key] = None if none else value
        elif key == "duration":
            if not none:
                m = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s+(\w+)", value)
                if not m:
                    raise SheetError(f"duration must be '<number> <unit>': {value!r}")
                unit = _unit(m.group(2))
                q["timespan"]["duration"] = {"value": _num(m.group(1)), "unit": unit}
                q["timespan"]["span_unit"] = unit
        elif key == "costs":
            if not none:
                for item in value.split(" + "):
                    m = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s+(\S+)\s*(.*)", item.strip())
                    if not m:
                        raise SheetError(f"cost must be '<amount> <unit> <what>': {item!r}")
                    q["costs"].append({"amount": _num(m.group(1)), "unit": m.group(2), "what": m.group(3)})
        elif key == "repetition":
            q["counts"]["entity"] = "unknown" if none else (int(value) if value.isdigit() else value)
        elif key == "world" and not none:
            raise SheetError("world stays blank: it is computed from data, never judged")
    return q


def parse_competence(text: str) -> list[dict]:
    out = []
    for label in _labels(text):
        m = re.fullmatch(r"(.+?)\s*\((demonstrated|predicted)\)", label)
        if not m:
            raise SheetError(f"competence label without (demonstrated) or (predicted): {label!r}")
        out.append({"label": m.group(1), "basis": m.group(2)})
    return out


def _labels(text: str) -> list[str]:
    text = text.strip()
    if text.lower() in (EMPTY, ""):
        return []
    return [t.strip() for t in text.split(",") if t.strip()]


def _new_event(eid: str, text: str) -> dict:
    return {"id": eid, "text": text, "mode": None, "links": [], **{f: [] for f in FACETS}, "quantities": None}


def _event_line(ev: dict, key: str, value: str, where: str):
    if key == "mode":
        if value not in MODES:
            raise SheetError(f"{where}: mode {value!r} not one of {MODES}")
        ev["mode"] = value
    elif key == "link":
        m = re.fullmatch(r"(\w+)\s+(e\d+)", value)
        if not m or m.group(1) not in LINKS:
            raise SheetError(f"{where}: link must be '<{'|'.join(LINKS)}> eN': {value!r}")
        ev["links"].append({"type": m.group(1), "other": m.group(2)})
    elif key == "competence":
        ev["competence"] = parse_competence(value)
    elif key in FACETS:
        ev[key] = _labels(value)
    elif key == "quantities":
        ev["quantities"] = parse_quantities(value)
    else:
        raise SheetError(f"{where}: unknown line {key!r}")


def parse_sheet(text: str, catalogue: dict | None = None, status: str = "author") -> list[dict]:
    catalogue = load_catalogue() if catalogue is None else catalogue
    records, item, ev = [], None, None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        where = f"line {n}"
        if line.startswith("## "):
            m = re.match(r"##\s+\d+\.\s+(\S+)", line)
            if not m:
                raise SheetError(f"{where}: item heading must be '## n. <id> (...)'")
            iid = m.group(1)
            if iid not in catalogue:
                raise SheetError(f"{where}: {iid} is not in the held-out catalogue")
            c = catalogue[iid]
            item = {"id": iid, "status": status, "statement": None, "lang": c["lang"], "scale_band": c["scale_band"],
                    "sector_hint": c["sector_hint"], "harm": c["harm"], "shapes": list(c["shapes"]), "events": []}
            records.append(item)
            ev = None
            continue
        if item is None or not line:
            continue
        if line.lower() == "skip" or line.lower().startswith("skip:"):
            item["status"] = "skip"
            item["skip_reason"] = line.partition(":")[2].strip() or None
            continue
        if line.startswith("### "):
            m = re.fullmatch(r"###\s+(e\d+):\s*(.+)", line)
            if not m:
                raise SheetError(f"{where}: event heading must be '### eN: <text>'")
            ev = _new_event(m.group(1), m.group(2))
            item["events"].append(ev)
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise SheetError(f"{where}: expected 'key: value', got {line!r}")
        key, value = key.strip().lower(), value.strip()
        if key == "statement":
            item["statement"] = value
        elif key == "translation":
            item["translation"] = value
        else:
            if ev is None:
                if item["events"]:
                    raise SheetError(f"{where}: facet line outside an event section")
                ev = _new_event("e1", None)
                item["events"].append(ev)
            _event_line(ev, key, value, where)
    for item in records:
        if item["statement"] is None:
            raise SheetError(f"{item['id']}: no statement")
        if item["statement"] != catalogue[item["id"]]["text"]:
            raise SheetError(f"{item['id']}: statement differs from the catalogue")
        for ev in item["events"]:
            if ev["text"] is None:
                ev["text"] = item["statement"]
            if item["status"] != "skip":
                if ev["mode"] is None:
                    raise SheetError(f"{item['id']} {ev['id']}: no mode")
                if ev["quantities"] is None:
                    raise SheetError(f"{item['id']} {ev['id']}: no quantities")
    return records


def _fmt_num(v) -> str:
    return str(v)


def render_quantities(q: dict) -> str:
    ts, parts = q["timespan"], []
    for key in ("start", "end"):
        if ts.get(key) is not None:
            parts.append(f"{key} {ts[key]}")
    d = ts.get("duration")
    parts.append(f"duration {_fmt_num(d['value'])} {d['unit']}" if d else "duration none")
    parts.append(f"recurrence {ts['recurrence']}" if ts.get("recurrence") else "recurrence none")
    costs = " + ".join(f"{_fmt_num(c['amount'])} {c['unit']} {c['what']}".rstrip() for c in q["costs"])
    parts.append(f"costs {costs}" if costs else "costs none")
    parts.append(f"repetition {q['counts']['entity']}")
    parts.append("world blank")
    return "; ".join(parts)


def _heading_meta(item: dict) -> str:
    bits = [item["scale_band"], item["sector_hint"].removeprefix("s."), item["lang"]]
    if item["harm"]:
        bits.append("harm event")
    bits += item["shapes"]
    return ", ".join(bits)


def _render_event(ev: dict, lines: list[str]):
    lines.append(f"mode: {ev['mode']}")
    for link in ev["links"]:
        lines.append(f"link: {link['type']} {link['other']}")
    for f in FACETS:
        if f == "competence":
            labels = [f"{c['label']} ({c['basis']})" for c in ev[f]]
        else:
            labels = ev[f]
        lines.append(f"{f}: {', '.join(labels) if labels else EMPTY}")
    lines.append(f"quantities: {render_quantities(ev['quantities'])}")


def render_sheet(records: list[dict]) -> str:
    out = [HEADER]
    for n, item in enumerate(records, 1):
        lines = [f"## {n}. {item['id']} ({_heading_meta(item)})", f"statement: {item['statement']}"]
        if item.get("translation"):
            lines.append(f"translation: {item['translation']}")
        if item["status"] == "skip":
            lines.append(f"skip: {item['skip_reason']}" if item.get("skip_reason") else "skip")
        if len(item["events"]) == 1 and item["events"][0]["text"] == item["statement"]:
            _render_event(item["events"][0], lines)
        else:
            for ev in item["events"]:
                lines += ["", f"### {ev['id']}: {ev['text']}"]
                _render_event(ev, lines)
        out.append("\n".join(lines) + "\n")
    return "\n".join(out)


def write_jsonl(records: list[dict], path: Path):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("parse", help="read a (corrected) sheet into records")
    p.add_argument("--sheet", type=Path, default=DRAFT_SHEET)
    p.add_argument("--out", type=Path, default=AUTHOR_RECORDS)
    p.add_argument("--status", default="author", help="status of the records that are not skipped (author; draft for the draft sheet)")
    r = sub.add_parser("render", help="render records as a sheet")
    r.add_argument("--records", type=Path, default=DRAFT_RECORDS)
    r.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    if a.cmd == "parse":
        records = parse_sheet(a.sheet.read_text(encoding="utf-8"), status=a.status)
        write_jsonl(records, a.out)
        kept = sum(r["status"] != "skip" for r in records)
        print(f"{a.out}: {len(records)} items ({kept} kept, {len(records) - kept} skipped), "
              f"{sum(len(r['events']) for r in records)} events")
    else:
        text = render_sheet(read_jsonl(a.records))
        if a.out:
            a.out.write_text(text, encoding="utf-8")
        else:
            sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
