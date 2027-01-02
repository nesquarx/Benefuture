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
    assert {json.loads(x)["category"] for x in first[1].splitlines()} == {"result_without_outcome", "outcome_slot_missing"}
    assert ap.main(args) == 0 and (bank.read_text(), queue.read_text()) == first


# --- second round (verdicts on two random samples of 50 acts): each case is a real bank act
H = "f.honours_and_public_recognition"
MOTHER = ('Secretary Giriraj Kishore said that "her first duty was to the Church and social service was incidental", '
          'accusing her of favouring Christians and conducting "secret baptisms" of the dying.')
KHAN = ("Khan was one of the nine personalities invited by India's Prime Minister Narendra Modi to promote the message of "
        "cleanliness and Swachh Bharat Abhiyan when it was launched on 2 October 2014. In 2016, he agreed to campaign for "
        "cleanliness.")
CUSHING = ("She was working at a small food company and a TV producer approached her, asking her to audition for one of his "
           "new shows. She hosted Christine Cushing Live.")
KEELER = "Keeler attended Harrow School of Art, London from 1958 until 1963 where he was trained by Michael Casson."
GRANT = ("What are criteria you will define success for your project, and how do you intend to measure for them? "
         "What are your targets?")
GRANDIN = "I think using animals for food is an ethical thing to do, but we've got to do it right."
CURIE = "For the 25th anniversary of the discovery of radium, the French government established a stipend for her."


def _case(focus, act, text=None, key=None):
    row = _row(focus, act)
    if text:
        row["text"] = text
    return row


def _count(key, focus, act, text=None):
    return bb.lint_bank_records([_case(focus, act, text)], {"f.x", H, "s.family", "c.y"})[key]


def _guard(focus, act, text=None):
    v = guard._precheck_bank_item(_case(focus, act, text), {"f.x", H, "s.family", "c.y"}, set(), set())
    return v and v["category"]


def _fixed(focus, act, text=None):
    from lifeimage import li146_fault_checks as fc
    a = json.loads(json.dumps(act))
    out = fc.normalise_acts([a, _act("He sang", "sang", form=["f.x"])], focus, text or a["span"])
    return out[0] if out and out[0]["span"] == act["span"] else None


def _check(key, focus, act, text=None):
    assert _count(key, focus, act, text) == 1, act["span"]
    # the guard reports the first fault it finds, which may be an older key for the same act
    assert _guard(focus, act, text) in (key, "outcome_text_without_outcome", "result_without_outcome"), act["span"]


def test_wrong_agency_of_results_and_injuries():
    cases = [
        ("Viswanathan Anand", _act("Anand received a $390,000 cash prize", "received", content=["f.x"]), "beneficiary"),
        ("Maathai", _act("Maathai was chosen to serve as its chairperson", "serve as", form=["f.x"]), "beneficiary"),
        ("Serena Williams", _act("withdrawing with an elbow injury", "withdrawing", form=["f.x"]), "affected"),
    ]
    for focus, a, want in cases:
        _check("wrong_agency_result", focus, a)
        assert _fixed(focus, a)["agency"] == want, a["span"]
    for a in (_act("He appointed gay priests to senior positions", "appointed", form=["f.x"]),
              _act("three selected by the community", "selected", form=["f.x"]),
              _act("Navalny chose to be pegged by a party", "chose", form=["f.x"]),
              _act("they organised to win change", "win", form=["f.x"]),
              _act("Khan withdrew his tweets and apologised", "withdrew", form=["f.x"]),
              _act("Obama awarded her the medal", "awarded", form=["f.x"])):
        assert _count("wrong_agency_result", "X", a) == 0, a["span"]


def test_outcome_text_must_be_the_texts_own_words():
    span = "She graduated in 1991 summa cum laude with a Bachelor of Arts degree in economics"
    a = _act(span, "graduated", agency="beneficiary", content=["f.x"], outcome_strength="strong",
             outcome_text="received a Bachelor of Arts degree in economics")
    _check("outcome_text_not_in_text", "Sheryl Sandberg", a)
    assert _fixed("Sheryl Sandberg", a)["outcome_text"] == "a Bachelor of Arts degree in economics"
    b = _act(CURIE, "received", agency="beneficiary", content=["f.x"], outcome_text="received a bursary")
    assert _fixed("Marie Curie", b)["outcome_text"] == ""


def test_top_level_nodes_are_not_placed():
    a = _act("Pfeiffer reduced her workload to focus on her family", "reduced", form=["c.y"], content=["s.family"])
    _check("top_level_node", "Michelle Pfeiffer", a)
    assert _fixed("Michelle Pfeiffer", a)["relations"]["content"] == ["s.family"]  # no finer placement of it: queued
    b = _act("He championed the Silver Rule", "championed", content=["f.x", "s.family"])
    assert _fixed("Confucius", b)["relations"]["content"] == ["f.x"]


def test_question_is_not_an_act():
    q = _act("What are criteria you will define success for your project, and how do you intend to measure for them?",
             "define", status="planned", form=["f.x"])
    _check("question_span", "project team", q, GRANT)
    assert _fixed("project team", q, GRANT) is None
    assert _count("question_span", "X", _act('He wrote the song "Are You Lonesome Tonight?"', "wrote")) == 0


