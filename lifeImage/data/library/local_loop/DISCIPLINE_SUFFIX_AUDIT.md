# Discipline Suffix Audit Report

Audit of domain and alias inventory across 14 discipline/practice suffix families (`-ology`/`-logy`, `-ics`, `-istics`, `-graphy`, `-metry`, `-nomy`, `-iatry`, `-sophy`, `-urgy`, `-tecture`, `-culture`, `-craft`, `-scopy`, `-mancy`) against `seed_v3.jsonl` (263 coarse/super-coarse), `fine_v1.jsonl` (1,634 fine), `alias_proposals_coarse_fine.jsonl` (1,130 cards), and pending queues (`promotion_proposals.jsonl`, `standard_candidates.jsonl`, `domain_proposals_local.jsonl`).

## 1. Executive Summary & Inventory Counts

- **Curated Master Catalog**: **561** well-established real-world disciplines/fields across 14 suffix families.
- **Already Canonical** (`seed_v3.jsonl` / `fine_v1.jsonl` exact label or alias): **99**
- **Already in Pending Queues** (exact or near-exact): **20** total (**2** in `alias_proposals_coarse_fine.jsonl` + **18** in `promotion_proposals.jsonl` / `domain_proposals_local.jsonl` flagged as `in_pending_queue: true` in `discipline_suffix_missing_domains.jsonl`; note 2 staged aliases—`Biology` and `Economics`—also appear as alias proposals in `li130/promotion_proposals.jsonl` but are missing from `seed_v3.jsonl` and `alias_proposals_coarse_fine.jsonl`).
- **Staged as Missing Aliases** (`discipline_suffix_aliases_staged.jsonl`): **59** aliases across **48** existing canonical `c.*`/`f.*` cards (7 coarse, 41 fine).
- **Missing Domains** (`discipline_suffix_missing_domains.jsonl`): **401** total (**18** already in pending queues + **383** net-new truly missing domains).

| Suffix Family | Master Catalog | Already Canonical | In `alias_proposals` | Staged Missing Aliases | Missing (In Pending Queue) | Missing (Net-New) | Total Missing Domains |
|---|---:|---:|---:|---:|---:|---:|---:|
| `-ology` | 201 | 53 | 2 | 26 | 4 | 116 | 120 |
| `-ics` | 117 | 26 | 0 | 17 | 1 | 73 | 74 |
| `-istics` | 33 | 1 | 0 | 4 | 1 | 27 | 28 |
| `-graphy` | 48 | 3 | 0 | 3 | 6 | 36 | 42 |
| `-metry` | 32 | 0 | 0 | 1 | 1 | 30 | 31 |
| `-nomy` | 12 | 2 | 0 | 3 | 0 | 7 | 7 |
| `-iatry` | 10 | 1 | 0 | 1 | 1 | 7 | 8 |
| `-sophy` | 9 | 1 | 0 | 0 | 0 | 8 | 8 |
| `-urgy` | 10 | 0 | 0 | 0 | 0 | 10 | 10 |
| `-tecture` | 10 | 1 | 0 | 2 | 1 | 6 | 7 |
| `-culture` | 34 | 9 | 0 | 1 | 0 | 24 | 24 |
| `-craft` | 15 | 1 | 0 | 0 | 3 | 11 | 14 |
| `-scopy` | 14 | 1 | 0 | 0 | 0 | 13 | 13 |
| `-mancy` | 16 | 0 | 0 | 1 | 0 | 15 | 15 |
| **Total** | **561** | **99** | **2** | **59** | **18** | **383** | **401** |

## 2. Staged Missing Aliases (`discipline_suffix_aliases_staged.jsonl`)

All **59** missing aliases map cleanly to **48** verified existing canonical cards (7 coarse `c.*` cards, 41 fine `f.*` cards) where the exact discipline/specialty name was omitted from labels, aliases, and `alias_proposals_coarse_fine.jsonl`.

| Suffix Family | Canonical ID | Level | Canonical Label | Staged Aliases | Rationale / Notes |
|---|---|---|---|---|---|
| `-nomy` | `c.astronomy_space` | coarse | Astronomy and space science | `Astronomy` | Standalone discipline name for coarse card 'Astronomy and space science'. |
| `-ics` | `c.economics` | coarse | Economics and finance research | `Economics` | Standalone discipline name for coarse card 'Economics and finance research' (also queued in promo.1d74d39c86395065). |
| `-ology` | `c.life_sciences` | coarse | Biology and life sciences | `Biology` | Standalone discipline name for coarse card 'Biology and life sciences' (also queued in promo.c96abdb351c44e9e). |
| `-ics` | `c.political_science` | coarse | Political science and law scholarship | `Politics` | Discipline-level term matching coarse description 'Politics, governance, law as disciplines'. |
| `-ology` | `c.sociology` | coarse | Sociology and social research | `Sociology` | Standalone discipline name for coarse card 'Sociology and social research'. |
| `-istics` | `c.transport_logistics` | coarse | Transport and logistics work | `Logistics` | Standalone discipline/operations term for coarse card 'Transport and logistics work'. |
| `-culture` | `c.youth_culture` | coarse | Youth and peer culture | `Youth culture` | Standalone term for coarse card 'Youth and peer culture'. |
| `-ics` | `f.acoustics_ultrasonics` | fine | Acoustics and Ultrasonics | `Acoustics`, `Ultrasonics` | Standalone constituent of 'Acoustics and Ultrasonics' (alias_proposals only has singular 'Acoustics and Ultrasonic'). / Standalone constituent of 'Acoustics and Ultrasonics'. |
| `-nomy` | `f.agronomy_crop_science` | fine | Agronomy and Crop Science | `Agronomy` | Standalone discipline name for 'Agronomy and Crop Science'. |
| `-ology` | `f.allergy_immunology` | fine | Immunology and Allergy | `Allergology` | Clinical specialty term for 'Immunology and Allergy'. |
| `-ology` | `f.animal_science_zoology` | fine | Animal Science and Zoology | `Zoology` | Standalone discipline name for 'Animal Science and Zoology'. |
| `-ology` | `f.aquatic_science` | fine | Aquatic Science | `Hydrobiology` | Standard scientific term for 'Aquatic Science' (freshwater and marine ecosystems). |
| `-ology` | `f.archeology` | fine | Archeology | `Archaeology` | Standard international/British spelling missing from 'Archeology'. |
| `-tecture` | `f.architecture_hardware` | fine | Hardware and Architecture | `Computer architecture`, `Hardware architecture` | Canonical computing discipline term for 'Hardware and Architecture'. / Direct constituent term for 'Hardware and Architecture'. |
| `-ics` | `f.astronomy_astrophysics` | fine | Astronomy and Astrophysics | `Astrophysics` | Standalone constituent of 'Astronomy and Astrophysics'. |
| `-ology` | `f.atmospheric_science` | fine | Atmospheric Science | `Meteorology` | Core discipline name for 'Atmospheric Science' (already carries 'atmospherology'; work variant in promo.2fa3598b0e904b28). |
| `-ics` | `f.atomic_molecular_optics_physics` | fine | Atomic and Molecular Physics, and Optics | `Optics` | Standalone constituent of 'Atomic and Molecular Physics, and Optics' (alias_proposals only has malformed 'and Optics'). |
| `-ics` | `f.behavior_ecology_evolution_systematics` | fine | Ecology, Evolution, Behavior and Systematics | `Systematics` | Standalone taxonomy/systematics constituent of 'Ecology, Evolution, Behavior and Systematics'. |
| `-ology` | `f.cardiology_cardiovascular_medicine` | fine | Cardiology and Cardiovascular Medicine | `Cardiology` | Standalone specialty name for 'Cardiology and Cardiovascular Medicine'. |
| `-istics` | `f.casuistry` | fine | Casuistry | `Casuistics` | Direct plural/variant form for 'Casuistry'. |
| `-ics, -ology` | `f.child_health_pediatrics_perinatology` | fine | Pediatrics, Perinatology and Child Health | `Perinatology`, `Pediatrics` | Standalone constituent of 'Pediatrics, Perinatology and Child Health'. / Standalone US spelling for 'Pediatrics, Perinatology and Child Health' (only 'paediatrics' is present). |
| `-ics` | `f.combinatorics_discrete_mathematics` | fine | Discrete Mathematics and Combinatorics | `Discrete mathematics`, `Combinatorics` | Standalone constituent of 'Discrete Mathematics and Combinatorics'. / Standalone constituent of 'Discrete Mathematics and Combinatorics'. |
| `-ology` | `f.dentistry_general` | fine | General Dentistry | `Odontology`, `Stomatology` | Scientific/forensic dental term corresponding to 'General Dentistry'. / International/European clinical term for oral medicine and 'General Dentistry'. |
| `-ology` | `f.developmental_educational_psychology` | fine | Developmental and Educational Psychology | `Developmental psychology` | Standalone constituent of 'Developmental and Educational Psychology' (Educational Psychology is in alias_proposals). |
| `-ics` | `f.dietetics_nutrition` | fine | Nutrition and Dietetics | `Dietetics` | Standalone constituent of 'Nutrition and Dietetics' (alias_proposals only has malformed 'Nutrition and Dietetic'). |
| `-nomy` | `f.ecology` | fine | Ecology | `Bionomy` | Historical/classical synonym for ecology. |
| `-ics` | `f.econometrics_economics` | fine | Economics and Econometrics | `Econometrics` | Standalone constituent of 'Economics and Econometrics'. |
| `-ics` | `f.ergonomics_factor_human` | fine | Human Factors and Ergonomics | `Ergonomics` | Standalone discipline name for 'Human Factors and Ergonomics' (already carries 'human factors'). |
| `-ology` | `f.food_science` | fine | Food Science | `Food technology` | Closely paired alias for 'Food Science' (already carries 'food science and technology'). |
| `-ology` | `f.forensic_medicine_pathology` | fine | Pathology and Forensic Medicine | `Pathology` | Standalone specialty half of 'Pathology and Forensic Medicine'. |
| `-ology` | `f.geochemistry_petrology` | fine | Geochemistry and Petrology | `Petrology` | Standalone rock-science half of 'Geochemistry and Petrology'. |
| `-metry, -ology` | `f.geometry_topology` | fine | Geometry and Topology | `Topology`, `Geometry` | Standalone constituent of 'Geometry and Topology'. / Standalone constituent of 'Geometry and Topology'. |
| `-ology` | `f.geriatrics_gerontology` | fine | Geriatrics and Gerontology | `Gerontology` | Standalone constituent of 'Geriatrics and Gerontology' (already carries 'Geriatrics'). |
| `-ics, -ology` | `f.gynecology_obstetrics` | fine | Obstetrics and Gynecology | `Gynecology`, `Obstetrics` | Standalone specialty half of 'Obstetrics and Gynecology'. / Standalone specialty half of 'Obstetrics and Gynecology'. |
| `-iatry` | `f.health_mental_psychiatry` | fine | Psychiatry and Mental health | `Psychiatry` | Standalone specialty name for 'Psychiatry and Mental health'. |
| `-ology` | `f.hearing_speech` | fine | Speech and Hearing | `Audiology`, `Speech-language pathology` | Hearing science/clinical half of 'Speech and Hearing' (clinical work variant in promo.4530d832fedeeb66). / Speech disorders clinical term covered by 'Speech and Hearing'. |
| `-ology` | `f.imaging_medicine_nuclear_radiology` | fine | Radiology, Nuclear Medicine and Imaging | `Radiology` | Standalone specialty constituent of 'Radiology, Nuclear Medicine and Imaging'. |
| `-ology` | `f.insect_science` | fine | Insect Science | `Entomology` | Standard scientific term for 'Insect Science'. |
| `-ics` | `f.medicine_orthopedics_sport` | fine | Orthopedics and Sports Medicine | `Orthopedics` | Standalone US spelling for 'Orthopedics and Sports Medicine' (only 'orthopaedics' is present). |
| `-ology` | `f.medicine_pulmonary_respiratory` | fine | Pulmonary and Respiratory Medicine | `Pulmonology` | Standard medical specialty name for 'Pulmonary and Respiratory Medicine'. |
| `-ology` | `f.neuropsychology_physiological_psychology` | fine | Neuropsychology and Physiological Psychology | `Neuropsychology` | Standalone constituent of 'Neuropsychology and Physiological Psychology'. |
| `-ics` | `f.nonlinear_physics_statistical` | fine | Statistical and Nonlinear Physics | `Statistical physics` | Standalone constituent of 'Statistical and Nonlinear Physics'. |
| `-ology` | `f.otorhinolaryngology` | fine | Otorhinolaryngology | `Otolaryngology` | Standard shortened specialty name missing from 'Otorhinolaryngology'. |
| `-mancy, -ology` | `f.palmistry` | fine | palmistry | `Chirology`, `Chiromancy` | Traditional/alternative study of the hand synonymous with 'palmistry'. / Classical divination term synonymous with 'palmistry'. |
| `-ics` | `f.plastics_polymer` | fine | Polymers and Plastics | `Plastics` | Standalone constituent of 'Polymers and Plastics' (already carries 'polymers'). |
| `-istics` | `f.probability_statistics` | fine | Statistics and Probability | `Statistics` | Standalone discipline name for 'Statistics and Probability' (already carries 'Stats'). |
| `-graphy` | `f.radiological_technology_ultrasound` | fine | Radiological and Ultrasound Technology | `Radiography`, `Ultrasonography`, `Sonography` | Radiological imaging technique covered by 'Radiological and Ultrasound Technology'. / Diagnostic imaging modality name for 'Radiological and Ultrasound Technology'. / Clinical synonym for ultrasound imaging under 'Radiological and Ultrasound Technology'. |
| `-istics` | `f.study_urban` | fine | Urban Studies | `Urbanistics` | International/European academic synonym for 'Urban Studies'. |

