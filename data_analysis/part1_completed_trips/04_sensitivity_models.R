#!/usr/bin/env Rscript

# Log-response sensitivity models with simple nonlinear predictor adjustments.
# Zero-fare rows are excluded only here because log(0) is undefined.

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

prepare_factors <- function(data, include_hour) {
  data <- data |>
    mutate(category_group = pool_rare_levels(category))

  category_reference <- largest_level(data$category_group)
  data$category_group <- factor(
    data$category_group,
    levels = c(
      category_reference,
      setdiff(sort(unique(data$category_group)), category_reference)
    )
  )

  hour_reference <- NA_character_
  if (include_hour) {
    data <- data |>
      mutate(trip_hour_group = pool_rare_levels(as.character(trip_hour)))
    hour_reference <- largest_level(data$trip_hour_group)
    observed_hours <- unique(data$trip_hour_group)
    numeric_hours <- sort(as.integer(setdiff(observed_hours, other_level)))
    hour_levels <- c(
      as.character(numeric_hours),
      if (other_level %in% observed_hours) other_level
    )
    data$trip_hour_group <- factor(
      data$trip_hour_group,
      levels = c(hour_reference, setdiff(hour_levels, hour_reference))
    )
  }

  attr(data, "category_reference") <- category_reference
  attr(data, "hour_reference") <- hour_reference
  data
}

