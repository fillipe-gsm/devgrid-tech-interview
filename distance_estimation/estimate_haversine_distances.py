#!/usr/bin/env python3
"""Add haversine distance to every request and validate it on finished trips."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from distance_providers import haversine_distance_miles

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = PROJECT_DIR / "input" / "request_outcomes_tidy.csv"
DEFAULT_OUTPUT = PROJECT_DIR / "output"

COORDINATE_COLUMNS = ["pickup_lat", "pickup_lon", "dropoff_lat", "dropoff_lon"]
REQUIRED_COLUMNS = [
    "trip_id",
    "status",
    "category",
    "distance_in_miles",
    *COORDINATE_COLUMNS,
]


def safe_pearson(x: pd.Series, y: pd.Series) -> float:
    eligible = x.notna() & y.notna()
    x = x[eligible]
    y = y[eligible]
    if len(x) < 2 or x.nunique() < 2 or y.nunique() < 2:
        return np.nan
    return float(stats.pearsonr(x, y).statistic)


def safe_spearman(x: pd.Series, y: pd.Series) -> float:
    eligible = x.notna() & y.notna()
    x = x[eligible]
    y = y[eligible]
    if len(x) < 2 or x.nunique() < 2 or y.nunique() < 2:
        return np.nan
    return float(stats.spearmanr(x, y).statistic)


def summarize_comparison(frame: pd.DataFrame) -> dict[str, float | int]:
    """Errors are recorded minus haversine, so positive bias means longer road distance."""
    recorded = frame["distance_in_miles"]
    straight = frame["haversine_distance_miles"]
    error = frame["distance_error_miles"]
    absolute_error = frame["distance_abs_error_miles"]
    positive_straight = straight > 0
    ratio = frame.loc[positive_straight, "distance_ratio_recorded_to_haversine"]
    at_least_one_mile = straight >= 1
    ratio_at_least_one_mile = frame.loc[
        at_least_one_mile, "distance_ratio_recorded_to_haversine"
    ]

    return {
        "n": len(frame),
        "pearson_recorded_vs_haversine": safe_pearson(recorded, straight),
        "spearman_recorded_vs_haversine": safe_spearman(recorded, straight),
        "pearson_log1p_distances": safe_pearson(
            np.log1p(recorded), np.log1p(straight)
        ),
        "mean_recorded_miles": recorded.mean(),
        "mean_haversine_miles": straight.mean(),
        "median_recorded_miles": recorded.median(),
        "median_haversine_miles": straight.median(),
        "mean_error_miles": error.mean(),
        "median_error_miles": error.median(),
        "mae_miles": absolute_error.mean(),
        "median_absolute_error_miles": absolute_error.median(),
        "rmse_miles": np.sqrt(np.mean(np.square(error))),
        "share_absolute_error_within_0_5_mile": (absolute_error <= 0.5).mean(),
        "share_absolute_error_within_1_mile": (absolute_error <= 1).mean(),
        "share_recorded_shorter_than_haversine": (error < 0).mean(),
        "n_positive_haversine_for_ratio": int(positive_straight.sum()),
        "median_recorded_to_haversine_ratio": ratio.median(),
        "q25_recorded_to_haversine_ratio": ratio.quantile(0.25),
        "q75_recorded_to_haversine_ratio": ratio.quantile(0.75),
        "n_haversine_at_least_1_mile": int(at_least_one_mile.sum()),
        "median_ratio_haversine_at_least_1_mile": ratio_at_least_one_mile.median(),
    }


def make_overall_metrics(validation: pd.DataFrame) -> pd.DataFrame:
    summary = summarize_comparison(validation)
    recorded = validation["distance_in_miles"]
    straight = validation["haversine_distance_miles"]
    regression = stats.linregress(straight, recorded)
    total_variation = np.sum(np.square(recorded - recorded.mean()))
    residual_variation = np.sum(np.square(recorded - straight))
    identity_r_squared = 1 - residual_variation / total_variation

    definitions = {
        "n": "Finished trips with nonmissing recorded and haversine distances",
        "pearson_recorded_vs_haversine": "Linear correlation on original miles",
        "spearman_recorded_vs_haversine": "Rank-based monotonic correlation",
        "pearson_log1p_distances": "Linear correlation after log(1 + miles)",
        "mean_recorded_miles": "Mean recorded finished-trip distance",
        "mean_haversine_miles": "Mean straight-line distance",
        "median_recorded_miles": "Median recorded finished-trip distance",
        "median_haversine_miles": "Median straight-line distance",
        "mean_error_miles": "Mean signed error: recorded minus haversine",
        "median_error_miles": "Median signed error: recorded minus haversine",
        "mae_miles": "Mean absolute error in miles",
        "median_absolute_error_miles": "Median absolute error in miles",
        "rmse_miles": "Root mean squared error in miles",
        "share_absolute_error_within_0_5_mile": "Absolute error <= 0.5 mile",
        "share_absolute_error_within_1_mile": "Absolute error <= 1 mile",
        "share_recorded_shorter_than_haversine": "Recorded distance below geometric baseline",
        "n_positive_haversine_for_ratio": "Trips eligible for distance ratio",
        "median_recorded_to_haversine_ratio": "Median recorded/haversine ratio where haversine > 0",
        "q25_recorded_to_haversine_ratio": "25th percentile of recorded/haversine ratio",
        "q75_recorded_to_haversine_ratio": "75th percentile of recorded/haversine ratio",
        "n_haversine_at_least_1_mile": "Trips with haversine distance >= 1 mile",
        "median_ratio_haversine_at_least_1_mile": "Median ratio excluding very short geometric distances",
        "identity_r_squared": "1 - SSE/SST using haversine directly as prediction, not fitted R-squared",
        "regression_intercept_miles": "OLS recorded = intercept + slope * haversine",
        "regression_slope": "OLS slope for recorded against haversine",
    }
    summary["identity_r_squared"] = identity_r_squared
    summary["regression_intercept_miles"] = regression.intercept
    summary["regression_slope"] = regression.slope

    return pd.DataFrame(
        {
            "metric": list(summary),
            "value": [summary[key] for key in summary],
            "definition": [definitions[key] for key in summary],
        }
    )


def grouped_validation(validation: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    distance_band = pd.cut(
        validation["haversine_distance_miles"],
        bins=[-np.finfo(float).eps, 0.5, 1, 2, 5, 10, 20, np.inf],
        labels=["0–0.5", "0.5–1", "1–2", "2–5", "5–10", "10–20", ">20"],
        include_lowest=True,
    )
    for group, frame in validation.groupby(distance_band, observed=True):
        rows.append(
            {"group_type": "haversine_distance_band_miles", "group": str(group), **summarize_comparison(frame)}
        )

    for group, frame in validation.groupby("category", dropna=False):
        rows.append({"group_type": "category", "group": group, **summarize_comparison(frame)})

    airport = np.where(
        validation["category"].str.contains("Airport|Heathrow", case=False, na=False),
        "Airport/Heathrow category",
        "Other category",
    )
    for group, frame in validation.groupby(airport):
        rows.append(
            {"group_type": "airport_group", "group": group, **summarize_comparison(frame)}
        )

    return pd.DataFrame(rows).sort_values(["group_type", "group"], ignore_index=True)


def save_figures(validation: pd.DataFrame, output_dir: Path) -> None:
    figure_dir = output_dir / "figures"
    figure_dir.mkdir(parents=True, exist_ok=True)
    recorded = validation["distance_in_miles"]
    straight = validation["haversine_distance_miles"]
    pearson = safe_pearson(recorded, straight)
    spearman = safe_spearman(recorded, straight)

    fig, ax = plt.subplots(figsize=(10, 7))
    ax.scatter(straight, recorded, s=10, alpha=0.22, color="#24557A", linewidths=0)
    upper = max(recorded.max(), straight.max()) * 1.02
    ax.plot([0, upper], [0, upper], color="#B2182B", linewidth=1.5, label="Identity: recorded = haversine")
    ax.set(xlim=(0, upper), ylim=(0, upper), xlabel="Haversine pickup-to-dropoff distance (miles)", ylabel="Recorded completed-trip distance (miles)")
    ax.set_title("Recorded road distance versus great-circle baseline", fontweight="bold")
    ax.text(
        0.02,
        0.98,
        f"n = {len(validation):,}\nPearson = {pearson:.3f}\nSpearman = {spearman:.3f}",
        transform=ax.transAxes,
        va="top",
        bbox={"boxstyle": "round", "facecolor": "white", "alpha": 0.9, "edgecolor": "lightgrey"},
    )
    ax.legend(loc="lower right")
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(figure_dir / "haversine_vs_recorded_distance.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 7))
    error = validation["distance_error_miles"]
    ax.scatter(straight, error, s=10, alpha=0.22, color="#24557A", linewidths=0)
    ax.axhline(0, color="#B2182B", linewidth=1.4)
    binned = validation.assign(
        distance_band=pd.cut(
            straight,
            bins=[-np.finfo(float).eps, 0.5, 1, 2, 5, 10, 20, np.inf],
            include_lowest=True,
        )
    ).groupby("distance_band", observed=True).agg(
        median_haversine=("haversine_distance_miles", "median"),
        median_error=("distance_error_miles", "median"),
    )
    ax.plot(
        binned["median_haversine"],
        binned["median_error"],
        color="#E69F00",
        marker="o",
        linewidth=2,
        label="Median error within distance band",
    )
    ax.set(
        xlabel="Haversine pickup-to-dropoff distance (miles)",
        ylabel="Recorded minus haversine distance (miles)",
        title="Distance discrepancy by straight-line trip length",
    )
    ax.set_title(ax.get_title(), fontweight="bold")
    ax.grid(alpha=0.2)
    ax.legend()
    fig.tight_layout()
    fig.savefig(figure_dir / "haversine_error_by_distance.png", dpi=180)
    plt.close(fig)


def write_summary(
    requests: pd.DataFrame,
    validation: pd.DataFrame,
    metrics: pd.DataFrame,
    output_dir: Path,
) -> None:
    values = metrics.set_index("metric")["value"]
    ratio = values["median_recorded_to_haversine_ratio"]
    ratio_one_mile = values["median_ratio_haversine_at_least_1_mile"]
    summary = f"""# Haversine distance validation

