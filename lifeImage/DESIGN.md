# Life Image: design

Status tags follow the parent repository: `[R]` ratified by the author, `[P]` proposed, `[OPEN]` unresolved.
Everything before v1.0 is open to experiment (author, 2026-11-20); `[R]` marks the current direction, not a freeze.

## Scope

- **[R] A separate subproject** (author, 2026-11-20): its own folder, workflows and releases; it may borrow from
  Benefuture and must operate and publish without it.
- **[R] The product** (author, 2026-11-20): a library with an API contract, fillable at the simplest by a basic
  language model reading a resume or prospectus, rendering an infinitely zoomable image that resolves down to the
  individual pieces of reputation.
- **[R] Users** (author, 2026-11-20): real entities on the real basemap, and Benefuture simulations on a synthetic
  basemap until they adopt real domain subsets. Both use the same contract.
- **[R] Ownership** (author, 2026-11-20): held by the project before v1.0 is published. The parent repository is
  LGPL; the basemap data needs its own licence, compatible with its sources' terms `[OPEN]`.

- **[R] Domains concern everything, not only work** (author, 2026-11-20): they are to be the backbone of
  Benefuture's behavioural transaction substrate, so the graph must incorporate and classify any life event or
  behaviour (care, health, home, relationships, play, faith, civic life, consumption, harm), not only knowledge,
  skills and occupations.

- **[R] Everything is a domain; membership is typed** (author, 2026-11-21; Benefuture L22 `Dn(T) := [(Dn_i, RelType,
  Wt)]` and ruling 8.156, partition of unity per relation type). Harm, consumption, transitions and events are domains
  like any other. A thing or event belongs to many domains at once through different relations: a birth is an event
  in family and health; it happens to the mother, who also causes it; it causes the newborn; the attending doctor
  handles it and gains expertise in it; a poet writing about it engages in poetry about birth. Watching a film is
  consumption (as a kind of act, subdomain watching), and also culture and recreation (as content and purpose).
  Cross-cutting domains therefore appear on the image as spread patterns, not contiguous slices.

## Layers

1. **Domain graph (basemap).** Every domain, nested and overlapping (Benefuture L22: fuzzy nesting, natural overlap,
   relations learnt from memory rather than declared). Built as part of this work: a real domain graph.
2. **Ingestion.** Adapters turn sources into evidence rows. Tiers: claimed (resume, prospectus, read by a language
   model) → attested (issuers, employers, co-authors, background checks) → measured (publications, logs, causal
   contribution in Benefuture). Confidence never reaches 1.
3. **Contract.** One row per piece of evidence: entity, the entity's relation to the event (relation type), domain
   memberships as (domain, relation type, weight) summing to 1 within each relation type, with the basemap version,
   channel and sign, magnitude, date, tier, confidence, provenance (source and span), revocation. Benefuture's
   per-domain reputation (L101: positive, negative, prediction accuracy, relevance net of decay) is a fold over rows.
4. **Projection.** Angle and radius come from the basemap, never from the entity, so images are comparable and
   combinable (sum for groups, intersection for comparison).
5. **Renderer.** Additive colour on black; semantic zoom from the whole disc to domains, leaves and single rows;
   low confidence visible in the image.

## Basemap

- **[R] The whole domain space from the start, refined progressively without breaking the angles; basemaps change
  yearly; non-raster images update automatically** (author, 2026-11-20). Rows keep their original domain identifiers
  and basemap version; each release ships a migration table (split with weights, merge, rename, deprecate) and
  migration is a pure function. Raster images carry their basemap version (the flange is a natural place).
