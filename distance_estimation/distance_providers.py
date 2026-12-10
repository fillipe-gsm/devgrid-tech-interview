"""Distance providers.

Only the haversine provider is implemented at this stage. A future OSRM provider
can use the same scalar/vector interface and HTTP requests without changing the
request-outcome schema or overwriting the recorded distance field.
"""

from __future__ import annotations

import numpy as np

# IUGG mean Earth radius: 6,371,008.8 metres, converted to statute miles.
EARTH_MEAN_RADIUS_MILES = 3958.761316


def haversine_distance_miles(
    pickup_lat,
    pickup_lon,
    dropoff_lat,
    dropoff_lon,
) -> np.ndarray:
    """Return great-circle distance in miles, or NaN for invalid coordinates.

    Inputs may be scalars or array-like values. Latitude/longitude are in decimal
    degrees. The result is a lower-bound geometric baseline, not road distance.
    """
    lat1 = np.asarray(pickup_lat, dtype=float)
    lon1 = np.asarray(pickup_lon, dtype=float)
    lat2 = np.asarray(dropoff_lat, dtype=float)
    lon2 = np.asarray(dropoff_lon, dtype=float)

    valid = (
        np.isfinite(lat1)
        & np.isfinite(lon1)
        & np.isfinite(lat2)
        & np.isfinite(lon2)
        & (np.abs(lat1) <= 90)
        & (np.abs(lat2) <= 90)
        & (np.abs(lon1) <= 180)
        & (np.abs(lon2) <= 180)
    )

    phi1 = np.radians(lat1)
    phi2 = np.radians(lat2)
    delta_phi = phi2 - phi1
    delta_lambda = np.radians(lon2 - lon1)

    with np.errstate(invalid="ignore"):
        a = (
            np.sin(delta_phi / 2) ** 2
            + np.cos(phi1) * np.cos(phi2) * np.sin(delta_lambda / 2) ** 2
        )
        # Floating-point rounding can put a fractionally outside [0, 1].
        a = np.clip(a, 0, 1)
        central_angle = 2 * np.arctan2(np.sqrt(a), np.sqrt(1 - a))
        distance = EARTH_MEAN_RADIUS_MILES * central_angle

    return np.where(valid, distance, np.nan)
