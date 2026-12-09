# Data tidying

This directory contains the Step 1 tidy/audit workflow described in `../investigation_steps.md`.

## Input

`raw/interview-take-home-dataset.csv` is a byte-for-byte copy of the original CSV. The original project-level file is not modified.

## Scripts

The two analyses are intentionally independent and can be rerun separately:

```bash
Rscript data_tidying/01_tidy_completed_trips.R
Rscript data_tidying/02_tidy_request_outcomes.R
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
