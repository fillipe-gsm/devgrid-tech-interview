from __future__ import annotations

import unittest
from pathlib import Path

import pandas as pd

from models import Coordinate, FareModel, haversine_miles
from routing import RouteResult
from simulation import BehaviorConfig, FleetSimulation, SimulationConfig


class DeterministicRoutes:
    def __init__(self):
        self.misses = 0
        self.failures = 0

    def get(self, origin: Coordinate, destination: Coordinate) -> RouteResult:
        distance = haversine_miles(origin.lat, origin.lon, destination.lat, destination.lon)
        return RouteResult("ok", distance * 1.2, distance * 1.2 / 20 * 60)

    def save(self):
        pass


def request_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "trip_id": ["request-1"],
            "dispatched_datetime": [pd.Timestamp("2026-08-17 06:00:00")],
            "order_accepted_timestamp": [pd.Timestamp("2026-08-17 06:00:06")],
            "pickup_waiting_duration_min": [0.0],
            "category": ["Bolt [Greater London]"],
            "trip_hour": [6],
            "pickup_lat": [51.50],
            "pickup_lon": [-0.10],
            "dropoff_lat": [51.52],
            "dropoff_lon": [-0.12],
        }
    )


def behavior(finished: float = 1.0, acceptance: float = 1.0) -> BehaviorConfig:
    return BehaviorConfig(
        response_probability=1.0,
        acceptance_probability_given_response=acceptance,
        finished_probability_given_acceptance=finished,
        response_timeout_min=0.1,
        rejection_delay_min=0.1,
        post_acceptance_failure_delay_min=5.0,
    )


class SimulationTests(unittest.TestCase):
    def setUp(self):
        self.fare = FareModel(Path(__file__).parent / "input" / "fare_model.json")

    def test_successful_request_finishes_and_frees_vehicle(self):
        simulation = FleetSimulation(
            request_frame(),
            self.fare,
            DeterministicRoutes(),
            SimulationConfig(1, "random", 1, seed=7),
            behavior(),
        )
        metrics, details = simulation.run()
        self.assertEqual(details.iloc[0]["status"], "Finished")
        self.assertEqual(metrics["finished_requests"], 1)
        self.assertGreater(metrics["total_fare_gbp"], 0)
        self.assertEqual(simulation.units[0].state, "free")
        self.assertAlmostEqual(simulation.units[0].position.lat, 51.52)
        self.assertGreater(details.iloc[0]["engaged_min"], 0)
        expected_miles = details.iloc[0]["passenger_miles"] + details.iloc[0]["deadhead_miles"]
        self.assertAlmostEqual(metrics["total_traveled_miles"], expected_miles)
        self.assertAlmostEqual(
            metrics["revenue_per_total_traveled_mile_gbp"],
            metrics["total_fare_gbp"] / expected_miles,
        )
        self.assertAlmostEqual(
            metrics["passenger_time_share_of_engaged_time"],
            details.iloc[0]["passenger_min"] / details.iloc[0]["engaged_min"],
        )

    def test_rejections_retry_until_attempt_cap(self):
        simulation = FleetSimulation(
            request_frame(),
            self.fare,
            DeterministicRoutes(),
            SimulationConfig(1, "random", 2, seed=7),
            behavior(acceptance=0.0),
        )
        metrics, details = simulation.run()
        self.assertEqual(details.iloc[0]["status"], "Unmet - max attempts")
        self.assertEqual(details.iloc[0]["attempts"], 2)
        self.assertEqual(metrics["finished_requests"], 0)

    def test_post_acceptance_failure_has_no_passenger_fare(self):
        simulation = FleetSimulation(
            request_frame(),
            self.fare,
            DeterministicRoutes(),
            SimulationConfig(1, "random", 1, seed=7),
            behavior(finished=0.0),
        )
        metrics, details = simulation.run()
        self.assertIn(
            details.iloc[0]["status"],
            {"Rider cancelled", "Driver cancelled", "Rider did not show"},
        )
        self.assertEqual(metrics["total_fare_gbp"], 0)
        self.assertEqual(details.iloc[0]["passenger_min"], 0)
        self.assertEqual(simulation.units[0].state, "free")

    def test_nearest_first_uses_haversine_candidate_ranking(self):
        simulation = FleetSimulation(
            request_frame(),
            self.fare,
            DeterministicRoutes(),
            SimulationConfig(2, "nearest_first", 1, seed=7),
            behavior(),
        )
        simulation.units[0].position = Coordinate(51.52, -0.12)
        simulation.units[1].position = Coordinate(51.50, -0.10)
        _, details = simulation.run()
        self.assertEqual(details.iloc[0]["unit_id"], 1)

    def test_wait_deadline_terminates_without_zero_time_loop(self):
        requests = pd.concat([request_frame(), request_frame()], ignore_index=True)
        requests["trip_id"] = ["request-1", "request-2"]
        waiting_behavior = BehaviorConfig(
            response_probability=0.0,
            response_timeout_min=40.0,
            rejection_delay_min=0.1,
            post_acceptance_failure_delay_min=5.0,
        )
        simulation = FleetSimulation(
            requests,
            self.fare,
            DeterministicRoutes(),
            SimulationConfig(1, "random", 1, seed=7, max_rider_wait_min=30.0),
            waiting_behavior,
        )
        _, details = simulation.run()
        self.assertEqual(len(details), 2)
        self.assertEqual(set(details["status"]), {"Stale", "Unmet - max attempts"})

    def test_fare_spec_has_no_deadhead_term(self):
        self.assertFalse(self.fare.spec["includes_deadhead"])
        self.assertFalse(any("deadhead" in term for term in self.fare.coefficients))
        prediction = self.fare.predict("Bolt [Greater London]", 6, 5.0, 15.0)
        expected = (
            self.fare.coefficients["(Intercept)"]
            + self.fare.coefficients["distance_in_miles"] * 5.0
            + self.fare.coefficients["passenger_trip_duration_min"] * 15.0
            + self.fare.coefficients["trip_hour_group6"]
        )
        self.assertAlmostEqual(prediction.raw_fare_gbp, expected, places=10)


if __name__ == "__main__":
    unittest.main()
