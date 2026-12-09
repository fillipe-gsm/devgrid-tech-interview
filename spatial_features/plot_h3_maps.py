#!/usr/bin/env python3
"""Create interactive Folium maps of trip coordinates and H3 cell counts.

Run from the project root with:
    uv run --project spatial_features python spatial_features/plot_h3_maps.py

By default, maps are generated for resolutions 6, 7, and 8. The corresponding
completed_trips_h3_res*.csv files must already exist in spatial_features/output.
"""

from __future__ import annotations

import argparse
import csv
import html
from collections import Counter
from pathlib import Path
from statistics import median

import branca.colormap
import folium
import h3
from branca.element import MacroElement
from folium.elements import JSCSSMixin
from folium.plugins import Fullscreen, MousePosition
from folium.template import Template

PROJECT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = PROJECT_DIR / "output"


class OpenFreeMapLayer(JSCSSMixin, MacroElement):
    """Use OpenFreeMap vector tiles inside a Folium/Leaflet map."""

    default_js = [
        (
            "maplibre_gl_5_24_1",
            "https://unpkg.com/maplibre-gl@5.24.1/dist/maplibre-gl.js",
        ),
        (
            "maplibre_gl_leaflet_0_1_4",
            "https://unpkg.com/@maplibre/maplibre-gl-leaflet@0.1.4/"
            "leaflet-maplibre-gl.js",
        ),
    ]
    default_css = [
        (
            "maplibre_gl_css_5_24_1",
            "https://unpkg.com/maplibre-gl@5.24.1/dist/maplibre-gl.css",
        ),
    ]
    _template = Template(
        """
        {% macro script(this, kwargs) %}
        var {{ this.get_name() }} = MaplibreGLLeaflet.maplibreGL({
            style: {{ this.style_url|tojson }}
        }).addTo({{ this._parent.get_name() }});
        {{ this._parent.get_name() }}.attributionControl.addAttribution(
            {{ this.attribution|tojson }}
        );
        {% endmacro %}
        """
    )

    def __init__(self, style: str = "positron") -> None:
        super().__init__()
        self._name = "OpenFreeMapLayer"
        self.style_url = f"https://tiles.openfreemap.org/styles/{style}"
        self.attribution = (
            '<a href="https://openfreemap.org">OpenFreeMap</a> | '
            '© <a href="https://www.openmaptiles.org/">OpenMapTiles</a> | '
            'Data from <a href="https://www.openstreetmap.org/copyright">'
            "OpenStreetMap</a>"
        )


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--resolutions",
        type=int,
        nargs="+",
        default=[6, 7, 8],
        choices=range(0, 16),
        metavar="0..15",
        help="H3 resolutions to map (default: 6 7 8)",
    )
    parser.add_argument(
        "--show-points",
        action="store_true",
        help="Show pickup and dropoff coordinates when the map opens",
    )
    return parser.parse_args()


def read_enriched_trips(resolution: int) -> tuple[list[dict[str, str]], Path]:
    input_path = OUTPUT_DIR / f"completed_trips_h3_res{resolution}.csv"
    if not input_path.exists():
        raise FileNotFoundError(
            f"Missing {input_path}. Generate it first with: "
            f"uv run --project spatial_features python "
            f"spatial_features/add_h3_cells.py --resolution {resolution}"
        )
    with input_path.open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source)), input_path


def percentile_95(values: list[int]) -> int:
    """Return an upper colour scale value without requiring NumPy."""
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, round(0.95 * (len(ordered) - 1))))
    return max(1, ordered[index])


def add_cell_layer(
    trip_map: folium.Map,
    rows: list[dict[str, str]],
    resolution: int,
    prefix: str,
    colour_scale: branca.colormap.LinearColormap,
    show: bool,
) -> Counter[str]:
    cell_field = f"{prefix}_h3_res{resolution}"
    counts = Counter(row[cell_field] for row in rows)
    upper_scale = percentile_95(list(counts.values()))
    colour_scale = colour_scale.scale(1, upper_scale)
    colour_scale.caption = (
        f"{prefix.title()} trips per H3 cell at resolution {resolution} "
        "(colour scale capped at the 95th percentile)"
    )
    colour_scale.add_to(trip_map)

    layer = folium.FeatureGroup(
        name=f"{prefix.title()} H3 cells (trip counts)",
        show=show,
    )
    total = len(rows)
    for cell, count in counts.items():
        colour = colour_scale(count)
        boundary = h3.cell_to_boundary(cell)
        popup = folium.Popup(
            html.escape(
                f"{prefix.title()} H3 cell: {cell}\n"
                f"Resolution: {resolution}\n"
                f"Trips: {count}\n"
                f"Share of trips: {count / total:.2%}"
            ),
            max_width=350,
        )
        folium.Polygon(
            locations=boundary,
            color=colour,
            weight=1.2,
            opacity=0.8,
            fill=True,
            fill_color=colour,
            fill_opacity=0.5,
            tooltip=f"{prefix.title()} cell: {count} trips",
            popup=popup,
        ).add_to(layer)

    layer.add_to(trip_map)
    return counts


