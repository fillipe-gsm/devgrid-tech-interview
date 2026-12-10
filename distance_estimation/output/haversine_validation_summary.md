# Haversine distance validation

## Coverage

- Requests in input: **5,576**.
- Requests with a haversine estimate: **5,576**.
- Finished trips eligible for comparison: **1,608**.
- Finished trips flagged for distance-comparison review: **13**.
- The recorded `distance_in_miles` field was not overwritten or imputed.

## Overall agreement

| Measure | Value |
|---|---:|
| Pearson correlation, original miles | 0.955 |
| Spearman correlation | 0.953 |
| Pearson correlation after log1p | 0.944 |
| MAE | 2.278 miles |
| Median absolute error | 1.380 miles |
| RMSE | 3.831 miles |
| Mean signed error, recorded minus haversine | 2.228 miles |
| Median recorded/haversine ratio, haversine > 0 | 1.413 |
| Median ratio, haversine >= 1 mile | 1.396 |
| Absolute error within 1 mile | 34.5% |
| Recorded distance shorter than haversine | 0.5% |

The fitted descriptive line is:

```text
recorded_miles = 0.410 + 1.355 * haversine_miles
```

This line is a diagnostic, not a calibrated replacement for routing. The identity R-squared (0.772) evaluates haversine directly as a predictor and is not the square of Pearson correlation.

## Interpretation

Haversine measures geometric pickup-to-dropoff separation, not actual road distance. Correlation alone can look strong because short and airport trips cover a wide range, so absolute error, ratios, short-trip behaviour, and the by-distance/category tables should also be inspected.

Positive errors mean the recorded distance is longer than the geometric baseline. Negative errors can arise from coordinate precision, GPS snapping, rounding, or data semantics; they should be reviewed rather than forced to zero. Ratios near zero straight-line distance are unstable, which is why a separate summary excludes haversine distances below one mile.

The review file identifies coincident/nearly coincident endpoints with recorded distance above two miles, recorded distances more than one mile below haversine, and zero recorded distance with positive geometric separation. These are comparison flags, not automatic proof of bad data. Routing cannot repair an inconsistency between the supplied endpoints and the recorded trip.

Use the grouped validation outputs and largest-discrepancy table to decide whether this baseline is adequate for Part 2 or whether local OSRM routing is justified.
