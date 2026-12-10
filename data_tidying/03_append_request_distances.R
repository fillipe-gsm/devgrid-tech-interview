#!/usr/bin/env Rscript

# Append independently estimated distance features to the Part 2 tidy requests.
# This does not overwrite realized distance, duration, fare, or outcome fields.

suppressPackageStartupMessages(library(tidyverse))

script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
if (length(script_arg) != 1) {
  stop("Run this file with Rscript so its project directory can be located.")
}
script_path <- normalizePath(sub("^--file=", "", script_arg))
project_dir <- dirname(script_path)
output_dir <- file.path(project_dir, "output")

request_path <- file.path(output_dir, "request_outcomes_tidy.csv")
distance_path <- file.path(project_dir, "input", "request_distance_features.csv")

requests <- read_csv(
  request_path,
  na = c("", "NA"),
  progress = FALSE,
  show_col_types = FALSE,
  col_types = cols(trip_id = col_character())
)
distance_features <- read_csv(
  distance_path,
  na = c("", "NA"),
  progress = FALSE,
  show_col_types = FALSE,
  col_types = cols(trip_id = col_character())
) |>
  select(
    trip_id,
    haversine_distance_miles,
    street_distance_meters,
    street_distance_miles,
    street_distance_status
  )

stopifnot(
  !anyDuplicated(requests$trip_id),
  !anyDuplicated(distance_features$trip_id),
  nrow(requests) == nrow(distance_features),
  setequal(requests$trip_id, distance_features$trip_id)
)

combined <- requests |>
  left_join(distance_features, by = "trip_id")

stopifnot(
  nrow(combined) == nrow(requests),
  identical(combined$trip_succeeded, requests$trip_succeeded),
  identical(combined$status, requests$status),
  isTRUE(all.equal(combined$distance_in_miles, requests$distance_in_miles)),
  !anyNA(combined$street_distance_miles),
  all(combined$street_distance_status == "ok"),
  all(combined$street_distance_miles >= 0)
)

output_path <- file.path(output_dir, "request_outcomes_tidy_with_distances.csv")
write_csv(combined, output_path, na = "")

audit <- tibble(
  metric = c(
    "requests",
    "unique_trip_ids",
    "successful_trips",
    "street_distance_available",
    "street_distance_status_ok",
    "haversine_distance_available",
    "recorded_distance_unchanged",
    "outcome_unchanged"
  ),
  value = c(
    nrow(combined),
    n_distinct(combined$trip_id),
    sum(combined$trip_succeeded),
    sum(!is.na(combined$street_distance_miles)),
    sum(combined$street_distance_status == "ok"),
    sum(!is.na(combined$haversine_distance_miles)),
    isTRUE(all.equal(combined$distance_in_miles, requests$distance_in_miles)),
    identical(combined$trip_succeeded, requests$trip_succeeded)
  )
)
write_csv(audit, file.path(output_dir, "request_distance_append_audit.csv"))

message("Wrote ", output_path)
message("  Requests: ", nrow(combined))
message("  Street distances available: ", sum(!is.na(combined$street_distance_miles)))
message("  Successful trips: ", sum(combined$trip_succeeded))