## 3. Suggested Missing Domains (`discipline_suffix_missing_domains.jsonl`)

Complete inventory of all **401** genuinely distinct missing disciplines grouped by sector (**18** marked `in_pending_queue: true` with `pending_id`; **383** net-new).

### Natural & Formal Sciences (108 domains; 1 in pending queue, 107 net-new)

| Proposed Name | Suffix | Track | Pending Queue | Suggested Multi-Parents | Note |
|---|---|---|---|---|---|
| **Mineralogy** | `-ology` | `high_value` | No | `f.geology`, `f.geochemistry_petrology`, `c.earth_sciences` | Study of crystal structure, chemistry, and physical properties of minerals; distinct from general geology and petrology. |
| **Seismology** | `-ology` | `high_value` | No | `f.geophysics`, `f.geology`, `c.disaster_experience` | Scientific study of earthquakes and seismic wave propagation through Earth; distinct from general geophysics. |
| **Volcanology** | `-ology` | `high_value` | No | `f.geology`, `f.geophysics`, `c.earth_sciences` | Study of volcanoes, magma, and volcanic eruptions; distinct hazard and geological subdiscipline. |
| **Hydrology** | `-ology` | `high_value` | No | `c.earth_sciences`, `f.science_technology_water`, `c.environmental_stewardship` | Earth science of the distribution, circulation, and properties of terrestrial water; distinct from aquatic biology and water engineering. |
| **Glaciology** | `-ology` | `high_value` | No | `c.earth_sciences`, `f.change_global_planetary`, `f.change_climate` | Study of glaciers, ice sheets, and cryospheric processes; key to sea-level and climate research. |
| **Limnology** | `-ology` | `high_value` | No | `f.aquatic_science`, `f.ecology`, `c.earth_sciences` | Study of inland freshwater ecosystems (lakes, rivers, wetlands); distinct from marine oceanography. |
| **Speleology** | `-ology` | `high_value` | No | `f.geology`, `f.caving_climbing_spelunking`, `c.earth_sciences` | Scientific study and exploration of caves and karst systems; distinct from recreational caving. |
| **Edaphology** | `-ology` | `high_value` | No | `f.science_soil`, `f.agronomy_crop_science`, `f.ecology` | Study of soil influence on living organisms and plant growth; distinct from pedogenetic pedology. |
| **Geomorphology** | `-ology` | `high_value` | No | `f.geology`, `f.earth_process_surface`, `f.development_geography_planning` | Study of landforms and the physical/chemical processes shaping Earth's surface. |
| **Sedimentology** | `-ology` | `high_value` | No | `f.geology`, `f.geochemistry_petrology`, `f.earth_process_surface` | Study of sedimentary rocks, sand/silt deposition, and basin stratigraphy. |
| **Geochronology** | `-ology` | `high_value` | No | `f.geology`, `f.paleontology`, `c.earth_sciences` | Science of determining the age of rocks, fossils, and sediments via radiometric and stratigraphic dating. |
| **Paleoclimatology** | `-ology` | `high_value` | No | `f.paleontology`, `f.change_climate`, `c.earth_sciences` | Reconstruction and study of ancient climates from ice cores, sediments, and proxy records. |
| **Paleoecology** | `-ology` | `high_value` | No | `f.paleontology`, `f.ecology`, `c.earth_sciences` | Study of interactions between ancient organisms and prehistoric environments. |
| **Palynology** | `-ology` | `high_value` | No | `f.plant_science`, `f.paleontology`, `f.archeology` | Study of pollen, spores, and microscopic organic-walled particles across botany, paleoecology, and forensics. |
| **Astrobiology** | `-ology` | `high_value` | No | `c.life_sciences`, `c.astronomy_space`, `f.planetary_science_space` | Study of the origins, evolution, and potential distribution of life in the universe. |
| **Cosmology** | `-ology` | `high_value` | `promo.f87a1f6fd7bb0db7` | `c.astronomy_space`, `f.astronomy_astrophysics`, `c.physics` | Study of the origin, large-scale structure, and evolution of the universe (queued as alias in promo.f87a1f6fd7bb0db7). |
| **Climatology** | `-ology` | `high_value` | No | `f.atmospheric_science`, `f.change_climate`, `c.weather_climate_adaptation` | Scientific study of long-term climate systems and climate variability; distinct from short-term meteorology. |
| **Ornithology** | `-ology` | `high_value` | No | `f.animal_science_zoology`, `f.bird_conservation`, `c.life_sciences` | Zoological branch devoted to the scientific study of birds. |
| **Ichthyology** | `-ology` | `high_value` | No | `f.animal_science_zoology`, `f.aquatic_science`, `c.life_sciences` | Zoological branch devoted to the scientific study of fishes. |
| **Herpetology** | `-ology` | `high_value` | No | `f.animal_science_zoology`, `c.life_sciences`, `f.ecology` | Zoological branch studying amphibians and reptiles. |
| **Mammalogy** | `-ology` | `high_value` | No | `f.animal_science_zoology`, `c.life_sciences`, `f.biology_conservation` | Zoological branch studying mammals. |
| **Primatology** | `-ology` | `high_value` | No | `f.animal_science_zoology`, `f.anthropology`, `f.behavior_ecology_evolution_systematics` | Scientific study of non-human primates across biology, behavior, and conservation. |
| **Ethology** | `-ology` | `high_value` | No | `f.animal_science_zoology`, `f.behavior_ecology_evolution_systematics`, `c.life_sciences` | Scientific study of animal behavior in natural and evolutionary contexts. |
| **Malacology** | `-ology` | `high_value` | No | `f.animal_science_zoology`, `f.aquatic_science`, `c.life_sciences` | Zoological branch studying mollusks. |
| **Carcinology** | `-ology` | `high_value` | No | `f.animal_science_zoology`, `f.aquatic_science`, `c.life_sciences` | Zoological branch studying crustaceans. |
| **Arachnology** | `-ology` | `high_value` | No | `f.animal_science_zoology`, `c.life_sciences`, `f.ecology` | Zoological branch studying spiders and related arachnids. |
| **Mycology** | `-ology` | `high_value` | No | `c.life_sciences`, `f.microbiology`, `f.plant_science` | Scientific study of fungi, covering fungal biology, ecology, medical mycology, and fermentation. |
| **Phycology** | `-ology` | `high_value` | No | `f.plant_science`, `f.aquatic_science`, `c.life_sciences` | Scientific study of algae and marine/freshwater seaweeds. |
| **Bryology** | `-ology` | `high_value` | No | `f.plant_science`, `f.ecology`, `c.life_sciences` | Botanical subfield studying mosses, liverworts, and hornworts. |
| **Dendrology** | `-ology` | `high_value` | No | `f.plant_science`, `f.forestry`, `c.life_sciences` | Scientific study of trees and woody plants. |
| **Phytopathology** | `-ology` | `high_value` | No | `f.plant_science`, `f.agronomy_crop_science`, `f.microbiology` | Study of plant diseases caused by pathogens and environmental stress. |
| **Phenology** | `-ology` | `high_value` | No | `f.ecology`, `f.plant_science`, `f.change_climate` | Study of cyclic and seasonal natural phenomena in plants and animals relative to climate. |
| **Histology** | `-ology` | `high_value` | No | `f.biology_cell`, `f.anatomy`, `c.medicine_science` | Microscopic study of biological tissue structure and organization. |
| **Embryology** | `-ology` | `high_value` | No | `f.biology_developmental`, `c.life_sciences`, `c.reproduction_fertility` | Study of embryo formation, morphogenesis, and prenatal development. |
| **Morphology** | `-ology` | `high_value` | No | `c.life_sciences`, `f.anatomy`, `f.language_linguistics` | Study of form and structure in organisms (biological morphology) and words (linguistic morphology). |
| **Bacteriology** | `-ology` | `high_value` | No | `f.microbiology`, `f.disease_infectious`, `c.life_sciences` | Branch of microbiology studying bacteria, bacterial genetics, and pathogenesis. |
| **Chronobiology** | `-ology` | `high_value` | No | `c.life_sciences`, `f.physiology`, `c.sleep` | Study of biological rhythms, circadian clocks, and temporal physiology. |
| **Cryobiology** | `-ology` | `high_value` | No | `c.life_sciences`, `f.biophysics`, `c.biotechnology` | Study of low-temperature effects on living organisms and cryopreservation. |
| **Radiobiology** | `-ology` | `high_value` | No | `c.life_sciences`, `f.radiation`, `f.oncology` | Study of ionizing radiation effects on living tissues and organisms. |
| **Enzymology** | `-ology` | `high_value` | No | `f.biochemistry`, `f.catalysis`, `f.biology_molecular` | Study of enzymes, enzyme kinetics, and biochemical catalysis. |
| **Marine biology** | `-ology` | `high_value` | No | `f.aquatic_science`, `f.oceanography`, `c.life_sciences` | Scientific study of marine organisms and ocean ecosystems. |
| **Evolutionary biology** | `-ology` | `high_value` | No | `f.behavior_ecology_evolution_systematics`, `f.genetics`, `c.life_sciences` | Study of evolutionary processes, natural selection, speciation, and macroevolution. |
| **Synthetic biology** | `-ology` | `high_value` | No | `f.biotechnology`, `f.bioengineering`, `f.biology_molecular` | Engineering of novel biological parts, circuits, and organisms. |
| **Systems biology** | `-ology` | `high_value` | No | `c.life_sciences`, `f.modeling_simulation`, `f.biology_molecular` | Computational and mathematical modeling of complex biological networks. |
| **Cryptology** | `-ology` | `high_value` | No | `c.mathematics`, `f.encryption`, `c.cybersecurity` | Overarching mathematical discipline encompassing both cryptography and cryptanalysis. |
| **Methodology** | `-ology` | `high_value` | No | `f.research_theory`, `f.philosophy`, `c.science_research_work` | Systematic study of research methods, experimental design, and disciplinary procedures. |
| **Mechanics** | `-ics` | `high_value` | No | `c.physics`, `c.mechanical_engineering`, `f.computational_mechanics` | Foundational branch of physics studying motion, forces, and equilibrium of physical bodies. |
| **Quantum mechanics** | `-ics` | `high_value` | No | `c.physics`, `f.atomic_molecular_optics_physics`, `f.mathematical_physics` | Fundamental physical theory describing nature at atomic and subatomic scales. |
| **Fluid mechanics** | `-ics` | `high_value` | No | `c.physics`, `f.flow_fluid_process_transfer`, `c.mechanical_engineering` | Study of liquids and gases at rest and in motion. |
| **Thermodynamics** | `-ics` | `high_value` | No | `c.physics`, `f.chemistry_physical_theoretical`, `c.mechanical_engineering` | Study of heat, work, temperature, entropy, and energy transformations. |
| **Aerodynamics** | `-ics` | `high_value` | No | `c.physics`, `f.aerospace_engineering`, `f.flow_fluid_process_transfer` | Study of airflow and aerodynamic forces on moving bodies and aircraft. |
| **Hydrodynamics** | `-ics` | `high_value` | No | `c.physics`, `f.flow_fluid_process_transfer`, `f.engineering_ocean` | Study of fluids in motion, waves, and fluid forces on submerged or marine structures. |
| **Electrodynamics** | `-ics` | `high_value` | No | `c.physics`, `c.electrical_engineering` | Study of electric charges in motion and time-varying electromagnetic fields. |
| **Kinematics** | `-ics` | `high_value` | No | `c.physics`, `c.mechanical_engineering`, `c.mathematics` | Geometry of motion describing trajectories, velocities, and accelerations without forces. |
| **Bioinformatics** | `-ics` | `high_value` | No | `c.computer_science`, `f.genetics`, `f.biology_molecular` | Computational analysis of biological sequences, structures, and omics datasets. |
| **Cheminformatics** | `-ics` | `high_value` | No | `c.chemistry`, `c.computer_science`, `f.discovery_drug` | Computational storage, indexing, and modeling of chemical structures and molecular properties. |
| **Genomics** | `-ics` | `high_value` | No | `f.genetics`, `f.biology_molecular`, `c.biotechnology` | Study of whole genomes, genome sequencing, and comparative genomic structure. |
| **Proteomics** | `-ics` | `high_value` | No | `f.biochemistry`, `f.biology_molecular`, `f.biology_structural` | Large-scale study of proteomes, protein expression, and post-translational modifications. |
| **Metabolomics** | `-ics` | `high_value` | No | `f.biochemistry`, `f.analytical_chemistry`, `f.biology_molecular` | Large-scale profiling of cellular metabolites and metabolic pathways. |
| **Transcriptomics** | `-ics` | `high_value` | No | `f.genetics`, `f.biology_molecular`, `c.life_sciences` | Study of complete sets of RNA transcripts and gene expression profiles. |
| **Epigenetics** | `-ics` | `high_value` | No | `f.genetics`, `f.biology_developmental`, `f.biology_molecular` | Study of heritable gene-expression changes without DNA sequence alteration. |
| **Phylogenetics** | `-ics` | `high_value` | No | `f.behavior_ecology_evolution_systematics`, `f.genetics`, `c.life_sciences` | Study of evolutionary relationships among species using molecular and morphological trees. |
| **Chemometrics** | `-ics` | `high_value` | No | `f.analytical_chemistry`, `f.probability_statistics`, `c.chemistry` | Application of multivariate statistics and machine learning to chemical measurement data. |
| **Neurolinguistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `c.neuroscience`, `f.cognitive_neuroscience` | Study of neural mechanisms in the human brain controlling language comprehension and production. |
| **Computational linguistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `c.ai_ml`, `c.computer_science` | Statistical and computational modeling of natural language (NLP, parsing, speech, machine translation). |
| **Biostatistics** | `-istics` | `high_value` | No | `f.probability_statistics`, `c.public_health_science`, `c.medicine_science` | Statistical methodology applied to clinical trials, epidemiology, and biological research. |
| **Geostatistics** | `-istics` | `high_value` | No | `f.probability_statistics`, `f.geology`, `c.earth_sciences` | Spatial statistical modeling applied to ore estimation, hydrology, and environmental mapping. |
| **Heuristics** | `-istics` | `high_value` | No | `c.computer_science`, `f.decision_general_science`, `c.ai_ml` | Study and design of practical problem-solving, search, and decision rules. |
| **Cladistics** | `-istics` | `high_value` | No | `f.behavior_ecology_evolution_systematics`, `c.life_sciences` | Classification of organisms based on shared derived traits and common ancestry. |
| **Floristics** | `-istics` | `high_value` | No | `f.plant_science`, `f.ecology` | Study of regional flora composition, species checklists, and plant distribution. |
| **Faunistics** | `-istics` | `high_value` | No | `f.animal_science_zoology`, `f.ecology` | Study of regional fauna composition and animal species inventories. |
| **Physical geography** | `-graphy` | `high_value` | No | `f.development_geography_planning`, `c.earth_sciences`, `f.earth_process_surface` | Branch of geography studying natural features, landforms, climate, and Earth surface processes. |
| **Biogeography** | `-graphy` | `high_value` | No | `f.ecology`, `f.development_geography_planning`, `f.behavior_ecology_evolution_systematics` | Study of the geographic distribution of species and ecosystems across space and geological time. |
| **Topography** | `-graphy` | `high_value` | No | `f.development_geography_planning`, `f.earth_process_surface`, `c.civil_engineering` | Study and mapping of terrain elevation, relief, and surface features. |
| **Hydrography** | `-graphy` | `high_value` | No | `f.oceanography`, `f.development_geography_planning`, `c.transport_logistics` | Measurement and charting of oceans, seas, rivers, and coastal waters for navigation and science. |
| **Crystallography** | `-graphy` | `high_value` | No | `f.chemistry_inorganic`, `f.condensed_matter_physics`, `f.biology_structural` | Experimental determination of atomic and molecular crystal structures via diffraction. |
| **Chromatography** | `-graphy` | `high_value` | No | `f.analytical_chemistry`, `f.filtration_separation`, `c.chemistry` | Analytical separation science partitioning chemical mixtures across mobile and stationary phases. |
| **Stratigraphy** | `-graphy` | `high_value` | No | `f.geology`, `f.paleontology`, `c.earth_sciences` | Study of rock layers (strata) and geological layering across time. |
| **Petrography** | `-graphy` | `high_value` | No | `f.geochemistry_petrology`, `f.geology`, `c.earth_sciences` | Descriptive and microscopic analysis of rock mineral composition and textures. |
| **Seismography** | `-graphy` | `high_value` | No | `f.geophysics`, `f.instrumentation`, `c.earth_sciences` | Recording and instrumentation of seismic ground motion and earthquake waveforms. |
| **Cryptography** | `-graphy` | `high_value` | No | `f.encryption`, `c.mathematics`, `c.cybersecurity` | Practice and study of secure communication, ciphers, hashes, signatures, and cryptographic protocols. |
| **Steganography** | `-graphy` | `high_value` | No | `f.information_security`, `f.encryption`, `c.cybersecurity` | Practice of concealing secret data within ordinary non-secret media or messages. |
| **Trigonometry** | `-metry` | `high_value` | No | `f.geometry_topology`, `c.mathematics` | Branch of mathematics studying relationships between side lengths and angles of triangles. |
| **Stereometry** | `-metry` | `high_value` | No | `f.geometry_topology`, `c.mathematics` | Measurement and geometry of three-dimensional solid figures. |
| **Bathymetry** | `-metry` | `high_value` | No | `f.oceanography`, `f.engineering_ocean`, `c.earth_sciences` | Measurement of underwater depth and seafloor topography of oceans, seas, and lakes. |
| **Spectrometry** | `-metry` | `high_value` | No | `f.spectroscopy`, `f.analytical_chemistry`, `f.instrumentation` | Quantitative measurement of spectra, mass-to-charge ratios, and radiation intensities. |
| **Mass spectrometry** | `-metry` | `high_value` | No | `f.analytical_chemistry`, `f.spectroscopy`, `f.biochemistry` | Analytical technique measuring mass-to-charge ratios of ionized chemical and biological molecules. |
| **Spectrophotometry** | `-metry` | `high_value` | No | `f.analytical_chemistry`, `f.spectroscopy`, `f.atomic_molecular_optics_physics` | Quantitative measurement of light absorption or transmission as a function of wavelength. |
| **Calorimetry** | `-metry` | `high_value` | No | `f.chemistry_physical_theoretical`, `c.physics`, `f.instrumentation` | Measurement of heat transfer and enthalpy changes in chemical reactions or physical processes. |
| **Colorimetry** | `-metry` | `high_value` | No | `f.analytical_chemistry`, `f.atomic_molecular_optics_physics`, `f.sensory_system` | Quantification of color perception and colorimetric chemical concentration. |
| **Interferometry** | `-metry` | `high_value` | No | `f.atomic_molecular_optics_physics`, `c.physics`, `f.instrumentation` | Precision measurement via interference of superimposed optical, radio, or matter waves. |
| **Gravimetry** | `-metry` | `high_value` | No | `f.geophysics`, `f.analytical_chemistry`, `c.physics` | Measurement of gravitational field strength (geodesy) and gravimetric mass analysis. |
| **Magnetometry** | `-metry` | `high_value` | No | `f.geophysics`, `c.physics`, `f.instrumentation` | Measurement of magnetic fields in geophysics, space physics, and archaeology. |
| **Radiometry** | `-metry` | `high_value` | No | `c.physics`, `f.atomic_molecular_optics_physics`, `f.radiation` | Measurement of electromagnetic radiation across optical, infrared, and microwave bands. |
| **Hygrometry** | `-metry` | `high_value` | No | `f.atmospheric_science`, `f.humidity`, `f.instrumentation` | Measurement of atmospheric moisture and humidity. |
| **Astrometry** | `-metry` | `high_value` | No | `c.astronomy_space`, `f.astronomy_astrophysics`, `c.mathematics` | Precise measurement of positions, distances, and motions of stars and celestial bodies. |
| **Stoichiometry** | `-metry` | `high_value` | No | `c.chemistry`, `f.analytical_chemistry`, `c.mathematics` | Quantitative calculation of reactants and products in chemical reactions. |
| **Titrimetry** | `-metry` | `high_value` | No | `f.analytical_chemistry`, `c.chemistry` | Quantitative volumetric chemical analysis using standard titrant solutions. |
| **Thermometry** | `-metry` | `high_value` | No | `c.physics`, `f.instrumentation` | Science and instrumentation of temperature measurement. |
| **Morphometry** | `-metry` | `high_value` | No | `c.life_sciences`, `f.geometry_topology`, `f.anatomy` | Quantitative analysis of biological form, size, and shape variation. |
| **Biometry** | `-metry` | `high_value` | No | `f.probability_statistics`, `c.life_sciences` | Application of statistical methods to biological measurements and agricultural experiments. |
| **Flow cytometry** | `-metry` | `high_value` | No | `f.biology_cell`, `f.immunology`, `f.instrumentation` | Laser-based analytical technique for rapid single-cell counting, sorting, and biomarker detection. |
| **Observational astronomy** | `-nomy` | `high_value` | No | `c.astronomy_space`, `f.astronomy_astrophysics`, `f.instrumentation` | Acquisition and analysis of astronomical observations across telescopes and sky surveys. |
| **Radio astronomy** | `-nomy` | `high_value` | No | `c.astronomy_space`, `f.astronomy_astrophysics`, `f.processing_signal` | Subfield of astronomy studying celestial objects at radio wavelengths. |
| **Taxonomy** | `-nomy` | `high_value` | No | `f.behavior_ecology_evolution_systematics`, `c.life_sciences`, `f.information_library_science` | Science of naming, defining, and classifying biological organisms and knowledge structures. |
| **Tissue culture** | `-culture` | `high_value` | No | `f.biology_cell`, `f.biotechnology`, `f.horticulture` | In vitro cultivation and maintenance of biological cells, tissues, or plant explants. |
| **Microscopy** | `-scopy` | `high_value` | No | `f.atomic_molecular_optics_physics`, `f.biology_cell`, `f.instrumentation` | Technical field using optical, electron, and scanning probe microscopes to resolve micro/nanoscale structures. |
| **Telescopy** | `-scopy` | `high_value` | No | `c.astronomy_space`, `f.atomic_molecular_optics_physics`, `f.instrumentation` | Design and observational practice of optical and astronomical telescopes. |

