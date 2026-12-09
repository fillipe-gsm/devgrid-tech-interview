#!/usr/bin/env Rscript

# Part 1 / Step 1: tidy and audit finished trips for completed-trip economics.
# Run from any directory with:
#   Rscript data_tidying/01_tidy_completed_trips.R

suppressPackageStartupMessages(library(tidyverse))

script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
if (length(script_arg) != 1) {
  stop("Run this file with Rscript so its project directory can be located.")
}

script_path <- normalizePath(sub("^--file=", "", script_arg))
project_dir <- dirname(script_path)
raw_path <- file.path(project_dir, "raw", "interview-take-home-dataset.csv")
output_dir <- file.path(project_dir, "output")
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

raw_trips <- read_csv(
  raw_path,
  na = c("", "NA"),
  progress = FALSE,
  col_types = cols(
    trip_id = col_character(),
    category = col_character(),
    vehicle_model = col_character(),
    driver_id = col_character(),
    vehicle_id = col_character(),
    trip_booking_datetime = col_datetime(format = "%Y-%m-%d %H:%M:%S"),
    dispatched_datetime = col_datetime(format = "%Y-%m-%d %H:%M:%S"),
    order_accepted_timestamp = col_datetime(format = "%Y-%m-%d %H:%M:%S"),
    arrived_to_pickup_datetime = col_datetime(format = "%Y-%m-%d %H:%M:%S"),
    pickedup_trip_datetime = col_datetime(format = "%Y-%m-%d %H:%M:%S"),
    dropoff_trip_datetime = col_datetime(format = "%Y-%m-%d %H:%M:%S"),
    trip_farefinalized_datetime = col_datetime(format = "%Y-%m-%d %H:%M:%S"),
    trip_hour = col_integer(),
    is_scheduled = col_logical(),
    pickup_lat_long = col_character(),
    dropoff_latlong = col_character(),
    distance_in_miles = col_double(),
    ride_duration_in_min = col_double(),
    waiting_duration_in_min = col_double(),
    inroute_duration_in_min = col_double(),
    pickup_duration_in_min = col_double(),
    payment_type = col_character(),
    status = col_character(),
    driver_cancelled_reason = col_character(),
    trip_price_in_pound = col_double(),
    rider_tips_in_pound = col_double(),
    toll_fees_in_pound = col_double(),
    cancellation_fees_in_pound = col_double()
  )
)

is_after <- function(timestamp, reference) {
  !is.na(timestamp) & !is.na(reference) & timestamp > reference
}

duration_mismatch <- function(recorded, end, start, tolerance_min = 0.02) {
  calculated <- as.numeric(difftime(end, start, units = "mins"))
  !is.na(recorded) &
    !is.na(calculated) &
    abs(recorded - calculated) > tolerance_min
}

parsed_trips <- raw_trips |>
  separate(
    pickup_lat_long,
    into = c("pickup_lat", "pickup_lon"),
    sep = ",",
    convert = TRUE,
    remove = TRUE
  ) |>
  separate(
    dropoff_latlong,
    into = c("dropoff_lat", "dropoff_lon"),
    sep = ",",
    convert = TRUE,
    remove = TRUE
  ) |>
  rename(
    deadhead_to_pickup_duration_min = pickup_duration_in_min,
    passenger_trip_duration_min = ride_duration_in_min,
    pickup_waiting_duration_min = waiting_duration_in_min
  ) |>
  mutate(
    booking_date = as.Date(trip_booking_datetime),
    booking_day_of_week = wday(
      trip_booking_datetime,
      label = TRUE,
      abbr = TRUE,
      week_start = 1
    )
  )

