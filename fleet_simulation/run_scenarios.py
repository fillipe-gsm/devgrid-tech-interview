#!/usr/bin/env python
"""Run a factorial SimPy experiment over dispatch, fleet size, and retries."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from dataclasses import asdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from models import FareModel
from routing import RouteCache
from simulation import BehaviorConfig, FleetSimulation, SimulationConfig

METRICS = [
    "completion_rate",
    "revenue_per_fleet_online_hour_gbp",
    "revenue_per_engaged_hour_gbp",
    "revenue_per_passenger_mile_gbp",
    "revenue_per_total_traveled_mile_gbp",
    "passenger_time_share_of_engaged_time",
    "total_fare_gbp",
    "attempts_per_request",
    "mean_deadhead_min",
    "mean_dispatch_to_pickup_min",
    "vehicle_utilization",
    "stale_requests",
    "route_failures",
]


def sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


SLIDE_PLOT_METRICS = {
    "total_fare_gbp": "total_fare",
    "revenue_per_engaged_hour_gbp": "fare_per_engaged_hour",
    "completion_rate": "request_completion_rate",
}


def write_slide_plot_data(summary: pd.DataFrame, output_dir: Path) -> None:
    """Write wide scenario-mean CSVs for native pgfplots slide figures."""
    plot_dir = Path(output_dir) / "plot_data"
    plot_dir.mkdir(parents=True, exist_ok=True)
    means = summary.loc[summary["statistic"] == "mean"]
    for metric, stem in SLIDE_PLOT_METRICS.items():
        for policy in ["random", "nearest_first"]:
            subset = means.loc[means["dispatch_policy"] == policy]
            wide = (
                subset.pivot(
                    index="fleet_size",
                    columns="max_order_attempts",
                    values=metric,
                )
                .reset_index()
                .rename(
                    columns={
                        1: "attempts_1",
                        3: "attempts_3",
                        5: "attempts_5",
                    }
                )
                .sort_values("fleet_size")
            )
            wide.to_csv(plot_dir / f"{stem}_{policy}.csv", index=False)


def plot_scenarios(runs: pd.DataFrame, output_dir: Path) -> None:
    grouped = runs.groupby(
        ["dispatch_policy", "fleet_size", "max_order_attempts"], as_index=False
    )[METRICS].mean()
    for metric, ylabel, filename in [
        (
            "revenue_per_fleet_online_hour_gbp",
            "Fare per fleet-online hour (£)",
            "revenue_per_fleet_online_hour.png",
        ),
        ("completion_rate", "Completed requests / all requests", "request_completion_rate.png"),
        ("total_fare_gbp", "Total simulated fare (£)", "total_fare.png"),
        ("vehicle_utilization", "Vehicle utilization", "vehicle_utilization.png"),
        ("mean_deadhead_min", "Mean deadhead per finished trip (min)", "mean_deadhead_time.png"),
    ]:
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
        for axis, policy in zip(axes, ["random", "nearest_first"], strict=True):
            subset = grouped[grouped["dispatch_policy"] == policy]
            for attempts, values in subset.groupby("max_order_attempts"):
                axis.plot(
                    values["fleet_size"],
                    values[metric],
                    marker="o",
                    label=f"max attempts = {attempts}",
                )
            axis.set_title(policy)
            axis.set_xlabel("Active driver–vehicle units")
            axis.grid(alpha=0.25)
            axis.legend(fontsize=8)
        axes[0].set_ylabel(ylabel)
        fig.suptitle(f"{ylabel}: scenario means")
        fig.tight_layout()
        fig.savefig(output_dir / filename, dpi=160)
        plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="fleet_simulation/input/requests.csv")
    parser.add_argument("--fare-model", default="fleet_simulation/input/fare_model.json")
    parser.add_argument("--cache", default="fleet_simulation/cache/osrm_routes.csv")
    parser.add_argument("--output-dir", default="fleet_simulation/output")
    parser.add_argument("--osrm-url", default="http://localhost:5000")
    parser.add_argument("--fleet-sizes", type=int, nargs="+", default=[20, 30, 42, 60])
    parser.add_argument("--max-attempts", type=int, nargs="+", default=[1, 3, 5])
    parser.add_argument(
        "--policies", nargs="+", choices=["random", "nearest_first"],
        default=["random", "nearest_first"],
    )
    parser.add_argument("--replications", type=int, default=5)
    parser.add_argument("--seed", type=int, default=20260817)
    parser.add_argument("--max-rider-wait-min", type=float, default=30.0)
    parser.add_argument("--response-timeout-min", type=float, default=2.0)
    parser.add_argument("--rejection-delay-min", type=float, default=0.1)
    parser.add_argument("--post-acceptance-failure-delay-min", type=float, default=5.0)
    parser.add_argument("--travel-time-multiplier", type=float, default=1.0)
    parser.add_argument("--max-requests", type=int, default=0, help="0 means all requests")
    parser.add_argument("--save-details", action="store_true")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    requests = pd.read_csv(args.input)
    requests["dispatched_datetime"] = pd.to_datetime(
        requests["dispatched_datetime"], format="mixed", utc=True
    ).dt.tz_convert(None)
    if args.max_requests > 0:
        requests = requests.sort_values("dispatched_datetime").head(args.max_requests).copy()
    fare_model = FareModel(args.fare_model)
    routes = RouteCache(args.cache, args.osrm_url)
    behavior = BehaviorConfig(
        response_timeout_min=args.response_timeout_min,
        rejection_delay_min=args.rejection_delay_min,
        post_acceptance_failure_delay_min=args.post_acceptance_failure_delay_min,
    )

    run_rows = []
    detail_frames = []
    total = (
        len(args.policies) * len(args.fleet_sizes) * len(args.max_attempts) * args.replications
    )
    run_number = 0
    for policy in args.policies:
        for fleet_size in args.fleet_sizes:
            for max_attempts in args.max_attempts:
                for replication in range(args.replications):
                    run_number += 1
                    seed = args.seed + replication
                    config = SimulationConfig(
                        fleet_size=fleet_size,
                        dispatch_policy=policy,
                        max_order_attempts=max_attempts,
                        seed=seed,
                        max_rider_wait_min=args.max_rider_wait_min,
                        travel_time_multiplier=args.travel_time_multiplier,
                    )
                    simulation = FleetSimulation(requests, fare_model, routes, config, behavior)
                    metrics, details = simulation.run()
                    routes.save()
                    row = {
                        "dispatch_policy": policy,
                        "fleet_size": fleet_size,
                        "max_order_attempts": max_attempts,
                        "replication": replication,
                        "seed": seed,
                        **metrics,
                    }
                    run_rows.append(row)
                    if args.save_details:
                        details.insert(0, "seed", seed)
                        details.insert(0, "replication", replication)
                        details.insert(0, "max_order_attempts", max_attempts)
                        details.insert(0, "fleet_size", fleet_size)
                        details.insert(0, "dispatch_policy", policy)
                        detail_frames.append(details)
                    print(
                        f"[{run_number}/{total}] {policy}, fleet={fleet_size}, "
                        f"attempts={max_attempts}, rep={replication}: "
                        f"finished={metrics['finished_requests']:,}, "
                        f"£/online h={metrics['revenue_per_fleet_online_hour_gbp']:.2f}",
                        flush=True,
                    )

    runs = pd.DataFrame(run_rows)
    runs.to_csv(output_dir / "simulation_run_metrics.csv", index=False)

    if {"random", "nearest_first"}.issubset(set(runs["dispatch_policy"])):
        pairing_keys = ["fleet_size", "max_order_attempts", "replication", "seed"]
        random_runs = runs[runs["dispatch_policy"] == "random"]
        nearest_runs = runs[runs["dispatch_policy"] == "nearest_first"]
        paired = random_runs.merge(
            nearest_runs,
            on=pairing_keys,
            suffixes=("_random", "_nearest_first"),
            validate="one_to_one",
        )
        paired["total_fare_difference_gbp"] = (
            paired["total_fare_gbp_random"] - paired["total_fare_gbp_nearest_first"]
        )
        paired["total_fare_percent_difference"] = (
            100
            * (
                paired["total_fare_gbp_random"]
                / paired["total_fare_gbp_nearest_first"]
                - 1
            )
        )
        paired["random_total_fare_higher"] = paired["total_fare_difference_gbp"] > 0
        paired.to_csv(output_dir / "simulation_policy_comparisons.csv", index=False)
        comparison_summary = (
            paired.groupby(["fleet_size", "max_order_attempts"])
            .agg(
                paired_runs=("total_fare_difference_gbp", "size"),
                mean_total_fare_random_gbp=("total_fare_gbp_random", "mean"),
                mean_total_fare_nearest_first_gbp=(
                    "total_fare_gbp_nearest_first", "mean"
                ),
                mean_difference_gbp=("total_fare_difference_gbp", "mean"),
                mean_percent_difference=("total_fare_percent_difference", "mean"),
                random_higher_share=("random_total_fare_higher", "mean"),
            )
            .reset_index()
        )
        comparison_summary.to_csv(
            output_dir / "simulation_policy_comparison_summary.csv", index=False
        )

    summary = (
        runs.groupby(["dispatch_policy", "fleet_size", "max_order_attempts"])[METRICS]
        .agg(["mean", "std", lambda x: x.quantile(0.05), lambda x: x.quantile(0.95)])
        .rename(columns={"<lambda_0>": "p05", "<lambda_1>": "p95"})
        .stack(future_stack=True)
        .rename_axis(index={None: "statistic"})
        .reset_index()
    )
    summary.to_csv(output_dir / "simulation_scenario_summary.csv", index=False)
    write_slide_plot_data(summary, output_dir)
    if detail_frames:
        pd.concat(detail_frames, ignore_index=True).to_csv(
            output_dir / "simulation_request_outcomes.csv", index=False
        )
    plot_scenarios(runs, output_dir)

    metadata = {
        "arguments": vars(args),
        "behavior": asdict(behavior),
        "input_sha256": sha256(args.input),
        "fare_model_sha256": sha256(args.fare_model),
        "requests_in_simulation": len(requests),
        "package_versions": {
            package: importlib.metadata.version(package)
            for package in ["simpy", "numpy", "pandas", "requests", "matplotlib"]
        },
        "interpretation": (
            "Assumption-driven scenarios, not causal estimates or fleet forecasts. "
            "All units are online for the full horizon; demand is fixed and exogenous."
        ),
    }
    with (output_dir / "simulation_run_metadata.json").open("w", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2)
    print(f"Wrote {len(runs)} run rows and scenario summaries to {output_dir}")


if __name__ == "__main__":
    main()