### Medicine & Clinical (54 domains; 3 in pending queue, 51 net-new)

| Proposed Name | Suffix | Track | Pending Queue | Suggested Multi-Parents | Note |
|---|---|---|---|---|---|
| **Neonatology** | `-ology` | `high_value` | No | `f.child_health_pediatrics_perinatology`, `c.birth_of_child`, `c.medical_care` | Pediatric subspecialty focused on medical care of newborn and premature infants. |
| **Diabetology** | `-ology` | `high_value` | No | `f.diabetes_endocrinology_metabolism`, `f.endocrinology`, `c.medical_care` | Clinical subspecialty dedicated to diabetes mellitus diagnosis and metabolic management. |
| **Andrology** | `-ology` | `high_value` | No | `f.urology`, `f.medicine_reproductive`, `c.reproduction_fertility` | Medical specialty addressing male reproductive health and urological disorders. |
| **Proctology** | `-ology` | `high_value` | No | `f.gastroenterology`, `f.surgery`, `c.medical_care` | Medical and surgical specialty dealing with disorders of the rectum, anus, and colon. |
| **Angiology** | `-ology` | `high_value` | No | `f.cardiology_cardiovascular_medicine`, `c.medicine_science` | Medical specialty studying diseases of blood vessels and the lymphatic system. |
| **Phlebology** | `-ology` | `high_value` | No | `f.cardiology_cardiovascular_medicine`, `c.medical_care` | Clinical subspecialty focused on venous disorders such as varicose veins and thrombosis. |
| **Traumatology** | `-ology` | `high_value` | No | `f.emergency_medicine`, `f.medicine_orthopedics_sport`, `c.accident_injury` | Study and surgical treatment of severe physical wounds and acute traumatic injuries. |
| **Somnology** | `-ology` | `high_value` | No | `c.sleep`, `f.neurology`, `c.medicine_science` | Clinical sleep medicine studying sleep architecture and sleep disorders. |
| **Venereology** | `-ology` | `high_value` | No | `f.dermatology`, `f.disease_infectious`, `c.sexuality` | Medical specialty dealing with sexually transmitted infections (often paired as dermatovenereology). |
| **Serology** | `-ology` | `high_value` | No | `f.immunology`, `f.laboratory_medical_technology`, `f.disease_infectious` | Diagnostic study of blood serum antibodies and immune reactions. |
| **Cytopathology** | `-ology` | `high_value` | No | `f.forensic_medicine_pathology`, `f.biology_cell`, `f.oncology` | Diagnostic pathology examining individual cells (e.g., Pap smears, fine-needle aspirates). |
| **Histopathology** | `-ology` | `high_value` | No | `f.forensic_medicine_pathology`, `f.anatomy`, `f.oncology` | Microscopic examination of biopsied biological tissue to diagnose disease. |
| **Neuropathology** | `-ology` | `high_value` | No | `f.forensic_medicine_pathology`, `f.neurology`, `c.neuroscience` | Pathological study of nervous system tissues, neurodegeneration, and brain tumors. |
| **Psychopathology** | `-ology` | `high_value` | No | `f.health_mental_psychiatry`, `f.clinical_psychology`, `c.mental_health` | Scientific study of mental disorders, abnormal cognition, and psychiatric symptomatology. |
| **Kinesiology** | `-ology` | `high_value` | No | `f.physiology`, `f.physical_rehabilitation_sport_therapy_therapy`, `c.exercise_fitness` | Scientific study of human body movement, biomechanics, and exercise physiology. |
| **Reflexology** | `-ology` | `universal_floor` | No | `c.alternative_medicine`, `f.complementary_manual_therapy` | Complementary manual practice applying pressure to reflex zones on feet, hands, or ears. |
| **Pharmacokinetics** | `-ics` | `high_value` | No | `f.pharmacology`, `f.discovery_drug`, `c.medication_adherence` | Study of drug absorption, distribution, metabolism, and excretion (ADME) over time. |
| **Pharmacogenomics** | `-ics` | `high_value` | No | `f.pharmacology`, `f.genetics`, `f.medicine_molecular` | Study of how genetic variation shapes individual responses to pharmaceuticals. |
| **Endodontics** | `-ics` | `high_value` | No | `f.dentistry_general`, `c.medical_care` | Dental specialty treating dental pulp, root canals, and periapical tissues. |
| **Prosthodontics** | `-ics` | `high_value` | No | `f.dentistry_general`, `c.medical_care` | Dental specialty designing and fitting crowns, bridges, dentures, and dental implants. |
| **Pedodontics** | `-ics` | `high_value` | No | `f.dentistry_general`, `f.child_health_pediatrics_perinatology` | Pediatric dentistry dedicated to oral health of infants, children, and adolescents. |
| **Prosthetics** | `-ics` | `high_value` | `promo.08bb74465c66e114` | `f.biomedical_engineering`, `f.rehabilitation`, `c.disability_adaptation` | Design, fitting, and clinical use of artificial limbs and prosthetic devices (queued in promo.08bb74465c66e114). |
| **Orthotics** | `-ics` | `high_value` | No | `f.medicine_orthopedics_sport`, `f.rehabilitation`, `c.disability_adaptation` | Design and clinical fitting of braces, splints, and musculoskeletal support devices. |
| **Bariatrics** | `-ics` | `high_value` | No | `c.medicine_science`, `f.dietetics_nutrition`, `f.surgery` | Branch of medicine addressing causes, prevention, and surgical/medical treatment of obesity. |
| **Tomography** | `-graphy` | `high_value` | No | `f.imaging_medicine_nuclear_radiology`, `f.radiological_technology_ultrasound`, `c.physics` | Cross-sectional imaging by waves (CT, PET, seismic, and optical coherence tomography). |
| **Mammography** | `-graphy` | `high_value` | No | `f.imaging_medicine_nuclear_radiology`, `c.preventive_health`, `f.oncology` | Low-energy X-ray breast imaging for early breast cancer screening and diagnosis. |
| **Angiography** | `-graphy` | `high_value` | No | `f.cardiology_cardiovascular_medicine`, `f.imaging_medicine_nuclear_radiology` | Medical imaging visualizing the lumen of blood vessels and coronary arteries. |
| **Echocardiography** | `-graphy` | `high_value` | No | `f.cardiology_cardiovascular_medicine`, `f.radiological_technology_ultrasound` | Diagnostic ultrasound imaging of heart chambers, valves, and blood flow. |
| **Electroencephalography** | `-graphy` | `high_value` | No | `f.neurology`, `f.clinical_neurology`, `c.neuroscience` | Electrophysiological monitoring of brain electrical activity (EEG) for epilepsy and sleep. |
| **Electrocardiography** | `-graphy` | `high_value` | No | `f.cardiology_cardiovascular_medicine`, `c.medical_care` | Diagnostic recording of cardiac electrical activity (ECG/EKG). |
| **Polysomnography** | `-graphy` | `high_value` | No | `c.sleep`, `f.neurology`, `c.medical_care` | Multi-parametric overnight sleep study recording EEG, breathing, oxygen, and heart rhythm. |
| **Dosimetry** | `-metry` | `high_value` | No | `f.imaging_medicine_nuclear_radiology`, `f.radiation`, `c.occupational_safety` | Measurement and calculation of absorbed ionizing radiation doses in medicine and nuclear safety. |
| **Optometry** | `-metry` | `high_value` | `promo.c9696dca574d93a5` | `f.ophthalmology`, `c.medical_care`, `f.sensory_system` | Healthcare profession examining vision, prescribing corrective lenses, and detecting ocular disorders (queued in promo.c9696dca574d93a5). |
| **Audiometry** | `-metry` | `high_value` | No | `f.hearing_speech`, `f.auditory_disease_system`, `f.instrumentation` | Diagnostic measurement of hearing acuity across frequencies and intensities. |
| **Spirometry** | `-metry` | `high_value` | No | `f.medicine_pulmonary_respiratory`, `f.physiology` | Pulmonary function testing measuring lung volume and airflow rates. |
| **Oximetry** | `-metry` | `high_value` | No | `f.medicine_pulmonary_respiratory`, `f.care_care_critical_intensive_medicine` | Non-invasive measurement of blood oxygen saturation (pulse oximetry). |
| **Densitometry** | `-metry` | `high_value` | No | `f.imaging_medicine_nuclear_radiology`, `f.analytical_chemistry` | Quantitative measurement of optical, radiographic, or bone mineral density (DEXA). |
| **Child psychiatry** | `-iatry` | `high_value` | No | `f.health_mental_psychiatry`, `f.child_health_pediatrics_perinatology`, `c.mental_health` | Psychiatric subspecialty diagnosing and treating mental and behavioral disorders in children and adolescents. |
| **Forensic psychiatry** | `-iatry` | `high_value` | No | `f.health_mental_psychiatry`, `c.legal_system`, `c.policing_enforcement` | Interface of psychiatry and law covering competency evaluations, risk assessment, and criminal responsibility. |
| **Neuropsychiatry** | `-iatry` | `high_value` | No | `f.health_mental_psychiatry`, `f.neurology`, `c.neuroscience` | Clinical specialty bridging neurology and psychiatry for brain-behavior and neurocognitive disorders. |
| **Podiatry** | `-iatry` | `high_value` | No | `c.medicine_science`, `c.medical_care`, `f.medicine_orthopedics_sport` | Clinical specialty devoted to diagnosis and medical/surgical care of foot, ankle, and lower extremity disorders. |
| **Physiatry** | `-iatry` | `high_value` | `local_promo.6cbbc64f7f4b4a4e` | `f.rehabilitation`, `c.medicine_science`, `f.physical_rehabilitation_sport_therapy_therapy` | Medical specialty of Physical Medicine and Rehabilitation (PM&R) restoring functional ability (related local_promo.6cbbc64f7f4b4a4e). |
| **Phoniatry** | `-iatry` | `high_value` | No | `f.otorhinolaryngology`, `f.hearing_speech`, `c.medical_care` | Medical specialty treating voice, speech, swallowing, and vocal-fold disorders. |
| **Phthisiatry** | `-iatry` | `high_value` | No | `f.medicine_pulmonary_respiratory`, `f.disease_infectious` | Clinical subspecialty historically and internationally dedicated to tuberculosis treatment. |
| **Hippiatry** | `-iatry` | `high_value` | No | `f.veterinarian`, `f.equine`, `f.service_veterinary` | Veterinary medicine specializing in equine health and horse care. |
| **Endoscopy** | `-scopy` | `high_value` | No | `f.gastroenterology`, `f.surgery`, `c.medical_care` | Minimally invasive internal visual examination and procedure using an endoscope. |
| **Laparoscopy** | `-scopy` | `high_value` | No | `f.surgery`, `f.gynecology_obstetrics`, `c.medical_care` | Minimally invasive abdominal/pelvic surgery using keyhole incisions and a laparoscope. |
| **Arthroscopy** | `-scopy` | `high_value` | No | `f.medicine_orthopedics_sport`, `f.surgery` | Minimally invasive surgical examination and repair of joint interiors. |
| **Bronchoscopy** | `-scopy` | `high_value` | No | `f.medicine_pulmonary_respiratory`, `c.medical_care` | Endoscopic visualization and biopsy of airways and bronchial passages. |
| **Colonoscopy** | `-scopy` | `high_value` | No | `f.gastroenterology`, `c.preventive_health` | Endoscopic examination of the large bowel for cancer screening and gastrointestinal diagnosis. |
| **Dermoscopy** | `-scopy` | `high_value` | No | `f.dermatology`, `f.oncology` | Non-invasive magnified skin-surface microscopy for melanoma and lesion diagnosis. |
| **Ophthalmoscopy** | `-scopy` | `high_value` | No | `f.ophthalmology`, `c.medical_care` | Clinical examination of the ocular fundus, retina, and optic disc. |
| **Otoscopy** | `-scopy` | `high_value` | No | `f.otorhinolaryngology`, `c.medical_care` | Clinical inspection of the external ear canal and tympanic membrane. |
| **Fluoroscopy** | `-scopy` | `high_value` | No | `f.imaging_medicine_nuclear_radiology`, `f.radiological_technology_ultrasound` | Real-time continuous X-ray imaging used in interventional radiology and surgery. |

