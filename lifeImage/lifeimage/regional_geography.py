"""Regional socio-ethno-political geography seed hierarchy & data-driven matching (LI.133).

Provides the structured regional geography subdomain branch under `c.geography_science`
(`f.regional_socio_ethno_political_geography` -> `f.region_*`) without exploding the
2D circle into individual towns/streets, plus data-driven matching against the seeded
region cards and aliases.
"""
from __future__ import annotations

import re
from typing import Any

from .validate import norm_label


def _tp(target_id: str, rel: str = "via_content", weight: float = 0.5, confidence: float = 0.86) -> dict[str, Any]:
    return {
        "id": target_id,
        "rel": rel,
        "weight": round(float(weight), 4),
        "confidence": round(float(confidence), 4),
    }


def _seed_region(
    domain_id: str,
    name: str,
    aliases: list[str],
    upstream: dict[str, float],
    typed_parents: list[dict[str, Any]],
    *,
    label_desc: str | None = None,
) -> dict[str, Any]:
    slug = domain_id.split(".", 1)[-1]
    return {
        "id": f"local_seed.{slug}",
        "kind": "fine_domain",
        "domain_id": domain_id,
        "name": name,
        "name_variants": [name],
        "aliases": aliases,
        "field": "policy_governance",
        "track": "high_value",
        "upstream": upstream,
        "typed_parents": typed_parents,
        "epistemic_class": "non_experimental_progress",
        "angle_group": "non_experimental_progress",
        "contributes_to_progress": True,
        "requires_experimental_rigor": False,
        "verdict": "accept_new_fine",
        "verdict_confidence": 0.92,
        "source_candidate_id": "seed.regional_geography",
        "source_candidate_label": label_desc or name,
        "cycle": 0,
        "status": "proposed",
    }


_ROOT_GEO_ID = "f.regional_socio_ethno_political_geography"

