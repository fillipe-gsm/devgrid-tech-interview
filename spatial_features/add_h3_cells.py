#!/usr/bin/env python3
"""Append H3 pickup/dropoff cells and audit their occupancy.

Run from the project root with:
    uv run --project spatial_features python spatial_features/add_h3_cells.py

Use --resolution 6 or --resolution 8 for a sensitivity dataset. Resolution 7
is the default and does not overwrite outputs from other resolutions.
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path
from statistics import median

import h3

PROJECT_DIR = Path(__file__).resolve().parent
INPUT_PATH = PROJECT_DIR / "input" / "completed_trips_tidy.csv"
OUTPUT_DIR = PROJECT_DIR / "output"
COORDINATE_FIELDS = ("pickup_lat", "pickup_lon", "dropoff_lat", "dropoff_lon")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--resolution",
        type=int,
        default=7,
        choices=range(0, 16),
        metavar="0..15",
        help="H3 resolution (default: 7)",
    )
    return parser.parse_args()


def read_trips() -> tuple[list[dict[str, str]], list[str]]:
    with INPUT_PATH.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None:
            raise ValueError(f"No header found in {INPUT_PATH}")
        missing = set(COORDINATE_FIELDS) - set(reader.fieldnames)
        if missing:
            raise ValueError(f"Missing coordinate columns: {sorted(missing)}")
        return list(reader), list(reader.fieldnames)


def h3_cell(row: dict[str, str], prefix: str, resolution: int) -> str:
    try:
        latitude = float(row[f"{prefix}_lat"])
        longitude = float(row[f"{prefix}_lon"])
    except (TypeError, ValueError) as error:
        raise ValueError(
            f"Invalid {prefix} coordinates for trip_id={row.get('trip_id')!r}: "
            f"{row.get(f'{prefix}_lat')!r}, {row.get(f'{prefix}_lon')!r}"
        ) from error

    return h3.latlng_to_cell(latitude, longitude, resolution)


def write_enriched_trips(
    rows: list[dict[str, str]], fieldnames: list[str], resolution: int
) -> tuple[Path, Counter[str], Counter[str]]:
    pickup_field = f"pickup_h3_res{resolution}"
    dropoff_field = f"dropoff_h3_res{resolution}"
    output_path = OUTPUT_DIR / f"completed_trips_h3_res{resolution}.csv"

    pickup_counts: Counter[str] = Counter()
    dropoff_counts: Counter[str] = Counter()

    with output_path.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(
            destination,
            fieldnames=[*fieldnames, pickup_field, dropoff_field],
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            pickup_cell = h3_cell(row, "pickup", resolution)
            dropoff_cell = h3_cell(row, "dropoff", resolution)
            pickup_counts[pickup_cell] += 1
            dropoff_counts[dropoff_cell] += 1
            writer.writerow(
                row
                | {
                    pickup_field: pickup_cell,
                    dropoff_field: dropoff_cell,
                }
            )

    return output_path, pickup_counts, dropoff_counts


def write_cell_counts(
    pickup_counts: Counter[str], dropoff_counts: Counter[str], resolution: int
) -> Path:
    output_path = OUTPUT_DIR / f"h3_res{resolution}_cell_counts.csv"
    with output_path.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(
            destination,
            fieldnames=["location", "h3_cell", "n_trips", "share_of_trips"],
            lineterminator="\n",
        )
        writer.writeheader()
        for location, counts in (
            ("pickup", pickup_counts),
            ("dropoff", dropoff_counts),
        ):
            total = sum(counts.values())
            for cell, count in sorted(
                counts.items(), key=lambda item: (-item[1], item[0])
            ):
                writer.writerow(
                    {
                        "location": location,
                        "h3_cell": cell,
                        "n_trips": count,
                        "share_of_trips": count / total,
                    }
                )
    return output_path


def occupancy_row(location: str, counts: Counter[str]) -> dict[str, object]:
    frequencies = list(counts.values())
    total = sum(frequencies)
    sparse_cells = {cell for cell, count in counts.items() if count < 5}
    trips_in_sparse_cells = sum(counts[cell] for cell in sparse_cells)

    return {
        "location": location,
        "n_trips": total,
        "n_cells": len(counts),
        "median_trips_per_cell": median(frequencies),
        "max_trips_per_cell": max(frequencies),
        "n_single_trip_cells": sum(count == 1 for count in frequencies),
        "n_cells_with_fewer_than_5_trips": len(sparse_cells),
        "share_cells_with_fewer_than_5_trips": len(sparse_cells) / len(counts),
        "n_trips_in_cells_with_fewer_than_5_trips": trips_in_sparse_cells,
        "share_trips_in_cells_with_fewer_than_5_trips": (
            trips_in_sparse_cells / total
        ),
    }


def write_occupancy_audit(
    pickup_counts: Counter[str], dropoff_counts: Counter[str], resolution: int
) -> tuple[Path, list[dict[str, object]]]:
    output_path = OUTPUT_DIR / f"h3_res{resolution}_occupancy_audit.csv"
    audit_rows = [
        occupancy_row("pickup", pickup_counts),
        occupancy_row("dropoff", dropoff_counts),
    ]
    with output_path.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(
            destination,
            fieldnames=list(audit_rows[0]),
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(audit_rows)
    return output_path, audit_rows


def main() -> None:
    resolution = parse_arguments().resolution
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rows, fieldnames = read_trips()

    enriched_path, pickup_counts, dropoff_counts = write_enriched_trips(
        rows, fieldnames, resolution
    )
    counts_path = write_cell_counts(pickup_counts, dropoff_counts, resolution)
    audit_path, audit_rows = write_occupancy_audit(
        pickup_counts, dropoff_counts, resolution
    )

    print(f"Rows processed: {len(rows)}")
    print(f"H3 resolution: {resolution}")
    for row in audit_rows:
        print(
            f"{row['location'].title()} cells: {row['n_cells']}; "
            f"median trips/cell: {row['median_trips_per_cell']}; "
            f"cells with <5 trips: {row['n_cells_with_fewer_than_5_trips']} "
            f"({row['share_cells_with_fewer_than_5_trips']:.1%}); "
            f"trips in those cells: "
            f"{row['share_trips_in_cells_with_fewer_than_5_trips']:.1%}"
        )
    print(f"Enriched data: {enriched_path}")
    print(f"Cell counts: {counts_path}")
    print(f"Occupancy audit: {audit_path}")


if __name__ == "__main__":
    main()
