# Attribution

The Life Image basemap is derived in part from the following sources. Their licences travel with every release of
the basemap data (LI.4, LI.17); the code's licence is separate.

| Source | Use | Licence | Attribution |
|---|---|---|---|
| ESCO (European Skills, Competences, Qualifications and Occupations), European Commission | skill groups, occupation labels | CC BY 4.0 | © European Union, ESCO, https://esco.ec.europa.eu |
| ISCO-08 (International Standard Classification of Occupations), International Labour Organization, as distributed through ESCO | occupation groups | CC BY 4.0 | ISCO-08, International Labour Organization, via ESCO, https://esco.ec.europa.eu |
| OpenAlex, OurResearch | academic subfields | CC0 1.0 | not required; credited: OpenAlex, https://openalex.org |
| Wikidata, Wikimedia Foundation | classes | CC0 1.0 | not required; credited: Wikidata, https://www.wikidata.org |
| American Time Use Survey activity lexicon, US Bureau of Labor Statistics | life-activity domains | public domain (US government work) | not required; credited: BLS ATUS, https://www.bls.gov/tus/ |
| Getty Art & Architecture Thesaurus (AAT), J. Paul Getty Trust | ceremony, clothing, hairstyle and game groups | ODC-By 1.0 | Contains information from the J. Paul Getty Trust, Getty Research Institute, Art & Architecture Thesaurus, which is made available under the ODC Attribution License, https://vocab.getty.edu |
| Disease Ontology | disease groups | CC0 1.0 | not required; credited: Disease Ontology, https://disease-ontology.org |
| MONDO Disease Ontology, Monarch Initiative | disease and injury groups | CC BY 4.0 | MONDO, Monarch Initiative, https://github.com/monarch-initiative/mondo; groups selected and relabelled |
| O*NET 31.0 Database, US Department of Labor, Employment and Training Administration | work activity groups | CC BY 4.0 | O*NET 31.0 Database and the U.S. Department of Labor, Employment and Training Administration, https://www.onetcenter.org; licensed CC BY 4.0, activities selected and relabelled |
| EuroVoc, Publications Office of the European Union | policy topic groups | CC BY 4.0 | EuroVoc, Publications Office of the European Union, https://eur-lex.europa.eu/eurovoc.html |
| Library of Congress Subject Headings (LCSH) | topic groups | US public domain | credited: Library of Congress, https://id.loc.gov; no endorsement implied |
| BLS Consumer Expenditure categories, US Bureau of Labor Statistics | consumption and income groups | US public domain | credited: BLS Consumer Expenditure Surveys, https://www.bls.gov/cex/; no endorsement implied |

Changes: labels were normalised, deduplicated and linked to coarse fields by the Life Image pipeline; placement,
radius and links are the project's own. The UN International Classification of Activities for Time-Use Statistics
(ICATUS) is not distributed (all rights reserved) and is used only as a local benchmark.

## Inspiration

- The author's concept document "Concept - Life Image" (2019), the origin of the project:
  [docs/inspiration/Concept_-_Life_Image_2019.pdf](docs/inspiration/Concept_-_Life_Image_2019.pdf).
- [Matt Might](https://matt.might.net/), [The Illustrated Guide to a Ph.D.](https://matt.might.net/articles/phd-school-in-pictures/):
  a visual essay depicting human knowledge as a circle, with specialisation extending radially outward until it pushes the
  boundary (the dent is the Ph.D.). It inspired the image's polar coordinates: basic knowledge near the centre, depth and
  specialisation outward, related subjects angularly close. The concept document links to it as its inspiration. No part of
  the essay or its images is reproduced here; the essay is licensed CC BY-NC 4.0.
- Dmytro Filatov and Taras Filatov, [Unified vector space mapping for knowledge representation systems](https://arxiv.org/abs/1502.06124)
  (arXiv:1502.06124, 2015): proposes a multidimensional Global Knowledge Map, a homogeneous space extracted without supervision
  from a document corpus, where each concept is a point, a document maps to one or several points, and distance measures
  relatedness; it argues from the Johnson-Lindenstrauss lemma that 2D or 3D maps cannot hold such distances, judging a mapping's
  dimensionality by the stability of pairwise distances across runs. The concept document cites it for the multidimensional
  classification that must precede the circle's angular arrangement. Cited, not reproduced (arXiv non-exclusive licence).