REGIONAL_GEOGRAPHY_DOMAINS: list[dict[str, Any]] = [
    _seed_region(
        _ROOT_GEO_ID,
        "Regional socio-ethno-political geography",
        ["Regional geography", "Socio-political geography", "Cultural and regional geography", "Ethno-political regions"],
        {"c.geography_science": 0.6, "c.political_science": 0.2, "c.cultural_identity": 0.2},
        [
            _tp("c.history_science", "via_content", 0.55, 0.88),
            _tp("c.anthropology", "via_content", 0.45, 0.87),
        ],
        label_desc="Regional socio-ethno-political and cultural geography",
    ),
    # Asia, Himalaya & MENA
    _seed_region(
        "f.region_east_asia",
        "East Asia region",
        ["East Asia", "East Asian region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("c.history_science", "via_content", 0.5, 0.86)],
    ),
    _seed_region(
        "f.region_south_asia",
        "South Asia region",
        ["South Asia", "Indian subcontinent region", "South Asian region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("c.history_science", "via_content", 0.5, 0.86)],
    ),
    _seed_region(
        "f.region_southeast_asia",
        "Southeast Asia region",
        ["Southeast Asia", "Maritime and Mainland Southeast Asia"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("c.history_science", "via_content", 0.45, 0.85)],
    ),
    _seed_region(
        "f.region_central_asia",
        "Central Asia region",
        ["Central Asia", "Inner Asia", "Eurasian Steppe and Central Asia"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("c.history_science", "via_content", 0.45, 0.85)],
    ),
    _seed_region(
        "f.region_middle_east_north_africa",
        "Middle East and North Africa region",
        ["Middle East", "North Africa", "MENA region", "West Asia"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("c.history_science", "via_content", 0.5, 0.86)],
    ),
    _seed_region(
        "f.region_tibet",
        "Tibet and Himalayan region",
        ["Tibet", "Tibetan", "Tibetology", "Tibetan Plateau", "Himalayan region", "Tibetan region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.3, "c.political_science": 0.2},
        [
            _tp(_ROOT_GEO_ID, "via_setting", 0.75, 0.92),
            _tp("c.history_science", "via_content", 0.55, 0.88),
            _tp("c.religion_worship", "via_content", 0.45, 0.85),
            _tp("c.anthropology", "via_content", 0.4, 0.84),
        ],
        label_desc="Tibet, the Tibetan Plateau, and Himalayan socio-cultural region",
    ),
    _seed_region(
        "f.region_china",
        "China region",
        ["China", "Chinese", "Sinology", "Greater China region", "Chinese region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("f.region_east_asia", "via_setting", 0.6, 0.89), _tp("c.history_science", "via_content", 0.5, 0.87)],
    ),
    _seed_region(
        "f.region_india",
        "India region",
        ["India", "Indian", "Indology", "Sanskrit", "Indian region", "Indian cultural sphere"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("f.region_south_asia", "via_setting", 0.65, 0.9), _tp("c.history_science", "via_content", 0.5, 0.87)],
    ),
    _seed_region(
        "f.region_japan",
        "Japan region",
        ["Japan", "Japanese", "Japanology", "Japanese archipelago", "Japanese region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("f.region_east_asia", "via_setting", 0.6, 0.89), _tp("c.history_science", "via_content", 0.5, 0.87)],
    ),
    _seed_region(
        "f.region_korea",
        "Korea region",
        ["Korea", "Korean", "Koreanology", "Korean Peninsula", "Korean region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("f.region_east_asia", "via_setting", 0.6, 0.89), _tp("c.history_science", "via_content", 0.45, 0.86)],
    ),
    _seed_region(
        "f.region_iran_persia",
        "Iran and Persianate region",
        ["Iran", "Iranian", "Persia", "Persian", "Iranology", "Persianate world", "Iranian plateau"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.3, "c.political_science": 0.2},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_middle_east_north_africa", "via_setting", 0.5, 0.86), _tp("c.history_science", "via_content", 0.55, 0.88)],
    ),
    _seed_region(
        "f.region_mongolia_steppe",
        "Mongolia and Inner Asian Steppe region",
        ["Mongolia", "Mongolian", "Mongolic", "Mongolology", "Mongolian Steppe", "Inner Asian Steppe"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.3, "c.political_science": 0.2},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_central_asia", "via_setting", 0.55, 0.87), _tp("c.history_science", "via_content", 0.5, 0.86)],
    ),
    _seed_region(
        "f.region_turkic_eurasia",
        "Turkic Eurasia and Anatolia region",
        ["Turkic", "Turkology", "Anatolia", "Turkic Eurasia", "Anatolia and Central Asia", "Turkic world"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.3, "c.political_science": 0.2},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_central_asia", "via_setting", 0.5, 0.86), _tp("c.history_science", "via_content", 0.5, 0.86)],
    ),
    _seed_region(
        "f.region_arab_world",
        "Arab world region",
        ["Arab", "Arabic", "Arabistics", "Arab world", "Arabian Peninsula and Levant", "Arabic-speaking region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.3, "c.political_science": 0.2},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_middle_east_north_africa", "via_setting", 0.65, 0.89), _tp("c.history_science", "via_content", 0.5, 0.86)],
    ),
    _seed_region(
        "f.region_mesopotamia_ancient_near_east",
        "Mesopotamia and Ancient Near East region",
        ["Mesopotamia", "Mesopotamian", "Assyria", "Assyrian", "Assyriology", "Sumerology", "Cuneiform", "Ancient Near East", "Fertile Crescent"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.3, "c.political_science": 0.2},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.65, 0.89), _tp("c.history_science", "via_content", 0.7, 0.91), _tp("c.anthropology", "via_content", 0.4, 0.84)],
    ),
    # Africa
    _seed_region(
        "f.region_sub_saharan_africa",
        "Sub-Saharan Africa region",
        ["Sub-Saharan Africa", "Africa", "African", "Africology", "Africa region", "African continent"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("c.history_science", "via_content", 0.5, 0.86), _tp("c.anthropology", "via_content", 0.45, 0.85)],
    ),
    _seed_region(
        "f.region_egypt_nile",
        "Egypt and Nile Valley region",
        ["Egypt", "Egyptian", "Egyptology", "Nile Valley", "Ancient and Modern Egypt region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.3, "c.political_science": 0.2},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_middle_east_north_africa", "via_setting", 0.55, 0.87), _tp("c.history_science", "via_content", 0.6, 0.89)],
    ),
    _seed_region(
        "f.region_west_africa",
        "West Africa region",
        ["West Africa", "Western Africa region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_sub_saharan_africa", "via_setting", 0.65, 0.89), _tp("c.history_science", "via_content", 0.45, 0.85)],
    ),
    _seed_region(
        "f.region_east_africa",
        "East Africa region",
        ["East Africa", "Horn of Africa and Great Lakes"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_sub_saharan_africa", "via_setting", 0.65, 0.89), _tp("c.history_science", "via_content", 0.45, 0.85)],
    ),
    _seed_region(
        "f.region_southern_africa",
        "Southern Africa region",
        ["Southern Africa", "Southern African region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_sub_saharan_africa", "via_setting", 0.65, 0.89), _tp("c.history_science", "via_content", 0.45, 0.85)],
    ),
    # Europe
    _seed_region(
        "f.region_europe",
        "Europe region",
        ["Europe", "European", "European region", "Continental Europe"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("c.history_science", "via_content", 0.5, 0.86)],
    ),
    _seed_region(
        "f.region_eastern_europe_slavic",
        "Eastern Europe and Slavic region",
        ["Eastern Europe", "Slavic", "Slavonic", "Slavistics", "Slavic region", "Slavic cultural sphere"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.3, "c.political_science": 0.2},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_europe", "via_setting", 0.6, 0.88), _tp("c.history_science", "via_content", 0.5, 0.86)],
    ),
    _seed_region(
        "f.region_western_europe",
        "Western Europe region",
        ["Western Europe", "Western European region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_europe", "via_setting", 0.65, 0.89), _tp("c.history_science", "via_content", 0.5, 0.86)],
    ),
    _seed_region(
        "f.region_mediterranean_classical",
        "Mediterranean and Classical world region",
        ["Mediterranean region", "Greco-Roman Mediterranean", "Southern Europe and Levant"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.3, "c.political_science": 0.2},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_europe", "via_setting", 0.5, 0.86), _tp("c.history_science", "via_content", 0.6, 0.89)],
    ),
    _seed_region(
        "f.region_celtic_atlantic",
        "Celtic and North Atlantic Europe region",
        ["Celtic", "Celtology", "Celtic world", "British Isles and Brittany", "Celtic cultural region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.3, "c.political_science": 0.2},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_western_europe", "via_setting", 0.55, 0.87), _tp("c.history_science", "via_content", 0.5, 0.86)],
    ),
    _seed_region(
        "f.region_nordic_scandinavia",
        "Nordic and Scandinavian region",
        ["Scandinavia", "Scandinavian", "Nordic", "Nordic countries", "Nordic region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_europe", "via_setting", 0.6, 0.88), _tp("c.history_science", "via_content", 0.45, 0.85)],
    ),
    # Americas, Oceania & Polar
    _seed_region(
        "f.region_north_america",
        "North America region",
        ["North America", "North American region"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("c.history_science", "via_content", 0.45, 0.85)],
    ),
    _seed_region(
        "f.region_latin_america",
        "Latin America region",
        ["Latin America", "Ibero-America", "Central and South America"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.91), _tp("c.history_science", "via_content", 0.5, 0.86)],
    ),
    _seed_region(
        "f.region_andes_south_america",
        "Andes and South America region",
        ["South America", "Andean", "Andean region", "Amazon and Southern Cone"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.25, "c.political_science": 0.25},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_latin_america", "via_setting", 0.65, 0.89), _tp("c.anthropology", "via_content", 0.45, 0.85)],
    ),
    _seed_region(
        "f.region_caribbean",
        "Caribbean region",
        ["Caribbean", "West Indies region", "Caribbean archipelago"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.3, "c.political_science": 0.2},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("f.region_latin_america", "via_setting", 0.5, 0.86), _tp("c.history_science", "via_content", 0.45, 0.85)],
    ),
    _seed_region(
        "f.region_oceania_pacific",
        "Oceania and Pacific Islands region",
        ["Oceania", "Pacific Islands", "Australasia and Polynesia"],
        {"c.geography_science": 0.5, "c.cultural_identity": 0.3, "c.political_science": 0.2},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("c.anthropology", "via_content", 0.5, 0.86), _tp("c.ecology_science", "via_content", 0.35, 0.82)],
    ),
    _seed_region(
        "f.region_arctic_polar",
        "Arctic and Polar regions",
        ["Arctic", "Polar regions", "Antarctic and Polar regions", "Circumpolar North"],
        {"c.geography_science": 0.6, "c.earth_sciences": 0.2, "c.cultural_identity": 0.2},
        [_tp(_ROOT_GEO_ID, "via_setting", 0.7, 0.9), _tp("c.ecology_science", "via_content", 0.5, 0.85), _tp("c.anthropology", "via_content", 0.4, 0.83)],
    ),
]


