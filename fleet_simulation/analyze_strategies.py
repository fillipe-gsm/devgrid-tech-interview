#!/usr/bin/env python
"""Paired Monte Carlo strategy tests and fleet revenue-per-vehicle plots."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

RESPONSES = {
    "revenue_per_engaged_hour_gbp": "Fare per engaged hour",
    "revenue_per_total_traveled_mile_gbp": "Fare per total traveled mile",
    "passenger_time_share_of_engaged_time": "Passenger-time share of engaged time",
    "total_fare_gbp": "Total fare",
    "total_fare_per_vehicle_gbp": "Total fare per active vehicle",
    "revenue_per_fleet_online_hour_gbp": "Fare per fleet-online hour",
}


def bh_adjust(frame: pd.DataFrame) -> pd.DataFrame:
    """Benjamini-Hochberg adjustment within each pre-specified response."""
    frame = frame.copy()
    frame["p_bh_within_response"] = np.nan
    for response, indices in frame.groupby("response").groups.items():
        p = frame.loc[indices, "p_value"].to_numpy()
        order = np.argsort(p)
        ranked = p[order]
        adjusted = ranked * len(p) / np.arange(1, len(p) + 1)
        adjusted = np.minimum.accumulate(adjusted[::-1])[::-1]
        restored = np.empty_like(adjusted)
        restored[order] = np.minimum(adjusted, 1.0)
        frame.loc[indices, "p_bh_within_response"] = restored
    return frame


def paired_tests(paired: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (fleet, attempts), scenario in paired.groupby(["fleet_size", "max_order_attempts"]):
        for response, label in RESPONSES.items():
            random = scenario[f"{response}_random"].to_numpy()
            nearest = scenario[f"{response}_nearest_first"].to_numpy()
            differences = random - nearest
            n = len(differences)
            mean = differences.mean()
            sd = differences.std(ddof=1)
            se = sd / np.sqrt(n)
            if sd == 0:
                t_statistic = 0.0 if mean == 0 else np.copysign(np.inf, mean)
                p_value = 1.0 if mean == 0 else 0.0
            else:
                t_statistic = mean / se
                p_value = 2 * stats.t.sf(abs(t_statistic), df=n - 1)
            critical = stats.t.ppf(0.975, df=n - 1)
            rows.append(
                {
                    "response": response,
                    "response_label": label,
                    "fleet_size": fleet,
                    "max_order_attempts": attempts,
                    "n_pairs": n,
                    "mean_random": random.mean(),
                    "mean_nearest_first": nearest.mean(),
                    "mean_difference_random_minus_nearest": mean,
                    "mean_percent_difference": 100 * mean / nearest.mean(),
                    "difference_sd": sd,
                    "difference_ci_low": mean - critical * se,
                    "difference_ci_high": mean + critical * se,
                    "paired_cohen_dz": mean / sd if sd > 0 else np.nan,
                    "t_statistic": t_statistic,
                    "df": n - 1,
                    "p_value": p_value,
                }
            )
    result = bh_adjust(pd.DataFrame(rows))
    result["monte_carlo_difference_bh_05"] = result["p_bh_within_response"] < 0.05
    return result.sort_values(["response", "fleet_size", "max_order_attempts"])


def plot_strategy_metric(
    runs: pd.DataFrame,
    metric: str,
    ylabel: str,
    filename: str,
    title: str,
    output_dir: Path,
) -> None:
    grouped = runs.groupby(
        ["dispatch_policy", "fleet_size", "max_order_attempts"], as_index=False
    )[metric].mean()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
    for axis, policy in zip(axes, ["random", "nearest_first"], strict=True):
        subset = grouped[grouped["dispatch_policy"] == policy]
        for attempts, values in subset.groupby("max_order_attempts"):
            axis.plot(
                values["fleet_size"], values[metric],
                marker="o", label=f"max attempts = {attempts}",
            )
        axis.set_title(policy)
        axis.set_xlabel("Active driver–vehicle units")
        axis.grid(alpha=0.25)
        axis.legend(fontsize=8)
    axes[0].set_ylabel(ylabel)
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(output_dir / filename, dpi=160)
    plt.close(fig)


def plot_fare_per_vehicle(paired: pd.DataFrame, output_dir: Path) -> None:
    grouped = paired.groupby(
        ["dispatch_policy", "fleet_size", "max_order_attempts"], as_index=False
    )["total_fare_per_vehicle_gbp"].mean()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
    for axis, policy in zip(axes, ["random", "nearest_first"], strict=True):
        subset = grouped[grouped["dispatch_policy"] == policy]
        for attempts, values in subset.groupby("max_order_attempts"):
            axis.plot(
                values["fleet_size"], values["total_fare_per_vehicle_gbp"],
                marker="o", label=f"max attempts = {attempts}",
            )
        axis.set_title(policy)
        axis.set_xlabel("Active driver–vehicle units")
        axis.grid(alpha=0.25)
        axis.legend(fontsize=8)
    axes[0].set_ylabel("Total fare per active vehicle (£)")
    fig.suptitle("Average fare per active vehicle over the simulation horizon")
    fig.tight_layout()
    fig.savefig(output_dir / "total_fare_per_vehicle.png", dpi=160)
    plt.close(fig)


def plot_marginal_fare(paired: pd.DataFrame, output_dir: Path) -> None:
    grouped = paired.groupby(
        ["dispatch_policy", "fleet_size", "max_order_attempts"], as_index=False
    )["total_fare_gbp"].mean()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
    for axis, policy in zip(axes, ["random", "nearest_first"], strict=True):
        subset = grouped[grouped["dispatch_policy"] == policy]
        for attempts, values in subset.groupby("max_order_attempts"):
            values = values.sort_values("fleet_size")
            fleets = values["fleet_size"].to_numpy()
            fares = values["total_fare_gbp"].to_numpy()
            marginal = np.diff(fares) / np.diff(fleets)
            labels = [f"{left}–{right}" for left, right in zip(fleets[:-1], fleets[1:])]
            axis.plot(labels, marginal, marker="o", label=f"max attempts = {attempts}")
        axis.set_title(policy)
        axis.set_xlabel("Fleet-size interval")
        axis.grid(alpha=0.25)
        axis.legend(fontsize=8)
    axes[0].set_ylabel("Additional total fare per added vehicle (£)")
    fig.suptitle("Marginal fare per additional active vehicle over the horizon")
    fig.tight_layout()
    fig.savefig(output_dir / "marginal_fare_per_additional_vehicle.png", dpi=160)
    plt.close(fig)


def write_test_summary(tests: pd.DataFrame, output_dir: Path) -> None:
    lines = [
        "# Paired strategy statistical tests",
        "",
        "Each test compares random minus nearest-first using the same fleet size, attempt limit, and replication seed. Tests use paired t-tests with five pairs per scenario. Benjamini–Hochberg adjustment is applied separately across the 12 fleet/attempt cells for each pre-specified response.",
        "",
        "These tests quantify Monte Carlo differences under the fixed simulation assumptions, not real-world operational uncertainty. Five pairs give low power and unreliable normality checks. A non-significant result is not evidence of equivalence; an equivalence claim would require a pre-specified practically relevant margin.",
        "",
        "Significant Monte Carlo flags after BH adjustment:",
        "",
        "| Response | Significant cells / 12 |",
        "|---|---:|",
    ]
    for response, label in RESPONSES.items():
        subset = tests[tests["response"] == response]
        lines.append(f"| {label} | {int(subset['monte_carlo_difference_bh_05'].sum())}/12 |")
    lines.extend([
        "",
        "Negative differences favor nearest-first for these higher-is-better responses. The complete estimates, confidence intervals, effect sizes, and adjusted p-values are in `simulation_strategy_statistical_tests.csv`.",
        "",
        "| Response | Fleet | Attempts | Mean difference | 95% CI | Raw p | BH p |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for row in tests.itertuples():
        lines.append(
            f"| {row.response_label} | {row.fleet_size} | {row.max_order_attempts} "
            f"| {row.mean_difference_random_minus_nearest:.3f} "
            f"| [{row.difference_ci_low:.3f}, {row.difference_ci_high:.3f}] "
            f"| {row.p_value:.4g} | {row.p_bh_within_response:.4g} |"
        )
    (output_dir / "simulation_strategy_statistical_tests.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="fleet_simulation/output/simulation_run_metrics.csv")
    parser.add_argument("--output-dir", default="fleet_simulation/output")
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    runs = pd.read_csv(args.input)
    runs["total_fare_per_vehicle_gbp"] = runs["total_fare_gbp"] / runs["fleet_size"]
    if "revenue_per_total_traveled_mile_gbp" not in runs:
        total_miles = runs["total_passenger_miles"] + runs["total_deadhead_miles"]
        runs["revenue_per_total_traveled_mile_gbp"] = runs["total_fare_gbp"] / total_miles
    if "passenger_time_share_of_engaged_time" not in runs:
        runs["passenger_time_share_of_engaged_time"] = (
            runs["total_passenger_hours"] / runs["total_engaged_hours"]
        )
    keys = ["fleet_size", "max_order_attempts", "replication", "seed"]
    paired = runs[runs["dispatch_policy"] == "random"].merge(
        runs[runs["dispatch_policy"] == "nearest_first"],
        on=keys,
        suffixes=("_random", "_nearest_first"),
        validate="one_to_one",
    )
    paired.to_csv(output_dir / "simulation_analysis_paired_runs.csv", index=False)
    tests = paired_tests(paired)
    tests.to_csv(output_dir / "simulation_strategy_statistical_tests.csv", index=False)
    write_test_summary(tests, output_dir)
    plot_fare_per_vehicle(runs, output_dir)
    plot_marginal_fare(runs, output_dir)
    plot_strategy_metric(
        runs,
        "revenue_per_engaged_hour_gbp",
        "Total fare per engaged hour (£)",
        "fare_per_engaged_hour.png",
        "Engaged-hour revenue: scenario means",
        output_dir,
    )
    plot_strategy_metric(
        runs,
        "revenue_per_total_traveled_mile_gbp",
        "Fare per passenger + deadhead mile (£)",
        "fare_per_total_traveled_mile.png",
        "Revenue per total traveled mile: scenario means",
        output_dir,
    )
    plot_strategy_metric(
        runs,
        "passenger_time_share_of_engaged_time",
        "Passenger time / engaged time",
        "passenger_time_share_of_engaged_time.png",
        "Passenger-time share of engaged time: scenario means",
        output_dir,
    )
    print(f"Wrote {len(tests)} paired tests and strategy efficiency figures to {output_dir}")


if __name__ == "__main__":
    main()
