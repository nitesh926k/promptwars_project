from __future__ import annotations

import math
from typing import Any, Optional


EARTH_RADIUS_M = 6_371_000.0


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * EARTH_RADIUS_M * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def georeference_detection(
    upload: dict[str, Any],
    bbox: Optional[list[float]],
    img_width: Optional[int],
    img_height: Optional[int],
) -> tuple[Optional[float], Optional[float], str, str]:
    """
    Estimate (latitude, longitude, georeferencing_method, location_accuracy_status)
    strictly from available metadata. Returns (None, None, 'not_georeferenced', 'not_georeferenced')
    when geospatial inputs are unavailable — never fabricates GPS coordinates.
    """
    geo_bounds = upload.get("geo_bounds")
    w = img_width or upload.get("image_width")
    h = img_height or upload.get("image_height")

    # 1. GeoTIFF bounding-box affine interpolation
    if geo_bounds and all(k in geo_bounds for k in ("west", "south", "east", "north")):
        west = float(geo_bounds["west"])
        south = float(geo_bounds["south"])
        east = float(geo_bounds["east"])
        north = float(geo_bounds["north"])
        if bbox and w and h and w > 0 and h > 0:
            cx = (bbox[0] + bbox[2]) / 2.0
            cy = (bbox[1] + bbox[3]) / 2.0
            frac_x = max(0.0, min(1.0, cx / w))
            frac_y = max(0.0, min(1.0, cy / h))
            lon = west + frac_x * (east - west)
            lat = north - frac_y * (north - south)
            return (
                round(lat, 7),
                round(lon, 7),
                "geotiff_bounds_interpolation",
                "geotiff_georeferenced_unvalidated",
            )
        return (
            round((south + north) / 2.0, 7),
            round((west + east) / 2.0, 7),
            "geotiff_scene_center",
            "geotiff_center_only",
        )

    lat = upload.get("latitude")
    lon = upload.get("longitude")
    if lat is None or lon is None:
        return (None, None, "not_georeferenced", "not_georeferenced")

    lat = float(lat)
    lon = float(lon)
    alt = upload.get("altitude_m")

    # 2. Drone / camera pinhole projection using GNSS + altitude + camera params
    if alt is not None and float(alt) > 0 and bbox and w and h and w > 0 and h > 0:
        alt_m = float(alt)
        focal = float(upload.get("focal_length_mm") or 4.5)
        sensor_w = float(upload.get("sensor_width_mm") or 6.17)
        heading_deg = float(upload.get("camera_heading_deg") or 0.0)
        pitch_deg = float(upload.get("camera_pitch_deg") or -90.0)

        calibrated = (
            upload.get("focal_length_mm") is not None
            and upload.get("sensor_width_mm") is not None
        )

        # Ground Sample Distance (m/px) at nadir, adjusted mildly for oblique pitch
        pitch_rad = math.radians(max(15.0, abs(pitch_deg)))
        slant_scale = 1.0 / math.sin(pitch_rad)
        gsd_m_per_px = ((alt_m * sensor_w) / (focal * float(w))) * slant_scale

        dx_px = ((bbox[0] + bbox[2]) / 2.0) - (w / 2.0)
        dy_px = (h / 2.0) - ((bbox[1] + bbox[3]) / 2.0)  # up is +Y

        dx_m = dx_px * gsd_m_per_px
        dy_m = dy_px * gsd_m_per_px

        # Rotate image XY by camera heading clockwise from North
        theta = math.radians(heading_deg)
        east_m = dx_m * math.cos(theta) + dy_m * math.sin(theta)
        north_m = -dx_m * math.sin(theta) + dy_m * math.cos(theta)

        dlat = north_m / 111_320.0
        cos_lat = max(0.1, math.cos(math.radians(lat)))
        dlon = east_m / (111_320.0 * cos_lat)

        method = (
            "calibrated_camera_projection"
            if calibrated
            else "estimated_camera_projection_default_optics"
        )
        status = (
            "projected_unvalidated_no_ground_truth"
            if calibrated
            else "approximate_uncalibrated_projection"
        )
        return (round(lat + dlat, 7), round(lon + dlon, 7), method, status)

    # 3. Center GPS tag or manual coordinate without camera altitude/optics
    return (
        round(lat, 7),
        round(lon, 7),
        "platform_gps_or_manual_center",
        "center_coordinate_only",
    )


def evaluate_georeferencing_accuracy(
    detections_by_id: dict[str, dict[str, Any]],
    pairs: list[dict[str, Any]],
) -> dict[str, Any]:
    errors: list[float] = []
    details: list[dict[str, Any]] = []

    for pair in pairs:
        det_id = pair["detection_id"]
        det = detections_by_id.get(det_id)
        if not det or det.get("latitude") is None or det.get("longitude") is None:
            details.append(
                {
                    "detection_id": det_id,
                    "error_m": None,
                    "status": "detection_missing_or_not_georeferenced",
                }
            )
            continue

        err = haversine_meters(
            float(det["latitude"]),
            float(det["longitude"]),
            float(pair["ref_lat"]),
            float(pair["ref_lon"]),
        )
        err_round = round(err, 2)
        errors.append(err_round)
        details.append(
            {
                "detection_id": det_id,
                "object_class": det.get("object_class"),
                "estimated": [det["latitude"], det["longitude"]],
                "reference": [pair["ref_lat"], pair["ref_lon"]],
                "error_m": err_round,
                "within_10m": err_round <= 10.0,
            }
        )

    if not errors:
        return {
            "evaluated_count": 0,
            "mean_positional_error_m": 0.0,
            "max_positional_error_m": 0.0,
            "min_positional_error_m": 0.0,
            "within_10m_target": False,
            "details": details,
        }

    mean_err = round(sum(errors) / len(errors), 2)
    return {
        "evaluated_count": len(errors),
        "mean_positional_error_m": mean_err,
        "max_positional_error_m": round(max(errors), 2),
        "min_positional_error_m": round(min(errors), 2),
        "within_10m_target": mean_err <= 10.0,
        "details": details,
    }
