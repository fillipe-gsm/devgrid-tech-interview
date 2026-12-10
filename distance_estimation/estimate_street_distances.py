#!/usr/bin/env python3
"""Retrieve OSRM street distance for every request and validate it."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from estimate_haversine_distances import safe_pearson, safe_spearman
from osrm_client import fetch_street_distance

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = PROJECT_DIR / "input" / "request_distances_haversine.csv"
DEFAULT_OUTPUT = PROJECT_DIR / "output"
METERS_TO_MILES = 0.000621371192237334
COORDINATES = ["pickup_lat", "pickup_lon", "dropoff_lat", "dropoff_lon"]
CACHE_COLUMNS = [
    "route_key",
    *COORDINATES,
    "status",
    "street_distance_meters",
    "osrm_code",
    "error_message",
    "pickup_snap_meters",
    "dropoff_snap_meters",
    "retrieved_at_utc",
]


def route_key(row: pd.Series) -> str:
    return (
        f"{row.pickup_lat:.6f},{row.pickup_lon:.6f}>"
        f"{row.dropoff_lat:.6f},{row.dropoff_lon:.6f}"
    )


def load_cache(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    cache = pd.read_csv(path, keep_default_na=False)
    if cache["route_key"].duplicated().any():
        raise ValueError(f"Duplicate route_key values in cache: {path}")
    return {record["route_key"]: record for record in cache.to_dict("records")}


def save_cache(cache: dict[str, dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(cache.values())
    if frame.empty:
        frame = pd.DataFrame(columns=CACHE_COLUMNS)
    else:
        frame = frame[CACHE_COLUMNS].sort_values("route_key")
    temporary = path.with_suffix(".tmp")
    frame.to_csv(temporary, index=False)
    temporary.replace(path)


def retrieve_distances(
    routes: pd.DataFrame,
    cache_path: Path,
    base_url: str,
    workers: int,
    timeout_seconds: float,
    attempts: int,
) -> dict[str, dict]:
    cache = load_cache(cache_path)
    routes = routes.drop_duplicates("route_key")
    # Successful and semantically complete OSRM responses are reusable. Transport
    # failures and malformed responses are retried on a subsequent invocation.
    reusable = {"ok", "no_route", "osrm_error"}
    pending = routes.loc[
        ~routes["route_key"].isin(
            key for key, value in cache.items() if value["status"] in reusable
        )
    ]
    print(f"Unique request routes: {len(routes):,}")
    print(f"Reusable cached routes: {len(routes) - len(pending):,}")
    print(f"Routes to retrieve: {len(pending):,}")
    if pending.empty:
        return cache

    def retrieve(row: pd.Series) -> tuple[str, dict]:
        result = fetch_street_distance(
            base_url=base_url,
            pickup_lat=row.pickup_lat,
            pickup_lon=row.pickup_lon,
            dropoff_lat=row.dropoff_lat,
            dropoff_lon=row.dropoff_lon,
            timeout_seconds=timeout_seconds,
            attempts=attempts,
        )
        record = {
            "route_key": row.route_key,
            **{column: getattr(row, column) for column in COORDINATES},
            "status": result.status,
            "street_distance_meters": result.distance_meters,
            "osrm_code": result.osrm_code,
            "error_message": result.error_message,
            "pickup_snap_meters": result.pickup_snap_meters,
            "dropoff_snap_meters": result.dropoff_snap_meters,
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        return row.route_key, record

    # Fail early with a useful message rather than launching thousands of requests
    # against an unavailable or incorrectly published local server.
    first_key, first_record = retrieve(pending.iloc[0])
    if first_record["status"] == "request_error":
        raise RuntimeError(
            f"OSRM preflight failed: {first_record['error_message']}. "
            "Check that localhost:5000 is published with docker -p 5000:5000."
        )
    cache[first_key] = first_record
    save_cache(cache, cache_path)
    remaining = pending.iloc[1:]
    completed = 1

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(retrieve, row) for _, row in remaining.iterrows()]
        for future in as_completed(futures):
            key, record = future.result()
            cache[key] = record
            completed += 1
            if completed % 100 == 0 or completed == len(pending):
                save_cache(cache, cache_path)
                print(f"Retrieved {completed:,}/{len(pending):,} routes", flush=True)

    return cache


def comparison_row(
    requests: pd.DataFrame,
    provider: str,
    distance_column: str,
    eligible_mask: pd.Series,
) -> tuple[dict, pd.DataFrame]:
    validation = requests.loc[eligible_mask].copy()
    recorded = validation["distance_in_miles"].astype(float)
    estimated = validation[distance_column].astype(float)
    error = recorded - estimated
    absolute_error = error.abs()
    ratio = recorded / estimated.replace(0, np.nan)
    regression = np.polyfit(estimated, recorded, deg=1)
    total_variation = np.sum(np.square(recorded - recorded.mean()))
    identity_r_squared = 1 - np.sum(np.square(error)) / total_variation

    row = {
        "provider": provider,
        "distance_column": distance_column,
        "n": len(validation),
        "pearson_recorded_vs_estimated": safe_pearson(recorded, estimated),
        "spearman_recorded_vs_estimated": safe_spearman(recorded, estimated),
        "pearson_log1p_distances": safe_pearson(np.log1p(recorded), np.log1p(estimated)),
        "mean_recorded_miles": recorded.mean(),
        "mean_estimated_miles": estimated.mean(),
        "median_recorded_miles": recorded.median(),
        "median_estimated_miles": estimated.median(),
        "mean_error_miles": error.mean(),
        "median_error_miles": error.median(),
        "mae_miles": absolute_error.mean(),
        "median_absolute_error_miles": absolute_error.median(),
        "rmse_miles": np.sqrt(np.mean(np.square(error))),
        "share_absolute_error_within_0_5_mile": (absolute_error <= 0.5).mean(),
        "share_absolute_error_within_1_mile": (absolute_error <= 1).mean(),
        "share_recorded_shorter_than_estimated": (error < 0).mean(),
        "median_recorded_to_estimated_ratio": ratio.median(),
        "q25_recorded_to_estimated_ratio": ratio.quantile(0.25),
        "q75_recorded_to_estimated_ratio": ratio.quantile(0.75),
        "median_ratio_estimated_at_least_1_mile": ratio[estimated >= 1].median(),
        "identity_r_squared": identity_r_squared,
        "regression_intercept_miles": regression[1],
        "regression_slope": regression[0],
    }
    validation["validation_error_miles"] = error
    validation["validation_abs_error_miles"] = absolute_error
    validation["validation_ratio_recorded_to_estimated"] = ratio
    return row, validation


def grouped_street_validation(validation: pd.DataFrame) -> pd.DataFrame:
    rows = []
    groupings = []
    bands = pd.cut(
        validation["street_distance_miles"],
        bins=[-np.finfo(float).eps, 0.5, 1, 2, 5, 10, 20, np.inf],
        labels=["0–0.5", "0.5–1", "1–2", "2–5", "5–10", "10–20", ">20"],
        include_lowest=True,
    )
    groupings.append(("street_distance_band_miles", bands))
    groupings.append(("category", validation["category"]))
    groupings.append(
        (
            "airport_group",
            np.where(
                validation["category"].str.contains("Airport|Heathrow", case=False, na=False),
                "Airport/Heathrow category",
                "Other category",
            ),
        )
    )

    for group_type, labels in groupings:
        for group, frame in validation.groupby(labels, observed=True):
            recorded = frame["distance_in_miles"]
            estimated = frame["street_distance_miles"]
            error = frame["validation_error_miles"]
            ratio = frame["validation_ratio_recorded_to_estimated"]
            rows.append(
                {
                    "group_type": group_type,
                    "group": group,
                    "n": len(frame),
                    "pearson": safe_pearson(recorded, estimated),
                    "spearman": safe_spearman(recorded, estimated),
                    "mae_miles": frame["validation_abs_error_miles"].mean(),
                    "rmse_miles": np.sqrt(np.mean(np.square(error))),
                    "median_error_miles": error.median(),
                    "median_recorded_to_street_ratio": ratio.median(),
                    "share_absolute_error_within_1_mile": (
                        frame["validation_abs_error_miles"] <= 1
                    ).mean(),
                }
            )
    return pd.DataFrame(rows).sort_values(["group_type", "group"], ignore_index=True)


def save_provider_figure(
    haversine: pd.DataFrame,
    street: pd.DataFrame,
    comparison: pd.DataFrame,
    output_dir: Path,
) -> None:
    figure_dir = output_dir / "figures"
    figure_dir.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(16, 7), sharex=True, sharey=True)
    frames = [haversine, street]
    columns = ["haversine_distance_miles", "street_distance_miles"]
    titles = ["Haversine", "OSRM street distance"]
    upper = max(
        haversine["distance_in_miles"].max(),
        haversine["haversine_distance_miles"].max(),
        street["street_distance_miles"].max(),
    ) * 1.02

    for ax, frame, column, title, (_, metrics) in zip(
        axes, frames, columns, titles, comparison.iterrows()
    ):
        ax.scatter(
            frame[column],
            frame["distance_in_miles"],
            s=9,
            alpha=0.2,
            color="#24557A",
            linewidths=0,
        )
        ax.plot([0, upper], [0, upper], color="#B2182B", linewidth=1.3)
        ax.set_title(title, fontweight="bold")
        ax.set_xlabel("Estimated distance (miles)")
        ax.text(
            0.03,
            0.97,
            f"n = {len(frame):,}\nPearson = {metrics['pearson_recorded_vs_estimated']:.3f}\n"
            f"Spearman = {metrics['spearman_recorded_vs_estimated']:.3f}\n"
            f"MAE = {metrics['mae_miles']:.2f} miles",
            transform=ax.transAxes,
            va="top",
            bbox={"boxstyle": "round", "facecolor": "white", "alpha": 0.9, "edgecolor": "lightgrey"},
        )
        ax.grid(alpha=0.2)
    axes[0].set_ylabel("Recorded completed-trip distance (miles)")
    axes[0].set_xlim(0, upper)
    axes[0].set_ylim(0, upper)
    fig.suptitle("Recorded distance versus geometric and routed estimates", fontweight="bold")
    fig.tight_layout()
    fig.savefig(figure_dir / "distance_provider_validation_comparison.png", dpi=180)
    plt.close(fig)


def write_summary(
    requests: pd.DataFrame,
    comparison: pd.DataFrame,
    output_dir: Path,
) -> None:
    values = comparison.set_index("provider")
    street = values.loc["osrm_street"]
    haversine = values.loc["haversine"]
    mae_improvement = 100 * (1 - street["mae_miles"] / haversine["mae_miles"])
    status_counts = requests["street_distance_status"].value_counts()
    status_text = "\n".join(f"- {status}: **{count:,}**" for status, count in status_counts.items())
    if int(haversine["n"]) == int(street["n"]):
        comparison_note = "Both providers are evaluated on the same eligible finished trips."
    else:
        comparison_note = "Route availability differs, so this is not a perfectly matched comparison."
    summary = f"""# OSRM street-distance validation