finished_trips <- parsed_trips |>
  filter(status == "Finished") |>
  mutate(
    engaged_duration_min = deadhead_to_pickup_duration_min +
      pickup_waiting_duration_min +
      passenger_trip_duration_min,
    event_history_complete = !is.na(order_accepted_timestamp) &
      !is.na(arrived_to_pickup_datetime) &
      !is.na(pickedup_trip_datetime) &
      !is.na(dropoff_trip_datetime) &
      !is.na(trip_farefinalized_datetime),
    zero_distance = !is.na(distance_in_miles) & distance_in_miles == 0,
    zero_fare = !is.na(trip_price_in_pound) & trip_price_in_pound == 0,
    coordinate_missing = is.na(pickup_lat) |
      is.na(pickup_lon) |
      is.na(dropoff_lat) |
      is.na(dropoff_lon),
    coordinate_out_of_range = (!is.na(pickup_lat) & abs(pickup_lat) > 90) |
      (!is.na(dropoff_lat) & abs(dropoff_lat) > 90) |
      (!is.na(pickup_lon) & abs(pickup_lon) > 180) |
      (!is.na(dropoff_lon) & abs(dropoff_lon) > 180),
    timestamp_order_issue = is_after(
      trip_booking_datetime,
      dispatched_datetime
    ) |
      is_after(dispatched_datetime, order_accepted_timestamp) |
      is_after(order_accepted_timestamp, arrived_to_pickup_datetime) |
      is_after(arrived_to_pickup_datetime, pickedup_trip_datetime) |
      is_after(pickedup_trip_datetime, dropoff_trip_datetime) |
      is_after(dropoff_trip_datetime, trip_farefinalized_datetime),
    duration_mismatch = duration_mismatch(
      inroute_duration_in_min,
      arrived_to_pickup_datetime,
      dispatched_datetime
    ) |
      duration_mismatch(
        deadhead_to_pickup_duration_min,
        arrived_to_pickup_datetime,
        order_accepted_timestamp
      ) |
      duration_mismatch(
        pickup_waiting_duration_min,
        pickedup_trip_datetime,
        arrived_to_pickup_datetime
      ) |
      duration_mismatch(
        passenger_trip_duration_min,
        dropoff_trip_datetime,
        pickedup_trip_datetime
      ),
    # duplicated() alone omits the first occurrence; fromLast omits the last.
    # Their union marks every row belonging to a duplicated trip_id group.
    duplicate_trip_id = duplicated(trip_id) |
      duplicated(trip_id, fromLast = TRUE),
    eligible_total_fare = !is.na(trip_price_in_pound),
    eligible_engaged_time = event_history_complete &
      !is.na(engaged_duration_min) &
      engaged_duration_min > 0 &
      !duration_mismatch,
    eligible_passenger_mile = !is.na(distance_in_miles) & distance_in_miles > 0,
    fare_per_engaged_hour = if_else(
      eligible_engaged_time,
      60 * trip_price_in_pound / engaged_duration_min,
      NA_real_
    ),
    fare_per_passenger_mile = if_else(
      eligible_passenger_mile,
      trip_price_in_pound / distance_in_miles,
      NA_real_
    ),
    needs_review = duplicate_trip_id |
      !event_history_complete |
      zero_distance |
      zero_fare |
      coordinate_missing |
      coordinate_out_of_range |
      timestamp_order_issue |
      duration_mismatch
  )

# Count NA values separately in every column. In the ~ expression, .x is
# the current column vector supplied by across(), not an individual cell.
missingness <- finished_trips |>
  summarise(across(everything(), ~ sum(is.na(.x)))) |>
  # Convert the one-row, many-column result to one row per field.
  pivot_longer(everything(), names_to = "field", values_to = "n_missing") |>
  mutate(n_present = nrow(finished_trips) - n_missing)

review_flags <- finished_trips |>
  filter(needs_review) |>
  select(
    trip_id,
    status,
    trip_booking_datetime,
    distance_in_miles,
    trip_price_in_pound,
    engaged_duration_min,
    fare_per_engaged_hour,
    fare_per_passenger_mile,
    event_history_complete,
    zero_distance,
    zero_fare,
    coordinate_missing,
    coordinate_out_of_range,
    timestamp_order_issue,
    duration_mismatch,
    duplicate_trip_id,
    eligible_total_fare,
    eligible_engaged_time,
    eligible_passenger_mile
  )

