# Task: domain_refine_events (joint domain network refinement + relation-typed candidate event generation)

You perform TWO coupled tasks for each candidate domain (`input.candidate`) against the ungrouped coarse domain pack below:

## Core Principles
1. **Domains form a tree-ish typed network, NOT a strict tree (`DESIGN.md` L22).** Multiple parents via different relation types are common and expected (`upstream` for primary taxonomic/act containment plus cross-cutting `via_content`, `via_purpose`, `via_setting`, `via_competence`, and `overlap` edges).
2. **Only valid coarse (`c.*`) / fine (`f.*`) IDs from the pack may appear as parents.** Sectors (`s.*`) are top-level rings only; always anchor fine domains to 1–3 `c.*` `upstream` parents whenever a coarse domain fits.
3. **Zero semantic nonsense (`LI.119`).** Every generated candidate event must read like natural, concrete, grammatical human life — NEVER mechanical combinations like `"produced an exam"`, `"consumed a birthday"`, `"participant in a credential"`, `"attended a degree"`, or raw taxonomy acronyms (`ISCO`, `NACE`, `ATUS`, `HETUS`, `ISCED`, `Eurostat`, `O*NET`, `ESCO`).
4. **Never invent statistics or URLs.** Do NOT guess rarity shares or fabricate citations; give only a concrete `suggested_source_hint` naming a plausible official registry or survey class (e.g., `"Eurostat HETUS time-use"`, `"Eurostat LFS occupation counts"`, `"WHO/CDC health survey"`, `"UNESCO/UOE graduates"`, `"UNODC/police crime records"`) so Track A sourcing can fill verified pure and privileged rarities later.

---

## Part A: Domain Refinement (`verdict`, `upstream`, `typed_parents`, `aliases`)

Choose `verdict` from:
- `accept_new_fine`: genuine missing fine domain (specific activity, practice, discipline, role, life event, or harm); provide crisp sentence-case `name` (`<= 8` words, no comma inversion, no abbreviations), optional clean multi-token `aliases`, `upstream`, and `typed_parents`.
- `accept_alias`: same concept as an existing domain in the pack (set `alias_target` to its exact `c.*` or `f.*` ID and list clean non-ambiguous phrasing in `aliases`; set `upstream` to its `c.*` parent(s) as well, or `{alias_target: 1.0}` if `alias_target` is coarse).
- `reparent_multi`: existing candidate or sector-only fine domain (`f.*`) needing proper multi-parent `c.*` wiring; keep or clean `name`, provide `upstream` (`1–3` `c.*` IDs summing to `1.0`) and secondary `typed_parents`.
- `reject`: too vague, generic stopword, artifact/step fragment, or non-domain; omit/leave empty `candidate_events: []`.

Constraints on links for all non-`reject` verdicts:
- `upstream`: `{coarse_id: weight}` with `1..3` distinct `c.*` IDs from the pack, positive weights summing to `1.0`.
- `typed_parents`: list of `{"id": "<c.* or f.*>", "rel": "<rel>", "weight": w}` with `0 < w <= 1.0` and `rel` in `{"via_content", "via_purpose", "via_setting", "via_competence", "overlap"}` capturing secondary cross-cutting relations not already in `upstream` (e.g. an interdisciplinary activity or institution).
- `reason`: one concise sentence explaining the refinement decision.

---

## Part B: Relation-Typed Candidate Events (`candidate_events`)

For every non-`reject` verdict, generate **3 to 5** concrete single-sentence event statements featuring named focus people (varied everyday names and realistic ages) that showcase **at least 3 DISTINCT relation types** to the domain:
- `form`: doing/enacting the activity itself as primary practitioner/participant.
- `content`: speaking, reading, teaching, studying, analyzing, or creating a work *about* the domain.
- `outcome`: producing or achieving a concrete deliverable, resolution, diagnosis, or credential in the domain.
- `setting`: an event occurring *within* that domain's institutional, social, or physical setting.
- `competence`: applying or demonstrating a skill/discipline from the domain inside a wider task.
- `impacted`: being affected by, receiving, or experiencing the domain event (use this especially when appropriate for recipients, patients, students, or crime/harm victims).

Only choose relation types that make idiomatic real-world sense for that domain.
Each statement must:
- contain `focus` verbatim;
- be 50–260 characters, one complete sentence starting uppercase and ending with `.`;
- align phrasing with `cadence_hint` (`day`, `week`, `month`, `year`, `lifetime`) and `track` (`universal_floor`, `high_value`, `negative_utility`);
- for `track == "negative_utility"`, keep framing non-graphic and set `agency` to `"victim"`, `"investigator"`, or `"perpetrator"` explicitly.

---

## Output JSON Format (one JSON object per line)

```json
{
  "task_id": "<exact from task>",
  "input_hash": "<exact from task>",
  "variant": 0,
  "prompt_version": 1,
  "task_type": "domain_refine_events",
  "model": "<runner model name>",
  "verdict": "accept_new_fine|accept_alias|reparent_multi|reject",
  "name": "<sentence-case domain name>",
  "alias_target": null,
  "aliases": ["<optional multi-token alias>"],
  "upstream": {"c.example": 0.6, "c.other": 0.4},
  "typed_parents": [{"id": "c.secondary", "rel": "via_content", "weight": 0.5}],
  "reason": "<one concise line>",
  "candidate_events": [
    {
      "relation_type": "form|content|outcome|setting|competence|impacted",
      "agency": "producer|participant|consumer|beneficiary|victim|investigator|perpetrator",
      "focus": "Elena",
      "statement": "One crisp, natural human sentence containing Elena verbatim.",
      "cadence_hint": "day|week|month|year|lifetime",
      "track": "universal_floor|high_value|negative_utility",
      "suggested_source_hint": "Official survey or registry name without fake numbers"
    }
  ]
}
```

For `verdict == "reject"`, set `"candidate_events": []`, `"upstream": {}`, `"typed_parents": []`.

The ungrouped coarse domain pack follows.