### Engineering & Tech (52 domains; 3 in pending queue, 49 net-new)

| Proposed Name | Suffix | Track | Pending Queue | Suggested Multi-Parents | Note |
|---|---|---|---|---|---|
| **Nanotechnology** | `-ology` | `high_value` | `promo.0ebcb903fab06512` | `c.materials_science`, `c.physics`, `c.biotechnology` | Manipulation of matter at atomic and nanoscale dimensions (queued in promo.0ebcb903fab06512). |
| **Information technology** | `-ology` | `high_value` | No | `c.it_operations`, `c.computer_science`, `f.information_system` | Umbrella field of enterprise computing, networking, software infrastructure, and digital operations. |
| **Educational technology** | `-ology` | `high_value` | No | `f.education`, `c.digital_tool_use`, `c.higher_education` | Design and use of digital hardware, software, and pedagogy to facilitate learning. |
| **Tribology** | `-ology` | `high_value` | No | `c.mechanical_engineering`, `c.materials_science`, `f.coating_film_surface` | Science and engineering of friction, lubrication, and wear between interacting surfaces. |
| **Rheology** | `-ology` | `high_value` | No | `c.materials_science`, `c.physics`, `f.flow_fluid_process_transfer` | Study of flow and deformation of non-Newtonian fluids, polymers, gels, and soft matter. |
| **Gemology** | `-ology` | `high_value` | No | `f.geology`, `c.skilled_trades`, `c.materials_science` | Science of identifying, grading, and evaluating natural and synthetic gemstones. |
| **Horology** | `-ology` | `high_value` | No | `c.mechanical_engineering`, `c.skilled_trades`, `f.handicraft_worker` | Art and science of timekeeping and constructing precision clocks and watches. |
| **Oenology** | `-ology` | `high_value` | No | `f.food_science`, `f.agronomy_crop_science`, `c.eating_drinking` | Science and study of winemaking from fermentation through aging and sensory evaluation. |
| **Zymology** | `-ology` | `high_value` | No | `f.biochemistry`, `f.microbiology`, `f.food_science` | Scientific study of biochemical fermentation processes, yeasts, and fermentation kinetics. |
| **Mixology** | `-ology` | `universal_floor` | No | `c.hospitality_work`, `f.bartender_waiter`, `c.cooking` | Craft and technique of designing and preparing cocktails and mixed beverages. |
| **Cosmetology** | `-ology` | `universal_floor` | No | `c.personal_appearance`, `f.beautician_hairdresser_related_worker`, `f.cosmetics` | Professional practice and training in hair styling, skin care, makeup, and beauty treatments. |
| **Photonics** | `-ics` | `high_value` | No | `f.atomic_molecular_optics_physics`, `f.electrical_electronic_engineering`, `f.electronic_magnetic_material_optical` | Science and engineering of generating, detecting, and manipulating photons (lasers, fiber optics). |
| **Statics** | `-ics` | `high_value` | No | `c.mechanical_engineering`, `c.civil_engineering`, `c.physics` | Branch of mechanics analyzing forces and moments in bodies at static equilibrium. |
| **Geomatics** | `-ics` | `high_value` | No | `f.development_geography_planning`, `c.computer_science`, `f.architect_designer_planner_surveyor` | Discipline of gathering, storing, processing, and delivering spatially referenced geographic data (GIS/GNSS). |
| **Telematics** | `-ics` | `high_value` | No | `f.communication_computer_network`, `c.transport_logistics`, `f.automotive_engineering` | Integration of telecommunications and informatics for connected vehicles, fleet tracking, and IoT. |
| **Biometrics** | `-ics` | `high_value` | No | `c.statistics_data`, `c.cybersecurity`, `c.life_sciences` | Automated measurement and statistical analysis of physical/behavioral human traits for identity and biology. |
| **Robotics** | `-ics` | `high_value` | No | `c.ai_ml`, `c.mechanical_engineering`, `f.control_engineering_system` | Interdisciplinary engineering and AI field for designing, building, and operating autonomous robots. |
| **Cybernetics** | `-ics` | `high_value` | No | `f.control_engineering_system`, `c.computer_science`, `c.ai_ml` | Transdisciplinary study of feedback, control, and communication in machines and living systems. |
| **Mechatronics** | `-ics` | `high_value` | No | `c.mechanical_engineering`, `f.electrical_electronic_engineering`, `f.control_engineering_system` | Integration of mechanical, electronic, and control-software engineering in smart machinery. |
| **Avionics** | `-ics` | `high_value` | No | `f.aerospace_engineering`, `f.electrical_electronic_engineering`, `f.aircraft_operating` | Electronic navigation, flight-control, and communication systems used in aircraft and spacecraft. |
| **Bionics** | `-ics` | `high_value` | No | `f.bioengineering`, `f.biomedical_engineering`, `c.materials_science` | Application of biological mechanisms and functions to engineering and prosthetic devices. |
| **Microelectronics** | `-ics` | `high_value` | No | `f.electrical_electronic_engineering`, `f.electronic_magnetic_material_optical`, `c.manufacturing` | Design and fabrication of miniature semiconductor integrated circuits and microchips. |
| **Optoelectronics** | `-ics` | `high_value` | No | `f.electrical_electronic_engineering`, `f.atomic_molecular_optics_physics`, `f.electronic_magnetic_material_optical` | Study and engineering of electronic devices that source, detect, and control light. |
| **Spintronics** | `-ics` | `high_value` | No | `f.condensed_matter_physics`, `f.electrical_electronic_engineering`, `f.electronic_magnetic_material_optical` | Spin-based solid-state electronics exploiting electron spin alongside charge. |
| **Cryogenics** | `-ics` | `high_value` | No | `c.physics`, `c.mechanical_engineering`, `f.cooling_heating` | Production and behavior of materials and engineering systems at ultra-low temperatures. |
| **Hydraulics** | `-ics` | `high_value` | No | `c.mechanical_engineering`, `c.civil_engineering`, `f.flow_fluid_process_transfer` | Applied science of liquid pressure, fluid power machinery, and open-channel water flow. |
| **Pneumatics** | `-ics` | `high_value` | No | `c.mechanical_engineering`, `f.engineering_industrial_manufacturing`, `f.flow_fluid_process_transfer` | Use of pressurized gas or compressed air for mechanical actuation and control. |
| **Geotechnics** | `-ics` | `high_value` | No | `f.civil_engineering_structural`, `f.geology`, `f.science_soil` | Application of soil and rock mechanics to foundations, tunnels, slopes, and civil works. |
| **Aeronautics** | `-ics` | `high_value` | No | `f.aerospace_engineering`, `f.aircraft_operating`, `c.air_travel` | Science and engineering of atmospheric flight and aircraft design. |
| **Astronautics** | `-ics` | `high_value` | No | `f.aerospace_engineering`, `c.astronomy_space`, `f.planetary_science_space` | Theory and engineering of spaceflight and spacecraft operations beyond the atmosphere. |
| **Pyrotechnics** | `-ics` | `high_value` | No | `c.chemistry`, `c.celebrations`, `c.manufacturing` | Science and craft of self-sustained exothermic reactions for fireworks, flares, and propellants. |
| **Haptics** | `-ics` | `high_value` | No | `f.computer_human_interaction`, `f.sensory_system`, `c.mechanical_engineering` | Tactile feedback technology and touch-sensation engineering in interfaces and robotics. |
| **Photovoltaics** | `-ics` | `high_value` | No | `f.energy_environment_renewable_sustainability`, `f.energy_engineering_power_technology`, `c.electrical_engineering` | Conversion of sunlight into electricity via semiconductor solar cells. |
| **Ballistics** | `-istics` | `high_value` | No | `c.physics`, `c.military_defence`, `c.policing_enforcement` | Science of projectile propulsion, flight dynamics, terminal impact, and forensic firearms analysis. |
| **Cartography** | `-graphy` | `high_value` | `promo.77895e2b131194c5` | `f.development_geography_planning`, `f.architect_designer_planner_surveyor`, `c.visual_arts` | Science and art of mapmaking and spatial representation (queued in promo.77895e2b131194c5). |
| **Metallography** | `-graphy` | `high_value` | No | `c.materials_science`, `f.alloy_metal`, `f.general_material_science` | Microscopic study of the microstructure and grain boundaries of metals and alloys. |
| **Holography** | `-graphy` | `high_value` | No | `f.atomic_molecular_optics_physics`, `c.visual_arts`, `f.instrumentation` | Optical recording and reconstruction of three-dimensional light fields (holograms). |
| **Telemetry** | `-metry` | `high_value` | No | `f.instrumentation`, `f.communication_computer_network`, `f.control_engineering_system` | Automated remote measurement and wireless transmission of sensor data. |
| **Photogrammetry** | `-metry` | `high_value` | No | `f.computer_pattern_recognition_vision`, `f.development_geography_planning`, `f.architect_designer_planner_surveyor` | Extracting 3D measurements, maps, and models from overlapping photographs. |
| **Chronometry** | `-metry` | `high_value` | No | `f.instrumentation`, `c.physics`, `c.astronomy_space` | Science of precision time measurement and atomic/mechanical time standards. |
| **Metallurgy** | `-urgy` | `high_value` | No | `c.materials_science`, `f.alloy_metal`, `f.general_material_science` | Science and engineering of extracting, refining, alloying, and processing metals. |
| **Hydrometallurgy** | `-urgy` | `high_value` | No | `c.materials_science`, `f.alloy_metal`, `f.chemistry_inorganic` | Aqueous chemical extraction and recovery of metals from ores and recycled materials. |
| **Pyrometallurgy** | `-urgy` | `high_value` | No | `c.materials_science`, `f.alloy_metal`, `f.finishing_metal_operator_plant_processing` | High-temperature smelting, roasting, and thermal refining of metals. |
| **Siderurgy** | `-urgy` | `high_value` | No | `c.materials_science`, `f.iron`, `f.alloy_metal` | Extractive metallurgy and manufacturing technology specific to iron and steel. |
| **Zymurgy** | `-urgy` | `high_value` | No | `f.biochemistry`, `f.food_science`, `c.cooking` | Applied chemistry of fermentation in brewing, distilling, and industrial bio-fermentation. |
| **Chemurgy** | `-urgy` | `high_value` | No | `c.chemistry`, `c.agricultural_science`, `f.chemistry_process_technology` | Industrial chemistry converting agricultural raw materials into non-food chemicals and bio-products. |
| **Landscape architecture** | `-tecture` | `high_value` | `promo.7daedb16c42a6dfb` | `f.architecture`, `c.urban_planning`, `f.horticulture` | Design of outdoor public spaces, parks, campuses, and ecological landscapes (queued in promo.7daedb16c42a6dfb). |
| **Naval architecture** | `-tecture` | `high_value` | No | `f.architecture`, `f.engineering_ocean`, `c.mechanical_engineering` | Engineering and design of marine vessels, ships, submarines, and offshore structures. |
| **Software architecture** | `-tecture` | `high_value` | No | `c.software_development`, `c.computer_science`, `f.software` | High-level structural design of software systems, components, and interfaces. |
| **Information architecture** | `-tecture` | `high_value` | No | `f.information_library_science`, `f.computer_human_interaction`, `c.software_development` | Structural design and organization of shared information environments, navigation, and taxonomies. |
| **Enterprise architecture** | `-tecture` | `high_value` | No | `f.information_management_system`, `c.it_operations`, `f.management_strategy` | Alignment of organizational business strategy with IT infrastructure and data architecture. |
| **Stereoscopy** | `-scopy` | `high_value` | No | `f.atomic_molecular_optics_physics`, `c.film_tv_video`, `f.sensory_system` | Technique for creating or enhancing depth perception through binocular imaging. |

