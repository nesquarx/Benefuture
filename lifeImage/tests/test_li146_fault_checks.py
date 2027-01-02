"""Categorical faults of the 10k-act milestone review (LI.122): acts built from the real faulty labels in the bank."""
import json

from lifeimage import li146_credential_attach as attach
from lifeimage import li146_extractor as ext
from tools import li146_bank_build as bb
from tools import li146_grow_guard as guard


def _act(span, verb, actor="focus", status="occurred", agency="producer", form=(), content=(), **kw):
    return {"span": span, "verb": verb, "actor": actor, "status": status, "agency": agency,
            "relations": {"form": list(form), "content": list(content), "outcome": [], "setting": []},
            "outcome_text": "", "outcome_strength": None, "no_leaf_fits": not (form or content), "life_stage": "adult",
            "confidence": 0.9, **kw}


def _row(focus, *acts, rid="r1"):
    return {"id": rid, "focus": focus, "text": " ".join(a["span"] for a in acts), "life_stage": "adult",
            "acts": list(acts), "new_domains": []}


IDS = {"f.x"}


def _lint(focus, *acts):
    return bb.lint_bank_records([_row(focus, *acts)], IDS)


def _pre(focus, *acts):
    return guard._precheck_bank_item(_row(focus, *acts), IDS, set(), set())


# --- G fragment / vacuous acts
FRAGMENTS = [
    ("Nadia Murad", _act("as a result of her work", "work", form=["f.x"])),
    ("unnamed subject", _act("the artist continues up the rising trajectory", "continues", status="ongoing")),
    ("Alicia Vela-Bailey", _act("stunt performer", "performed", form=["f.x"])),
]
NOT_FRAGMENTS = [
    ("Nadia Murad", _act("Murad has received serious threats to her safety as a result of her work", "received", form=["f.x"])),
    ("I", _act("Held role: Lecturer in Nursing at King's College (1993–1996)", "held role", form=["f.x"])),
    ("Nelson Mandela", _act("he continued his studies in Johannesburg", "continued", form=["f.x"])),
    ("X", _act("She remained in Paris until 1900", "remained")),
    ("Mayo Clinic", _act("the court sided with the agency and required tax to be deducted going forward", "sided")),
]


def test_g_fragments_counted_and_flagged():
    for focus, a in FRAGMENTS:
        assert _lint(focus, a)["fragment_act"] == 1, a["span"]
        v = _pre(focus, a)
        assert v and v["verdict"] == "bad" and v["category"] == "fragment_act", a["span"]
    for focus, a in NOT_FRAGMENTS:
        assert _lint(focus, a)["fragment_act"] == 0, a["span"]


# --- H roles read as degrees
ROLE_SPANS = [
    "Held role: PhD Fellow at Western Norway University of Applied Sciences (2018–2022)",
    "Held role: PhD Candidate/ Course Instructor at KU Leuven (2017–2022)",
    "Held role: PhD Researcher (Fashion Design) at Jiangnan University (2016–2021)",
    "PhD student at Karolinska Institutet",
    "I am Abuzar Gudarz Qale Noei, a PhD student in international law.",
]
COMPLETIONS = [
    "She received her PhD in physics while a research fellow at MIT",
    "PhD in Nursing, University of York, 2015",
    "Dr Lee holds a PhD and is a lecturer at Leeds",
]


def test_h_role_never_attaches_a_degree():
    for span in ROLE_SPANS:
        a = _act(span, "held role", agency="participant", content=["f.x"])
        attach.attach_credential(a)
        assert "credential" not in a, span
        assert _lint("I", a)["role_as_credential"] == 0 and _lint("I", a)["credential_missing"] == 0, span
    for span in COMPLETIONS:
        a = _act(span, "received", agency="beneficiary", content=["f.x"])
        attach.attach_credential(a)
        assert a.get("credential", {}).get("record") == "cred.isced.8_doctorate", span


def test_h_role_credential_in_bank_is_counted_and_flagged():
    a = _act(ROLE_SPANS[0], "held role", agency="participant", content=["f.x"],
             credential={"record": "cred.isced.8_doctorate", "patch": None, "scores": None, "score_source": None,
                         "migrated_from": "words"})
    assert _lint("I", a)["role_as_credential"] == 1
    assert guard._precheck_bank_item(_row("I", a), IDS, set(), set())["category"] == "role_as_credential"


# --- D outcome missing on results
SERENA = _act("she and Venus won the doubles event at the Australian Open", "won", agency="participant", form=["f.x"])
FLOP = _act("Lamarr returned to MGM for a film noir with John Hodiak, A Lady Without Passport (1950), which flopped.",
            "returned", agency="participant", form=["f.x"])


def test_d_result_without_outcome():
    for focus, a in (("Serena Williams", SERENA), ("Hedy Lamarr", FLOP)):
        assert _lint(focus, a)["result_without_outcome"] == 1
        assert _pre(focus, a)["category"] == "result_without_outcome"
    for a in (_act("he hoped to win the title", "hoped", status="planned"),
              _act("She won the title", "won", outcome_strength="strong", form=["f.x"])):
        assert _lint("X", a)["result_without_outcome"] == 0


def test_d_strength_fixed_by_the_verb_only():
    from lifeimage import li146_fault_checks as fc
    a = json.loads(json.dumps(SERENA))
    assert fc.fix_result_strength(a) and a["outcome_strength"] == "strong" and a["relations"]["outcome"] == []
    b = json.loads(json.dumps(FLOP))
    assert not fc.fix_result_strength(b) and b["outcome_strength"] is None


