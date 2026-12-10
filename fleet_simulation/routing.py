"""Local OSRM routes with an explicit, reusable duration/distance cache."""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import requests

from models import Coordinate

METERS_PER_MILE = 1609.344
_thread_local = threading.local()


def _session() -> requests.Session:
    if not hasattr(_thread_local, "session"):
        session = requests.Session()
        session.headers.update({"User-Agent": "ride-hailing-fleet-simulation/0.1"})
        _thread_local.session = session
    return _thread_local.session


@dataclass(frozen=True)
class RouteResult:
    status: str
    distance_miles: float | None
    duration_min: float | None
    osrm_code: str = ""
    error_message: str = ""


def route_key(origin: Coordinate, destination: Coordinate) -> tuple[float, float, float, float]:
    return (
        round(origin.lat, 6),
        round(origin.lon, 6),
        round(destination.lat, 6),
        round(destination.lon, 6),
    )


def fetch_route(
    base_url: str,
    origin: Coordinate,
    destination: Coordinate,
    timeout_seconds: float = 30,
    attempts: int = 3,
) -> RouteResult:
    """Fetch street distance and duration without retaining route geometry."""
    coordinates = (
        f"{origin.lon:.6f},{origin.lat:.6f};"
        f"{destination.lon:.6f},{destination.lat:.6f}"
    )
    url = f"{base_url.rstrip('/')}/route/v1/driving/{coordinates}"
    params = {
        "overview": "false",
        "steps": "false",
        "alternatives": "false",
        "generate_hints": "false",
    }
    last_error = ""
    for attempt in range(attempts):
        try:
            response = _session().get(url, params=params, timeout=timeout_seconds)
            if response.status_code == 429 or response.status_code >= 500:
                last_error = f"HTTP {response.status_code}: {response.text[:200]}"
            else:
                payload = response.json()
                code = str(payload.get("code", f"HTTP {response.status_code}"))
                routes = payload.get("routes") or []
                if response.status_code == 200 and code == "Ok" and routes:
                    distance = routes[0].get("distance")
                    duration = routes[0].get("duration")
                    valid = (
                        distance is not None
                        and duration is not None
                        and math.isfinite(distance)
                        and math.isfinite(duration)
                        and distance >= 0
                        and duration >= 0
                    )
                    if valid:
                        return RouteResult(
                            status="ok",
                            distance_miles=float(distance) / METERS_PER_MILE,
                            duration_min=float(duration) / 60,
                            osrm_code=code,
                        )
                    return RouteResult(
                        "invalid_response", None, None, code, "Invalid route distance/duration"
                    )
                if code == "NoRoute":
                    return RouteResult(
                        "no_route",
                        None,
                        None,
                        code,
                        str(payload.get("message", ""))[:500],
                    )
                return RouteResult(
                    "osrm_error",
                    None,
                    None,
                    code,
                    str(payload.get("message", response.text))[:500],
                )
        except (requests.RequestException, ValueError) as error:
            last_error = f"{type(error).__name__}: {error}"[:500]
        if attempt + 1 < attempts:
            time.sleep(0.25 * (2**attempt))
    return RouteResult("request_error", None, None, error_message=last_error)


class RouteCache:
    def __init__(self, path: str | Path, base_url: str):
        self.path = Path(path)
        self.base_url = base_url
        self.routes: dict[tuple[float, float, float, float], RouteResult] = {}
        self.misses = 0
        self.failures = 0
        if self.path.exists():
            frame = pd.read_csv(self.path)
            for row in frame.itertuples(index=False):
                key = (row.origin_lat, row.origin_lon, row.destination_lat, row.destination_lon)
                self.routes[key] = RouteResult(
                    status=row.status,
                    distance_miles=(
                        float(row.distance_miles) if pd.notna(row.distance_miles) else None
                    ),
                    duration_min=float(row.duration_min) if pd.notna(row.duration_min) else None,
                    osrm_code="" if pd.isna(row.osrm_code) else str(row.osrm_code),
                    error_message="" if pd.isna(row.error_message) else str(row.error_message),
                )

    def get(self, origin: Coordinate, destination: Coordinate) -> RouteResult:
        key = route_key(origin, destination)
        if origin.lat == destination.lat and origin.lon == destination.lon:
            return RouteResult("ok", 0.0, 0.0, "SamePoint")
        if key not in self.routes:
            self.misses += 1
            result = fetch_route(self.base_url, origin, destination)
            self.routes[key] = result
            if result.status != "ok":
                self.failures += 1
        return self.routes[key]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        rows = []
        for key, result in self.routes.items():
            rows.append(
                {
                    "origin_lat": key[0],
                    "origin_lon": key[1],
                    "destination_lat": key[2],
                    "destination_lon": key[3],
                    "distance_miles": result.distance_miles,
                    "duration_min": result.duration_min,
                    "status": result.status,
                    "osrm_code": result.osrm_code,
                    "error_message": result.error_message,
                }
            )
        columns = [
            "origin_lat", "origin_lon", "destination_lat", "destination_lon",
            "distance_miles", "duration_min", "status", "osrm_code", "error_message",
        ]
        frame = pd.DataFrame(rows, columns=columns)
        if not frame.empty:
            frame = frame.sort_values(
                ["origin_lat", "origin_lon", "destination_lat", "destination_lon"]
            )
        frame.to_csv(self.path, index=False)
