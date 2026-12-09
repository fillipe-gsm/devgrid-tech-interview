#!/usr/bin/env python3
"""Map median fare per passenger mile by H3 dropoff cell, without trip points.

Run from the project root with:
    uv run --project spatial_features python spatial_features/plot_fare_maps.py
"""

from __future__ import annotations

import argparse
import csv
import html
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

import branca.colormap
import folium
import h3
from folium.plugins import Fullscreen, MousePosition

from plot_h3_maps import OpenFreeMapLayer

PROJECT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = PROJECT_DIR / "output"
RESPONSE_FIELD = "fare_per_passenger_mile"


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--resolution",
        type=int,
        default=6,
        choices=range(0, 16),
        metavar="0..15",
        help="H3 resolution to map (default: 6)",
    )
    return parser.parse_args()


def quantile(values: list[float], probability: float) -> float:
    """Linearly interpolated quantile, equivalent to the usual type-7 rule."""
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + fraction * (ordered[upper] - ordered[lower])


def summarize_cells(resolution: int) -> list[dict[str, object]]:
    input_path = OUTPUT_DIR / f"completed_trips_h3_res{resolution}.csv"
    if not input_path.exists():
        raise FileNotFoundError(
            f"Missing {input_path}. Run add_h3_cells.py for this resolution first."
        )

    cell_values: dict[str, list[float]] = defaultdict(list)
    with input_path.open(newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            value = row.get(RESPONSE_FIELD, "")
            if value == "":
                continue
            cell_values[row[f"dropoff_h3_res{resolution}"]].append(float(value))

    summaries = []
    for cell, values in cell_values.items():
        summaries.append(
            {
                "cell": cell,
                "n": len(values),
                "median": median(values),
                "mean": mean(values),
                "q1": quantile(values, 0.25),
                "q3": quantile(values, 0.75),
            }
        )
    if not summaries:
        raise ValueError("No non-missing fare-per-passenger-mile values found.")
    return summaries


def popup_html(summary: dict[str, object], resolution: int) -> str:
    values = [
        ("Dropoff H3 cell", str(summary["cell"])),
        ("Resolution", str(resolution)),
        ("Eligible finished trips", str(summary["n"])),
        ("Median £/mile", f"{summary['median']:.2f}"),
        ("Mean £/mile", f"{summary['mean']:.2f}"),
        (
            "Interquartile range £/mile",
            f"{summary['q1']:.2f}–{summary['q3']:.2f}",
        ),
        ("Reliability", "Sparse: fewer than 5 trips" if summary["n"] < 5 else "At least 5 trips"),
    ]
    rows = "".join(
        "<tr>"
        f"<th style='text-align:left;padding-right:8px'>{html.escape(label)}</th>"
        f"<td>{html.escape(value)}</td>"
        "</tr>"
        for label, value in values
    )
    return f"<table>{rows}</table>"


def create_fare_map(resolution: int) -> Path:
    summaries = summarize_cells(resolution)
    medians = [float(summary["median"]) for summary in summaries]
    lower = quantile(medians, 0.05)
    upper = quantile(medians, 0.95)
    colours = branca.colormap.linear.YlGnBu_09.scale(lower, upper)
    colours.caption = (
        f"Median fare per passenger mile (£/mile), dropoff H3 resolution {resolution}; "
        "colour scale capped at the 5th–95th percentiles of cell medians"
    )

    first_boundary = h3.cell_to_boundary(str(summaries[0]["cell"]))
    centre = (
        mean(point[0] for point in first_boundary),
        mean(point[1] for point in first_boundary),
    )
    fare_map = folium.Map(
        location=centre,
        zoom_start=10,
        tiles=False,
        min_zoom=1,
        prefer_canvas=True,
        control_scale=True,
    )
    OpenFreeMapLayer(style="positron").add_to(fare_map)
    colours.add_to(fare_map)
    fare_map.get_root().html.add_child(folium.Element(
        "<h3 style='margin:12px 16px'>"
        f"Median fare per passenger mile by dropoff H3 cell (resolution {resolution})"
        "</h3>"
    ))

    layer = folium.FeatureGroup(name="Dropoff cells: median £/mile", show=True)
    all_boundaries = []
    for summary in summaries:
        cell = str(summary["cell"])
        boundary = h3.cell_to_boundary(cell)
        all_boundaries.extend(boundary)
        sparse = summary["n"] < 5
        colour = colours(float(summary["median"]))
        folium.Polygon(
            locations=boundary,
            color=colour,
            weight=1.2,
            opacity=0.65 if sparse else 0.9,
            dash_array="4,4" if sparse else None,
            fill=True,
            fill_color=colour,
            fill_opacity=0.2 if sparse else 0.68,
            tooltip=(
                f"£{summary['median']:.2f}/mile; "
                f"n = {summary['n']}{' (sparse)' if sparse else ''}"
            ),
            popup=folium.Popup(
                popup_html(summary, resolution),
                max_width=400,
            ),
        ).add_to(layer)
    layer.add_to(fare_map)

    fare_map.fit_bounds(
        [
            [min(point[0] for point in all_boundaries), min(point[1] for point in all_boundaries)],
            [max(point[0] for point in all_boundaries), max(point[1] for point in all_boundaries)],
        ],
        padding=(15, 15),
    )
    Fullscreen(position="topright").add_to(fare_map)
    MousePosition(
        position="bottomright",
        prefix="Latitude / longitude:",
        separator=", ",
        num_digits=5,
    ).add_to(fare_map)
    folium.LayerControl(collapsed=False).add_to(fare_map)

    fare_map.get_root().html.add_child(folium.Element(
        "<div style='position:fixed;bottom:24px;left:12px;z-index:9999;"
        "background:rgba(255,255,255,0.9);padding:6px;max-width:520px'>"
        "Cells with fewer than five eligible trips are faded with dashed borders. "
        "No trip-level points are shown.</div>"
    ))

    output_path = OUTPUT_DIR / f"dropoff_h3_res{resolution}_fare_per_mile_map.html"
    fare_map.save(output_path)
    return output_path


def main() -> None:
    resolution = parse_arguments().resolution
    output_path = create_fare_map(resolution)
    print(f"Fare map written to {output_path}")


if __name__ == "__main__":
    main()
