#!/usr/bin/env python3
"""Add resolution-6 H3 cells to every Part 2 request and audit occupancy."""

from __future__ import annotations

import argparse
from pathlib import Path

import h3
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = PROJECT_DIR / "input" / "request_outcomes_tidy_with_distances.csv"
DEFAULT_OUTPUT = PROJECT_DIR / "output"
COORDINATES = ["pickup_lat", "pickup_lon", "dropoff_lat", "dropoff_lon"]


def occupancy(location: str, cells: pd.Series) -> dict[str, float | int | str]:
    counts = cells.value_counts()
    sparse = counts < 5
    return {
        "location": location,
        "requests": int(cells.size),
        "cells": int(counts.size),
        "median_requests_per_cell": float(counts.median()),
        "max_requests_per_cell": int(counts.max()),
        "single_request_cells": int((counts == 1).sum()),
        "cells_with_fewer_than_5_requests": int(sparse.sum()),
        "requests_in_cells_with_fewer_than_5_requests": int(
            counts.loc[sparse].sum()
        ),
        "cells_with_at_least_20_requests": int((counts >= 20).sum()),
        "cells_with_at_least_30_requests": int((counts >= 30).sum()),
        "requests_in_cells_with_at_least_30_requests": int(
            counts.loc[counts >= 30].sum()
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--resolution", type=int, default=6)
    args = parser.parse_args()
    if not 0 <= args.resolution <= 15:
        parser.error("--resolution must be between 0 and 15")

    requests = pd.read_csv(args.input, low_memory=False)
    if requests["trip_id"].duplicated().any():
        raise ValueError("trip_id values must be unique")
    if requests[COORDINATES].isna().any().any():
        raise ValueError("All requests must have complete coordinates")

    pickup_field = f"pickup_h3_res{args.resolution}"
    dropoff_field = f"dropoff_h3_res{args.resolution}"
    requests[pickup_field] = [
        h3.latlng_to_cell(lat, lon, args.resolution)
        for lat, lon in zip(requests.pickup_lat, requests.pickup_lon)
    ]
    requests[dropoff_field] = [
        h3.latlng_to_cell(lat, lon, args.resolution)
        for lat, lon in zip(requests.dropoff_lat, requests.dropoff_lon)
    ]

    args.output_dir.mkdir(parents=True, exist_ok=True)
    output_path = args.output_dir / f"request_outcomes_h3_res{args.resolution}.csv"
    requests.to_csv(output_path, index=False)
    audit = pd.DataFrame(
        [
            occupancy("pickup", requests[pickup_field]),
            occupancy("dropoff", requests[dropoff_field]),
        ]
    )
    audit["share_requests_in_cells_with_at_least_30_requests"] = (
        audit["requests_in_cells_with_at_least_30_requests"] / audit["requests"]
    )
    audit_path = args.output_dir / f"request_h3_res{args.resolution}_occupancy_audit.csv"
    audit.to_csv(audit_path, index=False)

    print(f"Requests: {len(requests):,}")
    print(audit.to_string(index=False))
    print(f"Enriched requests: {output_path}")
    print(f"Occupancy audit: {audit_path}")


if __name__ == "__main__":
    main()
