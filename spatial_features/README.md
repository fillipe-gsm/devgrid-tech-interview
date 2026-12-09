# H3 spatial features

This isolated Python project adds H3 cell identifiers to the completed-trip data. It does not modify the tidying or association-analysis projects.

## Input

`input/completed_trips_tidy.csv` is a copy of `../data_analysis/input/completed_trips_tidy.csv`.

## Setup and execution

From the project root:

```bash
uv sync --project spatial_features
uv run --project spatial_features python spatial_features/add_h3_cells.py
```

The dependency is declared in `pyproject.toml` and locked in `uv.lock`. The script uses the H3 v4 `latlng_to_cell` API.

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
