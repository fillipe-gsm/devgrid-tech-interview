# H3 spatial features

This isolated Python project adds H3 cell identifiers to the completed-trip data. It does not modify the tidying or association-analysis projects.

## Input

`input/completed_trips_tidy.csv` is a copy of `../data_analysis/part1_completed_trips/input/completed_trips_tidy.csv`.

## Setup and execution

From the project root:

```bash
uv sync --project spatial_features
uv run --project spatial_features python spatial_features/add_h3_cells.py
```

Dependencies are declared in `pyproject.toml` and locked in `uv.lock`. The cell-generation script uses the H3 v4 `latlng_to_cell` API. Folium provides interactive Leaflet maps.

The default is **resolution 7**, whose average hexagon area is approximately 5.16 km². This is a reasonable urban-aggregation starting point, but cell size alone does not guarantee adequate sample sizes.

To generate sensitivity datasets at other resolutions:

```bash
uv run --project spatial_features python spatial_features/add_h3_cells.py --resolution 6
uv run --project spatial_features python spatial_features/add_h3_cells.py --resolution 8
```

Each resolution writes distinct files and leaves the input unchanged.

## Outputs at resolution 7

- `output/completed_trips_h3_res7.csv`: every input column plus `pickup_h3_res7` and `dropoff_h3_res7`, preserving row order.
- `output/h3_res7_cell_counts.csv`: trip counts and shares by pickup/dropoff cell.
- `output/h3_res7_occupancy_audit.csv`: cell counts and sparsity summaries for each location type.

The audit highlights cells containing fewer than five trips. This is a diagnostic threshold, not an automatic rule for deletion or pooling.

H3 cells are spatial bins, not necessarily meaningful neighbourhoods. Use them first for maps and descriptive aggregation. Avoid treating every sparse cell as an independent categorical level in another association test. If resolution 7 is too sparse, resolution 6 may provide more stable summaries; resolution 8 provides finer geography but greater sparsity.

## Interactive coordinate and H3 maps

After generating the enriched data, create maps for resolutions 6, 7, and 8:

```bash
uv run --project spatial_features python spatial_features/plot_h3_maps.py
```

Or map selected resolutions:

```bash
uv run --project spatial_features python spatial_features/plot_h3_maps.py --resolutions 7
```

The script writes `output/h3_res6_map.html`, `output/h3_res7_map.html`, and `output/h3_res8_map.html` by default. Open these files in a web browser. Internet access is needed for the map tiles and browser-hosted Leaflet/Folium/MapLibre assets.

The basemap uses **OpenFreeMap's Positron vector style** rather than the public OpenStreetMap raster tile servers. A pinned MapLibre GL 5.24.1 client and MapLibre GL Leaflet 0.1.4 adapter keep the existing Folium layers and controls. The required OpenFreeMap/OpenMapTiles/OpenStreetMap attribution is displayed explicitly.

### Serve the maps locally

Serving the HTML over localhost is recommended because opening a `file://` URL can prevent some browser vector-tile resources from loading. From the project root, run:

```bash
python -m http.server 8765 --directory spatial_features/output
```

Then open, for example:

```text
http://localhost:8765/h3_res7_map.html
```

Stop the server with Ctrl-C when finished. The resolution-7 map has been rendered successfully in headless Chromium through this local-server setup, including the full basemap and H3 polygons.

Each map provides switchable layers for:

- pickup cells in blue, coloured by trip count;
- dropoff cells in orange, coloured by trip count;
- pickup coordinates as blue circle markers;
- dropoff coordinates as orange circle markers.

Pickup cells are shown initially; the other layers are hidden to reduce clutter. To show both coordinate layers when the map opens, add `--show-points` to the mapping command. Points are added directly to their toggleable groups and rendered on Leaflet's canvas, avoiding the previous nested marker-cluster/group behaviour.

Cell popups show the cell ID, trip count, and trip share. Coordinate popups show trip details and the corresponding H3 cell. Colour scales are capped at the 95th percentile of cell counts to prevent a few busy cells from dominating the colours; popups always report the actual count.

The H3 inspection maps are for geographic and data-quality inspection. Their cell colours represent **trip counts**, not revenue or fare efficiency.

## Dropoff-cell fare-per-mile map

To map revenue efficiency without trip-level points, run:

```bash
uv run --project spatial_features python spatial_features/plot_fare_maps.py
```

This writes `output/dropoff_h3_res6_fare_per_mile_map.html`. Each resolution-6 dropoff cell is coloured by its **median `fare_per_passenger_mile`**. Popups show the number of eligible finished trips, median, mean, and interquartile range. Cells with fewer than five eligible trips are faded and have dashed borders; they remain visible but should not support strong conclusions. The colour scale is capped at the 5th and 95th percentiles of cell medians, while popups report exact values.

Serve it with the same local-server command above and open:

```text
http://localhost:8765/dropoff_h3_res6_fare_per_mile_map.html
```

The map uses medians to reduce sensitivity to extreme short-trip ratios. Spatial differences remain unadjusted for distance, category, time, and driver mix.

## OSRM route example map

To create the presentation example comparing a road route with its straight-line distance, run:

```bash
uv run --project spatial_features python spatial_features/plot_osrm_route_example.py
```

The script uses finished trip `15160037` by default and queries the local OSRM service with `overview=full` and GeoJSON geometries. This presentation-only use of route geometry is separate from `distance_estimation/`, whose production cache remains distance-only. The script writes `output/osrm_route_example_map.html` and `output/osrm_route_example_metadata.json`. Serve `output/` locally and screenshot the HTML at a 1600×900 viewport to obtain the slide PNG.

## Part 2 request-funnel H3 features

All requests, including unsuccessful ones, use a separate input snapshot: `input/request_outcomes_tidy_with_distances.csv`.

Generate resolution-6 cells with:

```bash
uv run --project spatial_features python spatial_features/add_request_h3_cells.py
```

This writes `output/request_outcomes_h3_res6.csv` and `output/request_h3_res6_occupancy_audit.csv`. There are 82 pickup and 137 dropoff cells. At least 30 requests are present in 30 pickup and 37 dropoff cells, covering 93.1% and 91.7% of requests respectively.

The R script `../data_analysis/part2_request_outcomes/07_spatial_request_funnel.R` calculates response, acceptance, and completion rates with stage-eligible denominators, Wilson intervals, and a primary reliability threshold of 30 eligible requests. Its wide output is copied to `input/request_h3_cell_funnel_rates_wide.csv` for mapping.

Create the interactive map with:

```bash
uv run --project spatial_features python spatial_features/plot_request_funnel_maps.py
```

Then serve the output:

```bash
python -m http.server 8765 --directory spatial_features/output
```

Open:

```text
http://localhost:8765/request_funnel_h3_res6_map.html
```

The map provides pickup/dropoff layers for response, acceptance among responders, and completion among accepted requests. Pickup-cell acceptance is shown initially. Cells below 30 stage-eligible requests are faded and dashed. Popups retain exact request/status counts and all three conditional rates.

H3 IDs are nominal spatial bins. These maps are descriptive and unadjusted for category, time, driver, and trip mix. Sparse or extreme cells should not support causal zone claims. `output/request_funnel_h3_res6_preview.png` is a headless-browser preview of the initial layer.
