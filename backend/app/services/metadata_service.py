from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

import cv2
from PIL import ExifTags, Image

try:
    import rasterio
    from rasterio.warp import transform_bounds
    RASTERIO_AVAILABLE = True
except Exception:
    RASTERIO_AVAILABLE = False


def _rational_to_float(val: Any) -> Optional[float]:
    try:
        if hasattr(val, "numerator") and hasattr(val, "denominator"):
            return float(val.numerator) / float(val.denominator) if val.denominator else None
        if isinstance(val, tuple) and len(val) == 2 and val[1] != 0:
            return float(val[0]) / float(val[1])
        return float(val)
    except Exception:
        return None


def _dms_to_decimal(dms: Any, ref: str) -> Optional[float]:
    try:
        d = _rational_to_float(dms[0])
        m = _rational_to_float(dms[1])
        s = _rational_to_float(dms[2])
        if d is None or m is None or s is None:
            return None
        dec = d + m / 60.0 + s / 3600.0
        if ref in ("S", "W"):
            dec = -dec
        return round(dec, 7)
    except Exception:
        return None


def extract_image_metadata(file_path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "has_geospatial_metadata": False,
        "geospatial_format": None,
        "latitude": None,
        "longitude": None,
        "altitude_m": None,
        "focal_length_mm": None,
        "image_width": None,
        "image_height": None,
        "geo_bounds": None,
        "crs": None,
        "metadata_summary": {},
    }

    ext = file_path.suffix.lower()

    # 1. Try GeoTIFF inspection via rasterio for TIFF files
    if ext in {".tif", ".tiff", ".geotiff"} and RASTERIO_AVAILABLE:
        try:
            with rasterio.open(file_path) as src:
                info["image_width"] = int(src.width)
                info["image_height"] = int(src.height)
                info["metadata_summary"]["bands"] = int(src.count)
                info["metadata_summary"]["dtype"] = str(src.dtypes[0]) if src.count else None
                if src.crs is not None:
                    bounds = src.bounds
                    west, south, east, north = transform_bounds(
                        src.crs, "EPSG:4326", bounds.left, bounds.bottom, bounds.right, bounds.top
                    )
                    info["has_geospatial_metadata"] = True
                    info["geospatial_format"] = "GeoTIFF"
                    info["crs"] = str(src.crs)
                    info["geo_bounds"] = {
                        "west": round(west, 7),
                        "south": round(south, 7),
                        "east": round(east, 7),
                        "north": round(north, 7),
                    }
                    info["latitude"] = round((south + north) / 2.0, 7)
                    info["longitude"] = round((west + east) / 2.0, 7)
                    return info
        except Exception as exc:
            info["metadata_summary"]["geotiff_note"] = f"Opened as standard image ({exc})"

    # 2. Standard image + EXIF via Pillow
    try:
        with Image.open(file_path) as img:
            info["image_width"] = int(img.width)
            info["image_height"] = int(img.height)
            info["metadata_summary"]["format"] = img.format
            info["metadata_summary"]["mode"] = img.mode

            exif_raw = img.getexif()
            if exif_raw:
                exif_dict: dict[str, Any] = {}
                for tag_id, value in exif_raw.items():
                    tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                    exif_dict[tag_name] = value

                if "Model" in exif_dict:
                    info["metadata_summary"]["camera_model"] = str(exif_dict["Model"])
                if "DateTimeOriginal" in exif_dict or "DateTime" in exif_dict:
                    info["metadata_summary"]["captured_at"] = str(
                        exif_dict.get("DateTimeOriginal") or exif_dict.get("DateTime")
                    )
                if "FocalLength" in exif_dict:
                    fl = _rational_to_float(exif_dict["FocalLength"])
                    if fl:
                        info["focal_length_mm"] = round(fl, 2)

                # Extract GPS IFD (tag 34853)
                gps_ifd = None
                if hasattr(exif_raw, "get_ifd"):
                    try:
                        gps_ifd = exif_raw.get_ifd(0x8825)
                    except Exception:
                        gps_ifd = None
                if gps_ifd:
                    gps_parsed = {
                        ExifTags.GPSTAGS.get(k, str(k)): v for k, v in gps_ifd.items()
                    }
                    lat = _dms_to_decimal(
                        gps_parsed.get("GPSLatitude"),
                        str(gps_parsed.get("GPSLatitudeRef", "N")),
                    )
                    lon = _dms_to_decimal(
                        gps_parsed.get("GPSLongitude"),
                        str(gps_parsed.get("GPSLongitudeRef", "E")),
                    )
                    alt = _rational_to_float(gps_parsed.get("GPSAltitude"))
                    if lat is not None and lon is not None:
                        info["has_geospatial_metadata"] = True
                        info["geospatial_format"] = "EXIF_GPS"
                        info["latitude"] = lat
                        info["longitude"] = lon
                    if alt is not None:
                        info["altitude_m"] = round(alt, 2)
    except Exception as exc:
        info["metadata_summary"]["image_read_error"] = str(exc)

    return info


def extract_video_metadata(file_path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "has_geospatial_metadata": False,
        "geospatial_format": None,
        "image_width": None,
        "image_height": None,
        "metadata_summary": {},
    }
    cap = cv2.VideoCapture(str(file_path))
    if not cap.isOpened():
        info["metadata_summary"]["video_error"] = "Unable to open video stream with OpenCV"
        return info
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        duration = round(frame_count / fps, 2) if fps > 0 else None
        info["image_width"] = width or None
        info["image_height"] = height or None
        info["metadata_summary"] = {
            "fps": round(float(fps), 2) if fps else None,
            "frame_count": frame_count,
            "duration_sec": duration,
            "resolution": f"{width}x{height}" if width and height else None,
        }
    finally:
        cap.release()
    return info


def extract_geojson_metadata(file_path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "has_geospatial_metadata": False,
        "geospatial_format": None,
        "latitude": None,
        "longitude": None,
        "geo_bounds": None,
        "metadata_summary": {},
    }
    try:
        data = json.loads(file_path.read_text(encoding="utf-8"))
        features = data.get("features", []) if isinstance(data, dict) else []
        info["metadata_summary"]["geojson_type"] = data.get("type")
        info["metadata_summary"]["feature_count"] = len(features)
        coords: list[tuple[float, float]] = []

        def _walk(obj: Any) -> None:
            if isinstance(obj, list):
                if len(obj) >= 2 and isinstance(obj[0], (int, float)) and isinstance(obj[1], (int, float)):
                    coords.append((float(obj[0]), float(obj[1])))
                else:
                    for item in obj:
                        _walk(item)

        _walk(data.get("features") or data.get("geometry") or data)
        if coords:
            lons = [c[0] for c in coords]
            lats = [c[1] for c in coords]
            info["has_geospatial_metadata"] = True
            info["geospatial_format"] = "GeoJSON"
            info["geo_bounds"] = {
                "west": min(lons),
                "south": min(lats),
                "east": max(lons),
                "north": max(lats),
            }
            info["latitude"] = round((min(lats) + max(lats)) / 2.0, 7)
            info["longitude"] = round((min(lons) + max(lons)) / 2.0, 7)
    except Exception as exc:
        info["metadata_summary"]["geojson_error"] = str(exc)
    return info