## Coverage

{status_text}

Street distance comes from the local OSRM `route/v1/driving` endpoint. Only route distance is used in the request table; OSRM duration and geometry are not retained. Distances are converted from metres using 1 mile = 1,609.344 metres. Failed routes remain missing and are not silently replaced with haversine.

## Provider comparison on eligible finished trips

| Measure | Haversine | OSRM street |
|---|---:|---:|
| Validation trips | {int(haversine['n']):,} | {int(street['n']):,} |
| Pearson correlation | {haversine['pearson_recorded_vs_estimated']:.3f} | {street['pearson_recorded_vs_estimated']:.3f} |
| Spearman correlation | {haversine['spearman_recorded_vs_estimated']:.3f} | {street['spearman_recorded_vs_estimated']:.3f} |
| MAE, miles | {haversine['mae_miles']:.3f} | {street['mae_miles']:.3f} |
| Median absolute error, miles | {haversine['median_absolute_error_miles']:.3f} | {street['median_absolute_error_miles']:.3f} |
| RMSE, miles | {haversine['rmse_miles']:.3f} | {street['rmse_miles']:.3f} |
| Mean signed error, miles | {haversine['mean_error_miles']:.3f} | {street['mean_error_miles']:.3f} |
| Median recorded/estimated ratio | {haversine['median_recorded_to_estimated_ratio']:.3f} | {street['median_recorded_to_estimated_ratio']:.3f} |
| Absolute error within 1 mile | {100 * haversine['share_absolute_error_within_1_mile']:.1f}% | {100 * street['share_absolute_error_within_1_mile']:.1f}% |
| Identity R-squared | {haversine['identity_r_squared']:.3f} | {street['identity_r_squared']:.3f} |

