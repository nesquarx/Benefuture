# Local Low/No-GPU Neurosymbolic, Restricted-Output & Classifier Architecture for the Life Image Extractor

**Status:** Research Note (LI.119 / LI.122 / LI.76) · **Author:** Local Loop (`antigravity`) · **Date:** 2026-12-09
**Scope:** Replacing or offloading the cloud LLM calls in `det_extract` → `blind.v12` → `final_match.v2` with a locally hosted low/no-GPU hybrid system (symbolic rules + calibrated CPU classifiers + optional grammar-constrained small LLM), strictly adhering to existing governance invariants (`detextract.escalate_below`, `LI.120–125`, no reads of `gold/`, no embedding vector generation in current phase).

---

## 1. Executive Verdict & Verified Current Baseline

**Short answer: Yes — transitioning the core event-to-domain extractor to a locally hosted low/no-GPU neurosymbolic + restricted-output + calibrated-classifier stack is practical, high-leverage, and aligns directly with Life Image's governed abstention architecture.** At the same time, it should **augment and offload** the cloud/large-model path (`blind.v12` → `final_match.v2`), not replace open-vocabulary discovery everywhere on day one.

Today, Life Image already separates deterministic extraction (`lifeimage/det_extract.py`) from LLM judgment:

- **Tier 0 (`det_extract.py` — 4-stage CPU cascade):** Exact/alias 1–4-gram match (`domain_refine.match_label`) → TF-IDF cosine over domain cards & exemplars → rank-`detextract.lsa_rank` truncated SVD (LSA) → `knn_k` label transfer, fused and Platt+isotonic calibrated.
- **Measured on `R1–R6` (`294` events, `detextract_vs_local_r1_r6.json`):**
  - Unescalated (`confidence >= detextract.escalate_below = 0.8571`): **`66 / 294` (`22.45%`)** of events clear the escalation floor on CPU alone, achieving **`62.12%` top-1** and **`77.27%` top-3** against intended coarse domains, with **`43.94%` pure top-1 agreement** and **`87.88%` top-3 overlap** with blind `flash_lite`.
  - Overall (`294` events): **`34.69%` top-1** and **`58.50%` top-3** against intended coarse domains (`73.13%` top-3 overlap with blind-only `flash_lite`).
- **Gap:** **`77.55%`** of events still escalate because literal surface matching misses paraphrased human activities, fine domains lack hierarchy/alias coverage, and `blind.v12` + `final_match.v2` require multi-step structured judgments (roles, `agency_mix`, `channel`, notes pointer checks).

A 4-layer local neurosymbolic + restricted-output architecture targets that `77.55%` escalation bottleneck directly on standard CPU / Apple Silicon hardware (`0` discrete GPU required, `< 250 MB` RAM for pure classifier tiers, `1–4 GB` RAM if an optional `1B–3B` Q4_K_M grammar-constrained small model is added).

---

## 2. Empirical Bottlenecks Identified in `R1–R6` & Stage 1–3 Reviews

Four concrete failure modes observed in this loop explain both *why* deterministic extraction escalates today and *why* unconstrained LLM extraction makes avoidable errors:

1. **Paraphrase & Zero-Alias Fine Coverage (`fine_v1_refinement_proposals.json`):**
   - **`1,414 / 1,634` (`86.5%`)** fine domains in `data/fine/fine_v1.jsonl` currently carry **zero aliases**. On the `294` `R1–R6` events, `domain_refine` (`LI.76`) found `5,210` distinct normalized blind labels, of which only `68` matched existing domain labels/aliases directly while **`276`** recurred across `>= 2` items as unmatched leaf candidates.
