#!/usr/bin/env Rscript

# Preliminary association screen for the three completed-trip revenue responses.
# Numeric predictors: Spearman rank correlation.
# Categorical predictors: Kruskal-Wallis test and rank-based eta-squared.
# This screens associations; it does not establish causation or replace
# plots or models.

suppressPackageStartupMessages(library(tidyverse))

script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
if (length(script_arg) != 1) {
  stop("Run this file with Rscript so its project directory can be located.")
}

script_path <- normalizePath(sub("^--file=", "", script_arg))
project_dir <- dirname(script_path)
input_path <- file.path(project_dir, "input", "completed_trips_h3_res6.csv")
output_dir <- file.path(project_dir, "output")
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

completed_trips <- read_csv(
  input_path,
  na = c("", "NA"),
  progress = FALSE,
  show_col_types = FALSE,
  col_types = cols(trip_id = col_character())
)

responses <- c(
  "trip_price_in_pound",
  "fare_per_engaged_hour",
  "fare_per_passenger_mile"
)

numeric_predictors <- c(
  "distance_in_miles",
  "deadhead_to_pickup_duration_min",
  "passenger_trip_duration_min",
  "engaged_duration_min",
  "inroute_duration_in_min",
  "pickup_lat",
  "pickup_lon",
  "dropoff_lat",
  "dropoff_lon"
)

categorical_predictors <- c(
  "category",
  "vehicle_model",
  "driver_id",
  "vehicle_id",
  "payment_type",
  "is_scheduled",
  "trip_hour",
  "booking_day_of_week",
  "pickup_h3_res6",
  "dropoff_h3_res6"
)

# Levels smaller than this are pooled only for the preliminary categorical
# screen. The source tidy dataset remains unchanged.
minimum_level_size <- 20L
other_level <- "Other (source level n < 20)"

spearman_association <- function(data, response, predictor) {
  pair <- tibble(
    predictor_value = data[[predictor]],
    response_value = data[[response]]
  ) |>
    filter(!is.na(predictor_value), !is.na(response_value))

  if (
    nrow(pair) < 3 ||
      n_distinct(pair$predictor_value) < 2 ||
      n_distinct(pair$response_value) < 2
  ) {
    return(tibble(
      response = response,
      predictor = predictor,
      predictor_type = "numeric",
      n = nrow(pair),
      n_groups = NA_integer_,
      effect_name = "spearman_rho",
      effect_value = NA_real_,
      p_value = NA_real_
    ))
  }

  test <- suppressWarnings(cor.test(
    pair$predictor_value,
    pair$response_value,
    method = "spearman",
    exact = FALSE
  ))

  tibble(
    response = response,
    predictor = predictor,
    predictor_type = "numeric",
    n = nrow(pair),
    n_groups = NA_integer_,
    effect_name = "spearman_rho",
    effect_value = unname(test$estimate),
    p_value = test$p.value
  )
}

prepare_categorical <- function(data, response, predictor) {
  pair <- tibble(
    source_level = as.character(data[[predictor]]),
    response_value = data[[response]]
  ) |>
    filter(!is.na(source_level), !is.na(response_value))

  rare_levels <- pair |>
    count(source_level) |>
    filter(n < minimum_level_size) |>
    pull(source_level)

  pair |>
    mutate(
      level = if_else(
        source_level %in% rare_levels,
        other_level,
        source_level
      )
    )
}

kruskal_association <- function(data, response, predictor) {
  pair <- prepare_categorical(data, response, predictor)
  n_groups <- n_distinct(pair$level)

  if (nrow(pair) < 3 || n_groups < 2 || n_distinct(pair$response_value) < 2) {
    return(tibble(
      response = response,
      predictor = predictor,
      predictor_type = "categorical",
      n = nrow(pair),
      n_groups = n_groups,
      effect_name = "kruskal_wallis_eta_squared",
      effect_value = NA_real_,
      p_value = NA_real_
    ))
  }

  test <- kruskal.test(pair$response_value, factor(pair$level))
  h_statistic <- unname(test$statistic)
  n <- nrow(pair)

  # Rank-based eta-squared, using the common small-sample correction.
  # Negative estimates under the null are truncated to zero for presentation.
  eta_squared <- max(0, (h_statistic - n_groups + 1) / (n - n_groups))

  tibble(
    response = response,
    predictor = predictor,
    predictor_type = "categorical",
    n = n,
    n_groups = n_groups,
    effect_name = "kruskal_wallis_eta_squared",
    effect_value = eta_squared,
    p_value = test$p.value
  )
}

association_screen <- bind_rows(
  map_dfr(responses, function(response) {
    map_dfr(
      numeric_predictors,
      ~ spearman_association(completed_trips, response, .x)
    )
  }),
  map_dfr(responses, function(response) {
    map_dfr(
      categorical_predictors,
      ~ kruskal_association(completed_trips, response, .x)
    )
  })
) |>
  group_by(response) |>
  mutate(p_adjusted_BH = p.adjust(p_value, method = "BH")) |>
  ungroup() |>
  mutate(abs_effect = abs(effect_value)) |>
  group_by(response, predictor_type) |>
  mutate(association_rank = rank(-abs_effect, ties.method = "min")) |>
  arrange(response, predictor_type, association_rank) |>
  ungroup() |>
  relocate(p_adjusted_BH, .after = p_value)

categorical_group_summaries <- map_dfr(responses, function(response) {
  map_dfr(categorical_predictors, function(predictor) {
    prepare_categorical(completed_trips, response, predictor) |>
      group_by(level) |>
      summarise(
        n = n(),
        mean_response = mean(response_value),
        median_response = median(response_value),
        q1_response = quantile(response_value, 0.25),
        q3_response = quantile(response_value, 0.75),
        .groups = "drop"
      ) |>
      mutate(
        response = response,
        predictor = predictor,
        .before = level
      ) |>
      arrange(desc(n))
  })
})

write_csv(
  association_screen,
  file.path(output_dir, "completed_trips_association_screen.csv")
)
write_csv(
  categorical_group_summaries,
  file.path(output_dir, "completed_trips_categorical_group_summaries.csv")
)

message("Association screen written to: ", output_dir)
message(
  "Effect sizes should be compared within predictor type, not across tests."
)

association_screen |>
  group_by(response, predictor_type) |>
  slice_min(association_rank, n = 5, with_ties = FALSE) |>
  ungroup() |>
  select(
    response,
    predictor_type,
    predictor,
    n,
    n_groups,
    effect_value,
    p_adjusted_BH,
    association_rank
  ) |>
  print(n = 30, width = Inf)
