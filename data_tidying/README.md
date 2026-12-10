# Data tidying

This directory contains the Step 1 tidy/audit workflow described in `../investigation_steps.md`.

## Input

`raw/interview-take-home-dataset.csv` is a byte-for-byte copy of the original CSV. The original project-level file is not modified.

## Scripts

The two analyses are intentionally independent and can be rerun separately:

```bash
Rscript data_tidying/01_tidy_completed_trips.R
Rscript data_tidying/02_tidy_request_outcomes.R
Rscript data_tidying/03_append_request_distances.R
```

Both scripts locate their own directory, so these commands work from the project root. They require R and tidyverse; no plotting or external spatial packages are used.

### `01_tidy_completed_trips.R`

Restricts the data to `status == "Finished"` for Part 1. It parses types and coordinates, renames duration fields using the agreed terminology, and adds:

- booking date/day;
- observed engaged duration;
- `fare_per_engaged_hour = 60 * trip_price_in_pound / engaged_duration_min`;
- `fare_per_passenger_mile = trip_price_in_pound / distance_in_miles`;
- event-history, coordinate, timestamp, duration, zero-distance, and zero-fare review flags;
- eligibility flags for total-fare, engaged-time, and passenger-mile analyses.

Each derived fare is computed only when its corresponding eligibility flag is true; otherwise it is `NA`. Fare per passenger mile depends only on positive recorded distance, so it can remain available for a row whose incomplete event history prevents fare per engaged hour.

The script does not remove zero-fare/zero-distance rows or impute missing event history.

### `02_tidy_request_outcomes.R`

Retains all requests for Part 2. It parses types and coordinates and adds:

- `trip_succeeded` and `trip_failed`;
- an observed acceptance-timestamp flag rather than assuming all timestamps agree with status;
- booking date/day;
- coordinate, timestamp, duration, duplicate-ID, negative-value, and acceptance/status review flags.

It preserves structural missingness for requests that never reached later lifecycle stages. It does not create fake realized distances, durations, or fares for unsuccessful requests.

### `03_append_request_distances.R`

Joins the independently validated geometric/OSRM features from `input/request_distance_features.csv` onto every Part 2 request by unique `trip_id`. The source is a copied snapshot of `distance_estimation/output/request_street_distances.csv`.

The script validates one-to-one coverage, unchanged outcomes/statuses/recorded distances, and complete successful OSRM coverage. It writes `request_outcomes_tidy_with_distances.csv` and `request_distance_append_audit.csv` without overwriting the original tidy request file. Street distance is an estimated dispatch-time feature, not realized mileage.

## Outputs

Generated files are written to `output/`:

- `completed_trips_tidy.csv`
- `completed_trips_audit_summary.csv`
- `completed_trips_missingness.csv`
- `completed_trips_review_flags.csv`
- `request_outcomes_tidy.csv`
- `request_outcomes_audit_summary.csv`
- `request_outcomes_status_summary.csv`
- `request_outcomes_missingness_by_status.csv`
- `request_outcomes_review_flags.csv`
- `request_outcomes_tidy_with_distances.csv`
- `request_distance_append_audit.csv`

Review flags identify records for inspection; they do not automatically imply that a record is wrong or should be deleted.

Timestamps are parsed without performing any timezone conversion because the source timezone is undocumented. Monetary floating-point artefacts are retained in the tidy data and should be rounded only for presentation.

Coordinate range checks only test whether values can be valid latitude/longitude coordinates. London geographic coverage will be checked separately, potentially with an origin/destination map.