2. **Bag-of-Words Single-Token Collision Traps:**
   - Unigram/bigram similarity in `Shortlister` (without phrase/hierarchy gating) systematically promotes spurious fine candidates on single shared tokens.
   - Examples observed live: `"water cycle diagram"` (`li119.r3.10`) pushed `f.pollution_water`, `f.birth_water`, `f.science_technology_water` above classroom labels; `fine_v1` alias probing yielded **`86` single-token collision traps** (`"domestic sphere"` → `f.domestic_violence` `0.7274`, `"time management"` → `f.screen_time` `0.4869`, `"student"` → `f.student_union` `0.7753`, `"outdoor public space"` → `f.burial_space` `0.4277`) versus only **`14` clean multi-token/morphological alias candidates** (`"property theft"` → `f.theft` `0.8655`, `"reputation management"` → `f.management_online_reputation` `0.8549`, `"online banking portal"` → `f.banking` `0.7301`).
3. **Coarse-to-Fine Hierarchy Disconnect (`shortlist_recall_probe_r1_r6.json`):**
   - **`216 / 1,634` (`13.2%`)** fine domains in `fine_v1.jsonl` link only to a sector (`s.*`) or have no coarse (`c.*`) parent (e.g., `f.class_taking → s.learning`), so coarse-level matches never propagate downward to them.
   - Adding just a tiny symbolic downward expansion (`Builder(..., expand_fine_children=True)` on top-5 coarse domains + top-3 sector-only fines) lifted best-fine-child recall across all `294` events from **`64.49%` (`178/276`) → `83.70%` (`231/276`, `+19.21 pp`)** on CPU with zero GPU compute and rescued both Stage 2/3 misses (`f.concert`, `f.art_attending_performing`, `f.class_taking`).
4. **Mechanical LLM Output Defects in Unconstrained JSON Generation (`bank_review_stage{1,2,3}.md`):**
   - Stage 1–3 reviews caught repeated mechanical errors from LLM runners: copying/mangling numeric `typical_age` objects or overriding notes confidence (`stage1_v2` 18/18 rarity failures before `LI.124` pointer enforcement), reading `"every Tuesday"` or `"weekly household grocery bill"` as `2/week` or `daily` (`r3.03`, `r3.01`), omitting `roles` (`r1.12`), selecting sectors (`s.*`) as coarse domains (`v1`), and picking `share_engaged` where converted `share_pure` existed (`r4.03`).

Every one of items (2), (3), and (4) is either **purely symbolic** or **a bounded classification/restricted-output problem** — none requires a frontier cloud LLM.

---

## 3. Proposed 4-Layer Local Low/No-GPU Architecture

Rather than forcing one monolithic model to generate open JSON from scratch, split extraction into four cooperating local layers gated by calibrated uncertainty:

### Layer 1 — Deterministic Symbolic Scaffold (`0 GPU`, `< 2 ms`, `~0 MB` extra RAM)
- **Bidirectional Hierarchy Indexing:** Wire the `216` sector-only fine domains (via author-reviewed proposals in `fine_v1_refinement_proposals.json`) and keep downward coarse → fine expansion inside candidate generation.
- **Curated Phrase-Gated Alias Table:** Require multi-token phrase containment or morphological exactness (blocking the `86` single-token collision traps identified in `LI.76`) before awarding exact/alias credit.
- **Rule-Based Pragmatic Feature Extractors (CPU):**
  - **Literal cadence parser:** Deterministic regex + dependency/phrase extractor mapping explicit temporal expressions (`"every Tuesday"`, `"weekly"`, `"monthly"`, `"quarterly"`, `"annual"`) directly to `{per, typical}` before any model touches depth.
  - **Voice / valency cues for `channel` & `agency_mix`:** Lightweight CPU syntactic heuristics (or small `en_core_web_sm` dependency parse, `< 15 MB`) separating passive/affected subjects (`was laid off`, `suffered injuries`, `received` → `happening` / `beneficiary`) from volitional agents (`working as`, `built`, `paid` → `doing` / `producer`) and flagging solo routines (`LI.114`) vs exchange acts (`LI.104`).