finished_income <- sum(finished_trips$trip_price_in_pound, na.rm = TRUE)
non_finished_income <- parsed_trips |>
  filter(status != "Finished") |>
  summarise(total = sum(trip_price_in_pound, na.rm = TRUE)) |>
  pull(total)

audit_summary <- tibble(
  metric = c(
    "source_rows",
    "source_columns",
    "finished_rows",
    "finished_share_of_source",
    "unique_finished_trip_ids",
    "duplicate_finished_trip_id_rows",
    "incomplete_event_history",
    "zero_distance",
    "zero_fare",
    "coordinate_missing",
    "coordinate_out_of_range",
    "timestamp_order_issue",
    "duration_mismatch_over_0_02_min",
    "eligible_total_fare",
    "eligible_engaged_time",
    "eligible_passenger_mile",
    "rows_flagged_for_review",
    "booking_start",
    "booking_end",
    "pickup_latitude_min",
    "pickup_latitude_max",
    "pickup_longitude_min",
    "pickup_longitude_max",
    "dropoff_latitude_min",
    "dropoff_latitude_max",
    "dropoff_longitude_min",
    "dropoff_longitude_max",
    "finished_recorded_income_pounds",
    "non_finished_recorded_income_pounds",
    "non_finished_share_of_recorded_income",
    "source_positive_cancellation_fee_rows"
  ),
  value = c(
    nrow(parsed_trips),
    ncol(raw_trips),
    nrow(finished_trips),
    nrow(finished_trips) / nrow(parsed_trips),
    n_distinct(finished_trips$trip_id),
    sum(finished_trips$duplicate_trip_id),
    sum(!finished_trips$event_history_complete),
    sum(finished_trips$zero_distance),
    sum(finished_trips$zero_fare),
    sum(finished_trips$coordinate_missing),
    sum(finished_trips$coordinate_out_of_range),
    sum(finished_trips$timestamp_order_issue),
    sum(finished_trips$duration_mismatch),
    sum(finished_trips$eligible_total_fare),
    sum(finished_trips$eligible_engaged_time),
    sum(finished_trips$eligible_passenger_mile),
    sum(finished_trips$needs_review),
    format(min(finished_trips$trip_booking_datetime), "%Y-%m-%d %H:%M:%S"),
    format(max(finished_trips$trip_booking_datetime), "%Y-%m-%d %H:%M:%S"),
    min(finished_trips$pickup_lat, na.rm = TRUE),
    max(finished_trips$pickup_lat, na.rm = TRUE),
    min(finished_trips$pickup_lon, na.rm = TRUE),
    max(finished_trips$pickup_lon, na.rm = TRUE),
    min(finished_trips$dropoff_lat, na.rm = TRUE),
    max(finished_trips$dropoff_lat, na.rm = TRUE),
    min(finished_trips$dropoff_lon, na.rm = TRUE),
    max(finished_trips$dropoff_lon, na.rm = TRUE),
    finished_income,
    non_finished_income,
    non_finished_income / (finished_income + non_finished_income),
    sum(parsed_trips$cancellation_fees_in_pound > 0, na.rm = TRUE)
  )
)

write_csv(
  finished_trips,
  file.path(output_dir, "completed_trips_tidy.csv"),
  na = ""
)
write_csv(missingness, file.path(output_dir, "completed_trips_missingness.csv"))
write_csv(
  review_flags,
  file.path(output_dir, "completed_trips_review_flags.csv")
)
write_csv(
  audit_summary,
  file.path(output_dir, "completed_trips_audit_summary.csv")
)

message("Completed-trip tidying finished.")
message("  Finished rows: ", nrow(finished_trips))
message("  Rows flagged for review: ", sum(finished_trips$needs_review))
message("  Outputs: ", output_dir)
