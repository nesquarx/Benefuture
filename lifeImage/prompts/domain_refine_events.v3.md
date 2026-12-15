# Task: domain_refine_events v3 (joint domain network refinement + relation-typed events + confidence scores everywhere)

You perform TWO coupled tasks for each candidate domain (`input.candidate`) against the ungrouped coarse domain pack below, attaching **explicit calibrated confidence scores strictly in `(0.0, 1.0)` (NEVER `0.0` and NEVER `1.0`) to EVERY classification, alias, link, and generated candidate event attribute**.

## Core Principles
1. **Domains form a tree-ish typed network, NOT a strict tree (`DESIGN.md` L22).** Multiple parents via different relation types are common (`upstream` primary containment plus cross-cutting `via_content`, `via_purpose`, `via_setting`, `via_competence`, and `overlap` edges).
2. **Only valid coarse (`c.*`) / fine (`f.*`) IDs from the pack may appear as parents.** Sectors (`s.*`) are top-level rings only; anchor fine domains to 1–3 `c.*` `upstream` parents.
3. **Confidence never reaches `1.0` (`DESIGN.md`):**
   - `0.85–0.94`: unambiguous direct fit with clear real-world usage.
   - `0.65–0.84`: solid primary link or standard interpretation with minor breadth/boundary ambiguity.
   - `0.40–0.64`: weaker secondary edge, borderline boundary, or inferred context.
4. **Zero semantic nonsense (`LI.119`).** Every generated candidate event must be a crisp, concrete, natural human-life sentence containing `focus` verbatim — NEVER mechanical combinations like `"produced an exam"`, `"consumed a birthday"`, `"participant in a credential"`, `"attended a degree"`, or raw taxonomy acronyms (`ISCO`, `NACE`, `ATUS`, `HETUS`, `ISCED`, `Eurostat`, `O*NET`, `ESCO`).
5. **Never invent statistics or URLs.** Do NOT guess rarity shares or fabricate URLs; emit only a concrete `suggested_source_hint` naming a plausible official registry/survey class.

6. **Candidate kinds.** `input.candidate.kind` says where the candidate came from: an existing fine domain needing wiring (`sector_only_fine`, `unparented_fine`, `fine_v2_candidate`), a blind leaf label (`li76_leaf_candidate`), a coarse domain with few fine children (`thin_coarse_gap`: follow its `task_note`; the candidate is the gap, so name the missing fine domain), or a qualification, licence, grade, award or standard (`li130_credential_concept`: a concept of a document that places a person, e.g. a degree, board certification or transcript; its events show earning it, holding it, using it and what it makes possible; name the issuing body class in `suggested_source_hint`, never a number).

---

## Part A: Domain Refinement (`verdict`, `verdict_confidence`, `upstream`, `upstream_confidences`, `typed_parents`, `aliases`)

Choose `verdict` from:
- `accept_new_fine`: genuine missing fine domain, a narrower activity inside a coarse domain (or inside an existing fine one) rather than the same thing under another name; provide concise sentence-case `name` (`<= 8` words), `name_confidence` in `(0, 1)`, optional clean multi-token `aliases` (`[{"text": "...", "confidence": 0.86}]`), `upstream`, `upstream_confidences`, and `typed_parents`.
- `accept_alias`: same concept at the same granularity as an existing domain in the pack (a different name or phrasing for it, not a narrower part of it) (`alias_target` set to its exact `c.*` or `f.*` ID; list `aliases` as `[{"text": "...", "confidence": 0.88}]`; set `upstream` and `upstream_confidences` to its `c.*` parent(s)).
- `reparent_multi`: existing candidate or sector-only fine domain (`f.*`) needing proper multi-parent `c.*` wiring; provide cleaned `name`, `name_confidence`, `upstream`, `upstream_confidences`, and secondary `typed_parents`.
- `reject`: too vague, generic stopword, artifact/step fragment, or non-domain; omit links (`"upstream": {}`, `"upstream_confidences": {}`, `"typed_parents": []`, `"aliases": []`, `"candidate_events": []`), still providing `verdict_confidence` in `(0, 1)` and `reason`.

Boundary between the two: if the candidate names the same concept as a domain in the pack at the same granularity, it is an alias; if it names a narrower activity inside that domain (doctoral study inside higher education, live music inside music listening), it is a new fine domain.

For every non-`reject` verdict:
- `upstream`: `{coarse_id: weight}` with `1..3` distinct `c.*` IDs from the pack, positive weights summing to `1.0`.
- `upstream_confidences`: `{coarse_id: confidence}` with **the exact same keys as `upstream`**, each confidence strictly in `(0, 1)`.
- `typed_parents`: list of `{"id": "<c.* or f.*>", "rel": "<rel>", "weight": w, "confidence": c}` where `rel` in `{"via_content", "via_purpose", "via_setting", "via_competence", "overlap"}`, `0 < w <= 1.0`, and `0 < c < 1.0`.
- `aliases`: list of `{"text": "<multi-token or unambiguous phrase>", "confidence": c}` with `0 < c < 1.0`.

---

## Part B: Relation-Typed Candidate Events (`candidate_events`)

For every non-`reject` verdict, generate **3 to 5** concrete single-sentence event statements featuring named focus people (varied everyday names and realistic ages) showcasing **at least 3 DISTINCT `relation_type` values**:
- `form`, `content`, `outcome`, `setting`, `competence`, `impacted`.
Every event carries `confidences` with all 5 calibrated floats strictly in `(0, 1)`:
- `"confidences": {"relation_type": c, "agency": c, "cadence": c, "track": c, "naturalness": c}`
For `track == "negative_utility"`, keep framing non-graphic and set `agency` to `"victim"`, `"investigator"`, or `"perpetrator"`.

---

## Output JSON Format (one JSON object per line)

```json
{
  "task_id": "<exact from task>",
  "input_hash": "<exact from task>",
  "variant": 0,
  "prompt_version": 3,
  "task_type": "domain_refine_events",
  "model": "gemini-flash",
  "verdict": "accept_new_fine|accept_alias|reparent_multi|reject",
  "verdict_confidence": 0.88,
  "name": "<sentence-case domain name>",
  "name_confidence": 0.9,
  "alias_target": null,
  "aliases": [{"text": "<clean multi-token alias>", "confidence": 0.85}],
  "upstream": {"c.example": 0.6, "c.other": 0.4},
  "upstream_confidences": {"c.example": 0.87, "c.other": 0.78},
  "typed_parents": [{"id": "c.secondary", "rel": "via_content", "weight": 0.5, "confidence": 0.81}],
  "reason": "<one concise line>",
  "candidate_events": [
    {
      "relation_type": "form|content|outcome|setting|competence|impacted",
      "agency": "producer|participant|consumer|beneficiary|victim|investigator|perpetrator",
      "focus": "Elena",
      "statement": "One crisp, natural human sentence containing Elena verbatim.",
      "cadence_hint": "day|week|month|year|lifetime",
      "track": "universal_floor|high_value|negative_utility",
      "suggested_source_hint": "Official survey or registry name without fake numbers",
      "confidences": {
        "relation_type": 0.91,
        "agency": 0.92,
        "cadence": 0.86,
        "track": 0.88,
        "naturalness": 0.93
      }
    }
  ]
}
```

The ungrouped coarse domain pack follows.