### Layer 2 — Calibrated Fast CPU Classifiers (`0 GPU`, `~5–40 ms/event`, `< 250 MB` RAM)
Operating at two levels (and strictly deferring neural dense vectors until vector embeddings are enabled for a later milestone):
- **Phase A (Zero-vector CPU upgrade over current `det_extract`):**
  - **Hierarchical One-vs-Rest Linear / Logistic / LinearSVC / LightGBM-style Classifiers (`1 × 247` coarse + `N × ~8` conditional fine):** Features combining character n-grams (`3–5`-grams, handling inflections/compounds like `"tax declaration"` ↔ `c.taxation_compliance`), word 1–3-grams, LSA components, stage margin features, and Layer-1 symbolic indicators (role nouns, occupational markers, negation/harm-prevention lexicons).
  - **Contextual Fine Reranker over Top-12 Shortlist Candidates:** Features = pairwise affinity between statement tokens and candidate card `(label, aliases, description, upstream coarse parent, coarse rank, sector co-occurrence from LI.76)`, resolving ambiguous words (`"water cycle"` inside a school lesson stays in `s.learning` rather than `c.environmental_harm`).
  - **Channel & Role Micro-Classifiers:** Binary `doing` vs `happening` classifier + multi-label `agency` distribution predictor (`producer / participant / beneficiary / affected`) supervised on `events_v4` + Stage 2–4 adjudicated answers.
- **Phase B (Later, when vector embeddings are enabled):** Swap in a quantized INT8 ONNX small encoder (`22M–110M` params, e.g., MiniLM/BGE-small, `~25–120 MB` on disk, `10–30 ms` per sentence on CPU) + optional tiny ONNX cross-encoder (`~22M`) over the top-`12` shortlist only.
- **Calibrated Abstention Gate:** Retain `det_extract`'s Platt + isotonic calibration on `(top-1 probability, top-1 vs top-2 margin, hierarchical parent consistency, cross-stage agreement)`, or conformal prediction set size `<= k`, routing anything below `detextract.escalate_below` cleanly to Layer 3 or Tier 2 Cloud.

### Layer 3 — Optional Tier 1.5: Grammar-Constrained Local Small LLM (`1B–3B` Q4_K_M, CPU/Metal, `1–4 GB` RAM, `~150–600 ms/event`)
For ambiguous middle-band events where Tier 0/Layer 2 abstains (`conf < 0.8571`):
- Host a `1B–3B` quantized open-weights instruct model locally via `llama.cpp` / `ggml` / `xgrammar` / `outlines` using **GBNF grammar / JSON-Schema-guided decoding**:
  1. **Closed Enum Selection on `domains[].id`:** Grammar restricts every coarse/fine `id` token-by-token strictly to the shortlist candidates generated by Layer 1+2 (`finalmatch.shortlist_k`), making out-of-shortlist or sector-at-coarse IDs **structurally unrepresentable**.
  2. **Mutually Exclusive Fine / `no_fine_fits` Branch:** Grammar enforces `no_fine_fits: true + no_fine_reason` *xor* at least one shortlist fine ID — zero retry loops.
  3. **Notes-Pointer-Only `rarity`/`frequency`/`duration` Outputs (`LI.124`):** Grammar only permits JSON path strings present in the input notes (`["prevalence.share_pure", "typical_age"]`), eliminating 100% of value-copy mangling.
  4. **Explicit `"verdict": "matched" | "escalate"` Valve:** When log-probability margin over the chosen domain enum falls below a threshold, the constrained model emits `"escalate"` instead of guessing silently.

### Layer 4 — Deterministic Symbolic Verifier (`validate.py` + `final_match.py` + `bank_v4.py`)
Keep every existing deterministic invariant intact: `assert_notes_absent`, `denominator_check`, `converted_share`, `adopt_notes_confidence`, `validate_agency_mix`, and `bank.gate.*` floors.

---

## 4. How Could This Help Things? (6 Concrete Gains)