### Social Sciences (24 domains; 2 in pending queue, 22 net-new)

| Proposed Name | Suffix | Track | Pending Queue | Suggested Multi-Parents | Note |
|---|---|---|---|---|---|
| **Ethnology** | `-ology` | `high_value` | No | `f.anthropology`, `f.cultural_study` | Comparative branch of anthropology analyzing cultures, kinship, and peoples across societies. |
| **Sexology** | `-ology` | `high_value` | No | `c.sexuality`, `c.psychology`, `f.human_sexuality` | Scientific study of human sexuality, sexual behavior, and sexual health. |
| **Thanatology** | `-ology` | `high_value` | No | `c.death_dying`, `c.bereavement`, `c.psychology` | Interdisciplinary study of death, dying, palliative care, and bereavement. |
| **Futurology** | `-ology` | `high_value` | No | `c.sociology`, `f.management_strategy`, `f.research_theory` | Systematic study of long-term social, technological, and geopolitical futures (futures studies). |
| **Psychometrics** | `-ics` | `high_value` | No | `c.psychology`, `f.probability_statistics`, `f.standardized_test` | Theory and technique of psychological measurement, IQ/aptitude testing, and latent-trait modeling. |
| **Sociometrics** | `-ics` | `high_value` | No | `c.sociology`, `f.probability_statistics` | Quantitative measurement of social networks, group attraction, and interpersonal relationships. |
| **Bibliometrics** | `-ics` | `high_value` | No | `f.information_library_science`, `f.probability_statistics` | Statistical analysis of books, scholarly articles, and citation networks. |
| **Scientometrics** | `-ics` | `high_value` | No | `f.information_library_science`, `f.research_theory`, `f.probability_statistics` | Quantitative study of scientific output, journal impact, and research ecosystems. |
| **Cliometrics** | `-ics` | `high_value` | No | `f.history`, `f.econometrics_economics` | Systematic application of economic theory and econometrics to the study of history. |
| **Macroeconomics** | `-ics` | `high_value` | No | `c.economics`, `f.econometrics_economics` | Branch of economics analyzing aggregate national/global output, inflation, unemployment, and monetary policy. |
| **Microeconomics** | `-ics` | `high_value` | No | `c.economics`, `f.econometrics_economics` | Branch of economics studying individual consumer, household, and firm decision-making and markets. |
| **Pedagogics** | `-ics` | `high_value` | No | `f.education`, `c.tutoring_teaching` | Systematic study of educational theory and pedagogical practice. |
| **Didactics** | `-ics` | `high_value` | No | `f.education`, `c.tutoring_teaching` | Theory and systematic science of teaching methods and curriculum instruction. |
| **Sociolinguistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `c.sociology` | Study of how language varies and interacts with social class, gender, identity, and community. |
| **Psycholinguistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `c.psychology`, `f.cognitive_experimental_psychology` | Study of psychological and cognitive mechanisms underlying language acquisition and comprehension. |
| **Human geography** | `-graphy` | `high_value` | `promo.6a02430e4191c0bd` | `f.development_geography_planning`, `c.sociology`, `f.anthropology` | Branch of geography studying human populations, urban spaces, and cultural/economic landscapes (queued in promo.6a02430e4191c0bd). |
| **Economic geography** | `-graphy` | `high_value` | `local_promo.30556499deeb2ee0` | `f.development_geography_planning`, `c.economics` | Study of spatial distribution of economic activity, trade, and regional development (queued in local_promo.30556499deeb2ee0). |
| **Ethnography** | `-graphy` | `high_value` | No | `f.anthropology`, `c.sociology`, `f.cultural_study` | Qualitative field-research methodology describing living cultures and social groups through participant observation. |
| **Anthropometry** | `-metry` | `high_value` | No | `f.anthropology`, `f.ergonomics_factor_human`, `c.statistics_data` | Systematic measurement of human body dimensions for physical anthropology, clothing, and ergonomics. |
| **Psychometry** | `-metry` | `high_value` | No | `c.psychology`, `f.probability_statistics` | Measurement of mental traits/processes (and historical parapsychology term; distinct from psychometric testing). |
| **Political economy** | `-nomy` | `high_value` | No | `c.economics`, `c.political_science` | Interdisciplinary study of how political institutions, power, and law interact with economic systems. |
| **Circular economy** | `-nomy` | `high_value` | No | `c.economics`, `c.waste_recycling`, `f.sustainability` | Economic model centered on reuse, repair, remanufacturing, and closed-loop resource cycles. |
| **Folk culture** | `-culture` | `universal_floor` | No | `c.cultural_identity`, `f.cultural_study`, `c.folk_belief` | Traditional vernacular customs, oral lore, music, and everyday crafts of local communities. |
| **Material culture** | `-culture` | `high_value` | No | `f.archeology`, `f.anthropology`, `c.cultural_identity` | Study of physical artifacts, objects, architecture, and spaces shaped by human cultures. |