## Coverage

- Requests in input: **{len(requests):,}**.
- Requests with a haversine estimate: **{requests['haversine_distance_miles'].notna().sum():,}**.
- Finished trips eligible for comparison: **{len(validation):,}**.
- Finished trips flagged for distance-comparison review: **{int(requests['distance_comparison_review_flag'].sum()):,}**.
- The recorded `distance_in_miles` field was not overwritten or imputed.

## Overall agreement

| Measure | Value |
|---|---:|
| Pearson correlation, original miles | {values['pearson_recorded_vs_haversine']:.3f} |
| Spearman correlation | {values['spearman_recorded_vs_haversine']:.3f} |
| Pearson correlation after log1p | {values['pearson_log1p_distances']:.3f} |
| MAE | {values['mae_miles']:.3f} miles |
| Median absolute error | {values['median_absolute_error_miles']:.3f} miles |
| RMSE | {values['rmse_miles']:.3f} miles |
| Mean signed error, recorded minus haversine | {values['mean_error_miles']:.3f} miles |
| Median recorded/haversine ratio, haversine > 0 | {ratio:.3f} |
| Median ratio, haversine >= 1 mile | {ratio_one_mile:.3f} |
| Absolute error within 1 mile | {100 * values['share_absolute_error_within_1_mile']:.1f}% |
| Recorded distance shorter than haversine | {100 * values['share_recorded_shorter_than_haversine']:.1f}% |