def trip_popup_html(
    row: dict[str, str], prefix: str, resolution: int
) -> str:
    fields = [
        ("Trip ID", row.get("trip_id", "")),
        ("Location", prefix.title()),
        ("Category", row.get("category", "")),
        ("Fare (£)", row.get("trip_price_in_pound", "")),
        ("Distance (miles)", row.get("distance_in_miles", "")),
        ("Latitude", row.get(f"{prefix}_lat", "")),
        ("Longitude", row.get(f"{prefix}_lon", "")),
        (f"H3 resolution {resolution}", row.get(f"{prefix}_h3_res{resolution}", "")),
    ]
    rows = "".join(
        "<tr>"
        f"<th style='text-align:left;padding-right:8px'>{html.escape(label)}</th>"
        f"<td>{html.escape(str(value))}</td>"
        "</tr>"
        for label, value in fields
    )
    return f"<table>{rows}</table>"


def add_point_layer(
    trip_map: folium.Map,
    rows: list[dict[str, str]],
    resolution: int,
    prefix: str,
    colour: str,
    show: bool,
) -> None:
    group = folium.FeatureGroup(name=f"{prefix.title()} coordinates", show=show)

    for row in rows:
        latitude = float(row[f"{prefix}_lat"])
        longitude = float(row[f"{prefix}_lon"])
        folium.CircleMarker(
            location=(latitude, longitude),
            radius=4,
            color=colour,
            weight=1,
            fill=True,
            fill_color=colour,
            fill_opacity=0.75,
            tooltip=f"{prefix.title()}: {row['trip_id']}",
            popup=folium.Popup(
                trip_popup_html(row, prefix, resolution),
                max_width=450,
            ),
        ).add_to(group)

    group.add_to(trip_map)


def create_map(
    rows: list[dict[str, str]], resolution: int, show_points: bool = False
) -> Path:
    all_coordinates = [
        (float(row[f"{prefix}_lat"]), float(row[f"{prefix}_lon"]))
        for row in rows
        for prefix in ("pickup", "dropoff")
    ]
    pickup_coordinates = [
        (float(row["pickup_lat"]), float(row["pickup_lon"])) for row in rows
    ]
    centre = (
        median(point[0] for point in pickup_coordinates),
        median(point[1] for point in pickup_coordinates),
    )

    trip_map = folium.Map(
        location=centre,
        zoom_start=10,
        tiles=False,
        min_zoom=1,
        prefer_canvas=True,
        control_scale=True,
    )
    # OpenFreeMap's style includes the required OpenMapTiles/OSM attribution.
    OpenFreeMapLayer(style="positron").add_to(trip_map)
    trip_map.get_root().html.add_child(folium.Element(
        "<h3 style='margin:12px 16px'>"
        f"Completed trips: coordinates and H3 resolution {resolution}"
        "</h3>"
    ))

    add_cell_layer(
        trip_map,
        rows,
        resolution,
        "pickup",
        branca.colormap.linear.Blues_09,
        show=True,
    )
    add_cell_layer(
        trip_map,
        rows,
        resolution,
        "dropoff",
        branca.colormap.linear.Oranges_09,
        show=False,
    )
    add_point_layer(
        trip_map, rows, resolution, "pickup", "#08519c", show=show_points
    )
    add_point_layer(
        trip_map, rows, resolution, "dropoff", "#d94801", show=show_points
    )

    bounds = [
        [min(point[0] for point in all_coordinates), min(point[1] for point in all_coordinates)],
        [max(point[0] for point in all_coordinates), max(point[1] for point in all_coordinates)],
    ]
    trip_map.fit_bounds(bounds, padding=(15, 15))

    Fullscreen(position="topright").add_to(trip_map)
    MousePosition(
        position="bottomright",
        prefix="Latitude / longitude:",
        separator=", ",
        num_digits=5,
    ).add_to(trip_map)
    folium.LayerControl(collapsed=False).add_to(trip_map)

    output_path = OUTPUT_DIR / f"h3_res{resolution}_map.html"
    trip_map.save(output_path)
    return output_path


def main() -> None:
    arguments = parse_arguments()
    for resolution in arguments.resolutions:
        rows, _ = read_enriched_trips(resolution)
        output_path = create_map(rows, resolution, show_points=arguments.show_points)
        print(f"Resolution {resolution}: {len(rows)} trips mapped to {output_path}")


if __name__ == "__main__":
    main()