- **[R] Top level by the concept's axes first** (author, 2026-11-20; orientation amended 2026-12-04, `LI.80`): North (top) = personal/social, South (bottom) = public/global, East (right) = abstract, West (left) = tangible (180-degree flip from the v0 basemap orientation; pending basemap migration v1).
- **[R] Overlapping multi-level full-circle tessellation** (author, 2026-12-04, `LI.81`): subdomains overlap their parents rather than occupying disjoint outer rings, and each hierarchy level (sectors, coarse fields, subdomains/leaves) generally tessellates the full circle `[0, R]` on its own, so the composite Life Image of all humanity is a full white circle.
- **[R] Event-driven radial depth and non-uniform profiles** (author, 2026-12-04, `LI.82`, extends LI.26): radial position within a domain reflects the developmental/frontier depth of the activity (preschool science near the centre; frontier research near the rim). Each subdomain maps over `[r_min, r_max]` with a non-uniform angular-width/density profile (diamond or stretched dual-bellcurve) dictated by its supporting events (e.g. Newtonian mechanics ends before the rim; vehicle driving tapers to a point at the rim for frontier machinery).
- **[R] Composite event positioning** (author, 2026-12-04, `LI.87`, extends LI.76, LI.82): an event's radial/map position is estimated jointly from (1) aggregated repetition counts (daily universal acts by ~90% of the population stay near core — or near mid-disc when regular for adults but learned by children — never near the edge; rare acts sit outward) alongside asymmetric personal repetition (ordinary repetition does not push to the rim, whereas extreme upper-tail personal outliers or uniquely contributive works lift toward the edge), (2) the extractor's depth/position guess, and (3) the positioning of the event's domains on the basemap (`depth_profiles_v1` / `radius.py`), using governed combination weights and loud degradation when any signal is absent.
- **[R] Radial depth calibration anchors** (author, 2026-12-04, `LI.90`, calibrates LI.82, LI.87): the normalised radial scale `[0, 1]` puts birth and highly regular universal acts near `0.0`, average adult activities / highly regular half-population acts (`p ≈ 0.5`) / universal acts with half log-measure irregularity near `0.5`, and one-time unique achievements, world records, global awards, and frontier breakthroughs near `1.0`.
- **[R] The axes dictate sectors; domain pressure dictates slices** (author, 2026-11-21). Sectors are not a frozen
  list: they emerge from domains' approximate positions on the axes. A domain's slice width follows its pressure (how
  much recorded activity it carries), and each yearly version adjusts slightly: AI was a niche slice inside computer
  science, related to science fiction and philosophy, until the 2000s, and widens over the last decade; mRNA likewise.
  Stability then means gradual change (order kept, per-version drift bounded), not frozen angles; the sequence of
  basemaps is itself a history of what humanity does. Pressure measure `[OPEN]`: the share of recent evidence rows,
  works or postings per domain, smoothed over years.
- **[R] Radius from complexity, difficulty and specificity, which correlate naturally; outward means more of all
  three. Scale of impact is shown by colour intensity, not radius. A net new achievement (beyond known domains) gets
  a notch at the rim** (author, 2026-11-20).
- **[R] Domains are networks, not trees** (author, 2026-11-21): tree-ish and DAG-ish but not always (cycles are
  possible); "parent" is neither a strong nor a singular relation. Each domain is placed once, where it is closest.
- **[P] Angle-stability invariants**, each with acceptance and counterexample tests: a domain stays near the
  domains it is closest to (containment only where a strict hierarchy exists); neighbours keep their circular order (insertion takes the angle between them); a domain's centre
  angle moves less than a governed ε between versions; a removed domain leaves a tombstone mapping to successors,
  and its neighbours do not close the gap.
- **[P] Seed sources** (licences to verify before use): OpenAlex topics, ESCO, O*NET, Wikidata, and for the rest of life ICATUS, COICOP, ICF/ICD (later ICCS); overlap weights
  learnt from co-occurrence.

## Tiled basemap

Detail follows resolution (LI.52, LI.53). The disc is mapped into a unit square and cut into a z/x/y tile pyramid (MVT in a
PMTiles archive). Full detail for a resolution means the view equals a full-detail render downsampled to it (tested): a tile holds
the slices at least one pixel across at its zoom (a governed value), and slices narrower than that are not dropped but merged,
per pixel-sized cell, into aggregate polygons coloured by the area-weighted mean of their members in linear light, so a 200 px view
loads a fraction of what a 4096 px view does and zooming resolves the members until everything that exists is shipped. Tiles
carry domain ids only and are public; colour comes from a per-entity levels file joined at view time, so disclosure decides which
levels file exists. The vector page is a map (search and fly-to, selection with a panel, hover, labels by zoom without
collisions, channel toggles, legend, position indicator, linkable URL hash, group and comparison views) and exists online (static
folder, range requests) and offline (one file); the raster version covers 1x to 4x only (zoom 0 to 2). New basemap releases recolour
vector pages recolour from a migrated levels file and re-render the raster pyramid. Code: `render/tiles.py`, `render/tileview.py`,
`tools/build_tiles.py`.

- **[R] Seamless grids, expandable event inspection, and soft edges** (author, 2026-12-04, `LI.85`): domain outlines default to off at rest and render only on hover or selection (with optional seam-free full basemap grid toggle), every sample event exposes a plaintext line with expandable inspector details, domain fills support configurable soft-edge blur, and the viewport exterior outside the circular disc is painted dark grey (`#333`).
- **[R] Event-as-point-set fuzzy-dot rendering and closest-event hit** (author, 2026-12-04, `LI.89`, amends LI.36, LI.51, LI.82): an event record places a point per member domain inside that domain's `(r, θ)` footprint from its positioning estimate (`LI.87`) and renders as soft fuzzy dots with slight parent-domain bleed glow rather than lighting up whole domain wedges; hover and click highlight and inspect the closest event point (falling back to domain inspection when no event point is near).

Stated convention: interactive depth 0 to 3 (disc, sector, field, fine domain) is read at pyramid zoom 0, 2, 4, 6 (each depth is
four times the magnification, the step from the whole disc to one sector, to a field, to a fine domain; zoom 6 is where every
slice reaches a pixel). It is a convention for tests and measurements, not something the viewer reads.

## Building the graph

