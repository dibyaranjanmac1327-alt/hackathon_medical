"""Zero-dependency mobile-first offline PWA & API server for Odisha Emergency Finder."""

from __future__ import annotations

import argparse
import json
import mimetypes
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from odisha_emergency.db import (
    DEFAULT_DB_PATH,
    find_nearest_hospitals,
    init_db,
    list_all_hospitals,
    list_locations,
)
from odisha_emergency.seed_data import ODISHA_HELPLINES
from odisha_emergency.triage import evaluate_emergency, list_rules

STATIC_DIR = Path(__file__).resolve().parent / "static"


def _serialize_rule(rule) -> dict[str, Any]:
    return asdict(rule)


def _serialize_match(match) -> dict[str, Any]:
    return {
        "hospital": asdict(match.hospital),
        "distance_km": match.distance_km,
        "matched_capabilities": list(match.matched_capabilities),
        "missing_required": list(match.missing_required),
        "score": match.score,
        "is_exact_match": match.is_exact_match,
    }


def _json_response(payload: Any, status: int = HTTPStatus.OK) -> tuple[int, str, bytes]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return int(status), "application/json; charset=utf-8", body


def _file_response(file_path: Path) -> tuple[int, str, bytes]:
    if not file_path.is_file():
        return int(HTTPStatus.NOT_FOUND), "text/plain; charset=utf-8", b"File not found"
    mime_type, _ = mimetypes.guess_type(str(file_path))
    if file_path.suffix == ".js":
        mime_type = "application/javascript; charset=utf-8"
    elif file_path.suffix == ".json":
        mime_type = "application/manifest+json; charset=utf-8"
    elif file_path.suffix == ".css":
        mime_type = "text/css; charset=utf-8"
    elif file_path.suffix == ".html":
        mime_type = "text/html; charset=utf-8"
    return int(HTTPStatus.OK), mime_type or "application/octet-stream", file_path.read_bytes()


def dispatch_get(
    raw_path: str, db_path: Path | str = DEFAULT_DB_PATH
) -> tuple[int, str, bytes]:
    """Route a GET request without requiring a live socket (testable & pure)."""
    parsed = urlparse(raw_path)
    path = parsed.path
    params = parse_qs(parsed.query)

    if path == "/" or path == "/index.html":
        return _file_response(STATIC_DIR / "index.html")
    if path == "/sw.js":
        return _file_response(STATIC_DIR / "sw.js")
    if path == "/manifest.json":
        return _file_response(STATIC_DIR / "manifest.json")
    if path.startswith("/static/"):
        rel = path[len("/static/") :]
        target = (STATIC_DIR / rel).resolve()
        if STATIC_DIR.resolve() not in target.parents and target != STATIC_DIR.resolve():
            return int(HTTPStatus.FORBIDDEN), "text/plain; charset=utf-8", b"Forbidden"
        return _file_response(target)

    if path == "/api/health":
        return _json_response({"status": "ok", "mode": "offline-ready", "region": "Odisha"})

    if path == "/api/emergencies":
        return _json_response(
            {
                "helplines": list(ODISHA_HELPLINES),
                "rules": [_serialize_rule(r) for r in list_rules()],
            }
        )

    if path == "/api/locations":
        q = params.get("q", [""])[0]
        locs = list_locations(query=q, db_path=db_path)
        return _json_response({"locations": [asdict(loc) for loc in locs]})

    if path == "/api/offline-bundle":
        hospitals = [asdict(h) for h in list_all_hospitals(db_path)]
        locations = [asdict(loc) for loc in list_locations(db_path=db_path)]
        return _json_response(
            {
                "helplines": list(ODISHA_HELPLINES),
                "rules": [_serialize_rule(r) for r in list_rules()],
                "locations": locations,
                "hospitals": hospitals,
            }
        )

    if path == "/api/hospitals/nearest":
        try:
            lat = float(params["lat"][0])
            lon = float(params["lon"][0])
        except (KeyError, ValueError):
            return _json_response(
                {"error": "Valid 'lat' and 'lon' query parameters are required."},
                status=HTTPStatus.BAD_REQUEST,
            )

        code = params.get("code", [""])[0] or None
        query_text = params.get("q", [""])[0] or None
        try:
            limit = int(params.get("limit", ["8"])[0])
        except ValueError:
            limit = 8

        decision = evaluate_emergency(code=code, query=query_text)
        matches = find_nearest_hospitals(
            lat=lat,
            lon=lon,
            rule=decision.matched_rule,
            limit=limit,
            db_path=db_path,
        )
        return _json_response(
            {
                "triage": {
                    "is_acute": decision.is_acute,
                    "message": decision.message,
                    "rule": _serialize_rule(decision.matched_rule)
                    if decision.matched_rule
                    else None,
                },
                "results": [_serialize_match(m) for m in matches],
            }
        )

    return int(HTTPStatus.NOT_FOUND), "text/plain; charset=utf-8", b"Not found"


class EmergencyRequestHandler(BaseHTTPRequestHandler):
    """Serves mobile PWA assets and local offline SQLite API endpoints."""

    db_path: Path = DEFAULT_DB_PATH

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def do_GET(self) -> None:  # noqa: N802
        status, content_type, body = dispatch_get(self.path, db_path=self.db_path)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if content_type.startswith("application/json"):
            self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def create_server(
    host: str = "127.0.0.1",
    port: int = 8080,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> ThreadingHTTPServer:
    """Create configured HTTP server after ensuring SQLite DB is initialized."""
    resolved_db = init_db(db_path)

    class BoundHandler(EmergencyRequestHandler):
        db_path = resolved_db

    return ThreadingHTTPServer((host, port), BoundHandler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Odisha Offline Emergency Hospital Finder (Mobile PWA)")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind (default: 0.0.0.0 for LAN mobile access)")
    parser.add_argument("--port", type=int, default=8080, help="Port to listen on (default: 8080)")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="Path to offline SQLite hospital DB")
    args = parser.parse_args()

    server = create_server(host=args.host, port=args.port, db_path=args.db)
    print(f"Odisha Offline Emergency Finder running on http://{args.host}:{server.server_port}")
    print("Open on your mobile browser to cache the app + hospital DB for offline use.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.server_close()


if __name__ == "__main__":
    main()
