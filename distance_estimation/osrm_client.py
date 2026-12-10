"""Minimal local-OSRM client retrieving route distance only."""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass

import requests

_thread_local = threading.local()


@dataclass(frozen=True)
class OSRMDistanceResult:
    status: str
    distance_meters: float | None
    osrm_code: str
    error_message: str = ""
    pickup_snap_meters: float | None = None
    dropoff_snap_meters: float | None = None


def _session() -> requests.Session:
    if not hasattr(_thread_local, "session"):
        session = requests.Session()
        session.headers.update({"User-Agent": "ride-hailing-interview-local-osrm/1.0"})
        _thread_local.session = session
    return _thread_local.session


def fetch_street_distance(
    base_url: str,
    pickup_lat: float,
    pickup_lon: float,
    dropoff_lat: float,
    dropoff_lon: float,
    timeout_seconds: float = 30,
    attempts: int = 3,
) -> OSRMDistanceResult:
    """Fetch driving distance in metres; never request or persist route geometry."""
    coordinates = (
        f"{pickup_lon:.6f},{pickup_lat:.6f};"
        f"{dropoff_lon:.6f},{dropoff_lat:.6f}"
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
                if response.status_code == 200 and code == "Ok":
                    routes = payload.get("routes") or []
                    distance = routes[0].get("distance") if routes else None
                    if distance is None or not math.isfinite(distance) or distance < 0:
                        return OSRMDistanceResult(
                            status="invalid_response",
                            distance_meters=None,
                            osrm_code=code,
                            error_message="Missing or invalid routes[0].distance",
                        )
                    waypoints = payload.get("waypoints") or []
                    snap_distances = [
                        point.get("distance")
                        for point in waypoints
                        if point.get("distance") is not None
                    ]
                    return OSRMDistanceResult(
                        status="ok",
                        distance_meters=float(distance),
                        osrm_code=code,
                        pickup_snap_meters=float(snap_distances[0]) if snap_distances else None,
                        dropoff_snap_meters=float(snap_distances[1]) if len(snap_distances) > 1 else None,
                    )
                if code == "NoRoute":
                    return OSRMDistanceResult(
                        status="no_route",
                        distance_meters=None,
                        osrm_code=code,
                        error_message=str(payload.get("message", ""))[:500],
                    )
                return OSRMDistanceResult(
                    status="osrm_error",
                    distance_meters=None,
                    osrm_code=code,
                    error_message=str(payload.get("message", response.text))[:500],
                )
        except (requests.RequestException, ValueError) as error:
            last_error = f"{type(error).__name__}: {error}"[:500]

        if attempt + 1 < attempts:
            time.sleep(0.25 * (2**attempt))

    return OSRMDistanceResult(
        status="request_error",
        distance_meters=None,
        osrm_code="",
        error_message=last_error,
    )