clustered_coefficients <- function(model, data, response, model_name) {
  covariance <- sandwich::vcovCL(model, cluster = data$driver_id)
  estimates <- coef(model)
  standard_errors <- sqrt(diag(covariance))
  cluster_df <- n_distinct(data$driver_id) - 1L
  critical_value <- qt(0.975, df = cluster_df)

  coefficients <- tibble(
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

  coefficients |>
    mutate(
      effect_interpretation = case_when(
        str_detect(term, "ns\\(deadhead") ~
          "Spline basis term; interpret the joint plotted curve, not this coefficient",
        model_name == "passenger_mile_log_log" & term == "log(distance_in_miles)" ~
          "Elasticity: 1% longer distance is associated with approximately estimate% change in fare/mile",
        term == "(Intercept)" ~ "Log-scale intercept; not an effect contrast",
        TRUE ~ "Back-transformed multiplicative association per unit/category contrast"
      ),
      percent_effect = case_when(
        str_detect(term, "ns\\(deadhead") ~ NA_real_,
        model_name == "passenger_mile_log_log" & term == "log(distance_in_miles)" ~
          100 * (1.01^estimate - 1),
        term == "(Intercept)" ~ NA_real_,
        TRUE ~ 100 * (exp(estimate) - 1)
      ),
      percent_conf_low = case_when(
        str_detect(term, "ns\\(deadhead") ~ NA_real_,
        model_name == "passenger_mile_log_log" & term == "log(distance_in_miles)" ~
          100 * (1.01^conf_low - 1),
        term == "(Intercept)" ~ NA_real_,
        TRUE ~ 100 * (exp(conf_low) - 1)
      ),
      percent_conf_high = case_when(
        str_detect(term, "ns\\(deadhead") ~ NA_real_,
        model_name == "passenger_mile_log_log" & term == "log(distance_in_miles)" ~
          100 * (1.01^conf_high - 1),
        term == "(Intercept)" ~ NA_real_,
        TRUE ~ 100 * (exp(conf_high) - 1)
      )
    )
}

save_diagnostics <- function(model, model_name) {
  path <- file.path(
    figure_dir,
    paste0("sensitivity_", model_name, "_diagnostics.png")
  )
  png(path, width = 1800, height = 1500, res = 180)
  par(mfrow = c(2, 2), mar = c(4, 4, 3, 1))
  plot(model, which = 1:4, pch = 20, col = "#24557A", cex = 0.65)
  dev.off()
  message("Wrote ", path)
}

fit_sensitivity_model <- function(
  data, response, model_name, formula, include_hour
) {
  eligible <- data |>
    filter(!is.na(.data[[response]]), .data[[response]] > 0)
  excluded_zero <- sum(data[[response]] == 0, na.rm = TRUE)
  eligible <- prepare_factors(eligible, include_hour)
  model <- lm(formula, data = eligible)
  model_summary <- summary(model)
  model_aic <- AIC(model)
  model_residuals <- residuals(model)

  summary_row <- tibble(
    response = paste0("log(", response, ")"),
    model = model_name,
    n = nrow(eligible),
    zero_response_rows_excluded = excluded_zero,
    drivers = n_distinct(eligible$driver_id),
    category_reference = attr(eligible, "category_reference"),
    hour_reference = attr(eligible, "hour_reference"),
    r_squared_log_response = model_summary$r.squared,
    adjusted_r_squared_log_response = model_summary$adj.r.squared,
    rmse_log_response = sqrt(mean(model_residuals^2)),
    mae_log_response = mean(abs(model_residuals)),
    aic = model_aic
  )

  save_diagnostics(model, model_name)
  list(
    model = model,
    data = eligible,
    coefficients = clustered_coefficients(
      model, eligible, paste0("log(", response, ")"), model_name
    ),
    summary = summary_row
  )
}

total_fare <- fit_sensitivity_model(
  completed_trips,
  "trip_price_in_pound",
  "total_fare_log",
  log(trip_price_in_pound) ~
    distance_in_miles +
    passenger_trip_duration_min +
    deadhead_to_pickup_duration_min +
    category_group +
    trip_hour_group,
  include_hour = TRUE
)

engaged_hour <- fit_sensitivity_model(
  completed_trips,
  "fare_per_engaged_hour",
  "engaged_hour_log_spline",
  log(fare_per_engaged_hour) ~
    splines::ns(deadhead_to_pickup_duration_min, df = 3) +
    passenger_trip_duration_min +
    distance_in_miles +
    category_group +
    trip_hour_group,
  include_hour = TRUE
)

passenger_mile <- fit_sensitivity_model(
  completed_trips,
  "fare_per_passenger_mile",
  "passenger_mile_log_log",
  log(fare_per_passenger_mile) ~
    log(distance_in_miles) + category_group,
  include_hour = FALSE
)

results <- list(total_fare, engaged_hour, passenger_mile)

write_csv(
  map_dfr(results, "coefficients"),
  file.path(output_dir, "completed_trips_sensitivity_model_coefficients.csv")
)
write_csv(
  map_dfr(results, "summary"),
  file.path(output_dir, "completed_trips_sensitivity_model_summaries.csv")
)

# Back-transformed partial curves at reference category/hour and median numerics.
plot_theme <- theme_minimal(base_size = 12) +
  theme(
    plot.title = element_text(face = "bold", size = 15),
    plot.subtitle = element_text(colour = "grey30"),
    plot.caption = element_text(colour = "grey45", size = 9),
    panel.grid.minor = element_blank()
  )

engaged_grid <- tibble(
  deadhead_to_pickup_duration_min = seq(
    min(engaged_hour$data$deadhead_to_pickup_duration_min),
    max(engaged_hour$data$deadhead_to_pickup_duration_min),
    length.out = 150
  ),
  passenger_trip_duration_min = median(engaged_hour$data$passenger_trip_duration_min),
  distance_in_miles = median(engaged_hour$data$distance_in_miles),
  category_group = factor(
    levels(engaged_hour$data$category_group)[1],
    levels = levels(engaged_hour$data$category_group)
  ),
  trip_hour_group = factor(
    levels(engaged_hour$data$trip_hour_group)[1],
    levels = levels(engaged_hour$data$trip_hour_group)
  )
)
engaged_grid$predicted_rate <- exp(predict(engaged_hour$model, engaged_grid))

engaged_partial <- ggplot() +
  geom_point(
    data = engaged_hour$data,
    aes(deadhead_to_pickup_duration_min, fare_per_engaged_hour),
    alpha = 0.12,
    size = 0.8,
    colour = "#24557A"
  ) +
  geom_line(
    data = engaged_grid,
    aes(deadhead_to_pickup_duration_min, predicted_rate),
    colour = "#B2182B",
    linewidth = 1.2
  ) +
  labs(
    title = "Sensitivity: adjusted deadhead relationship",
    subtitle = "Log-response model with a three-df natural spline for deadhead",
    x = "Deadhead-to-pickup time (minutes)",
    y = "Fare per engaged hour (£/hour)",
    caption = paste(
      "Curve is back-transformed at reference category/hour and median distance/passenger duration.",
      "It is not a causal effect or an arithmetic-mean prediction."
    )
  ) +
  plot_theme

ggsave(
  file.path(figure_dir, "sensitivity_engaged_hour_deadhead_partial.png"),
  engaged_partial,
  width = 11,
  height = 7,
  dpi = 160,
  bg = "white"
)

mile_grid <- tibble(
  distance_in_miles = exp(seq(
    log(min(passenger_mile$data$distance_in_miles)),
    log(max(passenger_mile$data$distance_in_miles)),
    length.out = 150
  )),
  category_group = factor(
    levels(passenger_mile$data$category_group)[1],
    levels = levels(passenger_mile$data$category_group)
  )
)
mile_grid$predicted_rate <- exp(predict(passenger_mile$model, mile_grid))

mile_partial <- ggplot() +
  geom_point(
    data = passenger_mile$data,
    aes(distance_in_miles, fare_per_passenger_mile),
    alpha = 0.12,
    size = 0.8,
    colour = "#24557A"
  ) +
  geom_line(
    data = mile_grid,
    aes(distance_in_miles, predicted_rate),
    colour = "#B2182B",
    linewidth = 1.2
  ) +
  scale_x_log10() +
  labs(
    title = "Sensitivity: adjusted distance relationship",
    subtitle = "Log fare-per-mile model with log-distance and category",
    x = "Passenger-trip distance (miles; log10 axis)",
    y = "Fare per passenger mile (£/mile)",
    caption = paste(
      "Curve is back-transformed at the reference category.",
      "It is not a causal effect or an arithmetic-mean prediction."
    )
  ) +
  plot_theme

ggsave(
  file.path(figure_dir, "sensitivity_passenger_mile_distance_partial.png"),
  mile_partial,
  width = 11,
  height = 7,
  dpi = 160,
  bg = "white"
)

message("\nSensitivity model summaries:")
map_dfr(results, "summary") |>
  select(response, n, zero_response_rows_excluded, adjusted_r_squared_log_response) |>
  print(width = Inf)

message("\nKey numeric associations:")
map_dfr(results, "coefficients") |>
  filter(term %in% c(
    "distance_in_miles",
    "passenger_trip_duration_min",
    "deadhead_to_pickup_duration_min",
    "log(distance_in_miles)"
  )) |>
  select(
    model, term, estimate, conf_low, conf_high,
    percent_effect, percent_conf_low, percent_conf_high, p_value
  ) |>
  print(width = Inf)
