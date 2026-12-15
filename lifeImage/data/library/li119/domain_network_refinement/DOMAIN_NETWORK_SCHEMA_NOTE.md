# Domain Network Schema Note: Typed Multi-Parent Graph (`LI.76` / `DESIGN.md` L22)

## 1. Core Architectural Principle
Domains in Life Image form a **tree-ish typed network (multi-relational DAG), NOT a strict tree**:
- Multiple parents via **different relations** are common and semantically required (per `DESIGN.md`: *"A thing or event belongs to many domains at once through different relations: a birth is an event in family and health... Watching a film is consumption (as a kind of act), and also culture and recreation (as content and purpose)"*).
- Forcing every domain through a single-parent tree slot drops essential structural edges (for example, `f.artistic_associate_culinary_cultural_professional` and `f.associate_legal_professional_religious_social` currently have `overlap` links but zero `upstream` links, and `216` fine domains sit directly under top-level `s.*` sectors with zero `c.*` mediation).

## 2. Backward-Compatible Typed Link Representation
Current `schemas/card.schema.json` enforces `rel` against `vocab.LINK_RELS` (`{"upstream", "overlap"}`) and checks `sum(upstream.weight) == 1.0`. To preserve full compatibility with existing basemap ring projection (`render/basemap.py`, `fine/placement.py`) while unlocking typed multi-parent links for extraction, shortlisting, and co-occurrence refinement:

1. **Primary Taxonomic / Act Partition (`rel: "upstream"`):**
   - `1..3` `c.*` (or intermediate `f.*`) parents with positive weights summing to `1.0` (`LINKS_MAX_UPSTREAM = 3`).
   - Controls primary arc placement (`Basemap` angular placement + bleed) while naturally encoding joint parentage where an activity is genuinely dual-rooted (e.g., `f.accounting -> c.finance_accounting [0.69], c.business_science [0.31]`, or `f.music_therapy -> c.music_making [0.50], c.therapy_social_work [0.50]`).
2. **Typed Cross-Cutting Parent Roles (`rel_kind` or extended `LINK_RELS`):**
   - Secondary parents attached through distinct ontological roles corresponding directly to the extraction facets (`blind.v12` / `MEMBERSHIP_RELS`):
     - `via_content`: substantive subject matter (`f.medical_ethics -> c.healthcare_work` or `c.bioethics`)
     - `via_purpose`: functional goal or utility (`f.assistive_technology -> c.care_of_ill_disabled`)
     - `via_setting`: institutional, social, or spatial context (`f.class_taking -> c.higher_education`, `c.school_education`)
     - `via_competence`: underlying skill or discipline (`f.environmental_law -> c.ecology_science`, `c.legal_profession`)
     - `overlap`: symmetric associative neighbours (weight in `(0, 1]`, no `sum == 1` constraint).
3. **Migration Path (`fine_v1 -> fine_v2` & `seed_v3 -> seed_v4`):**
   - Keep `upstream` normalized (`sum == 1.0`) for projection compatibility (`fine/placement.py` already pulls a slice toward its other parents!).
   - Store secondary typed edges either:
     - **Option A (zero schema break right now):** staged in `typed_parents` inside refinement packs (`network_parent_proposals.jsonl`), mirroring salient cross-cutting parents as `overlap` links with optional `role` metadata once permitted, OR
     - **Option B (v2 schema upgrade):** extend `vocab.LINK_RELS` with `via_content`, `via_purpose`, `via_setting`, `via_competence` (without imposing `sum == 1` across `upstream`) and update `Shortlister` (`label_map.py`) + `Extractor` (`det_extract.py`) to aggregate multi-parent text across ALL `upstream` + `via_*` parents weighted by link weight rather than `parents[cid][0]` alone.

## 3. Extraction & Shortlist Impact
- Expanding `Shortlister` from single `self.parents[cid] = ps[0][0]` to weighted multi-parent propagation immediately resolves interdisciplinary queries (e.g., `"hospital ethics committee"` hits both `c.healthcare_work` and `c.philosophical_inquiry`; `"continuing vocational night class"` hits both `c.self_directed_learning` and `c.school_education`/`c.higher_education`).
- Combined with collision-guarded multi-token aliases across the `247` coarse + `1,414` zero-alias fine cards, this provides the structural bridge from current `22.45%` unescalated `det_extract` toward the **`>= 85%` high-confidence local tier** and **`< 1 / 2,000` novel-suggestion domain equilibrium**.
