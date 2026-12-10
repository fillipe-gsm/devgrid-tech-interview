"""Domain objects and the deadhead-free simulation fare model."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

EARTH_RADIUS_MILES = 3958.7613


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance, used only to rank dispatch candidates."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(min(1.0, math.sqrt(a)))


@dataclass(frozen=True)
class Coordinate:
    lat: float
    lon: float


@dataclass(frozen=True)
class FarePrediction:
    raw_fare_gbp: float
    fare_gbp: float
    was_floored: bool


class FareModel:
    """Apply the exported R linear model; deadhead is deliberately absent."""

    def __init__(self, path: str | Path):
        with Path(path).open(encoding="utf-8") as handle:
            self.spec = json.load(handle)
        if self.spec.get("includes_deadhead") is not False:
            raise ValueError("Simulation requires a fare model without deadhead.")
        self.coefficients = self.spec["coefficients"]
        self.category_levels = set(self.spec["category_levels"])
        self.hour_levels = set(self.spec["hour_levels"])
        self.rare_level = self.spec["rare_level"]

    def _category(self, category: str) -> str:
        return category if category in self.category_levels else self.rare_level

    def _hour(self, hour: int) -> str:
        value = str(int(hour))
        return value if value in self.hour_levels else self.rare_level

    def predict(
        self,
        category: str,
        trip_hour: int,
        passenger_distance_miles: float,
        passenger_duration_min: float,
    ) -> FarePrediction:
        category = self._category(category)
        hour = self._hour(trip_hour)
        fare = (
            self.coefficients["(Intercept)"]
            + self.coefficients["distance_in_miles"] * passenger_distance_miles
            + self.coefficients["passenger_trip_duration_min"]
            * passenger_duration_min
            + self.coefficients.get(f"category_group{category}", 0.0)
            + self.coefficients.get(f"trip_hour_group{hour}", 0.0)
        )
        floor = float(self.spec.get("prediction_floor_gbp", 0.0))
        return FarePrediction(
            raw_fare_gbp=fare,
            fare_gbp=max(floor, fare),
            was_floored=fare < floor,
        )
