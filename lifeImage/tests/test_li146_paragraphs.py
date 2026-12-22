"""LI.146: the tuning and sealed paragraphs are drawn by code, and no person is in both."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("li146", Path(__file__).resolve().parents[1] / "tools/li146_paragraphs.py")
li = importlib.util.module_from_spec(spec)
spec.loader.exec_module(li)


def person(i, split, source):
    return {"slug": f"{source}{i}", "title": f"T{i}", "split": split, "source": source, "paragraphs": [{"index": 0, "text": "word " * 10}, {"index": 1, "text": "word " * 60}]}


def test_sets_are_disjoint_by_person_balanced_by_source_and_repeatable():
    people = [person(i, s, src) for i in range(40) for s, src in (("train", "wikipedia"), ("held_out", "wikipedia"), ("train", "bios"), ("held_out", "bios"))]
    for i, p in enumerate(people):
        p["slug"] += f"_{i}"
    dev, test = li.draw(people, 20)
    assert (dev, test) == li.draw(people[::-1], 20)
    assert len(dev) == len(test) == 20 and not {r["person"] for r in dev} & {r["person"] for r in test}
    assert sum(r["source"] == "wikipedia" for r in dev) == 10
    assert all(len(r["text"].split()) == 60 for r in dev + test)
    assert len({r["source"] for r in dev[:10]}) == 2
