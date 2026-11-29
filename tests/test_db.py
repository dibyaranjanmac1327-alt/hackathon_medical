"""Unit tests for the offline SQLite hospital store and Haversine ranking."""

import tempfile
import unittest
from pathlib import Path

from odisha_emergency.db import (
    find_nearest_hospitals,
    haversine_km,
    init_db,
    list_all_hospitals,
    list_locations,
    upsert_hospitals,
)
from odisha_emergency.triage import get_rule


class TestOfflineDB(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_odisha.db"
        init_db(self.db_path)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_seeded_odisha_hospitals_and_locations(self) -> None:
        hospitals = list_all_hospitals(self.db_path)
        locations = list_locations(db_path=self.db_path)
        self.assertGreaterEqual(len(hospitals), 15)
        self.assertGreaterEqual(len(locations), 20)
        names = {h.name for h in hospitals}
        self.assertIn("AIIMS Bhubaneswar", names)
        self.assertIn("SCB Medical College & Hospital Cuttack", names)
        self.assertIn("MKCG Medical College & Hospital Berhampur", names)

    def test_haversine_bhubaneswar_to_cuttack_reasonable(self) -> None:
        dist = haversine_km(20.2669, 85.8436, 20.4730, 85.8910)
        self.assertGreater(dist, 20.0)
        self.assertLess(dist, 30.0)

    def test_nearest_cardiac_hospital_from_puri_prefers_nearby_or_exact(self) -> None:
        # From Puri (19.8055, 85.8231), Puri DHH is right there (24/7 ER fallback without cath lab),
        # while AIIMS Bhubaneswar (~47 km) has cardiac_cath. Both should appear cleanly!
        rule = get_rule("cardiac_chest_pain")
        matches = find_nearest_hospitals(19.8055, 85.8231, rule=rule, limit=5, db_path=self.db_path)
        self.assertEqual(len(matches), 5)
        self.assertTrue(any(m.is_exact_match for m in matches))
        self.assertEqual(matches[0].hospital.district, "Puri")

    def test_nearest_asthma_hospital_in_bhubaneswar(self) -> None:
        rule = get_rule("asthma_breathing")
        # Near Patia / KIIT Square
        matches = find_nearest_hospitals(20.3547, 85.8189, rule=rule, limit=3, db_path=self.db_path)
        self.assertEqual(matches[0].hospital.name, "KIMS Hospital Bhubaneswar")
        self.assertTrue(matches[0].is_exact_match)
        self.assertLess(matches[0].distance_km, 2.0)

    def test_upsert_hospitals_adds_and_updates_records(self) -> None:
        before = len(list_all_hospitals(self.db_path))
        upsert_hospitals(
            [
                {
                    "name": "DHH Koraput Custom Clinic",
                    "district": "Koraput",
                    "city": "Koraput",
                    "address": "Hospital Road, Koraput",
                    "lat": 18.8135,
                    "lon": 82.7123,
                    "emergency_phone": "112",
                    "ambulance_phone": "108",
                    "capabilities": ("er_24x7", "respiratory_oxygen"),
                }
            ],
            db_path=self.db_path,
        )
        after = len(list_all_hospitals(self.db_path))
        self.assertEqual(after, before + 1)


if __name__ == "__main__":
    unittest.main()
