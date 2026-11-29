"""Offline SQLite hospital store, Haversine distance, and capability ranking."""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path

from odisha_emergency.models import Hospital, HospitalMatch, OdishaLocation, TriageRule
from odisha_emergency.seed_data import SEED_HOSPITALS, SEED_LOCATIONS

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "odisha_hospitals.db"

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_KM * c


def _connect(db_path: Path | str) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path | str = DEFAULT_DB_PATH, seed_if_empty: bool = True) -> Path:
    """Create SQLite tables if missing and seed curated Odisha data when empty."""
    path = Path(db_path)
    with _connect(path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS hospitals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                district TEXT NOT NULL,
                city TEXT NOT NULL,
                address TEXT NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                emergency_phone TEXT NOT NULL,
                ambulance_phone TEXT NOT NULL,
                hospital_type TEXT NOT NULL,
                is_24x7 INTEGER NOT NULL DEFAULT 1,
                capabilities_json TEXT NOT NULL,
                data_source TEXT NOT NULL,
                verified_note TEXT NOT NULL DEFAULT '',
                UNIQUE(name, city)
            );

            CREATE TABLE IF NOT EXISTS locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                district TEXT NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                aliases_json TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_hospitals_district ON hospitals(district);
            CREATE INDEX IF NOT EXISTS idx_hospitals_coords ON hospitals(lat, lon);
            """
        )

        if seed_if_empty:
            count = conn.execute("SELECT COUNT(*) FROM hospitals").fetchone()[0]
            if count == 0:
                for item in SEED_HOSPITALS:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO hospitals (
                            name, district, city, address, lat, lon,
                            emergency_phone, ambulance_phone, hospital_type,
                            is_24x7, capabilities_json, data_source, verified_note
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            item["name"],
                            item["district"],
                            item["city"],
                            item["address"],
                            float(item["lat"]),
                            float(item["lon"]),
                            item["emergency_phone"],
                            item["ambulance_phone"],
                            item["hospital_type"],
                            1 if item["is_24x7"] else 0,
                            json.dumps(list(item["capabilities"])),
                            item["data_source"],
                            item.get("verified_note", ""),
                        ),
                    )

            loc_count = conn.execute("SELECT COUNT(*) FROM locations").fetchone()[0]
            if loc_count == 0:
                for loc in SEED_LOCATIONS:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO locations (name, district, lat, lon, aliases_json)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            loc["name"],
                            loc["district"],
                            float(loc["lat"]),
                            float(loc["lon"]),
                            json.dumps(list(loc.get("aliases", ()))),
                        ),
                    )
        conn.commit()
    return path


def _row_to_hospital(row: sqlite3.Row) -> Hospital:
    caps = tuple(json.loads(row["capabilities_json"]))
    return Hospital(
        id=int(row["id"]),
        name=row["name"],
        district=row["district"],
        city=row["city"],
        address=row["address"],
        lat=float(row["lat"]),
        lon=float(row["lon"]),
        emergency_phone=row["emergency_phone"],
        ambulance_phone=row["ambulance_phone"],
        hospital_type=row["hospital_type"],
        is_24x7=bool(row["is_24x7"]),
        capabilities=caps,
        data_source=row["data_source"],
        verified_note=row["verified_note"] or "",
    )


def list_all_hospitals(db_path: Path | str = DEFAULT_DB_PATH) -> list[Hospital]:
    """Load every hospital from the offline SQLite database."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM hospitals ORDER BY district, name").fetchall()
    return [_row_to_hospital(row) for row in rows]


