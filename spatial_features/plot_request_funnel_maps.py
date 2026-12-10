#!/usr/bin/env python3
"""Map resolution-6 H3 request-funnel rates with reliability flags."""

from __future__ import annotations

import html
from pathlib import Path

import branca.colormap
import folium
import h3
import pandas as pd
from folium.plugins import Fullscreen, MousePosition

from plot_h3_maps import OpenFreeMapLayer

PROJECT_DIR = Path(__file__).resolve().parent
INPUT_PATH = PROJECT_DIR / "input" / "request_h3_cell_funnel_rates_wide.csv"
OUTPUT_PATH = PROJECT_DIR / "output" / "request_funnel_h3_res6_map.html"
MINIMUM_ELIGIBLE = 30

STAGES = {
    "Driver responded": {
        "eligible": "requests",
        "events": "responders",
        "rate": "response_rate",
    },
    "Accepted among responders": {
        "eligible": "responders",
        "events": "accepted",
        "rate": "acceptance_rate",
    },
    "Finished among accepted": {
        "eligible": "accepted",
        "events": "finished",
        "rate": "completion_rate",
    },
}


def percentage(value: float) -> str:
    return "n/a" if pd.isna(value) else f"{value:.1%}"


def popup_html(row: pd.Series, location: str) -> str:
    cell = row.h3_cell
    fields = [
        ("Location", location.title()),
        ("H3 resolution-6 cell", cell),
        ("Requests", f"{int(row.requests):,}"),
        ("Median street distance", f"{row.median_street_distance_miles:.2f} miles"),
        (
            "Driver response",
            f"{percentage(row.response_rate)} ({int(row.responders):,}/{int(row.requests):,})",
        ),
        (
            "Acceptance among responders",
            f"{percentage(row.acceptance_rate)} ({int(row.accepted):,}/{int(row.responders):,})",
        ),
        (
            "Completion among accepted",
            f"{percentage(row.completion_rate)} ({int(row.finished):,}/{int(row.accepted):,})",
        ),
        ("Driver did not respond", f"{int(row.driver_did_not_respond):,}"),
        ("Driver rejected", f"{int(row.driver_rejected):,}"),
        ("Rider cancelled", f"{int(row.rider_cancelled):,}"),
        ("Driver cancelled", f"{int(row.driver_cancelled):,}"),
        ("Rider did not show", f"{int(row.rider_no_show):,}"),
    ]
    body = "".join(
        "<tr>"
        f"<th style='text-align:left;padding-right:10px'>{html.escape(label)}</th>"
        f"<td>{html.escape(value)}</td>"
        "</tr>"
        for label, value in fields
    )
    reliability = (
        f"Primary reliability threshold: at least {MINIMUM_ELIGIBLE} eligible "
        "requests separately for each stage. Sparse cells are faded/dashed. "
        "Rates are unadjusted and do not control for category, time, or driver mix."
    )
    return (
        f"<div style='min-width:380px'><table>{body}</table>"
        f"<p style='max-width:390px'>{html.escape(reliability)}</p></div>"
    )


def main() -> None:
    cells = pd.read_csv(INPUT_PATH)
    funnel_map = folium.Map(
        location=[51.51, -0.16],
        zoom_start=10,
        min_zoom=7,
        max_zoom=16,
        tiles=None,
        prefer_canvas=True,
    )
    OpenFreeMapLayer().add_to(funnel_map)

    colour_scale = branca.colormap.linear.RdYlGn_09.scale(0, 1)
    colour_scale.caption = (
        "Conditional event rate; sparse cells are faded/dashed "
        f"(stage denominator < {MINIMUM_ELIGIBLE})"
    )
    colour_scale.add_to(funnel_map)

    for location in ["pickup", "dropoff"]:
        location_cells = cells.loc[cells.location.eq(location)]
        for stage, fields in STAGES.items():
            show = location == "pickup" and stage == "Accepted among responders"
            layer = folium.FeatureGroup(
                name=f"{location.title()}: {stage}",
                show=show,
            )
            for row in location_cells.itertuples(index=False):
                eligible = getattr(row, fields["eligible"])
                if eligible == 0:
                    continue
                rate = getattr(row, fields["rate"])
                reliable = eligible >= MINIMUM_ELIGIBLE
                colour = colour_scale(rate)
                boundary = h3.cell_to_boundary(row.h3_cell)
                tooltip = (
                    f"{location.title()} {row.h3_cell} | {stage}: "
                    f"{percentage(rate)} (n={int(eligible):,})"
                )
                folium.Polygon(
                    locations=boundary,
                    color=colour,
                    weight=1.3 if reliable else 0.8,
                    opacity=0.85 if reliable else 0.35,
                    dash_array=None if reliable else "4,4",
                    fill=True,
                    fill_color=colour,
                    fill_opacity=0.62 if reliable else 0.12,
                    tooltip=tooltip,
                    popup=folium.Popup(popup_html(row, location), max_width=460),
                ).add_to(layer)
            layer.add_to(funnel_map)

    Fullscreen().add_to(funnel_map)
    MousePosition().add_to(funnel_map)
    folium.LayerControl(collapsed=False).add_to(funnel_map)
    title = """
    <div style="position:fixed;top:12px;left:55px;z-index:9999;
                background:rgba(255,255,255,.94);padding:10px 14px;
                border:1px solid #bbb;border-radius:4px;max-width:570px">
      <b>Part 2 request funnel by H3 resolution-6 cell</b><br>
      Initial layer: pickup-cell acceptance among responders.
      Use layer control for response/completion and dropoff cells.
      Rates are unadjusted; sparse cells have dashed borders and low opacity.
    </div>
    """
    funnel_map.get_root().html.add_child(folium.Element(title))
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    funnel_map.save(OUTPUT_PATH)
    print(f"Wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