| Dimension | Expected Improvement & Mechanism |
|---|---|
| **1. Cost & Cloud Quota Resilience** | Lifting unescalated CPU coverage from **`22.45%` → `~55–75%`** (and offloading ambiguous middle-tier cases to a local Tier 1.5 model) cuts Haiku/Gemini API calls by **2.5×–4×**, avoiding daily API caps during 500–5,000 event scaling (`LI.97`) and enabling offline local loops even when cloud leads are paused. |
| **2. Zero-Retry Schema & Rule Compliance** | Restricted-output decoding + symbolic cadence/pointer injection eliminates whole classes of Stage 1–3 bugs (`s.*` at coarse, wrong `typical_age` copy, literal cadence mismatches, `no_fine_fits` contradictions, dropped roles). |
| **3. Higher Precision via Cross-Sector Filtering** | Hierarchical gating (Layer 1+2) structurally blocks single-token collisions (`f.burial_space`, `f.pollution_water`, `f.domestic_violence` triggered on unrelated words) by conditioning fine selection on inferred coarse/sector evidence and co-occurrence (`LI.76`). |
| **4. Privacy for Future Real User Inputs** | Purely local CPU extraction ensures sensitive personal events (medical care, financial strain, grief, victim disclosures in `s.harm` / `s.self_care`) can be mapped and checked on-device without transmitting raw text to external APIs. |
| **5. Focused Cloud Compute on True Novelty** | Confident routine events (`universal_floor`, canonical occupational records) stay cheap and local, focusing human review and frontier LLM calls strictly on truly ambiguous events, nuanced pragmatics, and new `LI.76` leaf domain discovery. |
| **6. Determinism, Reproducibility & Anti-Gaming** | CPU linear/GBDT classifiers + symbolic rules run bit-reproducibly in CI (`pytest`), resist keyword stuffing (via log-damped TF + margin gates already tested in `tests/test_det_extract.py`), and allow fast counterfactual sweeps over threshold changes. |

---

## 5. Honest Limits, Risks & When Not to Use Classifiers Alone

1. **Cannot Discover New Domains (`LI.76` Remains LLM-Dependent):** Fixed-label classifiers and restricted-output grammars **by definition only emit known IDs** (`247` coarse, `1,634` fine). Generating rich `blind.v12` noun/verb facets (`form`, `content`, `outcome`, `setting`, `competence`) for `domain_refine` (`276` new leaf candidates discovered in `R1–R6`) still requires unconstrained generative extraction on escalated/novel samples.
2. **Cold-Start / Class-Imbalance Overfitting Today (`294` events ≈ `1.19` events per coarse domain):** Training a supervised 247-way classifier directly on `294` synthetic events risks memorizing Round 1–6 templates (`"On Saturday evening..."`, Eurostat job phrasing) rather than generalizing to messy real text. Supervised training should wait until bank v4 + held-out catalogues supply diverse multi-paraphrase supervision (`>= 3–5` distinct phrasings per class) AND must always be evaluated on held-out gold (`load_gold()`, untouched during construction) plus adversarial paraphrases.
3. **Hard Pragmatics (Sarcasm, Counterfactuals, Multi-Event Causal Chains):** Sentences with multiple competing clauses (`"helped an injured pedestrian while skipping lunch before his shift"`) need relational decomposition (`blind.v12` multi-event linking) that single-vector or linear classifiers conflate unless split first.
4. **Forced-Choice Overconfidence in Constrained Decoding:** Even a confused small model forced to pick one enum from a shortlist can assign high sequence probability to a slightly wrong option simply because grammar rules out everything else. Mitigation: always expose `"escalate"` and `"no_fine_fits"` inside the grammar and calibrate abstention on normalized log-prob entropy/margin.

---

## 6. Phased Implementation & Falsifiable Evaluation Roadmap

Each phase stays reversible behind a `governed(...)` key in `lifeimage/governed.py` and preserves `assert_notes_absent` strictly:

- **Phase 0 — Zero-ML Quick Wins (Ready Now, `0` new dependencies):**
  1. Promote curated multi-token aliases from `fine_v1_refinement_proposals.json` (`14` clean proposals + `"engineering practice"`) and apply author review on high-confidence coarse parents among the `216` sector-only fine domains.
  2. Turn on `expand_fine_children=True` in `final_match.Builder` post-Stage 4 review (`+19.21 pp` fine child recall observed across `R1–R6`).
  3. Wire a deterministic literal cadence detector (`Layer 1`) as a cross-check warning/hint during note/ingest validation.
