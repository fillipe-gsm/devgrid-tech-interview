#!/usr/bin/env Rscript

# Focused multivariable linear models for the three completed-trip responses.
# Numeric coefficients retain their original units. Inference uses
# driver-clustered covariance and G - 1 degrees of freedom (G = 40 drivers).

suppressPackageStartupMessages(library(tidyverse))

script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
if (length(script_arg) != 1) {
  stop("Run this file with Rscript so its project directory can be located.")
}

script_path <- normalizePath(sub("^--file=", "", script_arg))
project_dir <- dirname(script_path)
input_path <- file.path(project_dir, "input", "completed_trips_h3_res6.csv")
output_dir <- file.path(project_dir, "output")
figure_dir <- file.path(output_dir, "figures")
dir.create(figure_dir, recursive = TRUE, showWarnings = FALSE)

completed_trips <- read_csv(
  input_path,
  na = c("", "NA"),
  progress = FALSE,
  show_col_types = FALSE,
  col_types = cols(trip_id = col_character())
)

minimum_level_size <- 20L
other_level <- "Other (source level n < 20)"

pool_rare_levels <- function(x) {
  values <- as.character(x)
  counts <- table(values)
  rare <- names(counts)[counts < minimum_level_size]
  if_else(values %in% rare, other_level, values)
}

largest_level <- function(x) {
  counts <- table(x)
  names(counts)[which.max(counts)]
}

prepare_model_data <- function(data, response, include_duration_time) {
  predictors <- if (include_duration_time) {
    c(
      "distance_in_miles",
      "passenger_trip_duration_min",
      "deadhead_to_pickup_duration_min",
      "category",
      "trip_hour",
      "driver_id"
    )
  } else {
    c("distance_in_miles", "category", "driver_id")
  }

  model_data <- data |>
    select(trip_id, all_of(c(response, predictors))) |>
    filter(if_all(everything(), ~ !is.na(.x)))

  if (response == "fare_per_passenger_mile") {
    model_data <- model_data |>
      filter(distance_in_miles > 0)
  }

  model_data <- model_data |>
    mutate(
      category_group = pool_rare_levels(category),
      trip_hour_group = if (include_duration_time) {
        pool_rare_levels(as.character(trip_hour))
      } else {
        NA_character_
      }
    )

  category_reference <- largest_level(model_data$category_group)
  category_levels <- c(
    category_reference,
    setdiff(sort(unique(model_data$category_group)), category_reference)
  )
  model_data$category_group <- factor(
    model_data$category_group,
    levels = category_levels
  )

  hour_reference <- NA_character_
  if (include_duration_time) {
    hour_reference <- largest_level(model_data$trip_hour_group)
    observed_hours <- unique(model_data$trip_hour_group)
    numeric_hours <- sort(as.integer(setdiff(observed_hours, other_level)))
    hour_levels <- c(
      as.character(numeric_hours),
      if (other_level %in% observed_hours) other_level
    )
    model_data$trip_hour_group <- factor(
      model_data$trip_hour_group,
      levels = c(hour_reference, setdiff(hour_levels, hour_reference))
    )
  }

  attr(model_data, "category_reference") <- category_reference
  attr(model_data, "hour_reference") <- hour_reference
  model_data
}

clustered_coefficients <- function(model, data, response, model_name) {
  covariance <- sandwich::vcovCL(model, cluster = data$driver_id)
  estimates <- coef(model)
  standard_errors <- sqrt(diag(covariance))
  cluster_df <- n_distinct(data$driver_id) - 1L
  critical_value <- qt(0.975, df = cluster_df)

  tibble(
    response = response,
    model = model_name,
    term = names(estimates),
    estimate = estimates,
    std_error_driver_clustered = standard_errors,
    statistic = estimates / standard_errors,
    p_value = 2 * pt(-abs(estimates / standard_errors), df = cluster_df),
    conf_low = estimates - critical_value * standard_errors,
    conf_high = estimates + critical_value * standard_errors,
    cluster_df = cluster_df
  )
}

numeric_vif <- function(data, predictors, response, model_name) {
  if (length(predictors) < 2) {
    return(tibble(
      response = response,
      model = model_name,
      term = predictors,
      numeric_only_vif = NA_real_
    ))
  }

  map_dfr(predictors, function(target) {
    other_predictors <- setdiff(predictors, target)
    formula <- reformulate(other_predictors, response = target)
    r_squared <- summary(lm(formula, data = data))$r.squared
    tibble(
      response = response,
      model = model_name,
      term = target,
      numeric_only_vif = 1 / (1 - r_squared)
    )
  })
}

save_diagnostics <- function(model, model_name) {
  path <- file.path(
    figure_dir,
    paste0("model_", model_name, "_diagnostics.png")
  )
  png(path, width = 1800, height = 1500, res = 180)
  par(mfrow = c(2, 2), mar = c(4, 4, 3, 1))
  plot(model, which = 1:4, pch = 20, col = "#24557A", cex = 0.65)
  dev.off()
  message("Wrote ", path)
}

