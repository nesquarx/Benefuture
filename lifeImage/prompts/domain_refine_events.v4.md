# Task: domain_refine_events v4 (joint domain network refinement + universal cross-cutting sidelinks + relation-typed events + confidence scores everywhere)

You perform TWO coupled tasks for each candidate domain (`input.candidate`) against the ungrouped coarse domain pack below (plus `input.fine_neighbors`, when supplied), attaching **explicit calibrated confidence scores strictly in `(0.0, 1.0)` (NEVER `0.0` and NEVER `1.0`) to EVERY classification, alias, link, and generated candidate event attribute**.

## Core Principles
1. **Domains form a typed multi-relational network, NOT a strict tree (`DESIGN.md` L22).**
   - `upstream` (`1..3` `c.*` parents) governs **2D spatial map placement**.
   - `typed_parents` (`via_content`, `via_purpose`, `via_setting`, `via_competence`, `overlap`) captures **non-spatial cross-cutting knowledge/skill/experience relations**. Cross-cut linked domains do NOT need to sit near each other on the 2D circle!
2. **Universal Cross-Cutting Domain Inference Principle (REQUIRED across ALL life domains):**
   - Ask: *"Given an event in this domain is true as stated, what are ALL domains we may infer this entity has gained knowledge, skill, or experience about?"*
   - Diverse universal examples:
     1. *Language & Region* (`Tibetology` / Tibetan language): `upstream` near `c.arts_humanities_studies`/`c.linguistics_literature`; non-spatial `typed_parents` link to **Tibet** (`f.region_tibet` / `c.geography_science`), **languages/linguistics** (`f.language_linguistics`), `c.cultural_identity`, `c.history_science`.
     2. *Social Interaction & Caregiving* (e.g., `Eldercare` / `Parenting`): `upstream` near `c.eldercare`/`c.childcare_other`; `typed_parents` link across to `c.medical_care`, `c.personal_finance`, `c.legal_system`, `c.nutrition_diet`.
     3. *Workplace, Commerce & Public Affairs* (e.g., `Artisanal bakery operation` / `Tenants union organizing`): `typed_parents` link across to `c.business_science`, `c.public_health_science`, `c.legal_system`, `c.public_administration`, `c.housing_shelter`.
   - Never use `typed_parents` just to mirror `upstream`. `typed_parents` MUST capture **cross-cutting domains NOT already in `upstream`**.
3. **Only valid coarse (`c.*`) / fine (`f.*`) IDs from the pack or `input.fine_neighbors` may appear as parents.** Sectors (`s.*`) are top-level rings only; anchor fine domains to `1..3` `c.*` `upstream` parents, and link to `c.*` OR `f.*` targets in `typed_parents`.
4. **Confidence never reaches `1.0` (`DESIGN.md`):**
   - `0.85–0.94`: unambiguous direct fit with clear real-world usage.
   - `0.65–0.84`: solid primary link or standard interpretation with minor breadth/boundary ambiguity.
   - `0.40–0.64`: weaker secondary edge, borderline boundary, or inferred context.
5. **Zero semantic nonsense (`LI.119`).** Every generated candidate event must be a crisp, concrete, natural human-life sentence containing `focus` verbatim — NEVER mechanical combinations like `"produced an exam"`, `"consumed a birthday"`, `"participant in a credential"`, `"attended a degree"`, or raw taxonomy acronyms (`ISCO`, `NACE`, `ATUS`, `HETUS`, `ISCED`, `COFOG`, `OECD`, `Eurostat`, `O*NET`, `ESCO`).
6. **Never invent statistics or URLs.** Do NOT guess rarity shares or fabricate URLs; emit only a concrete `suggested_source_hint` naming a plausible official registry/survey class.
7. **Preserve classic discipline names.** When refining a named discipline (e.g., `Tibetology`, `Sinology`, `Dialectology`), either keep its classic discipline name as `name` or include it inside `aliases`.
8. **Candidate kinds.** `input.candidate.kind` says where the candidate came from: an existing fine domain needing wiring (`sector_only_fine`, `unparented_fine`, `fine_v2_candidate`), a blind leaf label (`li76_leaf_candidate`), a discipline audit entry (`discipline_suffix_audit`), a coarse domain with few fine children (`thin_coarse_gap`: follow its `task_note`; the candidate is the gap, so name the missing fine domain), or a qualification, licence, grade, award or standard (`li130_credential_concept`).

---

## Part A: Domain Refinement (`verdict`, `verdict_confidence`, `upstream`, `upstream_confidences`, `typed_parents`, `aliases`)