### Law & Policy (10 domains; 0 in pending queue, 10 net-new)

| Proposed Name | Suffix | Track | Pending Queue | Suggested Multi-Parents | Note |
|---|---|---|---|---|---|
| **Criminology** | `-ology` | `high_value` | No | `c.sociology`, `c.legal_system`, `c.policing_enforcement` | Scientific study of crime, criminal behavior, causation, and criminal justice responses. |
| **Penology** | `-ology` | `high_value` | No | `c.incarceration`, `c.legal_system`, `c.sociology` | Subfield of criminology studying punishment, prisons, corrections, and rehabilitation. |
| **Victimology** | `-ology` | `high_value` | No | `c.sociology`, `c.legal_system`, `c.human_rights` | Study of victimization, trauma, victim-offender relationships, and victim rights. |
| **Psephology** | `-ology` | `high_value` | No | `c.voting_elections`, `c.political_science`, `c.statistics_data` | Quantitative study and statistical analysis of elections, voting behavior, and polls. |
| **Geopolitics** | `-ics` | `high_value` | No | `c.political_science`, `f.international_political_relation_science`, `f.development_geography_planning` | Study of how geography, resources, and spatial power shape international relations. |
| **Civics** | `-ics` | `high_value` | No | `c.political_science`, `c.political_participation`, `f.education` | Study of rights, duties of citizenship, and civic institutions. |
| **Forensic linguistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `c.legal_system`, `c.policing_enforcement` | Application of linguistic analysis to legal texts, authorship attribution, and criminal investigations. |
| **Statecraft** | `-craft` | `high_value` | No | `c.political_science`, `c.public_administration`, `c.military_defence` | Art and practice of conducting state affairs, diplomacy, and national governance. |
| **Fieldcraft** | `-craft` | `universal_floor` | No | `c.military_defence`, `c.outdoor_recreation`, `c.security_services` | Practical tactical and survival skills for operating covertly or effectively in outdoor terrain. |
| **Dactyloscopy** | `-scopy` | `high_value` | No | `f.forensic_medicine_pathology`, `c.policing_enforcement` | Forensic science of fingerprint identification and ridge-pattern comparison. |

### Humanities & Arts (74 domains; 6 in pending queue, 68 net-new)