fit_and_audit <- function(
  response,
  model_name,
  include_duration_time,
  predictor_formula
) {
  data <- prepare_model_data(completed_trips, response, include_duration_time)
  model <- lm(predictor_formula, data = data)

  coefficients <- clustered_coefficients(model, data, response, model_name)
  fitted_values <- fitted(model)
  residuals <- residuals(model)
  numeric_predictors <- intersect(
    c(
      "distance_in_miles",
      "passenger_trip_duration_min",
      "deadhead_to_pickup_duration_min"
    ),
    names(coef(model))
  )

  model_summary <- summary(model)
  model_aic <- AIC(model)
  summary_row <- tibble(
    response = response,
    model = model_name,
    n = nrow(data),
    drivers = n_distinct(data$driver_id),
    category_groups = n_distinct(data$category_group),
    hour_groups = if (include_duration_time) {
      n_distinct(data$trip_hour_group)
    } else {
      NA_integer_
    },
    category_reference = attr(data, "category_reference"),
    hour_reference = attr(data, "hour_reference"),
    r_squared = model_summary$r.squared,
    adjusted_r_squared = model_summary$adj.r.squared,
    residual_standard_error = model_summary$sigma,
    rmse = sqrt(mean(residuals^2)),
    mae = mean(abs(residuals)),
    aic = model_aic
  )

  cooks <- cooks.distance(model)
  influential <- data |>
    mutate(
      fitted = fitted_values,
      residual = residuals,
      cooks_distance = as.numeric(cooks)
    ) |>
    arrange(desc(cooks_distance)) |>
    slice_head(n = 10) |>
    mutate(response = response, model = model_name, .before = trip_id)

  group_counts <- bind_rows(
    data |>
      count(category_group, name = "n") |>
      mutate(
        predictor = "category_group",
        level = as.character(category_group),
        reference = attr(data, "category_reference")
      ) |>
      select(predictor, level, n, reference),
    if (include_duration_time) {
      data |>
        count(trip_hour_group, name = "n") |>
        mutate(
          predictor = "trip_hour_group",
          level = as.character(trip_hour_group),
          reference = attr(data, "hour_reference")
        ) |>
        select(predictor, level, n, reference)
    } else {
      tibble()
    }
  ) |>
    mutate(response = response, model = model_name, .before = predictor)

  save_diagnostics(model, model_name)

  list(
    model = model,
    coefficients = coefficients,
    summary = summary_row,
    vif = numeric_vif(data, numeric_predictors, response, model_name),
    influential = influential,
    group_counts = group_counts
  )
}

results <- list(
  total_fare = fit_and_audit(
    response = "trip_price_in_pound",
    model_name = "total_fare",
    include_duration_time = TRUE,
    predictor_formula = trip_price_in_pound ~
      distance_in_miles +
      passenger_trip_duration_min +
      deadhead_to_pickup_duration_min +
      category_group +
      trip_hour_group
  ),
  total_fare_no_deadhead = fit_and_audit(
    response = "trip_price_in_pound",
    model_name = "total_fare_no_deadhead",
    include_duration_time = TRUE,
    predictor_formula = trip_price_in_pound ~
      distance_in_miles +
      passenger_trip_duration_min +
      category_group +
      trip_hour_group
  ),
  engaged_hour = fit_and_audit(
    response = "fare_per_engaged_hour",
    model_name = "engaged_hour",
    include_duration_time = TRUE,
    predictor_formula = fare_per_engaged_hour ~
      distance_in_miles +
      passenger_trip_duration_min +
      deadhead_to_pickup_duration_min +
      category_group +
      trip_hour_group
  ),
  passenger_mile = fit_and_audit(
    response = "fare_per_passenger_mile",
    model_name = "passenger_mile",
    include_duration_time = FALSE,
    predictor_formula = fare_per_passenger_mile ~
      distance_in_miles + category_group
  )
)

simulation_model <- results$total_fare_no_deadhead$model
simulation_coefficients <- as.list(coef(simulation_model))
simulation_spec <- list(
  model_name = "total_fare_no_deadhead",
  response = "trip_price_in_pound",
  distance_term = "distance_in_miles",
  passenger_duration_term = "passenger_trip_duration_min",
  includes_deadhead = FALSE,
  rare_level = other_level,
  minimum_level_size = minimum_level_size,
  category_levels = levels(simulation_model$model$category_group),
  hour_levels = levels(simulation_model$model$trip_hour_group),
  coefficients = simulation_coefficients,
  prediction_floor_gbp = 0,
  note = paste(
    "Simulation fare scenario only. Passenger distance and duration are",
    "OSRM proxies in simulation; deadhead has no direct fare contribution."
  )
)
jsonlite::write_json(
  simulation_spec,
  file.path(output_dir, "simulation_total_fare_no_deadhead_spec.json"),
  auto_unbox = TRUE,
  pretty = TRUE,
  digits = NA
)

write_csv(
  map_dfr(results, "coefficients"),
  file.path(output_dir, "completed_trips_model_coefficients.csv")
)
write_csv(
  map_dfr(results, "summary"),
  file.path(output_dir, "completed_trips_model_summaries.csv")
)
write_csv(
  map_dfr(results, "vif"),
  file.path(output_dir, "completed_trips_model_numeric_vif.csv")
)
write_csv(
  map_dfr(results, "influential"),
  file.path(output_dir, "completed_trips_model_influential_observations.csv")
)
write_csv(
  map_dfr(results, "group_counts"),
  file.path(output_dir, "completed_trips_model_predictor_groups.csv")
)

message("\nModel summaries:")
map_dfr(results, "summary") |>
  select(response, n, drivers, adjusted_r_squared, rmse, mae) |>
  print(width = Inf)

message("\nNumeric coefficients (driver-clustered inference):")
map_dfr(results, "coefficients") |>
  filter(
    term %in%
      c(
        "distance_in_miles",
        "passenger_trip_duration_min",
        "deadhead_to_pickup_duration_min"
      )
  ) |>
  select(
    response,
    term,
    estimate,
    std_error_driver_clustered,
    conf_low,
    conf_high,
    p_value
  ) |>
  print(width = Inf)

message("\nNumeric-only VIF (categorical terms excluded):")
map_dfr(results, "vif") |>
  print(width = Inf)