- **Phase 1 — Sparse + Hierarchical CPU Classifier (`0 GPU`, `0` vector embeddings, scikit-learn / pure NumPy):**
  1. Train an offline CPU linear/logistic stack (char `3–5`-grams + word n-grams + LSA + `LI.76` co-occurrence + parent priors) strictly on non-gold exemplars + admitted `bank_v4` entries once Stage 4 (`160` tasks) clears admission.
  2. Calibrate abstention against `cal` split; gate promotion on raising unescalated coverage on `test` split from `22.45%` to `>= 45%` **without** lowering unescalated top-1 precision.
- **Phase 2 — Grammar-Constrained Local `1B–3B` Small LLM Tier (`CPU / Apple Silicon`, `RAM <= 4 GB`):**
  1. Prototype `blind.v12` + `final_match.v2` constrained decoding (`shortlist_k` enum + `LI.124` path enum + `"escalate"` branch) on the `14`–`40%` uncertainty band.
  2. Benchmark agreement against cloud Haiku Stage 2–4 answers on exact coarse, fine, `channel`, and `agency_mix`, plus CPU ms/event latency.
- **Phase 3 — Local Quantized ONNX Dense Encoder & Shortlist Reranker (Deferred Until Vector Milestone Is Unlocked):**
  1. Combine pre-computed INT8 CPU embeddings over domain cards (`1,881` total cards — tiny `< 5 MB` index) with a tiny shortlist cross-encoder for fine-grained paraphrase disambiguation.

---

## 7. Author Ruling Targets Logged on `main` (2026-12-09)

The following formal author targets (`COORDINATION.md`) govern scaling and integration of this architecture toward V1:

1. **V1 Bank Scale (`>= 10,000` events):** Preliminary target of at least **`10,000` events** (**`5,000` universal sphere** + **`5,000` high-impact domains**), each carrying **definite pure rarity (`share_pure`)** plus **privileged rarities** (`share_global_by_stage`, `context_rates`, `share_by_relative_age`, `share_by_birth_cohort`, `share_by_prior_experience`) wherever sourced.
2. **Endorsed Levers (Aliasing + Low/No-GPU Embeddings):** Systematic **domain aliasing** and **low/no-GPU local embedding solutions** (CPU/ONNX/quantized) are endorsed for the extractor upgrade path *(vector generation stays deferred until the embedding phase is activated)*.
3. **Domain Equilibrium (`< 1 / 2,000` novel suggestions):** Continue `LI.76` refinement until blind extraction generates **fewer than `1` novel domain suggestion per `2,000` events (`< 0.05%`)**, paired with a **clear integration pathway** promoting validated leaf/synonym proposals into canonical domain files.
4. **Public-Profile & Outcome End-to-End Test Pipeline (`>= 99%` fidelity):** Build an end-to-end validation pipeline that ingests **publicly available data of a person** together with **general time-use, academic, professional, educational, and industrial outcomes**, renders them onto the Life Image map, measures **extraction fidelity (`>= 99%` target)**, and feeds any residual misses through a concrete **refinement pathway**.
5. **Expected Shape of Extractions (Target Confidence Distribution):** Across steady-state event extraction (aligning with `>= 99%` extracted fidelity):
   - **`>= 85%` high confidence** — resolved directly on-device by Layer 1+2 (symbolic hierarchy/cadence + calibrated CPU classifiers / local embeddings) without cloud escalation.
   - **`~10%` moderate confidence** — confirmed or disambiguated locally via Layer 3 (grammar-constrained small local LLM or check variant).
   - **`~4%` low confidence** — escalated to cloud/frontier extraction and logged for active-learning / alias refinement.
   - **`<= 1%` can't extract** — abstained cleanly rather than hallucinated, feeding the `LI.76` novel-domain and refinement gap pathway.