def list_locations(
    query: str | None = None, db_path: Path | str = DEFAULT_DB_PATH
) -> list[OdishaLocation]:
    """Return pre-cached Odisha towns/locations, optionally filtered by query."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM locations ORDER BY name").fetchall()

    results: list[OdishaLocation] = []
    q = (query or "").strip().lower()
    for row in rows:
        aliases = tuple(json.loads(row["aliases_json"]))
        loc = OdishaLocation(
            name=row["name"],
            district=row["district"],
            lat=float(row["lat"]),
            lon=float(row["lon"]),
            aliases=aliases,
        )
        if not q:
            results.append(loc)
            continue
        haystack = " ".join((loc.name, loc.district, *loc.aliases)).lower()
        if q in haystack:
            results.append(loc)
    return results


def upsert_hospitals(
    records: list[dict], db_path: Path | str = DEFAULT_DB_PATH
) -> int:
    """Insert or update hospital records (used by the offline OSM importer)."""
    init_db(db_path)
    changed = 0
    with _connect(db_path) as conn:
        for item in records:
            conn.execute(
                """
                INSERT INTO hospitals (
                    name, district, city, address, lat, lon,
                    emergency_phone, ambulance_phone, hospital_type,
                    is_24x7, capabilities_json, data_source, verified_note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name, city) DO UPDATE SET
                    district = excluded.district,
                    address = excluded.address,
                    lat = excluded.lat,
                    lon = excluded.lon,
                    emergency_phone = excluded.emergency_phone,
                    ambulance_phone = excluded.ambulance_phone,
                    hospital_type = excluded.hospital_type,
                    is_24x7 = excluded.is_24x7,
                    capabilities_json = excluded.capabilities_json,
                    data_source = excluded.data_source,
                    verified_note = excluded.verified_note
                """,
                (
                    item["name"],
                    item.get("district", "Odisha"),
                    item.get("city", "Odisha"),
                    item.get("address", ""),
                    float(item["lat"]),
                    float(item["lon"]),
                    item.get("emergency_phone", "112"),
                    item.get("ambulance_phone", "108"),
                    item.get("hospital_type", "general_hospital"),
                    1 if item.get("is_24x7", True) else 0,
                    json.dumps(list(item.get("capabilities", ("er_24x7",)))),
                    item.get("data_source", "osm_import"),
                    item.get("verified_note", ""),
                ),
            )
            changed += 1
        conn.commit()
    return changed


def find_nearest_hospitals(
    lat: float,
    lon: float,
    rule: TriageRule | None = None,
    limit: int = 8,
    max_distance_km: float | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[HospitalMatch]:
    """Rank nearest hospitals for an acute emergency, keeping 24/7 ER fallbacks visible.

    Scoring balances distance (km) with missing required capabilities so that:
    - Exact capability matches nearby rank at the top.
    - If no specialty center exists within ~40 km (common in rural districts),
      a nearby 24/7 DHH/ER still surfaces right away as a stabilization fallback
      instead of only returning a hospital 250 km away.
    """
    hospitals = list_all_hospitals(db_path)
    required = set(rule.required_capabilities) if rule else {"er_24x7"}
    preferred = set(rule.preferred_capabilities) if rule else set()

    matches: list[HospitalMatch] = []
    for hosp in hospitals:
        dist = round(haversine_km(lat, lon, hosp.lat, hosp.lon), 2)
        if max_distance_km is not None and dist > max_distance_km:
            continue

        cap_set = set(hosp.capabilities)
        matched = tuple(sorted(cap_set & (required | preferred)))
        missing = tuple(sorted(required - cap_set))
        is_exact = len(missing) == 0 and hosp.is_24x7

        # Penalty of 35 km per missing required capability ensures nearby specialty
        # hospitals win in cities while close DHH ERs still appear in rural areas.
        missing_penalty_km = len(missing) * 35.0
        non_24x7_penalty = 0.0 if hosp.is_24x7 else 50.0
        preferred_bonus_km = min(len(cap_set & preferred) * 1.5, 6.0)
        score = dist + missing_penalty_km + non_24x7_penalty - preferred_bonus_km

        matches.append(
            HospitalMatch(
                hospital=hosp,
                distance_km=dist,
                matched_capabilities=matched,
                missing_required=missing,
                score=round(score, 2),
                is_exact_match=is_exact,
            )
        )

    matches.sort(key=lambda m: (m.score, m.distance_km))
    return matches[: max(1, limit)]