| Proposed Name | Suffix | Track | Pending Queue | Suggested Multi-Parents | Note |
|---|---|---|---|---|---|
| **Philology** | `-ology` | `high_value` | `promo.27cb7ff918ab0500` | `f.language_linguistics`, `f.history`, `f.literary_literature_theory` | Historical and textual study of classical and historical languages and manuscripts (queued in promo.27cb7ff918ab0500). |
| **Phonology** | `-ology` | `high_value` | No | `f.language_linguistics`, `c.linguistics_literature` | Branch of linguistics studying systematic sound patterns and phonemes in languages. |
| **Etymology** | `-ology` | `high_value` | No | `f.language_linguistics`, `f.history` | Study of the origin, history, and semantic evolution of words. |
| **Lexicology** | `-ology` | `high_value` | No | `f.language_linguistics`, `c.linguistics_literature` | Linguistic study of vocabulary, lexical structure, and word meaning. |
| **Dialectology** | `-ology` | `high_value` | No | `f.language_linguistics`, `f.development_geography_planning` | Scientific study of regional and social dialects and linguistic geography. |
| **Narratology** | `-ology` | `high_value` | No | `f.literary_literature_theory`, `c.creative_writing`, `c.film_tv_video` | Theory and structural study of narrative, storytelling, and plot across media. |
| **Semiology** | `-ology` | `high_value` | No | `f.language_linguistics`, `f.philosophy`, `f.communication` | Saussurean study of signs and symbols as elements of communicative behavior. |
| **Musicology** | `-ology` | `high_value` | No | `c.arts_humanities_studies`, `f.music`, `c.music_making` | Scholarly study of music history, music theory, acoustics, and musical works. |
| **Ethnomusicology** | `-ology` | `high_value` | No | `c.arts_humanities_studies`, `f.anthropology`, `f.music` | Study of music in its cultural, social, and global ethnographic contexts. |
| **Organology** | `-ology` | `high_value` | No | `f.music`, `c.arts_humanities_studies`, `c.crafts_hobbies` | Scientific and historical study of musical instruments and their classification. |
| **Vexillology** | `-ology` | `universal_floor` | No | `f.history`, `c.cultural_identity` | Scholarly study of the history, symbolism, and design of flags. |
| **Genealogy** | `-ology` | `universal_floor` | No | `f.history`, `c.family_ties`, `f.archivist_curator_librarian` | Tracing and documentation of family lineages, pedigrees, and ancestral history. |
| **Codicology** | `-ology` | `high_value` | No | `f.history`, `f.archivist_curator_librarian` | Study of manuscripts as physical books (codices), bindings, parchment, and scribal practices. |
| **Theology** | `-ology` | `high_value` | `promo.1b4ba8e648b255ec` | `c.arts_humanities_studies`, `c.religion_worship`, `f.religious_study` | Systematic study of divine nature, scripture, and religious doctrine (queued in promo.1b4ba8e648b255ec). |
| **Ecclesiology** | `-ology` | `high_value` | No | `c.religion_worship`, `c.religious_community`, `c.arts_humanities_studies` | Theological and historical study of Christian church structure, governance, and doctrine. |
| **Eschatology** | `-ology` | `high_value` | No | `c.religion_worship`, `f.religious_study` | Theological study of end-times, afterlife, and ultimate destiny across religious traditions. |
| **Missiology** | `-ology` | `high_value` | No | `c.religion_worship`, `c.religious_community`, `f.religious_study` | Theological and historical study of religious missions and cross-cultural evangelism. |
| **Epistemology** | `-ology` | `high_value` | No | `f.philosophy`, `c.philosophical_inquiry` | Branch of philosophy investigating knowledge, justification, belief, and skepticism. |
| **Ontology** | `-ology` | `high_value` | No | `f.philosophy`, `c.philosophical_inquiry`, `c.computer_science` | Study of being/existence in philosophy and formal conceptual modeling in information science. |
| **Phenomenology** | `-ology` | `high_value` | No | `f.philosophy`, `c.philosophical_inquiry`, `c.psychology` | Philosophical and qualitative study of conscious lived experience and intentionality. |
| **Axiology** | `-ology` | `high_value` | No | `f.philosophy`, `c.life_purpose`, `c.ethical_choice` | Philosophical study of value, covering ethics and aesthetics. |
| **Deontology** | `-ology` | `high_value` | No | `f.philosophy`, `f.applied_ethics`, `c.ethical_choice` | Duty-based normative ethical theory focused on moral rules and obligations. |
| **Aesthetics** | `-ics` | `high_value` | No | `f.philosophy`, `c.visual_arts`, `f.art_general_humanity` | Branch of philosophy examining beauty, artistic taste, and sensory experience. |
| **Poetics** | `-ics` | `high_value` | No | `f.literary_literature_theory`, `c.creative_writing` | Theory of literary forms, poetic meter, genre conventions, and artistic composition. |
| **Hermeneutics** | `-ics` | `high_value` | No | `f.philosophy`, `f.literary_literature_theory`, `f.religious_study` | Theory and methodology of textual, legal, and biblical interpretation. |
| **Semiotics** | `-ics` | `high_value` | No | `f.language_linguistics`, `f.philosophy`, `f.communication` | General philosophical and linguistic study of signs, sign systems, and meaning-making. |
| **Semantics** | `-ics` | `high_value` | No | `f.language_linguistics`, `f.philosophy`, `c.computer_science` | Study of linguistic, logical, and formal meaning of words, phrases, and programs. |
| **Pragmatics** | `-ics` | `high_value` | No | `f.language_linguistics`, `f.communication`, `f.philosophy` | Linguistic study of how context shapes speaker intention and utterance interpretation. |
| **Phonetics** | `-ics` | `high_value` | No | `f.language_linguistics`, `c.linguistics_literature`, `f.hearing_speech` | Study of physical production, acoustics, and auditory perception of human speech sounds. |
| **Numismatics** | `-ics` | `high_value` | No | `f.history`, `f.archeology`, `c.crafts_hobbies` | Study and collection of coins, currency, tokens, and medals. |
| **Diplomatics** | `-ics` | `high_value` | No | `f.history`, `f.archivist_curator_librarian`, `f.law` | Critical analysis of authentication, structure, and provenance of historical charters and official documents. |
| **Apologetics** | `-ics` | `high_value` | No | `c.religion_worship`, `f.philosophy` | Reasoned theological defense of religious doctrines against philosophical or historical objections. |
| **Homiletics** | `-ics` | `high_value` | No | `c.religion_worship`, `c.religious_community` | Theological art and study of preaching and composing sermons. |
| **Liturgics** | `-ics` | `high_value` | No | `c.religion_worship`, `f.ceremony_religious` | Scholarly study of public worship rites, liturgical calendars, and ritual forms. |
| **Dialectics** | `-ics` | `high_value` | No | `f.philosophy`, `c.philosophical_inquiry` | Philosophical method of reasoned dialogue, contradiction resolution, and argument. |
| **Applied linguistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `c.language_learning`, `f.education` | Practical linguistic discipline covering language teaching, translation, and language policy. |
| **Historical linguistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `f.history` | Study of language change, language families, and diachronic reconstruction. |
| **Corpus linguistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `c.computer_science` | Empirical study of language through large digital text and speech corpora. |
| **Stylistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `f.literary_literature_theory` | Study of literary and linguistic style, register, and rhetorical variation in texts. |
| **Patristics** | `-istics` | `high_value` | No | `f.religious_study`, `f.history`, `f.classics` | Study of early Christian Church Fathers and late-antique theology. |
| **Folkloristics** | `-istics` | `high_value` | No | `f.anthropology`, `f.cultural_study`, `c.folk_belief` | Academic discipline studying folklore, oral traditions, myths, and folk narratives. |
| **Archivistics** | `-istics` | `high_value` | `promo.b9ffb8d167b8d597` | `f.archivist_curator_librarian`, `f.information_library_science` | Archival science governing appraisal, preservation, and access to records (related promo.b9ffb8d167b8d597). |
| **Germanistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `f.literary_literature_theory`, `f.cultural_study` | Philological, linguistic, and literary study of German and Germanic cultures. |
| **Romanistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `f.literary_literature_theory`, `f.cultural_study` | Study of Romance languages, literatures, and cultures. |
| **Hispanistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `f.literary_literature_theory`, `f.cultural_study` | Study of Spanish-language literature, linguistics, and Hispanic cultures. |
| **Anglistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `f.literary_literature_theory`, `f.cultural_study` | Academic study of English language, linguistics, and Anglophone literatures. |
| **Eristics** | `-istics` | `high_value` | No | `f.philosophy`, `f.communication` | Study of contentious disputation and winning debates. |
| **Historiography** | `-graphy` | `high_value` | No | `f.history`, `c.history_science`, `f.research_theory` | Study of historical writing, historical methods, and how history has been interpreted. |
| **Lexicography** | `-graphy` | `high_value` | No | `f.language_linguistics`, `c.media_publishing` | Theory and craft of compiling, editing, and structuring dictionaries. |
| **Epigraphy** | `-graphy` | `high_value` | No | `f.archeology`, `f.history`, `f.classics` | Study and decipherment of ancient inscriptions carved on stone, metal, or pottery. |
| **Paleography** | `-graphy` | `high_value` | No | `f.history`, `f.archivist_curator_librarian`, `f.language_linguistics` | Study and transcription of ancient and historical handwriting and manuscripts. |
| **Bibliography** | `-graphy` | `high_value` | No | `f.information_library_science`, `f.literary_literature_theory` | Systematic description, cataloging, and material history of books and printed works. |
| **Iconography** | `-graphy` | `high_value` | No | `c.arts_humanities_studies`, `c.visual_arts`, `f.history` | Identification, description, and interpretation of visual symbols and motifs in art. |
| **Hagiography** | `-graphy` | `high_value` | No | `f.religious_study`, `f.history` | Historical and literary study of biographies and veneration of saints. |
| **Prosopography** | `-graphy` | `high_value` | No | `f.history`, `c.history_science` | Collective biographical research into historical social groups and networks. |
| **Orthography** | `-graphy` | `high_value` | No | `f.language_linguistics`, `c.basic_skills` | Conventions and study of spelling, punctuation, and standardized writing systems. |
| **Photography** | `-graphy` | `high_value` | `promo.998f443fba8cb93c` | `c.visual_arts`, `f.art_art_performing_visual`, `c.media_publishing` | Art, science, and practice of capturing images with cameras and light (queued in promo.998f443fba8cb93c). |
| **Cinematography** | `-graphy` | `high_value` | `promo.de4c33683e8c3f15` | `c.film_tv_video`, `c.visual_arts`, `f.art_art_performing_visual` | Art and technical craft of motion-picture camera work, framing, and lighting (related promo.de4c33683e8c3f15). |
| **Choreography** | `-graphy` | `high_value` | `promo.dd3209e597dc69fd` | `c.performing_arts`, `f.dancing`, `f.art_art_performing_visual` | Art and practice of designing dance sequences and staged movement (queued in promo.dd3209e597dc69fd). |
| **Calligraphy** | `-graphy` | `universal_floor` | No | `c.visual_arts`, `c.crafts_hobbies`, `c.creative_writing` | Visual art of expressive, ornamental handwriting and brushwork across global scripts. |
| **Typography** | `-graphy` | `high_value` | No | `c.visual_arts`, `c.media_publishing`, `f.printing_trade_worker` | Art and technique of arranging type, typefaces, and readable printed/digital text. |
| **Lithography** | `-graphy` | `high_value` | No | `c.visual_arts`, `f.printing_trade_worker`, `c.manufacturing` | Planographic printmaking art and semiconductor photolithographic patterning. |
| **Serigraphy** | `-graphy` | `universal_floor` | No | `c.visual_arts`, `c.crafts_hobbies`, `f.printing_trade_worker` | Screen-printing art and stencil printmaking technique. |
| **Scenography** | `-graphy` | `high_value` | No | `c.performing_arts`, `c.visual_arts`, `f.art_art_performing_visual` | Design of theatrical stage sets, lighting, spatial atmosphere, and visual environments. |
| **Moral philosophy** | `-sophy` | `high_value` | No | `f.philosophy`, `c.ethical_choice`, `f.aspect_ethics_issue_legal` | Philosophical inquiry into right, wrong, virtue, and moral reasoning. |
| **Political philosophy** | `-sophy` | `high_value` | No | `f.philosophy`, `c.political_science`, `f.ethics_political` | Philosophical study of justice, liberty, rights, legitimacy, and state authority. |
| **Natural philosophy** | `-sophy` | `high_value` | No | `f.philosophy`, `f.history_philosophy_science`, `c.physics` | Historical philosophical study of nature and the physical universe preceding modern science. |
| **Ecosophy** | `-sophy` | `high_value` | No | `f.philosophy`, `f.ecology`, `c.environmental_stewardship` | Ecological philosophy emphasizing deep harmony between human ethics and ecosystems. |
| **Pansophy** | `-sophy` | `high_value` | No | `f.philosophy`, `f.education` | Philosophical ideal of universal encyclopedic wisdom and integrated education. |
| **Geosophy** | `-sophy` | `high_value` | No | `f.development_geography_planning`, `f.philosophy` | Study of geographical knowledge, mental maps, and cultural perceptions of place. |
| **Dramaturgy** | `-urgy` | `high_value` | No | `c.performing_arts`, `f.literary_literature_theory`, `f.art_art_performing_visual` | Theory and craft of dramatic composition and theatrical staging. |
| **Liturgy** | `-urgy` | `high_value` | No | `c.religion_worship`, `f.ceremony_religious` | Prescribed forms and rituals of public religious worship. |
| **Interior architecture** | `-tecture` | `high_value` | No | `f.architecture`, `c.home_organisation`, `c.visual_arts` | Spatial design, structural adaptation, and ergonomics of building interiors. |
| **Stagecraft** | `-craft` | `high_value` | No | `c.performing_arts`, `f.performing`, `c.skilled_trades` | Technical production of theatre, stage rigging, lighting, sound, and props. |

### Non-Western & Regional Studies (19 domains; 0 in pending queue, 19 net-new)

| Proposed Name | Suffix | Track | Pending Queue | Suggested Multi-Parents | Note |
|---|---|---|---|---|---|
| **Indology** | `-ology` | `high_value` | No | `c.arts_humanities_studies`, `f.cultural_study`, `f.history` | Scholarly study of Indian subcontinent history, languages, philosophies, and cultures. |
| **Sinology** | `-ology` | `high_value` | No | `c.arts_humanities_studies`, `f.cultural_study`, `f.history` | Academic study of Chinese civilization, classical/modern languages, history, and society. |
| **Japanology** | `-ology` | `high_value` | No | `c.arts_humanities_studies`, `f.cultural_study`, `f.history` | Area studies discipline covering Japanese language, history, literature, and society. |
| **Egyptology** | `-ology` | `high_value` | No | `f.archeology`, `f.history`, `f.classics` | Archaeological, linguistic, and historical study of ancient Egypt. |
| **Assyriology** | `-ology` | `high_value` | No | `f.archeology`, `f.history`, `f.language_linguistics` | Study of cuneiform texts, archaeology, and history of ancient Mesopotamia. |
| **Tibetology** | `-ology` | `high_value` | No | `c.arts_humanities_studies`, `f.cultural_study`, `f.religious_study` | Study of Tibetan language, history, Himalayan culture, and Tibetan Buddhism. |
| **Iranology** | `-ology` | `high_value` | No | `c.arts_humanities_studies`, `f.cultural_study`, `f.history` | Interdisciplinary study of Iranian peoples, Persian language, and history. |
| **Turkology** | `-ology` | `high_value` | No | `c.arts_humanities_studies`, `f.language_linguistics`, `f.history` | Study of Turkic languages, history, literature, and Eurasian cultures. |
| **Byzantinology** | `-ology` | `high_value` | No | `f.history`, `f.classics`, `c.arts_humanities_studies` | Study of the Byzantine Empire's history, Greek literature, art, and institutions. |
| **Coptology** | `-ology` | `high_value` | No | `f.history`, `f.archeology`, `f.religious_study` | Study of Coptic language, manuscripts, art, and Egyptian Christian history. |
| **Celtology** | `-ology` | `high_value` | No | `f.language_linguistics`, `f.history`, `f.cultural_study` | Academic study of Celtic languages, literatures, archaeology, and societies. |
| **Africology** | `-ology` | `high_value` | No | `f.cultural_study`, `f.anthropology`, `f.history` | Scholarly study of African and African-diasporic cultures, history, and thought. |
| **Buddhology** | `-ology` | `high_value` | No | `f.religious_study`, `c.arts_humanities_studies`, `f.philosophy` | Academic study of Buddhist texts, traditions, history, and philosophy. |
| **Islamology** | `-ology` | `high_value` | No | `f.religious_study`, `c.arts_humanities_studies`, `f.history` | Scholarly study of Islamic texts, law, history, and Muslim societies. |
| **Judaistics** | `-istics` | `high_value` | No | `f.religious_study`, `f.history`, `f.cultural_study` | Academic Jewish studies covering Hebrew/Aramaic philology, history, and rabbinic culture. |
| **Slavistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `f.literary_literature_theory`, `f.cultural_study` | Scholarly study of Slavic languages, literatures, and Eastern European cultures. |
| **Arabistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `f.literary_literature_theory`, `f.history` | Academic study of Arabic language, classical/modern literature, and Arab history. |
| **Mongolistics** | `-istics` | `high_value` | No | `f.language_linguistics`, `f.history`, `f.cultural_study` | Study of Mongolic languages, Steppe history, and Mongolian culture. |
| **Vernacular architecture** | `-tecture` | `high_value` | No | `f.architecture`, `f.anthropology`, `c.cultural_identity` | Study and building traditions using local materials, climate adaptation, and indigenous craft. |

### Agriculture & Ecology (21 domains; 0 in pending queue, 21 net-new)