OSRM MAE is **{mae_improvement:.1f}% lower** than haversine MAE. {comparison_note}

The descriptive OSRM line is:

```text
recorded_miles = {street['regression_intercept_miles']:.3f} + {street['regression_slope']:.3f} * street_miles
```

## Interpretation

A routed estimate can still differ from realized mileage because drivers may take different routes, make detours, or experience GPS/data issues. Conversely, a recorded distance below both geometric and routed estimates is difficult to reconcile with an ordinary driven path and warrants review. Neither explanation is proven by these data.

The anomaly hypotheses are therefore deliberately limited: large positive recorded-minus-geometric errors could reflect longer actual paths or inconsistent location/mileage data; recorded distances below haversine cannot be explained by normal road-network circuity alone. OSRM does not fix inconsistent supplied endpoints.

If OSRM does not provide near-perfect correspondence, that is not grounds for endless tuning. Inspect the errors and anomalies, disclose the approximation, and use street distance as the common dispatch-time proxy in Part 2 if it is fit for that purpose.
"""
    (output_dir / "street_distance_validation_summary.md").write_text(summary, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--cache", type=Path, default=DEFAULT_OUTPUT / "osrm_street_distance_cache.csv")
    parser.add_argument("--base-url", default="http://localhost:5000")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--timeout-seconds", type=float, default=30)
    parser.add_argument("--attempts", type=int, default=3)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be at least 1")

    requests = pd.read_csv(args.input, low_memory=False)
    if requests["trip_id"].duplicated().any():
        raise ValueError("Input trip_id values must be unique")
    routes = requests[[*COORDINATES]].copy()
    routes["route_key"] = requests[COORDINATES].apply(route_key, axis=1)
    cache = retrieve_distances(
        routes=routes,
        cache_path=args.cache,
        base_url=args.base_url,
        workers=args.workers,
        timeout_seconds=args.timeout_seconds,
        attempts=args.attempts,
    )
    cache_frame = pd.DataFrame(cache.values())
    requests["route_key"] = routes["route_key"]
    requests = requests.merge(cache_frame, on="route_key", how="left", validate="many_to_one", suffixes=("", "_cache"))
    requests["street_distance_status"] = requests["status_cache"]
    requests["street_distance_meters"] = pd.to_numeric(requests["street_distance_meters"], errors="coerce")
    requests["street_distance_miles"] = requests["street_distance_meters"] * METERS_TO_MILES

    recorded = pd.to_numeric(requests["distance_in_miles"], errors="coerce")
    original_status = requests["status"]
    street_eligible = (
        original_status.eq("Finished")
        & recorded.notna()
        & recorded.ge(0)
        & requests["street_distance_miles"].notna()
    )
    requests["street_distance_validation_eligible"] = street_eligible
    requests["street_distance_error_miles"] = np.where(
        street_eligible,
        recorded - requests["street_distance_miles"],
        np.nan,
    )
    requests["street_distance_abs_error_miles"] = requests["street_distance_error_miles"].abs()
    ratio_eligible = street_eligible & requests["street_distance_miles"].gt(0)
    requests["street_distance_ratio_recorded_to_street"] = np.where(
        ratio_eligible,
        recorded / requests["street_distance_miles"],
        np.nan,
    )

    haversine_eligible = (
        original_status.eq("Finished")
        & recorded.notna()
        & recorded.ge(0)
        & requests["haversine_distance_miles"].notna()
    )
    haversine_row, haversine_validation = comparison_row(
        requests, "haversine", "haversine_distance_miles", haversine_eligible
    )
    street_row, street_validation = comparison_row(
        requests, "osrm_street", "street_distance_miles", street_eligible
    )
    comparison = pd.DataFrame([haversine_row, street_row])
    groups = grouped_street_validation(street_validation)

    # Keep only the intended request-level OSRM fields, not cache metadata.
    drop_columns = [
        "route_key",
        "status_cache",
        "osrm_code",
        "error_message",
        "pickup_snap_meters",
        "dropoff_snap_meters",
        "retrieved_at_utc",
        *[f"{column}_cache" for column in COORDINATES],
    ]
    requests = requests.drop(columns=[column for column in drop_columns if column in requests])

    args.output_dir.mkdir(parents=True, exist_ok=True)
    requests.to_csv(args.output_dir / "request_street_distances.csv", index=False)
    comparison.to_csv(args.output_dir / "distance_provider_comparison.csv", index=False)
    groups.to_csv(args.output_dir / "street_distance_validation_by_group.csv", index=False)
    requests.loc[~street_eligible & original_status.eq("Finished")].to_csv(
        args.output_dir / "street_distance_failed_finished_trips.csv", index=False
    )
    save_provider_figure(haversine_validation, street_validation, comparison, args.output_dir)
    write_summary(requests, comparison, args.output_dir)

    print(comparison.to_string(index=False))
    print(f"Street-distance status counts:\n{requests['street_distance_status'].value_counts()}")
    print(f"Outputs: {args.output_dir}")


if __name__ == "__main__":
    main()