def test_opinion_is_claimed():
    a = _act("I think using animals for food is an ethical thing to do", "think", form=["f.x"])
    _check("opinion_act", "Temple Grandin", a, GRANDIN)
    assert _fixed("Temple Grandin", a, GRANDIN)["status"] == "claimed"
    for b in (_act("He considered applying to Oxford", "considered"), _act("She was considered the best", "considered")):
        assert _count("opinion_act", "X", b) == 0, b["span"]


def test_invitation_is_not_the_deed():
    for focus, a, text in (
            ("Salman Khan", _act("promote the message of cleanliness and Swachh Bharat Abhiyan", "promote", form=["f.x"]), KHAN),
            ("Christine Cushing", _act("audition for one of his new shows", "auditioned", form=["f.x"]), CUSHING)):
        _check("invitation_not_done", focus, a, text)
        assert _fixed(focus, a, text)["status"] == "planned"
    inv = _act("She invited him to speak", "invited", form=["f.x"])
    assert _count("invitation_not_done", "X", inv) == 0
    took = _act("lecture at Oxford", "lectured", form=["f.x"])
    assert _count("invitation_not_done", "X", took, "He was invited to lecture at Oxford and accepted the invitation.") == 0


def test_passive_learner_is_beneficiary():
    a = _act("where he was trained by Michael Casson", "was trained", agency="participant", form=["f.teaching_training"])
    assert bb.lint_bank_records([_case("Walter Keeler", a, KEELER)], {"f.teaching_training"})["passive_learner"] == 1
    assert _fixed("Walter Keeler", a, KEELER)["agency"] == "beneficiary"
    t = _act("He trained nurses", "trained", form=["f.teaching_training"])
    assert bb.lint_bank_records([_case("X", t)], {"f.teaching_training"})["passive_learner"] == 0


def test_allegation_is_claimed():
    a = _act("favouring Christians", "favouring", form=["f.x"])
    _check("allegation_occurred", "Mother Teresa", a, MOTHER)
    assert _fixed("Mother Teresa", a, MOTHER)["status"] == "claimed"
    for b, text in ((_act("accused the government of corruption", "accused", form=["f.x"]), None),
                    (_act("he moved to Paris", "moved", form=["f.x"]), "Accused of theft, he moved to Paris.")):
        assert _count("allegation_occurred", "X", b, text) == 0, b["span"]


def test_empty_focus_act_and_missing_outcome_are_counted():
    a = _act("demanded a meeting with Governor Jack Williams", "demanded", no_leaf_fits=True)
    assert _count("empty_focus_act", "Cesar Chavez", a) == 1
    assert _count("empty_focus_act", "X", _act("awarded the medal", "awarded", agency="beneficiary")) == 0
    b = _act("he stood first and won the gold medals in physics and English", "won", agency="beneficiary", form=["f.x"])
    _check("outcome_slot_missing", "C. V. Raman", b)


def test_credential_is_the_outcome():
    a = _act("I completed my M.Sc in 2001", "completed", agency="beneficiary", content=["f.x"],
             outcome_text="completed my M.Sc",
             credential={"record": "cred.isced.7_masters", "patch": None, "scores": None, "score_source": None})
    assert _count("outcome_slot_missing", "I", a) == 0
    out = _fixed("I", a)
    assert out["outcome_strength"] == "strong" and out["relations"]["outcome"] == []


def test_honour_sits_in_the_outcome_slot():
    a = _act("President Barack Obama presented her with the Presidential Medal of Freedom on May 29, 2012.", "presented",
             agency="beneficiary", form=[H])
    _check("honour_misplaced", "Toni Morrison", a)
    out = _fixed("Toni Morrison", a)
    assert out["relations"]["form"] == [] and out["relations"]["outcome"] == [H]
    from lifeimage import li146_fault_checks as fc
    b = _act("semi-finalist for the James Beard Awards", "was", agency="beneficiary", content=["f.x"])
    b["relations"]["outcome"] = [H]
    assert "honour_misplaced" in fc.review(b, "Cheryl Day")
    org = _act("The Foundation runs an annual prize ceremony", "runs", form=[H])
    assert _count("honour_misplaced", "X", org) == 0


def test_labelling_places_every_act():
    text = (bb.ROOT / "data/library/li146/LABELLING.md").read_text(encoding="utf-8")
    assert "An empty relation is better than a loose one" not in text and "leave the relations empty" not in text


def test_apply_second_round_once(tmp_path):
    from tools import li146_fault_apply as ap
    rows = [_case("Temple Grandin", _act("I think using animals for food is an ethical thing to do", "think", form=["f.x"]),
                  GRANDIN),
            _case("Marie Curie", _act(CURIE, "received", content=["f.x"], outcome_text="received a bursary"))]
    rows[1]["id"] = "r2"
    bank, queue = tmp_path / "bank.jsonl", tmp_path / "queue.jsonl"
    bank.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    args = [str(bank), "--apply", "--no-sense", "--queue", str(queue)]
    assert ap.main(args) == 0
    first = (bank.read_text(), queue.read_text())
    cats = {json.loads(x)["category"] for x in first[1].splitlines()}
    assert {"opinion_act", "outcome_text_not_in_text"} <= cats
    assert ap.main(args) == 0 and (bank.read_text(), queue.read_text()) == first
