#!/usr/bin/env python3
"""Create a presentation map comparing an OSRM road route with its straight line.

The selected finished trip is used only as a visual example of street distance.
Unlike the distance-estimation project, this presentation script intentionally
requests and draws route geometry.

Run from the project root with:

    uv run --project spatial_features python \
        spatial_features/plot_osrm_route_example.py

Serve ``spatial_features/output`` locally and screenshot the HTML at a wide
viewport to obtain a PNG suitable for slides.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import folium
from folium import Element

PROJECT_DIR = Path(__file__).resolve().parent
INPUT_PATH = PROJECT_DIR / "input" / "request_outcomes_tidy_with_distances.csv"
DEFAULT_OUTPUT_PATH = PROJECT_DIR / "output" / "osrm_route_example_map.html"
DEFAULT_METADATA_PATH = PROJECT_DIR / "output" / "osrm_route_example_metadata.json"
DEFAULT_TRIP_ID = "15160037"

ROUTE_COLOUR = "#B2182B"
DIRECT_COLOUR = "#24557A"


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--trip-id",
        default=DEFAULT_TRIP_ID,
        help=f"Finished trip used for the example (default: {DEFAULT_TRIP_ID})",
    )
    parser.add_argument(
        "--osrm-url",
        default=os.environ.get("OSRM_URL", "http://127.0.0.1:5000"),
        help="Base URL of the local OSRM service",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="HTML map output path",
    )
    parser.add_argument(
        "--metadata-output",
        type=Path,
        default=DEFAULT_METADATA_PATH,
        help="JSON metadata output path",
    )
    return parser.parse_args()


def load_trip(trip_id: str) -> dict[str, str]:
    with INPUT_PATH.open(newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            if row.get("trip_id") == trip_id:
                if row.get("status") != "Finished":
                    raise ValueError(f"Trip {trip_id} is not a finished trip.")
                return row
    raise ValueError(f"Trip {trip_id} was not found in {INPUT_PATH}")


def fetch_osrm_route(
    base_url: str, pickup_lat: float, pickup_lon: float, dropoff_lat: float, dropoff_lon: float
) -> dict[str, Any]:
    coordinates = f"{pickup_lon:.6f},{pickup_lat:.6f};{dropoff_lon:.6f},{dropoff_lat:.6f}"
    query = urllib.parse.urlencode(
        {
            "overview": "full",
            "geometries": "geojson",
            "steps": "false",
            "alternatives": "false",
        }
    )
    url = f"{base_url.rstrip('/')}/route/v1/driving/{coordinates}?{query}"
    with urllib.request.urlopen(url, timeout=30) as response:
        payload = json.load(response)

    if payload.get("code") != "Ok" or not payload.get("routes"):
        raise RuntimeError(f"OSRM did not return a route: {payload.get('code')}")
    return payload


def label(location: tuple[float, float], text: str, colour: str) -> folium.Marker:
    html = (
        f'<div style="font:600 13px system-ui,sans-serif;color:{colour};'
        'background:rgba(255,255,255,0.92);border:1.5px solid '
        f'{colour};border-radius:999px;padding:3px 8px;white-space:nowrap;'
        'text-align:center;box-shadow:0 1px 4px rgba(0,0,0,0.25)">'
        f"{text}</div>"
    )
    return folium.Marker(
        location=location,
        icon=folium.DivIcon(
            html=html,
            class_name="",
            icon_size=(92, 28),
            icon_anchor=(46, 42),
        ),
        tooltip=text,
    )


def create_map(
    trip: dict[str, str], osrm_payload: dict[str, Any], output_path: Path
) -> dict[str, Any]:
    pickup_lat = float(trip["pickup_lat"])
    pickup_lon = float(trip["pickup_lon"])
    dropoff_lat = float(trip["dropoff_lat"])
    dropoff_lon = float(trip["dropoff_lon"])
    pickup = (pickup_lat, pickup_lon)
    dropoff = (dropoff_lat, dropoff_lon)

    route = osrm_payload["routes"][0]
    # OSRM GeoJSON coordinates are [longitude, latitude]; Folium uses [lat, lon].
    route_locations = [
        (float(lat), float(lon)) for lon, lat in route["geometry"]["coordinates"]
    ]
    street_miles = float(route["distance"]) / 1609.344
    haversine_miles = float(trip["haversine_distance_miles"])

    route_map = folium.Map(
        location=((pickup_lat + dropoff_lat) / 2, (pickup_lon + dropoff_lon) / 2),
        zoom_start=13,
        tiles=False,
        zoom_control=False,
        prefer_canvas=True,
        control_scale=True,
    )
    folium.TileLayer(
        tiles="https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        attr=(
            '&copy; <a href="https://www.openstreetmap.org/copyright">'
            "OpenStreetMap contributors</a>"
        ),
        name="OpenStreetMap basemap",
        control=False,
    ).add_to(route_map)

    folium.PolyLine(
        locations=[pickup, dropoff],
        color=DIRECT_COLOUR,
        weight=3,
        opacity=0.9,
        dash_array="7,8",
        tooltip=(
            f"Straight-line distance: {haversine_miles:.2f} miles "
            "(haversine)"
        ),
    ).add_to(route_map)

    folium.PolyLine(
        locations=route_locations,
        color="white",
        weight=10,
        opacity=0.95,
    ).add_to(route_map)
    folium.PolyLine(
        locations=route_locations,
        color=ROUTE_COLOUR,
        weight=5.5,
        opacity=1,
        tooltip=f"OSRM street route: {street_miles:.2f} miles",
    ).add_to(route_map)

    for location, name in ((pickup, "Pickup"), (dropoff, "Dropoff")):
        folium.CircleMarker(
            location=location,
            radius=8,
            color="white",
            weight=2.5,
            fill=True,
            fill_color=DIRECT_COLOUR,
            fill_opacity=1,
            tooltip=name,
        ).add_to(route_map)
        label(location, name, DIRECT_COLOUR).add_to(route_map)

    legend = f"""
    <div style="position:fixed;left:18px;bottom:22px;z-index:9999;
                font:600 14px system-ui,sans-serif;color:#24557A;
                background:rgba(255,255,255,0.94);border:1px solid #24557A;
                border-radius:8px;padding:10px 12px;box-shadow:0 2px 8px rgba(0,0,0,0.22)">
      <div><span style="display:inline-block;width:34px;border-top:5px solid {ROUTE_COLOUR};
            vertical-align:middle;margin-right:8px"></span>
            Street route (OSRM): {street_miles:.2f} miles</div>
      <div style="margin-top:6px"><span style="display:inline-block;width:34px;
            border-top:3px dashed {DIRECT_COLOUR};vertical-align:middle;margin-right:8px"></span>
            Straight line (haversine): {haversine_miles:.2f} miles</div>
    </div>
    """
    route_map.get_root().html.add_child(Element(legend))

    latitudes = [point[0] for point in route_locations]
    longitudes = [point[1] for point in route_locations]
    route_map.fit_bounds(
        [[min(latitudes), min(longitudes)], [max(latitudes), max(longitudes)]],
        padding=(45, 45),
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    route_map.save(output_path)

    waypoints = osrm_payload.get("waypoints", [])
    return {
        "trip_id": trip["trip_id"],
        "category": trip.get("category", ""),
        "status": trip.get("status", ""),
        "pickup_lat": pickup_lat,
        "pickup_lon": pickup_lon,
        "dropoff_lat": dropoff_lat,
        "dropoff_lon": dropoff_lon,
        "recorded_distance_miles": float(trip["distance_in_miles"]),
        "haversine_distance_miles": haversine_miles,
        "cached_street_distance_miles": float(trip["street_distance_miles"]),
        "osrm_distance_meters": float(route["distance"]),
        "osrm_street_distance_miles": street_miles,
        "osrm_duration_seconds": float(route["duration"]),
        "route_point_count": len(route_locations),
        "pickup_road_name": waypoints[0].get("name", "") if waypoints else "",
        "dropoff_road_name": waypoints[1].get("name", "") if len(waypoints) > 1 else "",
        "bounds": {
            "min_lat": min(latitudes),
            "max_lat": max(latitudes),
            "min_lon": min(longitudes),
            "max_lon": max(longitudes),
        },
    }


def main() -> None:
    args = parse_arguments()
    trip = load_trip(args.trip_id)
    payload = fetch_osrm_route(
        args.osrm_url,
        float(trip["pickup_lat"]),
        float(trip["pickup_lon"]),
        float(trip["dropoff_lat"]),
        float(trip["dropoff_lon"]),
    )
    metadata = create_map(trip, payload, args.output)

    args.metadata_output.parent.mkdir(parents=True, exist_ok=True)
    args.metadata_output.write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Route map written to {args.output}")
    print(f"Metadata written to {args.metadata_output}")
    print(
        "OSRM street distance: "
        f"{metadata['osrm_street_distance_miles']:.3f} miles; "
        f"haversine: {metadata['haversine_distance_miles']:.3f} miles"
    )


if __name__ == "__main__":
    main()