| Proposed Name | Suffix | Track | Pending Queue | Suggested Multi-Parents | Note |
|---|---|---|---|---|---|
| **Urban agriculture** | `-culture` | `high_value` | No | `c.horticulture_farming`, `f.horticulture`, `c.urban_planning` | Cultivation and distribution of food within cities (rooftop farms, community plots, vertical farming). |
| **Precision agriculture** | `-culture` | `high_value` | No | `f.agronomy_crop_science`, `c.ai_ml`, `f.control_digital_machinery_tool_using` | Data-driven crop management using GPS, remote sensing, and variable-rate automation. |
| **Regenerative agriculture** | `-culture` | `high_value` | No | `f.agronomy_crop_science`, `f.science_soil`, `c.environmental_stewardship` | Farming practices prioritizing soil carbon, biodiversity, cover crops, and ecosystem restoration. |
| **Floriculture** | `-culture` | `high_value` | No | `f.horticulture`, `c.horticulture_farming` | Horticultural branch focused on cultivating flowering and ornamental plants. |
| **Olericulture** | `-culture` | `high_value` | No | `f.horticulture`, `c.horticulture_farming` | Science and practice of growing non-woody herbaceous vegetables for food. |
| **Arboriculture** | `-culture` | `high_value` | No | `f.horticulture`, `f.forestry`, `c.urban_planning` | Cultivation, pruning, and health management of individual trees and shrubs. |
| **Silviculture** | `-culture` | `high_value` | No | `f.forestry`, `c.agri_forestry_fishing_work`, `c.environmental_stewardship` | Science and practice of establishing, tending, and regenerating forest stands for timber and ecology. |
| **Viticulture** | `-culture` | `high_value` | No | `f.horticulture`, `f.agronomy_crop_science`, `c.horticulture_farming` | Science and cultivation of grapevines, especially for wine and table-grape production. |
| **Viniculture** | `-culture` | `high_value` | No | `f.horticulture`, `f.food_science`, `c.agri_forestry_fishing_work` | Wine-grape cultivation integrated with winemaking production. |
| **Aquaculture** | `-culture` | `high_value` | No | `f.aquatic_science`, `c.agri_forestry_fishing_work`, `f.fishery_hunter_trapper_worker` | Controlled farming of aquatic organisms including fish, crustaceans, mollusks, and aquatic plants. |
| **Mariculture** | `-culture` | `high_value` | No | `f.aquatic_science`, `f.oceanography`, `c.agri_forestry_fishing_work` | Marine aquaculture cultivating fish, shellfish, and seaweeds in ocean or coastal waters. |
| **Pisciculture** | `-culture` | `high_value` | No | `f.aquatic_science`, `c.agri_forestry_fishing_work` | Breeding, rearing, and harvesting of fish in ponds, tanks, or enclosures (fish farming). |
| **Algaculture** | `-culture` | `high_value` | No | `f.aquatic_science`, `f.biotechnology`, `c.agri_forestry_fishing_work` | Cultivation of microalgae and macroalgae for food, biofuels, and biochemicals. |
| **Apiculture** | `-culture` | `high_value` | No | `f.insect_science`, `c.animal_care_husbandry`, `c.agri_forestry_fishing_work` | Beekeeping: husbandry of honeybee colonies for honey, wax, and crop pollination. |
| **Sericulture** | `-culture` | `high_value` | No | `f.insect_science`, `c.agri_forestry_fishing_work`, `c.manufacturing` | Rearing of silkworms and cultivation of mulberry for raw silk fiber production. |
| **Vermiculture** | `-culture` | `universal_floor` | No | `f.science_soil`, `c.waste_recycling`, `c.horticulture_farming` | Cultivation of earthworms to convert organic waste into nutrient-rich vermicompost. |
| **Fungiculture** | `-culture` | `high_value` | No | `f.horticulture`, `c.horticulture_farming`, `f.food_science` | Controlled cultivation of edible, medicinal, and industrial mushrooms and mycelium. |
| **Permaculture** | `-culture` | `high_value` | No | `f.horticulture`, `f.ecology`, `c.environmental_stewardship` | Ecological design system integrating sustainable agriculture, water harvesting, and perennial polycultures. |
| **Aviculture** | `-culture` | `universal_floor` | No | `c.animal_care_husbandry`, `f.animal_science_zoology`, `f.bird_conservation` | Keeping, breeding, and conservation care of captive and ornamental birds. |
| **Citriculture** | `-culture` | `high_value` | No | `f.horticulture`, `f.agronomy_crop_science` | Orchard cultivation of citrus fruit trees (oranges, lemons, limes, grapefruits). |
| **Oliviculture** | `-culture` | `high_value` | No | `f.horticulture`, `f.agronomy_crop_science` | Cultivation and orchard management of olive trees for oil and table olives. |

### Crafts & Trades (12 domains; 3 in pending queue, 9 net-new)

| Proposed Name | Suffix | Track | Pending Queue | Suggested Multi-Parents | Note |
|---|---|---|---|---|---|
| **Stenography** | `-graphy` | `universal_floor` | No | `f.documenting_information_recording`, `f.administrative_secretary_specialised` | Rapid verbatim shorthand transcription and court-reporting practice. |
| **Gastronomy** | `-nomy` | `high_value` | No | `c.cooking`, `f.food_science`, `c.restaurants_dining` | Art, cultural study, and refined practice of culinary preparation and food appreciation. |
| **Handicraft** | `-craft` | `universal_floor` | `promo.d37b04cd851e82a6` | `c.crafts_hobbies`, `c.skilled_trades`, `f.handicraft_worker` | Artisanal production of useful and decorative objects by hand or simple tools (queued in promo.d37b04cd851e82a6). |
| **Woodcraft** | `-craft` | `universal_floor` | `promo.3dbb1230d2a0a7a6` | `c.crafts_hobbies`, `c.skilled_trades`, `f.cabinet_maker_related_trade_treater_wood_worker` | Woodworking, carving, joinery, and forest-skills craft (queued in promo.3dbb1230d2a0a7a6). |
| **Leathercraft** | `-craft` | `universal_floor` | No | `c.crafts_hobbies`, `c.skilled_trades`, `f.garment_related_trade_worker` | Craft of tooling, stitching, dyeing, and shaping leather goods. |
| **Metalcraft** | `-craft` | `universal_floor` | No | `c.skilled_trades`, `f.blacksmith_related_toolmaker_trade_worker`, `c.crafts_hobbies` | Artisan shaping, forging, casting, and fabricating of functional or decorative metalwork. |
| **Glasscraft** | `-craft` | `universal_floor` | `promo.6edc9a4ea4d62b59` | `c.skilled_trades`, `c.crafts_hobbies`, `c.visual_arts` | Artisanal glassblowing, stained glass, lampworking, and kiln-forming (queued in promo.6edc9a4ea4d62b59). |
| **Needlecraft** | `-craft` | `universal_floor` | No | `c.crafts_hobbies`, `f.maintaining_repairing_sewing_textile`, `f.garment_related_trade_worker` | Textile handcrafts including sewing, embroidery, knitting, crochet, and quilting. |
| **Stonecraft** | `-craft` | `universal_floor` | No | `c.skilled_trades`, `c.construction_trades`, `c.visual_arts` | Stone carving, dry-stone walling, and artisanal masonry. |
| **Papercraft** | `-craft` | `universal_floor` | No | `c.crafts_hobbies`, `c.visual_arts` | Creative folding, cutting, origami, bookmaking, and paper-sculpting crafts. |
| **Bushcraft** | `-craft` | `universal_floor` | No | `c.outdoor_recreation`, `c.crafts_hobbies` | Wilderness survival skills including shelter-building, firecraft, foraging, and navigation. |
| **Bookcraft** | `-craft` | `universal_floor` | No | `c.crafts_hobbies`, `f.printing_trade_worker`, `c.media_publishing` | Artisanal bookbinding, letterpress printing, and physical book design. |

### Sports & Recreation (3 domains; 0 in pending queue, 3 net-new)

| Proposed Name | Suffix | Track | Pending Queue | Suggested Multi-Parents | Note |
|---|---|---|---|---|---|
| **Athletics** | `-ics` | `high_value` | No | `f.sport`, `c.sport_participation`, `f.athletics_competitor` | Competitive track-and-field and organized athletic sports disciplines. |
| **Gymnastics** | `-ics` | `high_value` | No | `f.sport`, `c.sport_participation`, `f.doing_gymnastics` | Competitive and artistic physical discipline of balance, apparatus, tumbling, and strength. |
| **Aerobics** | `-ics` | `universal_floor` | No | `c.exercise_fitness`, `f.aerobics_doing`, `f.sport` | Rhythmic cardiovascular exercise discipline combining stretching and strength training. |

### Traditional & Esoteric (24 domains; 0 in pending queue, 24 net-new)

| Proposed Name | Suffix | Track | Pending Queue | Suggested Multi-Parents | Note |
|---|---|---|---|---|---|
| **Numerology** | `-ology` | `universal_floor` | No | `c.folk_belief`, `f.divination` | Belief system and divinatory practice attributing mystical significance to numbers and birth dates. |
| **Graphology** | `-ology` | `universal_floor` | No | `c.folk_belief`, `f.writing`, `c.psychology` | Analysis of handwriting traits to infer personality or historical character (distinct from forensic document examination). |
| **Iridology** | `-ology` | `universal_floor` | No | `c.alternative_medicine`, `c.folk_belief` | Alternative diagnostic practice examining iris patterns and colors. |
| **Physiognomy** | `-nomy` | `universal_floor` | No | `c.folk_belief`, `c.personal_appearance` | Historical and traditional practice of assessing character from facial features and appearance. |
| **Theosophy** | `-sophy` | `universal_floor` | No | `c.spirituality`, `f.philosophy`, `f.religious_study` | Esoteric religious philosophy seeking direct mystical insight into divine wisdom. |
| **Anthroposophy** | `-sophy` | `universal_floor` | No | `c.spirituality`, `f.philosophy`, `f.education` | Spiritual philosophy founded by Rudolf Steiner informing Waldorf education and biodynamic farming. |
| **Theurgy** | `-urgy` | `universal_floor` | No | `c.spirituality`, `f.religious_study`, `c.folk_belief` | Ritualistic invocation and divine union practices in Neoplatonism and esoteric traditions. |
| **Thaumaturgy** | `-urgy` | `universal_floor` | No | `c.folk_belief`, `c.religion_worship` | Traditional concept and ritual practice of wonder-working or miracle-performing magic. |
| **Spellcraft** | `-craft` | `universal_floor` | No | `f.witchcraft`, `c.folk_belief` | Practice of composing and performing ritual spells in modern paganism and folk magic. |
| **Geomancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief` | Divination and spatial harmony traditions (e.g., Feng Shui, Arabic khatt al-raml, earth omens). |
| **Cartomancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief` | Fortune-telling and divination using tarot or playing cards. |
| **Oneiromancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief`, `c.sleep` | Traditional divination through interpretation of dreams and dream symbols. |
| **Arithmancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief` | Traditional divination assigning mystical numerical values to names, words, and dates. |
| **Tasseomancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief` | Divination interpreting patterns in tea leaves or coffee grounds (tasseography). |
| **Bibliomancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief`, `c.religion_worship` | Divination by selecting random passages from sacred or literary texts. |
| **Cleromancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief` | Divination by casting lots, sticks, coins, or shells (e.g., I Ching, Ifa, Urim). |
| **Scapulimancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief`, `f.archeology` | Osteomantic divination reading cracks in heated animal shoulder blades (oracle bones). |
| **Runomancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief` | Divination using cast or drawn runic alphabets. |
| **Rhabdomancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief` | Dowsing or divination using rods or pendulums to locate water, minerals, or objects. |
| **Necromancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief`, `c.death_dying` | Historical occult and ritual practice of seeking divination or communication with the dead. |
| **Pyromancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief` | Traditional divination interpreting flames, smoke, or sacrificial fire. |
| **Hydromancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief` | Traditional divination observing ripples, reflections, or currents in water. |
| **Crystallomancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief` | Scrying or divination via gazing into crystal spheres, mirrors, or polished stones. |
| **Ornithomancy** | `-mancy` | `universal_floor` | No | `f.divination`, `c.folk_belief` | Ancient augury interpreting the flight paths, calls, and behavior of birds. |