def seed_regional_proposals(existing_proposals: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Idempotently ensure all `REGIONAL_GEOGRAPHY_DOMAINS` exist in `existing_proposals`."""
    present_ids = {str(p.get("domain_id") or "") for p in existing_proposals if p.get("domain_id")}
    present_ids |= {str(p.get("id") or "") for p in existing_proposals if p.get("id")}
    out = [dict(p) for p in existing_proposals]
    added = 0
    for seed in REGIONAL_GEOGRAPHY_DOMAINS:
        if seed["domain_id"] in present_ids or seed["id"] in present_ids:
            continue
        out.append(dict(seed))
        present_ids.add(seed["domain_id"])
        present_ids.add(seed["id"])
        added += 1
    return out, added


_REGION_STOP_TOKENS = frozenset({
    "region", "regions", "world", "culture", "cultural", "sphere", "north", "south",
    "east", "west", "eastern", "western", "central", "southern", "inner", "greater",
    "ancient", "modern", "studies", "continental", "archipelago", "peninsula", "valley",
    "plateau", "countries", "islands", "sea", "steppe",
})


def _build_region_index() -> list[tuple[str, tuple[str, ...], tuple[str, ...]]]:
    idx: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = []
    for seed in REGIONAL_GEOGRAPHY_DOMAINS:
        did = seed["domain_id"]
        if did == _ROOT_GEO_ID:
            continue
        phrases: list[str] = []
        single_tokens: list[str] = []
        for raw in seed.get("aliases") or []:
            nl = norm_label(str(raw))
            if not nl:
                continue
            words = nl.split()
            if len(words) == 1:
                if len(nl) >= 4 and nl not in _REGION_STOP_TOKENS:
                    single_tokens.append(nl)
            else:
                phrases.append(nl)
        # Ensure base name without "region" is also matched if multi-word
        base_nm = re.sub(r"\bregions?\b", "", norm_label(seed["name"])).strip()
        if base_nm and len(base_nm.split()) >= 2:
            phrases.append(base_nm)
        idx.append((did, tuple(dict.fromkeys(phrases)), tuple(dict.fromkeys(single_tokens))))
    return idx


_REGION_INDEX = _build_region_index()


def match_seeded_regions(text: str) -> list[str]:
    """Data-driven match of `f.region_*` IDs from `REGIONAL_GEOGRAPHY_DOMAINS` labels and aliases."""
    nl = norm_label(text)
    if not nl:
        return []
    toks = set(nl.split())
    hits: list[tuple[int, str]] = []
    for did, phrases, singles in _REGION_INDEX:
        score = 0
        for ph in phrases:
            if re.search(rf"(?:^|\s){re.escape(ph)}(?:\s|$)", nl):
                score = max(score, len(ph.split()) * 2)
        for st in singles:
            if st in toks or any(t.startswith(st) and len(t) <= len(st) + 5 for t in toks if len(st) >= 5):
                score = max(score, 2 if st in toks else 1)
        if score > 0:
            hits.append((score, did))
    hits.sort(key=lambda x: (-x[0], x[1]))
    # Prefer more specific region over macro-region unless specifically named by multi-word phrase
    return [did for _, did in hits]


def shortlist_fine_neighbors(
    cand: dict[str, Any],
    fine_cards: list[dict[str, Any]],
    local_proposals: list[dict[str, Any]],
    *,
    limit: int = 12,
) -> list[dict[str, Any]]:
    from .cross_cutting_inference import shortlist_cross_cutting_neighbors

    return shortlist_cross_cutting_neighbors(cand, fine_cards, local_proposals, limit=limit)


def deterministic_cross_cutting_sidelinks(
    domain_id: str,
    name: str,
    upstream: dict[str, float] | None,
    *,
    note: str = "",
    known_ids: set[str] | None = None,
    existing_typed_parents: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    from .cross_cutting_inference import enrich_cross_cutting_sidelinks

    return enrich_cross_cutting_sidelinks(
        domain_id,
        name,
        upstream,
        note=note,
        known_ids=known_ids,
        existing_typed_parents=existing_typed_parents,
    )
