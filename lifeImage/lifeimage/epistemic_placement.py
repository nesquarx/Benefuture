"""Epistemic classification & domain angle placement for Life Image and Benefuture.

Separates four orthogonal angles in the domain map and event bank:
1. ``experimental_sciences`` (`empirical_science`): fields advancing human knowledge via empirical/experimental rigor.
2. ``non_experimental_progress`` (`non_experimental_progress`): formal/deductive, engineering, computing, governance,
   economics, education, and humanities disciplines contributing directly to human progress without laboratory experiments.
3. ``cultural_religious_belief`` (`pseudoscience_cultural_belief` and `cultural_religious_belief`): divination, occult,
   pseudoscience, and doctrinal/ritual religion — anchored under `s.meaning` / cultural & religious domains, never sciences.
4. ``fiction_creative_media`` (`fictional_speculative`): fictional/speculative lore — anchored under `s.leisure` fiction & media,
   never sciences.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

EXPERIMENTAL_SCIENCE_COARSE_IDS: frozenset[str] = frozenset({
    "c.physics",
    "c.chemistry",
    "c.astronomy_space",
    "c.earth_sciences",
    "c.life_sciences",
    "c.ecology_science",
    "c.medicine_science",
    "c.neuroscience",
    "c.psychology",
    "c.public_health_science",
    "c.agricultural_science",
    "c.materials_science",
    "c.science_research_work",
    "c.biotechnology",
})

NON_EXPERIMENTAL_PROGRESS_COARSE_IDS: frozenset[str] = frozenset({
    "c.mathematics",
    "c.statistics_data",
    "c.computer_science",
    "c.software_development",
    "c.ai_ml",
    "c.economics",
    "c.business_science",
    "c.political_science",
    "c.geography_science",
    "c.history_science",
    "c.linguistics_literature",
    "c.arts_humanities_studies",
    "c.philosophical_inquiry",
    "c.research_training",
    "c.public_administration",
    "c.legal_system",
    "c.legal_profession",
    "c.school_education",
    "c.higher_education",
    "c.vocational_training",
    "c.early_childhood_education",
    "c.teaching_profession",
    "c.skilled_trades",
    "c.construction_trades",
    "c.mechanical_engineering",
    "c.electrical_engineering",
    "c.civil_engineering",
    "c.urban_planning",
    "c.manufacturing",
    "c.engineering_technology",
    "c.sociology",
    "c.anthropology",
})

ALL_SCIENCE_SECTOR_COARSE_IDS: frozenset[str] = EXPERIMENTAL_SCIENCE_COARSE_IDS | frozenset({
    "c.mathematics",
    "c.statistics_data",
    "c.computer_science",
    "c.economics",
    "c.business_science",
    "c.political_science",
    "c.geography_science",
    "c.history_science",
    "c.linguistics_literature",
    "c.arts_humanities_studies",
    "c.philosophical_inquiry",
    "c.research_training",
    "c.sociology",
    "c.anthropology",
})

CULTURAL_RELIGIOUS_ANCHORS: frozenset[str] = frozenset({
    "c.folk_belief",
    "c.religion_worship",
    "c.religious_community",
    "c.spirituality",
    "c.cultural_identity",
    "c.alternative_medicine",
    "c.life_purpose",
    "c.rites_of_passage",
    "c.funeral_mourning",
})

FICTION_MEDIA_ANCHORS: frozenset[str] = frozenset({
    "c.creative_writing",
    "c.reading",
    "c.film_tv_video",
    "c.games_play",
    "c.video_gaming",
})

_CLINICAL_OR_LEGAL_DISALLOWED = frozenset({
    "c.medical_care",
    "c.healthcare_work",
    "c.legal_profession",
    "c.legal_system",
})

_FICTIONAL_RX = re.compile(
    r"(?:fictional|fantasy|sci-?fi|science\s+fiction|worldbuilding|pataphysics|psychohistory|"
    r"warp_field|exotheology|conlang|fictional_magic|imaginary\s+discipline|speculative_fiction)",
    re.I,
)
_PSEUDOSCIENCE_RX = re.compile(
    r"(?:mancy\b|astrolog|numerolog|arithmanc|grapholog|physiogn|phrenolog|iridolog|reflexolog|"
    r"homeopath|reiki|chiroprac|ufolog|cryptozoo|parapsych|alchem|theurgy|thaumaturgy|theosoph|"
    r"anthroposoph|spellcraft|folk_magic|divination|tarot|dowsing|palmistry|feng[_\s]?shui|hermetic|kabbal|occult|pseudoscien)",
    re.I,
)
_HEALING_ADJACENT_PSEUDO_RX = re.compile(
    r"(?:reflexolog|iridolog|homeopath|reiki|chiroprac)",
    re.I,
)
_RELIGIOUS_CULTURAL_RX = re.compile(
    r"(?:theology|ecclesiology|eschatology|missiology|apologetics|homiletics|liturgics|liturgy|"
    r"patristics|hagiography|religious_mission|folk_culture|mythology)",
    re.I,
)
_CLINICAL_EMPIRICAL_RX = re.compile(
    r"(?:pathology|histology|cytopathology|neuropathology|angiology|andrology|diabetology|"
    r"radiobiology|epidemiolog|traumatology|clinical|medicine|medical_diagnostic|therapeutic_appliances)",
    re.I,
)


def _norm_weights(weights: dict[str, float]) -> dict[str, float]:
    clean = {str(k): float(v) for k, v in (weights or {}).items() if float(v) > 0}
    if not clean:
        return {}
    tot = sum(clean.values()) or 1.0
    return {k: round(v / tot, 6) for k, v in sorted(clean.items())}


def classify_epistemic_domain(
    domain_id: str,
    name: str,
    upstream: dict[str, float] | list[str] | None,
    *,
    note: str = "",
) -> dict[str, Any]:
    """Classify a domain's epistemic class, angle group, progress contribution, and rigor flag."""
    if isinstance(upstream, dict):
        up_ids = {str(k) for k, v in upstream.items() if float(v) > 0}
        up_map = {str(k): float(v) for k, v in upstream.items() if float(v) > 0}
    else:
        up_ids = {str(k) for k in (upstream or []) if k}
        up_map = {k: 1.0 / max(1, len(up_ids)) for k in up_ids}

    did = str(domain_id or "")
    blob = f"{did} {name or ''} {note or ''}".lower()

    if _FICTIONAL_RX.search(blob):
        return {
            "epistemic_class": "fictional_speculative",
            "angle_group": "fiction_creative_media",
            "contributes_to_progress": False,
            "requires_experimental_rigor": False,
        }

    if did in FICTION_MEDIA_ANCHORS:
        return {
            "epistemic_class": "creative_media_practice",
            "angle_group": "fiction_creative_media",
            "contributes_to_progress": False,
            "requires_experimental_rigor": False,
        }

    if _PSEUDOSCIENCE_RX.search(blob):
        return {
            "epistemic_class": "pseudoscience_cultural_belief",
            "angle_group": "cultural_religious_belief",
            "contributes_to_progress": False,
            "requires_experimental_rigor": False,
        }

    cultural_w = sum(up_map.get(k, 0.0) for k in up_ids & (CULTURAL_RELIGIOUS_ANCHORS | {"s.meaning"}))
    if (
        _RELIGIOUS_CULTURAL_RX.search(blob)
        or did in CULTURAL_RELIGIOUS_ANCHORS
        or did == "s.meaning"
        or (cultural_w > 0.45 and not (up_ids & EXPERIMENTAL_SCIENCE_COARSE_IDS))
    ):
        return {
            "epistemic_class": "cultural_religious_belief",
            "angle_group": "cultural_religious_belief",
            "contributes_to_progress": False,
            "requires_experimental_rigor": False,
        }

    exp_w = sum(up_map.get(k, 0.0) for k in up_ids & EXPERIMENTAL_SCIENCE_COARSE_IDS)
    non_exp_w = sum(up_map.get(k, 0.0) for k in up_ids & NON_EXPERIMENTAL_PROGRESS_COARSE_IDS)
    med_w = sum(up_map.get(k, 0.0) for k in up_ids & {"c.medical_care", "c.biotechnology"})

    if (
        did in EXPERIMENTAL_SCIENCE_COARSE_IDS
        or (exp_w > non_exp_w and exp_w >= 0.25)
        or exp_w >= 0.35
        or (med_w >= 0.5 and _CLINICAL_EMPIRICAL_RX.search(blob))
    ):
        return {
            "epistemic_class": "empirical_science",
            "angle_group": "experimental_sciences",
            "contributes_to_progress": True,
            "requires_experimental_rigor": True,
        }

    if did in NON_EXPERIMENTAL_PROGRESS_COARSE_IDS or non_exp_w >= 0.25 or did in {"s.technology", "s.learning", "s.public"}:
        return {
            "epistemic_class": "non_experimental_progress",
            "angle_group": "non_experimental_progress",
            "contributes_to_progress": True,
            "requires_experimental_rigor": False,
        }

    if did == "s.science":
        return {
            "epistemic_class": "empirical_science",
            "angle_group": "experimental_sciences",
            "contributes_to_progress": True,
            "requires_experimental_rigor": True,
        }

    return {
        "epistemic_class": "everyday_practice",
        "angle_group": "everyday_life",
        "contributes_to_progress": False,
        "requires_experimental_rigor": False,
    }


