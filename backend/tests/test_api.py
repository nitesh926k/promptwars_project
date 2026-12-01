from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
import rasterio
from fastapi.testclient import TestClient
from rasterio.transform import from_bounds


class DisasterApiTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        os.environ["STORAGE_DIR"] = cls._tmpdir.name
        import sys

        backend_dir = str(Path(__file__).resolve().parent.parent)
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)

        from main import app  # noqa: E402

        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmpdir.cleanup()

    def test_health_and_demo_lifecycle(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["storage_mode"], "persistent_custom_dir")

        load_res = self.client.post("/demo/load")
        self.assertEqual(load_res.status_code, 200)
        self.assertEqual(load_res.json()["status"], "loaded")

        ov = self.client.get("/overview").json()
        self.assertEqual(ov["demo_counts"]["detections"], 5)
        self.assertEqual(ov["real_counts"]["detections"], 0)

        # Manual georeferencing & ground-truth accuracy evaluation on demo detection
        eval_res = self.client.post(
            "/georef/evaluate-accuracy",
            json={
                "pairs": [
                    {"detection_id": "demo-det-01", "ref_lat": 26.17194, "ref_lon": 91.74982}
                ]
            },
        )
        self.assertEqual(eval_res.status_code, 200)
        self.assertEqual(eval_res.json()["evaluated_count"], 1)
        self.assertTrue(eval_res.json()["within_10m_target"])

        clr = self.client.delete("/demo/clear")
        self.assertEqual(clr.status_code, 200)

    def test_geotiff_camera_projection_and_exports(self) -> None:
        # 1. Reject unsupported extension
        bad = self.client.post(
            "/uploads",
            files={"file": ("payload.exe", b"mz", "application/octet-stream")},
            data={"media_category": "drone_image"},
        )
        self.assertEqual(bad.status_code, 400)

        # 2. Upload genuine GeoTIFF with EPSG:4326 bounds
        geotiff_path = Path(self._tmpdir.name) / "test_geo.tif"
        arr = np.full((3, 64, 64), 120, dtype=np.uint8)
        transform = from_bounds(91.73, 26.16, 91.76, 26.19, 64, 64)
        with rasterio.open(
            geotiff_path,
            "w",
            driver="GTiff",
            height=64,
            width=64,
            count=3,
            dtype="uint8",
            crs="EPSG:4326",
            transform=transform,
        ) as dst:
            dst.write(arr)

        with geotiff_path.open("rb") as f:
            geo_up = self.client.post(
                "/uploads",
                files={"file": ("test_geo.tif", f, "image/tiff")},
                data={
                    "disaster_name": "Unit Test GeoTIFF Flood",
                    "media_category": "satellite_geotiff",
                    "disaster_type": "flood",
                    "location_name": "GeoTIFF Sector",
                },
            )
        self.assertEqual(geo_up.status_code, 200)
        u_geo = geo_up.json()["upload"]
        self.assertTrue(u_geo["has_geospatial_metadata"])
        self.assertEqual(u_geo["geospatial_format"], "GeoTIFF")
        self.assertEqual(u_geo["crs"], "EPSG:4326")
        dis_id = u_geo["disaster_id"]

        # 3. Upload ordinary PNG without GPS (must be accepted cleanly)
        img = np.zeros((160, 160, 3), dtype=np.uint8)
        img[:] = (40, 120, 180)
        ok, buf = cv2.imencode(".png", img)
        self.assertTrue(ok)

        up = self.client.post(
            "/uploads",
            files={"file": ("flood_tile.png", buf.tobytes(), "image/png")},
            data={
                "disaster_id": dis_id,
                "media_category": "satellite_image",
                "disaster_type": "flood",
                "location_name": "No-GPS Ward",
            },
        )
        self.assertEqual(up.status_code, 200)
        self.assertFalse(up.json()["upload"]["has_geospatial_metadata"])

        # 4. Run satellite analysis deterministically
        sat = self.client.post(
            "/analysis/satellite",
            json={
                "disaster_id": dis_id,
                "upload_id": u_geo["id"],
                "run_gemini_interpretation": False,
            },
        )
        self.assertEqual(sat.status_code, 200)
        self.assertIn("visual_overlay_url", sat.json())

        # 5. Upload drone MP4 & extract frames
        vid_path = Path(self._tmpdir.name) / "uav_unit.mp4"
        writer = cv2.VideoWriter(
            str(vid_path), cv2.VideoWriter_fourcc(*"mp4v"), 4.0, (160, 120)
        )
        for _ in range(6):
            writer.write(np.full((120, 160, 3), 90, dtype=np.uint8))
        writer.release()

        with vid_path.open("rb") as f:
            dr_up = self.client.post(
                "/uploads",
                files={"file": ("uav_unit.mp4", f, "video/mp4")},
                data={
                    "disaster_id": dis_id,
                    "media_category": "drone_video",
                    "disaster_type": "flood",
                },
            )
        self.assertEqual(dr_up.status_code, 200)

        dr_an = self.client.post(
            "/analysis/drone",
            json={
                "disaster_id": dis_id,
                "upload_id": dr_up.json()["upload"]["id"],
                "frame_interval_sec": 0.5,
                "max_frames": 3,
                "use_gemini_fallback_if_needed": False,
            },
        )
        self.assertEqual(dr_an.status_code, 200)
        self.assertGreaterEqual(dr_an.json()["frames_extracted"], 2)
        self.assertIsNotNone(dr_an.json()["annotated_video_url"])

        # 6. Georeference pinhole projection unit check
        from app.services.georef_service import georeference_detection  # noqa: E402

        lat, lon, method, status = georeference_detection(
            {
                "latitude": 26.17,
                "longitude": 91.75,
                "altitude_m": 60.0,
                "focal_length_mm": 4.5,
                "sensor_width_mm": 6.17,
                "camera_heading_deg": 0.0,
                "camera_pitch_deg": -90.0,
            },
            [800.0, 400.0, 900.0, 500.0],
            1920,
            1080,
        )
        self.assertIsNotNone(lat)
        self.assertIsNotNone(lon)
        self.assertEqual(method, "calibrated_camera_projection")

        # 7. Multi-agent deterministic coordination + exports
        ag = self.client.post(
            "/agents/analyse",
            json={"disaster_id": dis_id, "include_gemini_reasoning": False},
        )
        self.assertEqual(ag.status_code, 200)
        self.assertEqual(len(ag.json()["agent_run"]["agent_outputs"]), 5)

        csv_res = self.client.get(f"/reports/csv?disaster_id={dis_id}")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("object_id,disaster_id,object_class", csv_res.text)

        geo_res = self.client.get(f"/reports/geojson?disaster_id={dis_id}")
        self.assertEqual(geo_res.status_code, 200)
        self.assertEqual(geo_res.json()["type"], "FeatureCollection")

    def test_invalid_gemini_key_does_not_fake_success(self) -> None:
        from app.services.gemini_service import GeminiService  # noqa: E402

        svc = GeminiService()
        svc.api_key = "INVALID_KEY_FOR_NEGATIVE_TEST"
        svc._client = None
        parsed, err = svc.generate_json('Return {"ok": true}')
        self.assertIsNone(parsed)
        self.assertIsNotNone(err)


if __name__ == "__main__":
    unittest.main()
