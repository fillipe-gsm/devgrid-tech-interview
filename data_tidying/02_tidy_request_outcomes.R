#!/usr/bin/env Rscript

# Part 2 / Step 1: tidy and audit every request for success/funnel analysis.
# Run from any directory with:
#   Rscript data_tidying/02_tidy_request_outcomes.R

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
  !is.na(recorded) & !is.na(calculated) & abs(recorded - calculated) > tolerance_min
}

request_outcomes <- raw_trips |>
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
    ),
    accepted_timestamp_present = !is.na(order_accepted_timestamp),
    trip_succeeded = status == "Finished" & accepted_timestamp_present,
    trip_failed = !trip_succeeded,
    duplicate_trip_id = duplicated(trip_id) | duplicated(trip_id, fromLast = TRUE),
    coordinate_missing =
      is.na(pickup_lat) | is.na(pickup_lon) |
      is.na(dropoff_lat) | is.na(dropoff_lon),
    coordinate_out_of_range =
      (!is.na(pickup_lat) & abs(pickup_lat) > 90) |
      (!is.na(dropoff_lat) & abs(dropoff_lat) > 90) |
      (!is.na(pickup_lon) & abs(pickup_lon) > 180) |
      (!is.na(dropoff_lon) & abs(dropoff_lon) > 180),
    timestamp_order_issue =
      is_after(trip_booking_datetime, dispatched_datetime) |
      is_after(dispatched_datetime, order_accepted_timestamp) |
      is_after(order_accepted_timestamp, arrived_to_pickup_datetime) |
      is_after(arrived_to_pickup_datetime, pickedup_trip_datetime) |
      is_after(pickedup_trip_datetime, dropoff_trip_datetime) |
      is_after(dropoff_trip_datetime, trip_farefinalized_datetime),
    duration_mismatch =
      duration_mismatch(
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
    acceptance_status_timestamp_review =
      (status %in% c("Driver did not respond", "Driver rejected") &
        accepted_timestamp_present) |
      (status == "Finished" & !accepted_timestamp_present),
    negative_numeric_value =
      (!is.na(distance_in_miles) & distance_in_miles < 0) |
      (!is.na(passenger_trip_duration_min) & passenger_trip_duration_min < 0) |
      (!is.na(pickup_waiting_duration_min) & pickup_waiting_duration_min < 0) |
      (!is.na(inroute_duration_in_min) & inroute_duration_in_min < 0) |
      (!is.na(deadhead_to_pickup_duration_min) & deadhead_to_pickup_duration_min < 0) |
      (!is.na(trip_price_in_pound) & trip_price_in_pound < 0),
    needs_review =
      duplicate_trip_id | coordinate_missing | coordinate_out_of_range |
      timestamp_order_issue | duration_mismatch |
      acceptance_status_timestamp_review | negative_numeric_value
  )

status_summary <- request_outcomes |>
  group_by(status) |>
  summarise(
    n_requests = n(),
    share_of_requests = n() / nrow(request_outcomes),
    accepted_timestamp_present = sum(accepted_timestamp_present),
    positive_trip_price = sum(trip_price_in_pound > 0, na.rm = TRUE),
    recorded_income_pounds = sum(trip_price_in_pound, na.rm = TRUE),
    positive_cancellation_fee = sum(cancellation_fees_in_pound > 0, na.rm = TRUE),
    .groups = "drop"
  ) |>
  arrange(desc(n_requests))

stage_fields <- c(
  "order_accepted_timestamp",
  "arrived_to_pickup_datetime",
  "pickedup_trip_datetime",
  "dropoff_trip_datetime",
  "trip_farefinalized_datetime",
  "distance_in_miles",
  "passenger_trip_duration_min",
  "pickup_waiting_duration_min",
  "inroute_duration_in_min",
  "deadhead_to_pickup_duration_min"
)

missingness_by_status <- request_outcomes |>
  group_by(status) |>
  summarise(
    n_requests = n(),
    across(all_of(stage_fields), ~ sum(is.na(.x)), .names = "n_missing_{.col}"),
    .groups = "drop"
  ) |>
  pivot_longer(
    starts_with("n_missing_"),
    names_to = "field",
    names_prefix = "n_missing_",
    values_to = "n_missing"
  ) |>
  mutate(
    n_present = n_requests - n_missing,
    missing_share = n_missing / n_requests
  ) |>
  arrange(status, field)