- **[R] Building and refining the domains is mechanical, and manageable by a small model** (author, 2026-11-20), to
  conserve tokens. Levels: coarse, fine, finer, and the event record. Plan: [PLAN.md](PLAN.md).

## Channels

- **[R] Parent bleed is faint and log-cumulative; an event's weight is conserved under decomposition** (author, `LI.136`, amends LI.30, LI.51, LI.89): a parent domain receives only a very faint bleed from its subdomains' events, weighted by membership and link weight and by event weight, level = `render.parent_bleed_scale` x log(1 + S) (it replaces the fine-to-coarse aggregate); an event broken into parts (`part_of`, optional `part_share`) weighs the same as the whole, the whole and its parts counting once (`levels.resolve_parts`).
- **[R] Colour stays in the event's domains** (author, 2026-11-21): no bleed to neighbouring domains (similarity never
  credits), a little bleed into major upstream domains.
- **[R] The image is a view over a subset of relations** (author, 2026-11-21). An event's memberships may be many;
  Benefuture's behavioural transaction substrate records them all, and the Life Image keeps only the relations that
  set its colours. Watching many films is all consumption in the substrate, but on the image gives at most some
  expertise in cinema; writing reviews and criticism are outputs, and count for more. The mapping from relation
  types to channels, with its caps, is a governed table.

- **[R] Each channel projects through its own relations** (author, 2026-11-21). Potential, expertise and impact
  apply differently through different relation types, so one entity or domain has a different shape per channel.
  Expertise follows what was done and engaged with (form, content): the shape of mRNA expertise changed only mildly
  over two decades. Impact follows what changed (outcome): mRNA's impact moved from research to health to survival.
  The projection table therefore maps (relation type, participation) to each channel separately.
- **[R] Potential is predicted expertise and predicted impact; self-assessment counts** (author, 2026-11-21; channel
  split amended by LI.37 in `BACKPROPAGATION.md`: red knowledge and potential, green demonstrated skill, blue impact).
  Channels: red potential, green expertise, blue impact (the concept's arrangement 1). The mix shows estimation:
  a mid-career image with much red and little yellow (red + green) or purple (red + blue) shows over-estimation;
  blues, teals and greens without red show under-estimation; a homogeneous blend gives whites and greys with flecks
  of colour: someone who estimated, learnt and contributed in much the same areas. This judges estimation and the use
  of expertise only, not worth. It is Benefuture's prediction accuracy per domain (L101) made visible.
- **[R] Two image versions for now** (author, 2026-11-21). The predicted/measured image (red potential, green
  expertise, blue impact; Benefuture's predicted and measured metric models, L86) fits a world before Benefuture and is
  the first product. The reputation image (positive and negative, L101) needs better negative records, which exist
  today mainly for public figures and convicted offenders, so it comes later and resolves the negative-channel colour.
- **[R] The negative channel comes later** (author, 2026-11-20), as criminal history, known impacts and background
  checks begin to supply it. The contract carries sign, tiers and revocation from v0, so adding it breaks nothing.
- **[R] Dual-domain imprinting for learning** (author, 2026-12-04, `LI.83`, reinforces LI.21): learning about a subject imprints both the Learning domain (`form`) and the subject domain (`content`), e.g. studying physics lights up both Learning and Physics.
- **[P] Obligations for negatives:** gating of sensitive personal data (Benefuture L133), legal erasure (spent
  convictions, expungement, right to erasure) through revocation and per-jurisdiction expiry, and decay with
  rehabilitation (Benefuture L117) as a tested property.
- **[OPEN]** Channel assignment (the concept's arrangement 1, arrangement 2, or a blend).

## Data for prototyping

- **[R] Data use** (author, 2026-11-21): no real minors; anonymised or synthetic data about students and young people
  is fair game. For testing extraction and comparisons any data is fair game provided identities are redacted and the
  test data is not saved; only public figures' data may be kept. Exceptional people are the easy case: the focus
  includes regular people.
- Consequences: a redaction step runs before anything is stored or shown; raw test inputs live only in an ignored
  ephemeral folder (`data/ephemeral/`) or the scratchpad, never in git; what is kept are derived metrics and public
  figures' records. Regular-people tracks: resume datasets (extraction tests only, redacted, unsaved), anonymised
  learning and time-use microdata, and synthetic personas generated from their distributions.

## Risks carried into the design

- Self-reports at the claimed tier: a beautiful image of an inflated resume overstates its authority; confidence
  must show in the image.
- Points are displayed, never peer-awarded: reputation comes from evidence (in Benefuture, causal contribution),
  since peer awards invite rating rings.
- Halo at a glance: no single score; per-domain detail on zoom.
- Regulation: evaluative use in hiring is high-risk under the EU AI Act and limited by GDPR Art. 22 (to verify);
  subject-controlled self-presentation is the safer default.

## Precedents to verify before citing

- Rafols, Porter and Leydesdorff (2010), science overlay maps: an organisation's publications overlaid on a fixed
  global map of science.
- Börner et al. (2012), the UCSD map of science: a stable, maintained base map of subdisciplines.
