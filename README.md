# Odisha Offline Emergency Hospital Finder (Mobile-Oriented)

An **offline-first Python emergency hospital finder** built for **Odisha**, focused exclusively on **immediate acute events** (road accidents, severe trauma, asthma/breathing attacks, chest pain, stroke, snakebite/poisoning, burns, anaphylaxis, and pediatric emergencies)—not chronic or routine care.

## How It Works Offline on Mobile

1. **Zero-Dependency Mobile PWA (`mobile_web.py`)**:
   - Serves a touch-friendly mobile web app backed by a local SQLite hospital database (`data/odisha_hospitals.db`).
   - Registers a Service Worker (`sw.js`) and caches `/api/offline-bundle` into browser storage (`localStorage` + Cache Storage).
   - Once opened on your phone (e.g., over local Wi-Fi or via Termux on Android), **it continues working in Airplane Mode**:
     - Uses the phone's built-in **GPS** offline (`navigator.geolocation`) or an **offline Odisha city/town selector** (25 cities/towns pre-cached).
     - Computes Haversine distances and ranks matching emergency hospitals directly in the browser.
     - Provides 1-tap `tel:` dialing (`108` Ambulance, `112` ERSS, `104` Health Helpline, hospital ER desk) and `geo:` links to offline map apps (like Organic Maps / OsmAnd).

2. **Native Android APK Path (`mobile_kivy.py` + `buildozer.spec`)**:
   - Uses the exact same `odisha_emergency` Python package and SQLite DB with Kivy + Plyer offline GPS.

## Quick Start (Mobile PWA)

```bash
python3 mobile_web.py --host 0.0.0.0 --port 8080
```

Then open `http://<your-computer-ip>:8080` on your phone (or `http://127.0.0.1:8080` locally/on Android Termux) to cache the app and Odisha hospital database for offline use.

## Expanding the Odisha Hospital Database (When Online)

The starter database includes 17 major Odisha medical colleges, tertiary centers, and District Headquarters Hospitals (Bhubaneswar, Cuttack, Puri, Berhampur, Burla, Rourkela, Balasore, Baripada, Koraput, Balangir, Angul, Jharsuguda, Kendrapara).

Before going offline, you can import hundreds more Odisha hospitals from OpenStreetMap into the SQLite DB:

```bash
python3 scripts/import_osm_odisha.py
```

## Building the Android `.apk`

Buildozer compiles Python-for-Android APKs on **Linux** (Ubuntu) or via **Docker** / **GitHub Actions** (not directly on bare macOS without a Linux container).

### Option A: Using Docker on your Mac (recommended locally)

1. Install Docker Desktop on macOS.
2. Run:
   ```bash
   docker build -f Dockerfile.apk -t odisha-er-apk .
   docker run --rm -v "$PWD/bin:/app/bin" odisha-er-apk
   ```
3. Your installable APK will appear in `bin/odishaerfinder-0.1.0-arm64-v8a_armeabi-v7a-debug.apk`.
4. Install it onto your connected Android phone with `adb`:
   ```bash
   adb install bin/*.apk
   ```

### Option B: Free Cloud Build via GitHub Actions

Push this directory to a GitHub repository; `.github/workflows/build-apk.yml` automatically builds the `.apk` on `ubuntu-latest` and lets you download it from the **Actions** tab.

### Option C: Directly on Ubuntu / WSL2 Linux

```bash
pip install buildozer cython==0.29.36
buildozer -v android debug
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## Important Safety Notice

- Offline mode **cannot** show live ER bed availability, doctor duty rosters, or real-time traffic.
- Always dial **108** (Emergency Ambulance) or **112** (Unified Emergency) immediately for life-threatening emergencies.