Choose `verdict` from:
- `accept_new_fine`: genuine missing fine domain, a narrower activity inside a coarse domain (or inside an existing fine one) rather than the same thing under another name; provide concise sentence-case `name` (`<= 8` words), `name_confidence` in `(0, 1)`, optional clean multi-token `aliases` (`[{"text": "...", "confidence": 0.86}]`), `upstream`, `upstream_confidences`, and `typed_parents`.
- `accept_alias`: same concept at the same granularity as an existing domain in the pack (a different name or phrasing for it, not a narrower part of it) (`alias_target` set to its exact `c.*` or `f.*` ID; list `aliases` as `[{"text": "...", "confidence": 0.88}]`; set `upstream` and `upstream_confidences` to its `c.*` parent(s); still include non-redundant `typed_parents` sidelinks).
- `reparent_multi`: existing candidate or sector-only fine domain (`f.*`) needing proper multi-parent `c.*` wiring; provide cleaned `name`, `name_confidence`, `upstream`, `upstream_confidences`, and non-redundant `typed_parents`.
- `reject`: too vague, generic stopword, artifact/step fragment, or non-domain; omit links (`"upstream": {}`, `"upstream_confidences": {}`, `"typed_parents": []`, `"aliases": []`, `"candidate_events": []`), still providing `verdict_confidence` in `(0, 1)` and `reason`.

Boundary between `accept_alias` and `accept_new_fine`: if the candidate names the same concept as a domain in the pack at the same granularity, it is an alias; if it names a narrower activity inside that domain (doctoral study inside higher education, live music inside music listening), it is a new fine domain.

For every non-`reject` verdict:
- `upstream`: `{coarse_id: weight}` with `1..3` distinct `c.*` IDs from the pack, positive weights summing to `1.0` (used for 2D basemap placement).
- `upstream_confidences`: `{coarse_id: confidence}` with **the exact same keys as `upstream`**, each confidence strictly in `(0, 1)`.
- `typed_parents`: **1 to 5** non-spatial cross-cutting sidelink objects `{"id": "<c.* or f.*>", "rel": "<rel>", "weight": w, "confidence": c}` where `rel` in `{"via_content", "via_purpose", "via_setting", "via_competence", "overlap"}`, `0 < w <= 1.0`, `0 < c < 1.0`, and **at least 1 (ideally all) `id` MUST NOT already be in `upstream`** — pick both relevant coarse `c.*` links AND matching `f.*` IDs from `input.fine_neighbors` (social, caregiving, legal, commercial, regional `f.region_*`, etc.).
- `aliases`: list of `{"text": "<multi-token or unambiguous phrase>", "confidence": c}` with `0 < c < 1.0`.

---

## Part B: Relation-Typed Candidate Events (`candidate_events`)

For every non-`reject` verdict, generate **3 to 5** concrete single-sentence event statements featuring named focus people (varied everyday names and realistic ages — avoid overused names like Amara, Elena, Liam, Priya, Mateo, Elias, Aris, Vance, Thorne, Ravi, Kenji) showcasing **at least 3 DISTINCT `relation_type` values**:
- `form`, `content`, `outcome`, `setting`, `competence`, `impacted`.
Optionally include `"implied_domains": ["c.xxx", ...]` listing additional valid `c.*`/`f.*` IDs outside primary `upstream` that we can infer the actor gained knowledge/skill/experience about from that specific sentence.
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
  "prompt_version": 4,
  "task_type": "domain_refine_events",
  "model": "gemini-flash",
  "verdict": "accept_new_fine|accept_alias|reparent_multi|reject",
  "verdict_confidence": 0.88,
  "name": "<sentence-case domain name>",
  "name_confidence": 0.9,
  "alias_target": null,
  "aliases": [{"text": "<clean multi-token alias>", "confidence": 0.85}],
  "upstream": {"c.eldercare": 0.7, "c.family_relationships": 0.3},
  "upstream_confidences": {"c.eldercare": 0.91, "c.family_relationships": 0.84},
  "typed_parents": [
    {"id": "c.medical_care", "rel": "via_purpose", "weight": 0.65, "confidence": 0.88},
    {"id": "c.personal_finance", "rel": "via_competence", "weight": 0.45, "confidence": 0.82},
    {"id": "c.legal_system", "rel": "via_setting", "weight": 0.35, "confidence": 0.78}
  ],
  "reason": "<one concise line>",
  "candidate_events": [
    {
      "relation_type": "form|content|outcome|setting|competence|impacted",
      "agency": "producer|participant|consumer|beneficiary|victim|investigator|perpetrator",
      "focus": "Nadia",
      "statement": "One crisp, natural human sentence containing Nadia verbatim.",
      "cadence_hint": "day|week|month|year|lifetime",
      "track": "universal_floor|high_value|negative_utility",
      "suggested_source_hint": "Official survey or registry name without fake numbers",
      "implied_domains": ["c.medical_care", "c.personal_finance"],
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
