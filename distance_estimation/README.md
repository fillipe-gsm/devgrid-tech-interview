# Distance estimation for all requests

This independent Part 2 stage adds a geometric pickup-to-dropoff distance for every request, including requests without realized trip distance. It validates that baseline against recorded distance on finished trips.

## Input and non-destructive outputs

`input/request_outcomes_tidy.csv` is a copied snapshot of `../data_tidying/output/request_outcomes_tidy.csv`. The original raw and tidy files are not modified.

The recorded `distance_in_miles` is retained unchanged. New estimates are named explicitly:

- `haversine_distance_miles`;
- `haversine_coordinate_status`;
- `distance_validation_eligible`;
- signed/absolute comparison errors and recorded/haversine ratio where defined;
- `distance_comparison_review_flag` and reason.

No missing recorded distance is filled in. The output is a new request-level feature table, not a claim that unfinished trips were driven.

## Method

Haversine great-circle distance uses the IUGG mean Earth radius of 6,371,008.8 metres (3,958.761316 statute miles). Coordinates are decimal latitude/longitude. Missing or out-of-range coordinates produce `NaN` rather than a fabricated distance.

Haversine measures geometric separation, not road distance. Road networks, one-way streets, river crossings, and routing restrictions normally make actual distance longer. Conversely, recorded values below the geometric baseline can indicate coordinate precision, GPS snapping, rounding, or data-quality issues.

## Run

From the project root:

```bash
uv run --project distance_estimation \
  python distance_estimation/estimate_haversine_distances.py
```

Run the formula tests with:

```bash
uv run --project distance_estimation \
  python -m unittest discover -s distance_estimation -p 'test_*.py'
```

Python was chosen so a future OSRM provider can use HTTP requests while preserving the same input/output contract. The `--provider` CLI currently accepts only `haversine`; no external service is contacted. `requests` is included for the later routing stage.

## Validation results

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

The descriptive regression is:

```text
recorded_miles = 0.410 + 1.355 * haversine_miles
```

This is a diagnostic, not a recommended calibration. A single multiplier would hide variation by trip length and would not repair inconsistent endpoints.

### Interpretation and OSRM decision

The high overall correlations show that haversine captures the broad short-to-long trip ordering. However, it is biased downward as a road-distance estimate: the typical recorded trip is about 40% longer than the geometric baseline. Only about one-third of trips have absolute error within one mile.

Agreement is weaker within distance bands, especially short trips. The `0–0.5 mile` haversine band contains substantial outliers and unstable ratios. Airport trips also have large absolute errors even when their relative errors are comparable to other categories.

There are **13 comparison-review flags**. Six finished trips have haversine below 0.1 mile but recorded distance above two miles. Two have exactly coincident endpoints with positive recorded distances. Seven have recorded distance more than one mile below haversine; these groups do not overlap. These are review signals, not automatic deletion rules.

**Conclusion:** haversine is a useful fallback and dispatch-time geometric feature, but not an adequate direct substitute for recorded road miles. If Part 2 needs approximate road distance or driving duration for every request, local OSRM validation is justified. OSRM can improve realistic routing but cannot fix rows whose supplied endpoints are inconsistent with their recorded distance.

## Outputs

- `output/request_distances_haversine.csv`: all requests plus estimates and comparison fields;
- `output/haversine_validation_metrics.csv`: overall metrics and definitions;
- `output/haversine_validation_by_group.csv`: distance-band, category, and airport-group checks;
- `output/haversine_largest_discrepancies.csv`: 30 largest absolute discrepancies;
- `output/haversine_short_trip_review.csv`: short geometric or recorded trips;
- `output/haversine_anomaly_review.csv`: explicit comparison-review records;
- `output/haversine_validation_summary.md`: generated summary;
- `output/figures/haversine_vs_recorded_distance.png`;
- `output/figures/haversine_error_by_distance.png`.

Correlation measures association, not distance accuracy. The overall correlation can be inflated by the wide range from short urban trips to airport journeys, so it should be read together with errors and within-band results.