# --- B act by another ascribed to the focus
BY_OTHERS = [
    ("Johann Sebastian Bach", _act("Scheibe suggested he write less complex music", "composed", form=["f.x"])),
    ("Rabindranath Tagore", _act("the annual Tagore Festival held in Urbana, Illinois (US)", "held", agency="participant",
                                 form=["f.x"])),
]
OWN = [
    ("Nelson Mandela", _act("Mandela marched in August 1943 in support of a successful bus boycott", "marched")),
    ("Serena Williams", SERENA),
    ("Viswanathan Anand", _act("He faced Carlsen in the world championship match in Sochi", "faced")),
    ("I", _act("Held role: Lecturer in Nursing at King's College (1993–1996)", "held role")),
    ("Acme Corp", _act("The company launched a new product", "launched")),
    ("Cesar Chavez", _act("The family spoke Spanish", "spoke")),
    ("John Dewey", _act("In 1894 Dewey founded the Laboratory School", "founded")),
    ("Marie Curie", _act("Together with Pierre Curie, she discovered polonium", "discovered")),
]


def test_b_act_of_another():
    for focus, a in BY_OTHERS:
        assert _lint(focus, a)["act_of_another"] == 1, a["span"]
        assert _pre(focus, a)["category"] == "act_of_another"
    for focus, a in OWN:
        assert _lint(focus, a)["act_of_another"] == 0, a["span"]


# --- A wrong sense (the rule, with a stand-in embedder; the calibrated figures are in li146_sense)
class _Embedder:
    prompts: dict = {}

    def __init__(self, table):
        self.table = table

    def encode(self, texts, **kw):
        return [self.table.get(t, [0.0, 1.0]) for t in texts]


def _sense_graph():
    nodes = [{"id": "f.social_work", "label": "Social work", "description": "d"}]
    nodes += [{"id": f"f.n{i:03d}", "label": f"N{i}", "description": "d"} for i in range(120)]
    return {"nodes": nodes, "edges": []}


def test_a_far_sense_flagged_and_guarded():
    from lifeimage import li146_sense as sense
    span = "Mandela marched in August 1943 in support of a successful bus boycott"
    table = {span: [1.0, 0.0], "Social work. d": [0.6, 0.8]}
    table.update({f"N{i}. d": [0.9, 0.4359] for i in range(120)})
    scorer = sense.SenseScorer(_sense_graph(), embedder=_Embedder(table))
    a = _act(span, "marched", form=["f.social_work"])
    assert [f["domain"] for f in scorer.flags(a)] == ["f.social_work"]
    assert not scorer.flags(_act(span, "marched", form=["f.n001"]))
    ids = {n["id"] for n in _sense_graph()["nodes"]}
    assert bb.lint_bank_records([_row("Nelson Mandela", a)], ids, sense=scorer)["sense_suspect"] == 1
    v = guard._precheck_bank_item(_row("Nelson Mandela", a), ids, set(), set(), sense=scorer)
    assert v["verdict"] == "bad" and v["category"] == "sense_suspect"


# --- extractor: the same normalisation
def test_extractor_normalises_flagged_acts():
    from lifeimage import li146_fault_checks as fc
    acts = [FRAGMENTS[1][1], dict(BY_OTHERS[0][1]), json.loads(json.dumps(SERENA))]
    out = fc.normalise_acts(json.loads(json.dumps(acts)), "Johann Sebastian Bach")
    assert [a["span"] for a in out] == [acts[1]["span"], acts[2]["span"]]  # vacuous act without relations dropped
    assert out[0]["needs_review"] and out[0]["confidence"] <= 0.5
    assert out[1]["outcome_strength"] == "strong" and out[1]["needs_review"]
    assert ext.fault_checks is fc


def test_apply_fixes_the_mechanical_part_once(tmp_path):
    from tools import li146_fault_apply as ap
    fellow = _act(ROLE_SPANS[0], "held role", agency="participant", content=["f.x"], outcome_text="completed PhD studies",
                  outcome_strength="strong",
                  credential={"record": "cred.isced.8_doctorate", "patch": None, "scores": None, "score_source": None,
                              "migrated_from": "words"})
    rows = [_row("Serena Williams", json.loads(json.dumps(FRAGMENTS[1][1])), json.loads(json.dumps(SERENA)), fellow)]
    rows[0]["text"] = " ".join(a["span"] for a in rows[0]["acts"])
    bank, queue = tmp_path / "bank.jsonl", tmp_path / "queue.jsonl"
    bank.write_text(json.dumps(rows[0]) + "\n", encoding="utf-8")
    args = [str(bank), "--apply", "--no-sense", "--queue", str(queue)]
    assert ap.main(args) == 0
    first = (bank.read_text(), queue.read_text())
    acts = json.loads(first[0])["acts"]
    assert [a["span"] for a in acts] == [SERENA["span"], ROLE_SPANS[0]]
    assert acts[0]["outcome_strength"] == "strong" and "credential" not in acts[1]
    assert acts[1]["outcome_text"] == "" and acts[1]["outcome_strength"] is None
    assert {json.loads(x)["category"] for x in first[1].splitlines()} == {"result_without_outcome"}
    assert ap.main(args) == 0 and (bank.read_text(), queue.read_text()) == first