The fitted descriptive line is:

```text
recorded_miles = {values['regression_intercept_miles']:.3f} + {values['regression_slope']:.3f} * haversine_miles
```

This line is a diagnostic, not a calibrated replacement for routing. The identity R-squared ({values['identity_r_squared']:.3f}) evaluates haversine directly as a predictor and is not the square of Pearson correlation.

## Interpretation

Haversine measures geometric pickup-to-dropoff separation, not actual road distance. Correlation alone can look strong because short and airport trips cover a wide range, so absolute error, ratios, short-trip behaviour, and the by-distance/category tables should also be inspected.

Positive errors mean the recorded distance is longer than the geometric baseline. Negative errors can arise from coordinate precision, GPS snapping, rounding, or data semantics; they should be reviewed rather than forced to zero. Ratios near zero straight-line distance are unstable, which is why a separate summary excludes haversine distances below one mile.

The review file identifies coincident/nearly coincident endpoints with recorded distance above two miles, recorded distances more than one mile below haversine, and zero recorded distance with positive geometric separation. These are comparison flags, not automatic proof of bad data. Routing cannot repair an inconsistency between the supplied endpoints and the recorded trip.

Use the grouped validation outputs and largest-discrepancy table to decide whether this baseline is adequate for Part 2 or whether local OSRM routing is justified.
"""
    (output_dir / "haversine_validation_summary.md").write_text(summary, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--provider",
        choices=["haversine"],
        default="haversine",
        help="Distance provider; OSRM can be added later without changing the output contract.",
    )
    args = parser.parse_args()

    requests = pd.read_csv(args.input, low_memory=False)
    missing_columns = set(REQUIRED_COLUMNS) - set(requests.columns)
    if missing_columns:
        raise ValueError(f"Missing required columns: {sorted(missing_columns)}")
    if requests["trip_id"].duplicated().any():
        raise ValueError("Input trip_id values must be unique")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    coordinates = requests[COORDINATE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    coordinate_missing = coordinates.isna().any(axis=1)
    coordinate_out_of_range = (
        coordinates["pickup_lat"].abs().gt(90)
        | coordinates["dropoff_lat"].abs().gt(90)
        | coordinates["pickup_lon"].abs().gt(180)
        | coordinates["dropoff_lon"].abs().gt(180)
    ).fillna(False)

    requests["haversine_distance_miles"] = haversine_distance_miles(
        coordinates["pickup_lat"],
        coordinates["pickup_lon"],
        coordinates["dropoff_lat"],
        coordinates["dropoff_lon"],
    )
    requests["haversine_coordinate_status"] = np.select(
        [coordinate_missing, coordinate_out_of_range],
        ["missing_coordinates", "out_of_range_coordinates"],
        default="estimated",
    )

    recorded = pd.to_numeric(requests["distance_in_miles"], errors="coerce")
    validation_eligible = (
        requests["status"].eq("Finished")
        & recorded.notna()
        & recorded.ge(0)
        & requests["haversine_distance_miles"].notna()
    )
    requests["distance_validation_eligible"] = validation_eligible

    for column in [
        "distance_error_miles",
        "distance_abs_error_miles",
        "distance_ratio_recorded_to_haversine",
    ]:
        requests[column] = np.nan

    requests.loc[validation_eligible, "distance_error_miles"] = (
        recorded[validation_eligible]
        - requests.loc[validation_eligible, "haversine_distance_miles"]
    )
    requests.loc[validation_eligible, "distance_abs_error_miles"] = requests.loc[
        validation_eligible, "distance_error_miles"
    ].abs()
    ratio_eligible = validation_eligible & requests["haversine_distance_miles"].gt(0)
    requests.loc[ratio_eligible, "distance_ratio_recorded_to_haversine"] = (
        recorded[ratio_eligible]
        / requests.loc[ratio_eligible, "haversine_distance_miles"]
    )

    coincident_long_recorded = (
        validation_eligible
        & requests["haversine_distance_miles"].lt(0.1)
        & recorded.gt(2)
    )
    recorded_much_shorter = validation_eligible & requests["distance_error_miles"].lt(-1)
    zero_recorded_separated_endpoints = (
        validation_eligible
        & recorded.eq(0)
        & requests["haversine_distance_miles"].gt(0)
    )
    requests["distance_comparison_review_flag"] = (
        coincident_long_recorded
        | recorded_much_shorter
        | zero_recorded_separated_endpoints
    )
    requests["distance_comparison_review_reason"] = np.select(
        [coincident_long_recorded, recorded_much_shorter, zero_recorded_separated_endpoints],
        [
            "Haversine < 0.1 mile but recorded distance > 2 miles",
            "Recorded distance more than 1 mile below haversine",
            "Zero recorded distance despite separated endpoints",
        ],
        default="",
    )

    validation = requests.loc[validation_eligible].copy()
    metrics = make_overall_metrics(validation)
    groups = grouped_validation(validation)

    review_columns = [
        "trip_id",
        "category",
        "status",
        *COORDINATE_COLUMNS,
        "distance_in_miles",
        "haversine_distance_miles",
        "distance_error_miles",
        "distance_abs_error_miles",
        "distance_ratio_recorded_to_haversine",
    ]
    largest = validation.nlargest(30, "distance_abs_error_miles")[review_columns]
    short = validation.loc[
        (validation["haversine_distance_miles"] < 0.5)
        | (validation["distance_in_miles"] < 0.5)
    ][review_columns].sort_values("haversine_distance_miles")
    anomalies = requests.loc[
        requests["distance_comparison_review_flag"],
        [*review_columns, "distance_comparison_review_reason"],
    ].sort_values("distance_abs_error_miles", ascending=False)

    requests.to_csv(args.output_dir / "request_distances_haversine.csv", index=False)
    metrics.to_csv(args.output_dir / "haversine_validation_metrics.csv", index=False)
    groups.to_csv(args.output_dir / "haversine_validation_by_group.csv", index=False)
    largest.to_csv(args.output_dir / "haversine_largest_discrepancies.csv", index=False)
    short.to_csv(args.output_dir / "haversine_short_trip_review.csv", index=False)
    anomalies.to_csv(args.output_dir / "haversine_anomaly_review.csv", index=False)
    save_figures(validation, args.output_dir)
    write_summary(requests, validation, metrics, args.output_dir)

    print(f"Requests: {len(requests):,}")
    print(f"Haversine estimates: {requests['haversine_distance_miles'].notna().sum():,}")
    print(f"Finished-trip validation rows: {len(validation):,}")
    print(metrics[["metric", "value"]].to_string(index=False))
    print(f"Outputs: {args.output_dir}")


if __name__ == "__main__":
    main()
