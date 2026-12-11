"""A compact SimPy request-replay and fleet-state simulation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
import simpy

from models import Coordinate, FareModel, haversine_miles
from routing import RouteCache


@dataclass(frozen=True)
class BehaviorConfig:
    response_probability: float = 3206 / 5576
    acceptance_probability_given_response: float = 2182 / 3206
    finished_probability_given_acceptance: float = 1608 / 2182
    response_timeout_min: float = 2.0
    rejection_delay_min: float = 0.1
    post_acceptance_failure_delay_min: float = 5.0


@dataclass(frozen=True)
class SimulationConfig:
    fleet_size: int
    dispatch_policy: str
    max_order_attempts: int
    seed: int
    max_rider_wait_min: float = 30.0
    travel_time_multiplier: float = 1.0


@dataclass
class FleetUnit:
    unit_id: int
    position: Coordinate
    state: str = "free"
    busy_since: float | None = None
    busy_minutes: float = 0.0


class FleetSimulation:
    def __init__(
        self,
        requests: pd.DataFrame,
        fare_model: FareModel,
        routes: RouteCache,
        config: SimulationConfig,
        behavior: BehaviorConfig | None = None,
    ):
        if config.fleet_size < 1 or config.max_order_attempts < 1:
            raise ValueError("fleet_size and max_order_attempts must be positive.")
        if config.dispatch_policy not in {"random", "nearest_first"}:
            raise ValueError("Unknown dispatch policy.")
        self.requests = (
            requests.sort_values("dispatched_datetime").reset_index(drop=True).copy()
        )
        self.requests["dispatched_datetime"] = pd.to_datetime(
            self.requests["dispatched_datetime"], format="mixed", utc=True
        ).dt.tz_convert(None)
        self.fare_model = fare_model
        self.routes = routes
        self.config = config
        self.behavior = behavior or BehaviorConfig()
        self.rng = np.random.default_rng(config.seed)
        self.env = simpy.Environment()
        self.start_datetime = self.requests["dispatched_datetime"].min()
        self.units = self._initial_units()
        self.availability_event = self.env.event()
        self.records: list[dict[str, Any]] = []
        self.initial_cache_misses = routes.misses
        self.initial_cache_failures = routes.failures
        self.acceptance_delays = self._acceptance_delays()
        self.pickup_delays = (
            self.requests["pickup_waiting_duration_min"].dropna().to_numpy()
        )
        if len(self.pickup_delays) == 0:
            self.pickup_delays = np.array([0.0])

    def _acceptance_delays(self) -> np.ndarray:
        accepted = pd.to_datetime(
            self.requests["order_accepted_timestamp"],
            errors="coerce",
            format="mixed",
            utc=True,
        ).dt.tz_convert(None)
        delays = (
            accepted - self.requests["dispatched_datetime"]
        ).dt.total_seconds() / 60
        delays = delays[(delays >= 0) & np.isfinite(delays)].to_numpy()
        return delays if len(delays) else np.array([self.behavior.rejection_delay_min])

    def _initial_units(self) -> list[FleetUnit]:
        coordinates = pd.concat(
            [
                self.requests[["pickup_lat", "pickup_lon"]].rename(
                    columns={"pickup_lat": "lat", "pickup_lon": "lon"}
                ),
                self.requests[["dropoff_lat", "dropoff_lon"]].rename(
                    columns={"dropoff_lat": "lat", "dropoff_lon": "lon"}
                ),
            ]
        ).drop_duplicates()
        positions = [
            Coordinate(float(row.lat), float(row.lon))
            for row in coordinates.itertuples()
        ]
        indices = self.rng.integers(0, len(positions), size=self.config.fleet_size)
        return [
            FleetUnit(index, positions[position])
            for index, position in enumerate(indices)
        ]

    def _release(self, unit: FleetUnit) -> None:
        if unit.busy_since is not None:
            unit.busy_minutes += self.env.now - unit.busy_since
        unit.state = "free"
        unit.busy_since = None
        if not self.availability_event.triggered:
            self.availability_event.succeed()
        self.availability_event = self.env.event()

    def _choose_unit(self, pickup: Coordinate) -> FleetUnit | None:
        free = [unit for unit in self.units if unit.state == "free"]
        if not free:
            return None
        if self.config.dispatch_policy == "random":
            return free[int(self.rng.integers(0, len(free)))]
        return min(
            free,
            key=lambda unit: haversine_miles(
                unit.position.lat, unit.position.lon, pickup.lat, pickup.lon
            ),
        )

    def _post_acceptance_status(self) -> str:
        # Conditional composition among accepted requests in the observed data.
        statuses = np.array(
            ["Finished", "Rider cancelled", "Driver cancelled", "Rider did not show"]
        )
        counts = np.array([1608, 441, 114, 19], dtype=float)
        if self.behavior.finished_probability_given_acceptance == 1:
            return "Finished"
        if self.behavior.finished_probability_given_acceptance == 0:
            counts[0] = 0
        else:
            counts[0] = self.behavior.finished_probability_given_acceptance
            remaining = 1 - counts[0]
            counts[1:] = counts[1:] / counts[1:].sum() * remaining
        probabilities = counts / counts.sum()
        return str(self.rng.choice(statuses, p=probabilities))

    def _request_process(self, row: Any):
        arrival_min = (
            row.dispatched_datetime - self.start_datetime
        ).total_seconds() / 60
        yield self.env.timeout(max(0.0, arrival_min))
        request_start = self.env.now
        pickup = Coordinate(float(row.pickup_lat), float(row.pickup_lon))
        dropoff = Coordinate(float(row.dropoff_lat), float(row.dropoff_lon))
        attempts = 0
        accepted = False
        unit = None
        assigned_unit_id = None
        status = "Unmet"
        deadhead_min = deadhead_miles = passenger_min = passenger_miles = 0.0
        pickup_wait = fare = raw_fare = 0.0
        fare_floored = False
        pickup_time = np.nan

        while attempts < self.config.max_order_attempts:
            elapsed = self.env.now - request_start
            if elapsed >= self.config.max_rider_wait_min - 1e-9:
                status = "Stale"
                break
            unit = self._choose_unit(pickup)
            if unit is None:
                remaining = self.config.max_rider_wait_min - elapsed
                if remaining <= 1e-9:
                    status = "Stale"
                    break
                waiter = self.availability_event
                timeout = self.env.timeout(remaining)
                yield waiter | timeout
                continue

            attempts += 1
            unit.state = "offered"
            unit.busy_since = self.env.now
            responded = self.rng.random() < self.behavior.response_probability
            if not responded:
                yield self.env.timeout(self.behavior.response_timeout_min)
                self._release(unit)
                unit = None
                continue

            accepted = (
                self.rng.random() < self.behavior.acceptance_probability_given_response
            )
            delay = (
                float(self.rng.choice(self.acceptance_delays))
                if accepted
                else self.behavior.rejection_delay_min
            )
            yield self.env.timeout(delay)
            if not accepted:
                self._release(unit)
                unit = None
                continue

            unit.state = "accepted"
            assigned_unit_id = unit.unit_id
            status = self._post_acceptance_status()
            if status != "Finished":
                yield self.env.timeout(self.behavior.post_acceptance_failure_delay_min)
                self._release(unit)
                unit = None
                break

            deadhead = self.routes.get(unit.position, pickup)
            if deadhead.status != "ok":
                status = "Route failure"
                self._release(unit)
                unit = None
                break
            unit.state = "to_pickup"
            deadhead_min = deadhead.duration_min * self.config.travel_time_multiplier
            deadhead_miles = deadhead.distance_miles
            yield self.env.timeout(deadhead_min)
            unit.position = pickup
            pickup_time = self.env.now

            unit.state = "waiting_at_pickup"
            pickup_wait = max(0.0, float(self.rng.choice(self.pickup_delays)))
            yield self.env.timeout(pickup_wait)

            passenger = self.routes.get(pickup, dropoff)
            if passenger.status != "ok":
                status = "Route failure"
                self._release(unit)
                unit = None
                break
            unit.state = "on_trip"
            passenger_min = passenger.duration_min * self.config.travel_time_multiplier
            passenger_miles = passenger.distance_miles
            yield self.env.timeout(passenger_min)
            unit.position = dropoff
            prediction = self.fare_model.predict(
                category=str(row.category),
                trip_hour=int(row.trip_hour),
                passenger_distance_miles=passenger_miles,
                passenger_duration_min=passenger_min,
            )
            fare = prediction.fare_gbp
            raw_fare = prediction.raw_fare_gbp
            fare_floored = prediction.was_floored
            self._release(unit)
            unit = None
            break
        else:
            status = "Unmet - max attempts"

        self.records.append(
            {
                "trip_id": row.trip_id,
                "status": status,
                "attempts": attempts,
                "accepted": accepted,
                "unit_id": assigned_unit_id,
                "request_start_min": request_start,
                "request_end_min": self.env.now,
                "dispatch_to_pickup_min": (
                    pickup_time - request_start if np.isfinite(pickup_time) else np.nan
                ),
                "deadhead_min": deadhead_min,
                "deadhead_miles": deadhead_miles,
                "pickup_wait_min": pickup_wait,
                "passenger_min": passenger_min,
                "passenger_miles": passenger_miles,
                "engaged_min": deadhead_min + pickup_wait + passenger_min,
                "raw_fare_gbp": raw_fare,
                "fare_gbp": fare,
                "fare_floored": fare_floored,
            }
        )

    def run(self) -> tuple[dict[str, float], pd.DataFrame]:
        for row in self.requests.itertuples(index=False):
            self.env.process(self._request_process(row))
        self.env.run()
        details = pd.DataFrame(self.records).sort_values("request_start_min")
        finished = details[details["status"] == "Finished"]
        horizon_min = self.env.now
        total_fare = finished["fare_gbp"].sum()
        engaged_min = finished["engaged_min"].sum()
        passenger_miles = finished["passenger_miles"].sum()
        passenger_min = finished["passenger_min"].sum()
        total_traveled_miles = passenger_miles + finished["deadhead_miles"].sum()
        online_hours = self.config.fleet_size * horizon_min / 60
        metrics = {
            "requests": len(details),
            "finished_requests": len(finished),
            "completion_rate": len(finished) / len(details),
            "stale_requests": int((details["status"] == "Stale").sum()),
            "unmet_max_attempts_requests": int(
                (details["status"] == "Unmet - max attempts").sum()
            ),
            "rider_cancellations": int((details["status"] == "Rider cancelled").sum()),
            "driver_cancellations": int(
                (details["status"] == "Driver cancelled").sum()
            ),
            "rider_no_shows": int((details["status"] == "Rider did not show").sum()),
            "route_failures": int((details["status"] == "Route failure").sum()),
            "attempts": int(details["attempts"].sum()),
            "attempts_per_request": details["attempts"].mean(),
            "total_fare_gbp": total_fare,
            "revenue_per_fleet_online_hour_gbp": total_fare / online_hours,
            "revenue_per_engaged_hour_gbp": (
                total_fare / (engaged_min / 60) if engaged_min > 0 else np.nan
            ),
            "revenue_per_passenger_mile_gbp": (
                total_fare / passenger_miles if passenger_miles > 0 else np.nan
            ),
            "revenue_per_total_traveled_mile_gbp": (
                total_fare / total_traveled_miles if total_traveled_miles > 0 else np.nan
            ),
            "passenger_time_share_of_engaged_time": (
                passenger_min / engaged_min if engaged_min > 0 else np.nan
            ),
            "total_engaged_hours": engaged_min / 60,
            "total_passenger_hours": passenger_min / 60,
            "total_traveled_miles": total_traveled_miles,
            "total_passenger_miles": passenger_miles,
            "mean_deadhead_min": finished["deadhead_min"].mean(),
            "total_deadhead_miles": finished["deadhead_miles"].sum(),
            "mean_dispatch_to_pickup_min": finished["dispatch_to_pickup_min"].mean(),
            "vehicle_utilization": sum(unit.busy_minutes for unit in self.units)
            / (self.config.fleet_size * horizon_min),
            "simulation_horizon_hours": horizon_min / 60,
            "fare_predictions_floored": int(finished["fare_floored"].sum()),
            "osrm_cache_misses": self.routes.misses - self.initial_cache_misses,
            "osrm_route_fetch_failures": self.routes.failures
            - self.initial_cache_failures,
        }
        return metrics, details
