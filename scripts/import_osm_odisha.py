"""Online utility to enrich the offline SQLite database with OpenStreetMap hospitals in Odisha.

Run this ONCE while connected to the internet before going offline:
    python3 scripts/import_osm_odisha.py
"""

from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from odisha_emergency.db import DEFAULT_DB_PATH, upsert_hospitals

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
# Bounding box covering Odisha state roughly: (17.78, 81.37, 22.57, 87.53)
ODISHA_OVERPASS_QUERY = """
[out:json][timeout:60];
(
  node["amenity"="hospital"](17.78,81.37,22.57,87.53);
  way["amenity"="hospital"](17.78,81.37,22.57,87.53);
  relation["amenity"="hospital"](17.78,81.37,22.57,87.53);
);
out center tags;
"""


def _infer_capabilities(tags: dict[str, str]) -> tuple[str, ...]:
    caps = set()
    emergency = tags.get("emergency", "").lower()
    opening = tags.get("opening_hours", "").lower()
    name = tags.get("name", "").lower()
    healthcare = tags.get("healthcare:speciality", "").lower()

    if emergency in {"yes", "designated"} or "24/7" in opening or "medical college" in name:
        caps.add("er_24x7")
    if "trauma" in healthcare or "trauma" in name or "medical college" in name:
        caps.add("trauma")
    if "cardio" in healthcare or "heart" in name:
        caps.add("cardiac_cath")
    if "pulmo" in healthcare or "chest" in name:
        caps.add("respiratory_oxygen")
    if "burn" in healthcare or "burn" in name:
        caps.add("burns_unit")
    if "paed" in healthcare or "pediat" in healthcare or "shishu" in name or "child" in name:
        caps.add("pediatrics_er")
    if not caps:
        caps.add("er_24x7")
    return tuple(sorted(caps))


def fetch_and_import(db_path: Path = DEFAULT_DB_PATH) -> int:
    data = urllib.parse.urlencode({"data": ODISHA_OVERPASS_QUERY}).encode("utf-8")
    req = urllib.request.Request(
        OVERPASS_URL,
        data=data,
        headers={"User-Agent": "OdishaEmergencyFinderOfflineImporter/0.1"},
    )
    with urllib.request.urlopen(req, timeout=75) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    records: list[dict] = []
    for elem in payload.get("elements", []):
        tags = elem.get("tags") or {}
        name = tags.get("name")
        if not name:
            continue
        lat = elem.get("lat") or (elem.get("center") or {}).get("lat")
        lon = elem.get("lon") or (elem.get("center") or {}).get("lon")
        if lat is None or lon is None:
            continue

        city = tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village") or "Odisha"
        district = tags.get("addr:district") or tags.get("addr:state_district") or city
        address_parts = [
            tags.get("addr:street", ""),
            tags.get("addr:suburb", ""),
            city,
            tags.get("addr:postcode", ""),
        ]
        address = ", ".join(p for p in address_parts if p) or f"{city}, Odisha"
        phone = tags.get("phone") or tags.get("contact:phone") or "112"
        is_24x7 = "24/7" in tags.get("opening_hours", "") or tags.get("emergency", "") == "yes"

        records.append(
            {
                "name": name.strip(),
                "district": district.strip(),
                "city": city.strip(),
                "address": address,
                "lat": float(lat),
                "lon": float(lon),
                "emergency_phone": phone,
                "ambulance_phone": "108",
                "hospital_type": "osm_hospital",
                "is_24x7": is_24x7,
                "capabilities": _infer_capabilities(tags),
                "data_source": "openstreetmap_overpass",
                "verified_note": "Imported from OpenStreetMap; verify ER capabilities locally.",
            }
        )

    return upsert_hospitals(records, db_path=db_path)


if __name__ == "__main__":
    count = fetch_and_import()
    print(f"Imported/updated {count} Odisha hospital records into {DEFAULT_DB_PATH}")
