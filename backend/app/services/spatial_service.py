from __future__ import annotations

import math
from typing import Any, Optional

import httpx
from shapely.geometry import Point

from app.services.georef_service import haversine_meters


OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]


def fetch_osm_facilities_near(
    lat: float, lon: float, radius_m: int = 5000
) -> tuple[list[dict[str, Any]], str]:
    """
    Query OpenStreetMap Overpass API for nearby emergency facilities (hospitals,
    clinics, shelters, fire stations). Falls back cleanly if Overpass is unreachable.
    """
    query = f"""
    [out:json][timeout:12];
    (
      node["amenity"~"hospital|clinic|fire_station|shelter|community_centre"](around:{radius_m},{lat},{lon});
      way["amenity"~"hospital|clinic|fire_station|shelter|community_centre"](around:{radius_m},{lat},{lon});
    );
    out center 25;
    """
    headers = {"User-Agent": "SENTINEL-Disaster-Intelligence/1.0"}
    last_exc: Optional[Exception] = None
    payload: Optional[dict[str, Any]] = None
    for url in OVERPASS_URLS:
        try:
            with httpx.Client(timeout=12.0, headers=headers) as client:
                resp = client.post(url, data={"data": query})
                resp.raise_for_status()
                payload = resp.json()
            break
        except Exception as exc:
            last_exc = exc
            continue

    if payload is None:
        # Secondary OpenStreetMap service: Nominatim bounded search when Overpass is overloaded
        try:
            d = max(0.02, radius_m / 111_000.0)
            viewbox = f"{lon - d},{lat + d},{lon + d},{lat - d}"
            nom_facilities: list[dict[str, Any]] = []
            seen_ids: set[str] = set()
            with httpx.Client(timeout=10.0, headers=headers) as client:
                for q_term, f_type in [
                    ("hospital", "hospital"),
                    ("fire station", "fire_station"),
                    ("community centre", "emergency_shelter"),
                ]:
                    resp = client.get(
                        "https://nominatim.openstreetmap.org/search",
                        params={
                            "q": q_term,
                            "format": "jsonv2",
                            "bounded": 1,
                            "viewbox": viewbox,
                            "limit": 5,
                        },
                    )
                    if resp.status_code != 200:
                        continue
                    for item in resp.json():
                        osm_id = f"nom-{item.get('osm_type', 'n')}-{item.get('osm_id')}"
                        if osm_id in seen_ids:
                            continue
                        seen_ids.add(osm_id)
                        f_lat = float(item["lat"])
                        f_lon = float(item["lon"])
                        dist_km = round(haversine_meters(lat, lon, f_lat, f_lon) / 1000.0, 2)
                        display = str(item.get("display_name") or "")
                        name = str(item.get("name") or display.split(",")[0] or f_type.title())
                        nom_facilities.append(
                            {
                                "id": osm_id,
                                "name": name,
                                "facility_type": f_type,
                                "latitude": round(f_lat, 6),
                                "longitude": round(f_lon, 6),
                                "address": display[:120] if display else None,
                                "capacity_note": "OSM Nominatim record (live capacity unverified)",
                                "source": "openstreetmap_nominatim",
                                "distance_km": dist_km,
                                "data_origin": "real_upload",
                            }
                        )
            if nom_facilities:
                nom_facilities.sort(key=lambda f: f.get("distance_km") or 9999.0)
                return nom_facilities, "openstreetmap_nominatim_fallback"
        except Exception:
            pass
        return [], f"osm_unavailable ({type(last_exc).__name__ if last_exc else 'Error'})"

    try:
        elements = payload.get("elements", [])
        facilities: list[dict[str, Any]] = []
        for idx, el in enumerate(elements):
            tags = el.get("tags", {})
            amenity = tags.get("amenity", "")
            name = tags.get("name") or f"Unnamed {amenity.replace('_', ' ').title()}"
            f_lat = el.get("lat") or (el.get("center") or {}).get("lat")
            f_lon = el.get("lon") or (el.get("center") or {}).get("lon")
            if f_lat is None or f_lon is None:
                continue
            if amenity in ("hospital", "clinic"):
                f_type = "hospital"
            elif amenity == "fire_station":
                f_type = "fire_station"
            else:
                f_type = "emergency_shelter"

            dist_km = round(
                haversine_meters(lat, lon, float(f_lat), float(f_lon)) / 1000.0, 2
            )
            facilities.append(
                {
                    "id": f"osm-{el.get('type', 'n')}-{el.get('id', idx)}",
                    "name": name,
                    "facility_type": f_type,
                    "latitude": round(float(f_lat), 6),
                    "longitude": round(float(f_lon), 6),
                    "address": tags.get("addr:street") or tags.get("addr:full"),
                    "capacity_note": "OSM record (live capacity unverified)",
                    "source": "openstreetmap_overpass",
                    "distance_km": dist_km,
                    "data_origin": "real_upload",
                }
            )
        facilities.sort(key=lambda f: f.get("distance_km") or 9999.0)
        return facilities, "openstreetmap_overpass"
    except Exception as exc:
        return [], f"osm_unavailable ({type(exc).__name__})"


def rank_nearby_facilities(
    lat: float,
    lon: float,
    facilities: list[dict[str, Any]],
    max_results: int = 5,
) -> list[dict[str, Any]]:
    ranked: list[dict[str, Any]] = []
    target_pt = Point(lon, lat)
    for fac in facilities:
        f_lat = fac.get("latitude")
        f_lon = fac.get("longitude")
        if f_lat is None or f_lon is None:
            continue
        _ = target_pt.distance(Point(float(f_lon), float(f_lat)))
        dist_km = round(haversine_meters(lat, lon, float(f_lat), float(f_lon)) / 1000.0, 2)
        ranked.append({**fac, "distance_km": dist_km})
    ranked.sort(key=lambda x: x["distance_km"])
    return ranked[:max_results]


def assess_road_accessibility(
    lat: Optional[float],
    lon: Optional[float],
    damage_assessments: list[dict[str, Any]],
    affected_zones: list[dict[str, Any]],
) -> str:
    """
    Never assume a road is safe merely because it appears on OpenStreetMap.
    Only report road accessibility where aerial/ground road-condition evidence exists.
    """
    road_evidence = [
        d
        for d in damage_assessments
        if d.get("category") == "road_condition"
        or "road" in (d.get("assessment_summary") or "").lower()
    ]
    if not road_evidence and not affected_zones:
        return (
            "Road accessibility unknown — no aerial or field road-condition evidence recorded. "
            "Do not assume OpenStreetMap roads are passable without verification."
        )

    if lat is not None and lon is not None:
        near_alerts: list[str] = []
        for d in road_evidence:
            d_lat, d_lon = d.get("latitude"), d.get("longitude")
            if d_lat is not None and d_lon is not None:
                dist = haversine_meters(lat, lon, float(d_lat), float(d_lon))
                if dist <= 1500:
                    near_alerts.append(
                        f"{d.get('severity', 'unknown').upper()}: {d.get('assessment_summary')}"
                    )
        if near_alerts:
            return (
                "Potential access disruption detected within 1.5 km: "
                + " | ".join(near_alerts[:2])
                + " (Requires field verification before dispatching heavy vehicles)."
            )

    if affected_zones:
        return (
            f"{len(affected_zones)} affected/flood zone(s) overlap or border the sector. "
            "Approach routes require live reconnaissance; OSM geometry alone does not confirm passability."
        )

    return (
        "Limited road-condition observations available; treat all routes as unverified "
        "until confirmed clear by field units."
    )
