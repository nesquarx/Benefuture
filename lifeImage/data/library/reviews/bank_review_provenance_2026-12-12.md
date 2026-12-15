# Bank provenance check (lead, 2026-12-12)

The source-first audit (P.LI140.4) found two bank entries citing Eurostat `ilc_scp03` for 2022. A fresh fetch of the cube
(updated 2026-04-24) holds EU-27 values for 2006 and 2015 only; 2022 has no EU-27 aggregate.

- `li119.r1.10` (cultural sites): the figure 40.9 is AC523H ("Cultural sites"), at least once in 12 months, ages 16+, 2015. Year and
  class code corrected; share unchanged.
- `li119.r2.08` (live performance): 42.8 matches no cell of the cube; AC522A ("Live performances"), at least once, ages 16+, 2015
  is 40.7. Share corrected to 0.407 with the 2015 citation.

Open, not acted on here: these rows set `share_pure` equal to the share of people aged 16+, where the source-first specs scale to the
whole population; which convention holds bank-wide needs a check across entries before any restatement.
