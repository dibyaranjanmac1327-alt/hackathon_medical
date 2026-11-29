"""Integration tests for the mobile PWA router and offline bundle API."""

import json
import tempfile
import unittest
from pathlib import Path

from mobile_web import dispatch_get
from odisha_emergency.db import init_db


class TestMobileWebRouter(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "web_odisha.db"
        init_db(self.db_path)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def _get_json(self, path: str) -> dict:
        status, content_type, body = dispatch_get(path, db_path=self.db_path)
        self.assertEqual(status, 200)
        self.assertIn("application/json", content_type)
        return json.loads(body.decode("utf-8"))

    def test_index_and_service_worker_served(self) -> None:
        status, _, body = dispatch_get("/", db_path=self.db_path)
        self.assertEqual(status, 200)
        self.assertIn("Odisha Immediate Emergency", body.decode("utf-8"))

        status_sw, ctype_sw, sw_body = dispatch_get("/sw.js", db_path=self.db_path)
        self.assertEqual(status_sw, 200)
        self.assertIn("javascript", ctype_sw)
        self.assertIn("/api/offline-bundle", sw_body.decode("utf-8"))

    def test_static_path_traversal_blocked(self) -> None:
        status, _, _ = dispatch_get("/static/../mobile_web.py", db_path=self.db_path)
        self.assertEqual(status, 403)

    def test_offline_bundle_endpoint(self) -> None:
        bundle = self._get_json("/api/offline-bundle")
        self.assertGreaterEqual(len(bundle["hospitals"]), 15)
        self.assertGreaterEqual(len(bundle["locations"]), 20)
        self.assertGreaterEqual(len(bundle["rules"]), 8)
        self.assertEqual(bundle["helplines"][0]["number"], "112")

    def test_nearest_hospitals_endpoint_for_rourkela_accident(self) -> None:
        data = self._get_json(
            "/api/hospitals/nearest?lat=22.2604&lon=84.8536&code=road_accident&limit=3"
        )
        self.assertTrue(data["triage"]["is_acute"])
        self.assertEqual(data["triage"]["rule"]["code"], "road_accident")
        self.assertEqual(
            data["results"][0]["hospital"]["name"],
            "Ispat General Hospital (IGH) Rourkela",
        )
        self.assertTrue(data["results"][0]["is_exact_match"])

    def test_nearest_hospitals_requires_lat_lon(self) -> None:
        status, _, body = dispatch_get("/api/hospitals/nearest", db_path=self.db_path)
        self.assertEqual(status, 400)
        self.assertIn("error", json.loads(body.decode("utf-8")))


if __name__ == "__main__":
    unittest.main()
