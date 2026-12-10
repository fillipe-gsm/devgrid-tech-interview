# Distance estimation for all requests

This independent Part 2 stage adds geometric and OSRM-routed pickup-to-dropoff distances for every request, including requests without realized trip distance. Both providers are validated against recorded distance on finished trips.

## Inputs and non-destructive outputs

- `input/request_outcomes_tidy.csv` is a copied snapshot of `../data_tidying/output/request_outcomes_tidy.csv`.
- `input/request_distances_haversine.csv` is the copied geometric-stage input to OSRM retrieval.
- `geofabrik_data/england-261209.osm.pbf` is the user-supplied England road-network extract.

The original raw and tidy files are not modified. The recorded `distance_in_miles` is retained unchanged. New estimates are named explicitly:

- `haversine_distance_miles`;
- `street_distance_meters` and `street_distance_miles` from local OSRM;
- `haversine_coordinate_status` and `street_distance_status`;
- provider-specific validation eligibility, signed/absolute errors, and recorded/estimated ratios;
- `distance_comparison_review_flag` and reason for the geometric comparison.

No missing recorded distance is filled in. The output is a new request-level feature table, not a claim that unfinished trips were driven.

## Haversine method

Haversine great-circle distance uses the IUGG mean Earth radius of 6,371,008.8 metres (3,958.761316 statute miles). Coordinates are decimal latitude/longitude. Missing or out-of-range coordinates produce `NaN` rather than a fabricated distance.

Haversine measures geometric separation, not road distance. Road networks, one-way streets, river crossings, and routing restrictions normally make actual distance longer. Conversely, recorded values below the geometric baseline can indicate coordinate precision, GPS snapping, rounding, or data-quality issues.

Run from the project root:

```bash
uv run --project distance_estimation \
  python distance_estimation/estimate_haversine_distances.py
```

Run formula tests with:

```bash
uv run --project distance_estimation \
  python -m unittest discover -s distance_estimation -p 'test_*.py'
```

The haversine script contacts no external service.

## Haversine validation results

All **5,576 requests** have valid coordinates and received an estimate. All **1,608 finished trips** have a nonnegative recorded distance and were included in primary validation, including anomalous records.

| Measure | Result |
|---|---:|
| Pearson correlation, original miles | 0.955 |
| Spearman correlation | 0.953 |
| Pearson correlation after log1p | 0.944 |
| MAE | 2.278 miles |
| Median absolute error | 1.380 miles |
| RMSE | 3.831 miles |
| Mean signed error, recorded minus haversine | 2.228 miles |
| Median recorded/haversine ratio, positive haversine | 1.413 |
| Median ratio, haversine at least 1 mile | 1.396 |
| Absolute error within 1 mile | 34.5% |
| Recorded shorter than haversine | 0.5% |

The descriptive regression is `recorded = 0.410 + 1.355 × haversine_miles`. It is not a recommended calibration: a single multiplier would hide variation by trip length and would not repair inconsistent endpoints.

Haversine captures the broad trip-length ordering but underestimates road distance. Agreement is weaker within distance bands, especially short trips. There are **13 comparison-review flags**: six nearly coincident-endpoint trips above two recorded miles (including two exactly coincident pairs), and seven recorded distances more than one mile below haversine. These groups do not overlap. Flags are review signals, not deletion rules.

## Local OSRM street distance

The routed provider uses OSRM **5.26.0**, `/opt/car.lua`, and MLD preprocessing. Exact Docker-image/PBF hashes and query parameters are recorded in `output/osrm_run_metadata.json`.

Start the server from `geofabrik_data/` with the required host-port publication and SELinux volume label:

```fish
docker run -d --name osrm-england \
  -p 5000:5000 \
  -v "$PWD:/data:z" \
  osrm/osrm-backend \
  osrm-routed --algorithm mld /data/england-261209.osrm
```

Then, from the project root:

```bash
uv run --project distance_estimation \
  python distance_estimation/estimate_street_distances.py
```