review_flags <- request_outcomes |>
  filter(needs_review) |>
  select(
    trip_id, status, trip_booking_datetime,
    accepted_timestamp_present, trip_succeeded,
    duplicate_trip_id, coordinate_missing, coordinate_out_of_range,
    timestamp_order_issue, duration_mismatch,
    acceptance_status_timestamp_review, negative_numeric_value
  )

audit_summary <- tibble(
  metric = c(
    "request_rows", "source_columns", "unique_trip_ids",
    "duplicate_trip_id_rows", "drivers", "vehicles", "scheduled_requests",
    "trip_succeeded", "trip_failed", "success_rate",
    "accepted_timestamp_present", "acceptance_status_timestamp_review",
    "coordinate_missing", "coordinate_out_of_range", "timestamp_order_issue",
    "duration_mismatch_over_0_02_min", "negative_numeric_value",
    "rows_flagged_for_review", "booking_start", "booking_end",
    "pickup_latitude_min", "pickup_latitude_max",
    "pickup_longitude_min", "pickup_longitude_max",
    "dropoff_latitude_min", "dropoff_latitude_max",
    "dropoff_longitude_min", "dropoff_longitude_max",
    "positive_cancellation_fee_rows", "non_finished_recorded_income_pounds"
  ),
  value = c(
    nrow(request_outcomes), ncol(raw_trips), n_distinct(request_outcomes$trip_id),
    sum(request_outcomes$duplicate_trip_id), n_distinct(request_outcomes$driver_id),
    n_distinct(request_outcomes$vehicle_id),
    sum(request_outcomes$is_scheduled, na.rm = TRUE),
    sum(request_outcomes$trip_succeeded), sum(request_outcomes$trip_failed),
    mean(request_outcomes$trip_succeeded),
    sum(request_outcomes$accepted_timestamp_present),
    sum(request_outcomes$acceptance_status_timestamp_review),
    sum(request_outcomes$coordinate_missing),
    sum(request_outcomes$coordinate_out_of_range),
    sum(request_outcomes$timestamp_order_issue),
    sum(request_outcomes$duration_mismatch),
    sum(request_outcomes$negative_numeric_value),
    sum(request_outcomes$needs_review),
    format(min(request_outcomes$trip_booking_datetime), "%Y-%m-%d %H:%M:%S"),
    format(max(request_outcomes$trip_booking_datetime), "%Y-%m-%d %H:%M:%S"),
    min(request_outcomes$pickup_lat, na.rm = TRUE),
    max(request_outcomes$pickup_lat, na.rm = TRUE),
    min(request_outcomes$pickup_lon, na.rm = TRUE),
    max(request_outcomes$pickup_lon, na.rm = TRUE),
    min(request_outcomes$dropoff_lat, na.rm = TRUE),
    max(request_outcomes$dropoff_lat, na.rm = TRUE),
    min(request_outcomes$dropoff_lon, na.rm = TRUE),
    max(request_outcomes$dropoff_lon, na.rm = TRUE),
    sum(request_outcomes$cancellation_fees_in_pound > 0, na.rm = TRUE),
    sum(
      request_outcomes$trip_price_in_pound[!request_outcomes$trip_succeeded],
      na.rm = TRUE
    )
  )
)

write_csv(request_outcomes, file.path(output_dir, "request_outcomes_tidy.csv"), na = "")
write_csv(status_summary, file.path(output_dir, "request_outcomes_status_summary.csv"))
write_csv(
  missingness_by_status,
  file.path(output_dir, "request_outcomes_missingness_by_status.csv")
)
write_csv(review_flags, file.path(output_dir, "request_outcomes_review_flags.csv"))
write_csv(audit_summary, file.path(output_dir, "request_outcomes_audit_summary.csv"))

message("Request-outcome tidying finished.")
message("  Request rows: ", nrow(request_outcomes))
message("  Successful trips: ", sum(request_outcomes$trip_succeeded))
message("  Rows flagged for review: ", sum(request_outcomes$needs_review))
message("  Outputs: ", output_dir)