def enforce_epistemic_placement(
    domain_id: str,
    name: str,
    upstream: dict[str, float] | None,
    *,
    note: str = "",
    typed_parents: list[dict[str, Any]] | None = None,
    field: str | None = None,
    track: str | None = None,
) -> dict[str, Any]:
    """Enforce epistemic placement: isolate pseudoscience/fictional/religious domains from sciences."""
    meta = classify_epistemic_domain(domain_id, name, upstream, note=note)
    ecls = meta["epistemic_class"]
    up = {str(k): float(v) for k, v in (upstream or {}).items() if float(v) > 0}
    tps = [dict(tp) for tp in (typed_parents or []) if isinstance(tp, dict)]
    blob = f"{domain_id or ''} {name or ''} {note or ''}".lower()

    if ecls == "pseudoscience_cultural_belief":
        banned = ALL_SCIENCE_SECTOR_COARSE_IDS | _CLINICAL_OR_LEGAL_DISALLOWED
        up = {k: v for k, v in up.items() if k not in banned}
        tps = [tp for tp in tps if str(tp.get("id") or "") not in banned]
        if _HEALING_ADJACENT_PSEUDO_RX.search(blob):
            if "c.alternative_medicine" not in up:
                up["c.alternative_medicine"] = 0.7
            if "c.folk_belief" not in up and len(up) == 1:
                up["c.folk_belief"] = 0.3
        else:
            up = {k: v for k, v in up.items() if k in CULTURAL_RELIGIOUS_ANCHORS or not k.startswith("c.")}
            if not up:
                up = {"c.folk_belief": 0.7, "c.cultural_identity": 0.3}
        out_field = "culture_belief"
        out_track = "universal_floor"
    elif ecls == "fictional_speculative":
        banned = ALL_SCIENCE_SECTOR_COARSE_IDS | _CLINICAL_OR_LEGAL_DISALLOWED
        up = {k: v for k, v in up.items() if k not in banned}
        tps = [tp for tp in tps if str(tp.get("id") or "") not in banned]
        up = {k: v for k, v in up.items() if k in FICTION_MEDIA_ANCHORS}
        if not up:
            up = {"c.creative_writing": 0.6, "c.reading": 0.2, "c.film_tv_video": 0.2}
        out_field = "fiction_media"
        out_track = "universal_floor"
    elif ecls == "cultural_religious_belief":
        meaning_present = any(k in up for k in CULTURAL_RELIGIOUS_ANCHORS)
        strip_sci = EXPERIMENTAL_SCIENCE_COARSE_IDS | ({"c.arts_humanities_studies"} if meaning_present else set())
        cleaned_up = {k: v for k, v in up.items() if k not in strip_sci}
        if cleaned_up:
            up = cleaned_up
            tps = [tp for tp in tps if str(tp.get("id") or "") not in strip_sci]
        elif not up:
            up = {"c.religion_worship": 0.6, "c.cultural_identity": 0.4}
        out_field = "religion_culture"
        out_track = "universal_floor"
    else:
        out_field = str(field or "")
        out_track = str(track or "universal_floor")

    return {
        **meta,
        "upstream": _norm_weights(up),
        "typed_parents": tps,
        "field": out_field,
        "track": out_track,
    }