The client requests `/route/v1/driving/{lon},{lat};{lon},{lat}` with `overview=false`, `steps=false`, and `alternatives=false`. It stores route distance, status, timestamps, and coordinate-snapping diagnostics in a resumable cache. Route duration and geometry are not retained in the request-level table. Eight local workers are used by default; duplicate coordinate pairs are queried once. Transport failures are retried, and cached routes make subsequent runs free of HTTP requests.

### OSRM validation results

All **5,576 requests** returned an OSRM route. There were **5,215 unique coordinate pairs**, and all are cached.

| Measure | Haversine | OSRM street |
|---|---:|---:|
| Finished-trip validation rows | 1,608 | 1,608 |
| Pearson correlation | 0.955 | 0.964 |
| Spearman correlation | 0.953 | 0.961 |
| MAE | 2.278 miles | **0.749 miles** |
| Median absolute error | 1.380 miles | **0.262 miles** |
| RMSE | 3.831 miles | **2.210 miles** |
| Mean signed error | 2.228 miles | **0.485 miles** |
| Median recorded/estimated ratio | 1.413 | **1.037** |
| Absolute error within 1 mile | 34.5% | **83.8%** |
| Identity R-squared | 0.772 | **0.924** |

OSRM reduces MAE by approximately **67%** on the same 1,608 finished trips. Its descriptive regression is `recorded = 0.167 + 1.046 × street_miles`, but no recalibration is needed for the Part 2 proxy.

This is good correspondence, not exact equality. Airport trips retain larger absolute errors because their distances are longer. Very short routed trips remain sensitive to a few substantial anomalies. Within-band correlations are less impressive than the overall values, which is another reason to inspect errors rather than rely on correlation alone.

**Decision:** proceed with `street_distance_miles` as the common dispatch-time distance proxy in Part 2. It represents OSRM's selected route under the car profile, not the exact route shown to the driver or the realized path. Haversine remains available as a fallback/geometric feature; failed OSRM routes would remain missing rather than being silently replaced.

## Interpretation of anomalies

A recorded distance far above the geometric distance could reflect a longer driven path, a detour, or a wrong turn. It could also reflect inconsistent coordinates, route traces, or mileage semantics. The dataset does not establish whether `distance_in_miles` comes from sensors, GPS traces, or another calculation, so these remain hypotheses.

A recorded distance below haversine cannot be explained by ordinary road-network circuity between the same exact endpoints. Possible explanations include coordinate issues, rounding, or different distance semantics, but the data do not identify which applies. A recorded distance modestly below OSRM is less problematic because a driver may take a different valid route; a value below the great-circle lower bound deserves closer review.

## Outputs

### Haversine

- `output/request_distances_haversine.csv`;
- `output/haversine_validation_metrics.csv`;
- `output/haversine_validation_by_group.csv`;
- `output/haversine_largest_discrepancies.csv`;
- `output/haversine_short_trip_review.csv`;
- `output/haversine_anomaly_review.csv`;
- `output/haversine_validation_summary.md`;
- `output/figures/haversine_vs_recorded_distance.png`;
- `output/figures/haversine_error_by_distance.png`.

### OSRM

- `output/request_street_distances.csv`: every request with street metres/miles and validation fields;
- `output/osrm_street_distance_cache.csv`: resumable unique-route results and snapping diagnostics;
- `output/osrm_run_metadata.json`: OSM/OSRM versions, hashes, profile, and query settings;
- `output/distance_provider_comparison.csv`: matched overall provider metrics;
- `output/street_distance_validation_by_group.csv`: street-distance band/category checks;
- `output/street_distance_failed_finished_trips.csv`: empty for this run because every route succeeded;
- `output/street_distance_validation_summary.md`;
- `output/figures/distance_provider_validation_comparison.png`.

Correlation measures association, not distance accuracy. The overall correlation can be inflated by the wide range from short urban trips to airport journeys, so it should be read together with errors and within-band results.
