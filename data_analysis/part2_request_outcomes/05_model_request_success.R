#!/usr/bin/env Rscript

# Part 2: multivariable logistic associations with Finished versus any other status.
# Predictors are limited to fields plausibly available at dispatch.

suppressPackageStartupMessages(library(tidyverse))

script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
if (length(script_arg) != 1) {
  stop("Run this file with Rscript so its project directory can be located.")
}
script_path <- normalizePath(sub("^--file=", "", script_arg))
project_dir <- dirname(script_path)
input_path <- file.path(
  project_dir,
  "input",
  "request_outcomes_tidy_with_distances.csv"
)
output_dir <- file.path(project_dir, "output")
figure_dir <- file.path(output_dir, "figures")
dir.create(figure_dir, recursive = TRUE, showWarnings = FALSE)

requests <- read_csv(
  input_path,
  na = c("", "NA"),
  progress = FALSE,
  show_col_types = FALSE,
  col_types = cols(trip_id = col_character())
)

minimum_level_size <- 20L
other_level <- "Other (source level n < 20)"

pool_rare_levels <- function(x, label = other_level) {
  values <- as.character(x)
  counts <- table(values)
  rare <- names(counts)[counts < minimum_level_size]
  if_else(values %in% rare, label, values)
}

largest_level <- function(x) {
  counts <- table(x)
  names(counts)[which.max(counts)]
}

factor_with_reference <- function(x, reference = largest_level(x)) {
  factor(x, levels = c(reference, setdiff(sort(unique(x)), reference)))
}

wilson_interval <- function(successes, n, confidence = 0.95) {
  z <- qnorm(1 - (1 - confidence) / 2)
  proportion <- successes / n
  denominator <- 1 + z^2 / n
  centre <- (proportion + z^2 / (2 * n)) / denominator
  half_width <- z * sqrt(
    proportion * (1 - proportion) / n + z^2 / (4 * n^2)
  ) / denominator
  list(low = centre - half_width, high = centre + half_width)
}

success_by_group <- function(data, variable, group_type = variable) {
  result <- data |>
    mutate(group_value = as.character(.data[[variable]])) |>
    group_by(group_value) |>
    summarise(
      n = n(),
      successes = sum(trip_succeeded),
      failures = n - successes,
      success_rate = mean(trip_succeeded),
      .groups = "drop"
    )
  interval <- wilson_interval(result$successes, result$n)
  result |>
    mutate(
      group_type = group_type,
      success_rate_ci_low = interval$low,
      success_rate_ci_high = interval$high
    ) |>
    select(group_type, group_value, everything()) |>
    arrange(group_type, desc(n), group_value)
}

model_data <- requests |>
  mutate(
    category_group = pool_rare_levels(category),
    driver_group = pool_rare_levels(driver_id, "Other drivers (n < 20)"),
    trip_hour_group = pool_rare_levels(as.character(trip_hour)),
    payment_type = as.character(payment_type),
    is_scheduled = as.character(is_scheduled),
    pickup_lat_0_1deg = pickup_lat / 0.1,
    pickup_lon_0_1deg = pickup_lon / 0.1,
    dropoff_lat_0_1deg = dropoff_lat / 0.1,
    dropoff_lon_0_1deg = dropoff_lon / 0.1
  )

references <- list(
  category = largest_level(model_data$category_group),
  driver = largest_level(model_data$driver_group),
  trip_hour = largest_level(model_data$trip_hour_group),
  payment_type = largest_level(model_data$payment_type),
  is_scheduled = largest_level(model_data$is_scheduled),
  booking_day = "Mon"
)

model_data$category_group <- factor_with_reference(
  model_data$category_group, references$category
)
model_data$driver_group <- factor_with_reference(
  model_data$driver_group, references$driver
)
observed_hours <- unique(model_data$trip_hour_group)
numeric_hours <- sort(as.integer(setdiff(observed_hours, other_level)))
hour_levels <- c(
  as.character(numeric_hours),
  if (other_level %in% observed_hours) other_level
)
model_data$trip_hour_group <- factor(
  model_data$trip_hour_group,
  levels = c(references$trip_hour, setdiff(hour_levels, references$trip_hour))
)
model_data$payment_type <- factor_with_reference(
  model_data$payment_type, references$payment_type
)
model_data$is_scheduled <- factor_with_reference(
  model_data$is_scheduled, references$is_scheduled
)
model_data$booking_day_of_week <- factor(
  model_data$booking_day_of_week,
  levels = c("Mon", "Tue", "Wed", "Thu", "Fri", "Sat")
)

# Vehicle ID/model are not included alongside driver fixed effects: each driver
# effectively has one vehicle/model, so these effects are not separately identified.
driver_vehicle_structure <- model_data |>
  group_by(driver_id) |>
  summarise(
    n_requests = n(),
    vehicles = n_distinct(vehicle_id),
    vehicle_models = n_distinct(vehicle_model),
    .groups = "drop"
  )
write_csv(
  driver_vehicle_structure,
  file.path(output_dir, "request_success_driver_vehicle_structure.csv")
)

formula <- trip_succeeded ~
  street_distance_miles +
  pickup_lat_0_1deg + pickup_lon_0_1deg +
  dropoff_lat_0_1deg + dropoff_lon_0_1deg +
  category_group +
  trip_hour_group +
  booking_day_of_week +
  is_scheduled +
  payment_type +
  driver_group

model <- glm(formula, data = model_data, family = binomial(link = "logit"))
if (!model$converged) {
  stop("Logistic model did not converge")
}

model_matrix <- model.matrix(model)
matrix_rank <- qr(model_matrix)$rank
if (matrix_rank < ncol(model_matrix)) {
  stop("Model matrix is rank deficient; inspect aliased terms before inference")
}

probabilities <- predict(model, type = "response")
observed <- as.integer(model_data$trip_succeeded)
success_count <- sum(observed)
failure_count <- length(observed) - success_count
ranks <- rank(probabilities, ties.method = "average")
auc <- (
  sum(ranks[observed == 1]) - success_count * (success_count + 1) / 2
) / (success_count * failure_count)
brier <- mean((probabilities - observed)^2)
tjur <- mean(probabilities[observed == 1]) - mean(probabilities[observed == 0])

covariance <- sandwich::vcovCL(model, cluster = model_data$driver_id)
estimates <- coef(model)
standard_errors <- sqrt(diag(covariance))
cluster_df <- n_distinct(model_data$driver_id) - 1L
critical_value <- qt(0.975, df = cluster_df)

coefficients <- tibble(
  term = names(estimates),
  log_odds_estimate = estimates,
  std_error_driver_clustered = standard_errors,
  statistic = estimates / standard_errors,
  p_value = if_else(
    str_detect(term, "^driver_group"),
    NA_real_,
    2 * pt(-abs(estimates / standard_errors), df = cluster_df)
  ),
  conf_low_log_odds = estimates - critical_value * standard_errors,
  conf_high_log_odds = estimates + critical_value * standard_errors,
  odds_ratio = exp(estimates),
  odds_ratio_conf_low = exp(conf_low_log_odds),
  odds_ratio_conf_high = exp(conf_high_log_odds),
  driver_clusters = n_distinct(model_data$driver_id),
  cluster_df = cluster_df
) |>
  mutate(
    p_value_bh = {
      adjusted <- rep(NA_real_, length(p_value))
      eligible <- !str_detect(term, "^driver_group") & !is.na(p_value)
      adjusted[eligible] <- p.adjust(p_value[eligible], method = "BH")
      adjusted
    },
    interpretation = case_when(
      term == "(Intercept)" ~ "Log-odds intercept; not an operational effect",
      term == "street_distance_miles" ~ "Odds ratio per additional street mile, holding other terms constant",
      str_detect(term, "_0_1deg$") ~ "Odds ratio per 0.1-degree coordinate increase, holding other terms constant",
      str_detect(term, "^driver_group") ~ "Driver fixed-effect control; cluster-robust inference is not reported for cluster-specific effects",
      TRUE ~ "Categorical odds-ratio contrast against the model reference level"
    ),
    across(
      c(
        std_error_driver_clustered, statistic, p_value,
        conf_low_log_odds, conf_high_log_odds,
        odds_ratio_conf_low, odds_ratio_conf_high
      ),
      ~ if_else(str_detect(term, "^driver_group"), NA_real_, .x)
    )
  )
write_csv(
  coefficients,
  file.path(output_dir, "request_success_logistic_coefficients.csv")
)

summary_table <- tibble(
  metric = c(
    "requests", "successes", "failures", "success_rate", "drivers",
    "model_parameters", "model_matrix_rank", "converged", "iterations",
    "null_deviance", "residual_deviance", "aic", "bic",
    "mcfadden_pseudo_r_squared", "tjur_r_squared", "brier_score", "roc_auc",
    "category_reference", "driver_reference", "trip_hour_reference",
    "day_reference", "payment_reference", "scheduled_reference"
  ),
  value = c(
    nrow(model_data), success_count, failure_count, mean(observed),
    n_distinct(model_data$driver_id), length(estimates), matrix_rank,
    model$converged, model$iter, model$null.deviance, model$deviance,
    AIC(model), BIC(model), 1 - model$deviance / model$null.deviance,
    tjur, brier, auc,
    references$category, references$driver, references$trip_hour,
    references$booking_day, references$payment_type, references$is_scheduled
  )
)
write_csv(
  summary_table,
  file.path(output_dir, "request_success_logistic_model_summary.csv")
)

numeric_terms <- c(
  "street_distance_miles", "pickup_lat_0_1deg", "pickup_lon_0_1deg",
  "dropoff_lat_0_1deg", "dropoff_lon_0_1deg"
)
numeric_vif <- tibble(term = numeric_terms) |>
  rowwise() |>
  mutate(
    vif = {
      other_terms <- setdiff(numeric_terms, term)
      response_formula <- reformulate(other_terms, response = term)
      r_squared <- summary(lm(response_formula, data = model_data))$r.squared
      1 / (1 - r_squared)
    }
  ) |>
  ungroup()
write_csv(
  numeric_vif,
  file.path(output_dir, "request_success_numeric_vif.csv")
)

# Pre-specified predictor-group Wald tests. These assess joint adjusted
# associations without iterative p-value-based variable elimination.
predictor_group_patterns <- list(
  street_distance = "^street_distance_miles$",
  pickup_coordinates = "^pickup_(lat|lon)_0_1deg$",
  dropoff_coordinates = "^dropoff_(lat|lon)_0_1deg$",
  category = "^category_group",
  trip_hour = "^trip_hour_group",
  booking_day = "^booking_day_of_week",
  scheduled_status = "^is_scheduled",
  payment_type = "^payment_type"
)
predictor_group_tests <- map_dfr(
  names(predictor_group_patterns),
  function(group_name) {
    indices <- grep(
      predictor_group_patterns[[group_name]],
      names(estimates)
    )
    group_beta <- estimates[indices]
    group_vcov <- covariance[indices, indices]
    chi_square <- as.numeric(t(group_beta) %*% solve(group_vcov, group_beta))
    degrees_freedom <- length(indices)
    f_statistic <- chi_square / degrees_freedom
    tibble(
      predictor_group = group_name,
      terms = degrees_freedom,
      wald_chi_square = chi_square,
      f_statistic = f_statistic,
      numerator_df = degrees_freedom,
      denominator_df = cluster_df,
      p_value = pf(
        f_statistic,
        degrees_freedom,
        cluster_df,
        lower.tail = FALSE
      )
    )
  }
) |>
  mutate(p_value_bh = p.adjust(p_value, method = "BH")) |>
  arrange(p_value)
write_csv(
  predictor_group_tests,
  file.path(output_dir, "request_success_predictor_group_tests.csv")
)

predictions <- model_data |>
  select(
    trip_id, status, trip_succeeded, driver_id, category,
    street_distance_miles, trip_hour, booking_day_of_week
  ) |>
  mutate(
    success_probability = probabilities,
    fitted_log_odds = predict(model, type = "link"),
    pearson_residual = residuals(model, type = "pearson"),
    cooks_distance = cooks.distance(model)
  )
write_csv(
  predictions,
  file.path(output_dir, "request_success_predictions.csv")
)

influential <- predictions |>
  arrange(desc(cooks_distance)) |>
  slice_head(n = 30)
write_csv(
  influential,
  file.path(output_dir, "request_success_influential_observations.csv")
)

# Grouped raw success rates; sparse groups are retained with counts and Wilson CIs.
requests_with_bands <- requests |>
  mutate(
    street_distance_band = cut(
      street_distance_miles,
      breaks = c(-.Machine$double.eps, 1, 2, 5, 10, 20, Inf),
      labels = c("0–1", "1–2", "2–5", "5–10", "10–20", ">20"),
      include.lowest = TRUE
    )
  )

grouped_rates <- bind_rows(
  success_by_group(requests_with_bands, "street_distance_band"),
  success_by_group(requests_with_bands, "category"),
  success_by_group(requests_with_bands, "trip_hour"),
  success_by_group(requests_with_bands, "booking_day_of_week"),
  success_by_group(requests_with_bands, "is_scheduled"),
  success_by_group(requests_with_bands, "payment_type"),
  success_by_group(requests_with_bands, "driver_id")
)
write_csv(
  grouped_rates,
  file.path(output_dir, "request_success_rates_by_group.csv")
)

status_summary <- requests |>
  group_by(status) |>
  summarise(
    n = n(),
    share_of_requests = n() / nrow(requests),
    successes = sum(trip_succeeded),
    median_street_distance_miles = median(street_distance_miles),
    .groups = "drop"
  ) |>
  arrange(desc(n))
write_csv(
  status_summary,
  file.path(output_dir, "request_success_status_summary.csv")
)

post_dispatch_fields <- c(
  "deadhead_to_pickup_duration_min",
  "passenger_trip_duration_min",
  "distance_in_miles",
  "trip_price_in_pound"
)
post_dispatch_missingness <- requests |>
  group_by(status) |>
  summarise(
    n = n(),
    across(
      all_of(post_dispatch_fields),
      ~ sum(!is.na(.x)),
      .names = "n_present_{.col}"
    ),
    .groups = "drop"
  ) |>
  pivot_longer(
    starts_with("n_present_"),
    names_to = "field",
    names_prefix = "n_present_",
    values_to = "n_present"
  ) |>
  mutate(share_present = n_present / n)
write_csv(
  post_dispatch_missingness,
  file.path(output_dir, "request_success_post_dispatch_missingness.csv")
)

calibration <- predictions |>
  mutate(probability_bin = ntile(success_probability, 10L)) |>
  group_by(probability_bin) |>
  summarise(
    n = n(),
    mean_predicted_probability = mean(success_probability),
    successes = sum(trip_succeeded),
    observed_success_rate = mean(trip_succeeded),
    .groups = "drop"
  )
calibration_interval <- wilson_interval(calibration$successes, calibration$n)
calibration <- calibration |>
  mutate(
    observed_ci_low = calibration_interval$low,
    observed_ci_high = calibration_interval$high
  )
write_csv(
  calibration,
  file.path(output_dir, "request_success_calibration_by_decile.csv")
)

plot_theme <- theme_minimal(base_size = 12) +
  theme(
    plot.title = element_text(face = "bold", size = 15),
    plot.subtitle = element_text(colour = "grey30"),
    plot.caption = element_text(colour = "grey45", size = 9),
    panel.grid.minor = element_blank()
  )

distance_rates <- grouped_rates |>
  filter(group_type == "street_distance_band") |>
  mutate(
    group_value = factor(
      group_value,
      levels = c("0–1", "1–2", "2–5", "5–10", "10–20", ">20")
    )
  )

distance_plot <- ggplot(
  distance_rates,
  aes(group_value, success_rate, group = 1)
) +
  geom_line(colour = "#24557A", linewidth = 1) +
  geom_point(colour = "#24557A", size = 2.5) +
  geom_errorbar(
    aes(ymin = success_rate_ci_low, ymax = success_rate_ci_high),
    width = 0.15,
    colour = "#24557A"
  ) +
  geom_text(aes(label = paste0("n=", n)), vjust = -1.8, size = 3.2) +
  scale_y_continuous(labels = scales::percent_format(accuracy = 1), limits = c(0, NA)) +
  labs(
    title = "Raw request success by OSRM street distance",
    subtitle = "Finished versus any other status; error bars are 95% Wilson intervals",
    x = "Street-distance band (miles)",
    y = "Observed success rate",
    caption = "Descriptive, unadjusted associations. Distances are available for every request."
  ) +
  plot_theme

ggsave(
  file.path(figure_dir, "request_success_by_street_distance.png"),
  distance_plot,
  width = 10,
  height = 6.5,
  dpi = 160,
  bg = "white"
)

category_rates <- grouped_rates |>
  filter(group_type == "category", n >= minimum_level_size) |>
  mutate(group_value = reorder(group_value, success_rate))

category_plot <- ggplot(category_rates, aes(group_value, success_rate)) +
  geom_point(colour = "#24557A", size = 2.5) +
  geom_errorbar(
    aes(ymin = success_rate_ci_low, ymax = success_rate_ci_high),
    width = 0.15,
    colour = "#24557A"
  ) +
  geom_text(aes(label = paste0("n=", n)), hjust = -0.25, size = 3.1) +
  coord_flip(clip = "off") +
  scale_y_continuous(labels = scales::percent_format(accuracy = 1), limits = c(0, NA)) +
  labs(
    title = "Raw request success by service category",
    subtitle = "Categories with at least 20 requests; 95% Wilson intervals",
    x = NULL,
    y = "Observed success rate",
    caption = "Unadjusted associations; category combines product and geography."
  ) +
  plot_theme +
  theme(plot.margin = margin(10, 55, 10, 10))

ggsave(
  file.path(figure_dir, "request_success_by_category.png"),
  category_plot,
  width = 11,
  height = 8,
  dpi = 160,
  bg = "white"
)

hour_rates <- grouped_rates |>
  filter(group_type == "trip_hour") |>
  mutate(hour = as.integer(group_value)) |>
  arrange(hour)

hour_plot <- ggplot(hour_rates, aes(hour, success_rate)) +
  geom_line(colour = "#24557A", linewidth = 1) +
  geom_point(colour = "#24557A", size = 2) +
  geom_errorbar(
    aes(ymin = success_rate_ci_low, ymax = success_rate_ci_high),
    width = 0.15,
    colour = "#24557A"
  ) +
  scale_x_continuous(breaks = seq(0, 23, 2)) +
  scale_y_continuous(labels = scales::percent_format(accuracy = 1), limits = c(0, NA)) +
  labs(
    title = "Raw request success by booking hour",
    subtitle = "Finished versus any other status; 95% Wilson intervals",
    x = "Booking hour",
    y = "Observed success rate",
    caption = "Unadjusted associations; some early-morning hours contain few requests."
  ) +
  plot_theme

ggsave(
  file.path(figure_dir, "request_success_by_trip_hour.png"),
  hour_plot,
  width = 11,
  height = 6.5,
  dpi = 160,
  bg = "white"
)

# Slide-ready copies of the plotted grouped rates. Percentages and explicit
# interval widths let pgfplots reproduce the ggplot2 points/error bars
# without refitting or recalculating Wilson intervals in TeX.
slide_plot_dir <- file.path(output_dir, "plot_data")
dir.create(slide_plot_dir, recursive = TRUE, showWarnings = FALSE)

write_slide_rates <- function(data, filename) {
  write_csv(
    data,
    file.path(slide_plot_dir, filename)
  )
}

slide_distance_rates <- distance_rates |>
  arrange(group_value) |>
  mutate(
    pos = row_number(),
    label = gsub("–", "-", group_value),
    label_n = paste0(label, " (n=", n, ")"),
    rate_pct = 100 * success_rate,
    low_pct = 100 * success_rate_ci_low,
    high_pct = 100 * success_rate_ci_high,
    err_minus = rate_pct - low_pct,
    err_plus = high_pct - rate_pct,
    point_label = paste0("n=", n)
  ) |>
  select(
    pos,
    label,
    label_n,
    point_label,
    rate_pct,
    low_pct,
    high_pct,
    err_minus,
    err_plus,
    n,
    successes,
    failures
  )
write_slide_rates(slide_distance_rates, "request_success_by_street_distance_points.csv")

slide_category_rates <- category_rates |>
  arrange(success_rate, group_value) |>
  mutate(
    pos = row_number(),
    label = group_value,
    label_n = paste0(label, " (n=", n, ")"),
    label_tex = gsub("&", "\\&", label_n, fixed = TRUE),
    rate_pct = 100 * success_rate,
    low_pct = 100 * success_rate_ci_low,
    high_pct = 100 * success_rate_ci_high,
    err_minus = rate_pct - low_pct,
    err_plus = high_pct - rate_pct
  ) |>
  select(
    pos,
    label,
    label_n,
    label_tex,
    rate_pct,
    low_pct,
    high_pct,
    err_minus,
    err_plus,
    n,
    successes,
    failures
  )
write_slide_rates(slide_category_rates, "request_success_by_category_points.csv")

slide_hour_rates <- hour_rates |>
  mutate(
    rate_pct = 100 * success_rate,
    low_pct = 100 * success_rate_ci_low,
    high_pct = 100 * success_rate_ci_high,
    err_minus = rate_pct - low_pct,
    err_plus = high_pct - rate_pct
  ) |>
  select(
    hour,
    rate_pct,
    low_pct,
    high_pct,
    err_minus,
    err_plus,
    n,
    successes,
    failures
  )
write_slide_rates(slide_hour_rates, "request_success_by_trip_hour_points.csv")

calibration_plot <- ggplot(
  calibration,
  aes(mean_predicted_probability, observed_success_rate)
) +
  geom_abline(
    intercept = 0,
    slope = 1,
    linetype = "dashed",
    colour = "grey45"
  ) +
  geom_line(colour = "#24557A", linewidth = 1) +
  geom_point(colour = "#24557A", size = 2.5) +
  geom_errorbar(
    aes(ymin = observed_ci_low, ymax = observed_ci_high),
    width = 0.008,
    colour = "#24557A"
  ) +
  scale_x_continuous(labels = scales::percent_format(accuracy = 1), limits = c(0, 1)) +
  scale_y_continuous(labels = scales::percent_format(accuracy = 1), limits = c(0, 1)) +
  labs(
    title = "Logistic-model calibration by predicted-probability decile",
    subtitle = "In-sample calibration with 95% Wilson intervals for observed rates",
    x = "Mean predicted success probability",
    y = "Observed success rate",
    caption = "Calibration is descriptive; driver-held-out or temporal validation would be needed for prediction claims."
  ) +
  plot_theme

ggsave(
  file.path(figure_dir, "request_success_logistic_calibration.png"),
  calibration_plot,
  width = 9,
  height = 7,
  dpi = 160,
  bg = "white"
)

# Nonlinear sensitivity: the raw distance plot is U-shaped, so a single linear
# log-odds slope may average opposite short- and long-distance patterns.
spline_formula <- update(
  formula,
  . ~ . - street_distance_miles + splines::ns(street_distance_miles, df = 3)
)
spline_model <- glm(
  spline_formula,
  data = model_data,
  family = binomial(link = "logit")
)
if (!spline_model$converged) {
  stop("Spline logistic model did not converge")
}
spline_matrix <- model.matrix(spline_model)
if (qr(spline_matrix)$rank < ncol(spline_matrix)) {
  stop("Spline model matrix is rank deficient")
}

spline_probabilities <- predict(spline_model, type = "response")
spline_covariance <- sandwich::vcovCL(
  spline_model,
  cluster = model_data$driver_id
)
spline_estimates <- coef(spline_model)
spline_standard_errors <- sqrt(diag(spline_covariance))
spline_coefficients <- tibble(
  term = names(spline_estimates),
  log_odds_estimate = spline_estimates,
  std_error_driver_clustered = spline_standard_errors,
  statistic = spline_estimates / spline_standard_errors,
  p_value = if_else(
    str_detect(term, "^driver_group"),
    NA_real_,
    2 * pt(
      -abs(spline_estimates / spline_standard_errors),
      df = cluster_df
    )
  ),
  conf_low_log_odds = spline_estimates - critical_value * spline_standard_errors,
  conf_high_log_odds = spline_estimates + critical_value * spline_standard_errors
) |>
  mutate(
    is_spline_basis = str_detect(term, "ns\\(street_distance_miles"),
    odds_ratio = if_else(is_spline_basis, NA_real_, exp(log_odds_estimate)),
    odds_ratio_conf_low = if_else(
      is_spline_basis,
      NA_real_,
      exp(conf_low_log_odds)
    ),
    odds_ratio_conf_high = if_else(
      is_spline_basis,
      NA_real_,
      exp(conf_high_log_odds)
    ),
    p_value_bh = {
      adjusted <- rep(NA_real_, length(p_value))
      eligible <- !str_detect(term, "^driver_group") & !is.na(p_value)
      adjusted[eligible] <- p.adjust(p_value[eligible], method = "BH")
      adjusted
    },
    interpretation = case_when(
      is_spline_basis ~
        "Spline basis term; interpret the joint test and adjusted curve, not this coefficient",
      str_detect(term, "^driver_group") ~
        "Driver fixed-effect control; cluster-robust inference is not reported",
      TRUE ~ "Adjusted categorical/numeric association under the distance-spline model"
    ),
    across(
      c(
        std_error_driver_clustered, statistic, p_value,
        conf_low_log_odds, conf_high_log_odds,
        odds_ratio_conf_low, odds_ratio_conf_high
      ),
      ~ if_else(str_detect(term, "^driver_group"), NA_real_, .x)
    )
  ) |>
  select(-is_spline_basis)
write_csv(
  spline_coefficients,
  file.path(output_dir, "request_success_logistic_spline_coefficients.csv")
)

binary_auc <- function(probability, outcome) {
  n_success <- sum(outcome)
  n_failure <- length(outcome) - n_success
  probability_rank <- rank(probability, ties.method = "average")
  (
    sum(probability_rank[outcome == 1]) - n_success * (n_success + 1) / 2
  ) / (n_success * n_failure)
}

model_comparison <- tibble(
  model_name = c("linear_distance", "natural_spline_distance_3df"),
  n = c(nrow(model_data), nrow(model_data)),
  parameters = c(length(coef(model)), length(coef(spline_model))),
  deviance = c(model$deviance, spline_model$deviance),
  aic = c(AIC(model), AIC(spline_model)),
  bic = c(BIC(model), BIC(spline_model)),
  mcfadden_pseudo_r_squared = c(
    1 - model$deviance / model$null.deviance,
    1 - spline_model$deviance / spline_model$null.deviance
  ),
  tjur_r_squared = c(
    mean(probabilities[observed == 1]) - mean(probabilities[observed == 0]),
    mean(spline_probabilities[observed == 1]) -
      mean(spline_probabilities[observed == 0])
  ),
  brier_score = c(
    mean((probabilities - observed)^2),
    mean((spline_probabilities - observed)^2)
  ),
  roc_auc = c(
    binary_auc(probabilities, observed),
    binary_auc(spline_probabilities, observed)
  )
)
write_csv(
  model_comparison,
  file.path(output_dir, "request_success_model_comparison.csv")
)

spline_terms <- grep(
  "ns\\(street_distance_miles",
  names(spline_estimates)
)
spline_beta <- spline_estimates[spline_terms]
spline_vcov <- spline_covariance[spline_terms, spline_terms]
spline_wald_chisq <- as.numeric(
  t(spline_beta) %*% solve(spline_vcov, spline_beta)
)
spline_joint_test <- tibble(
  test = c("driver_clustered_joint_wald", "nested_likelihood_ratio_descriptive"),
  statistic = c(
    spline_wald_chisq,
    model$deviance - spline_model$deviance
  ),
  df = c(
    length(spline_terms),
    model$df.residual - spline_model$df.residual
  ),
  p_value = c(
    pchisq(spline_wald_chisq, length(spline_terms), lower.tail = FALSE),
    pchisq(
      model$deviance - spline_model$deviance,
      model$df.residual - spline_model$df.residual,
      lower.tail = FALSE
    )
  ),
  note = c(
    "Joint test of all three street-distance spline basis terms",
    "Nested Gaussian-likelihood comparison; secondary to clustered Wald inference"
  )
)
write_csv(
  spline_joint_test,
  file.path(output_dir, "request_success_distance_spline_joint_test.csv")
)

# Standardize predictions over all observed requests rather than plotting only
# the reference driver. Limit the display to the 99th percentile to avoid
# presenting sparse extreme-distance extrapolations.
distance_grid <- seq(
  min(model_data$street_distance_miles),
  quantile(model_data$street_distance_miles, 0.99),
  length.out = 100
)
standardized_predictions <- map_dfr(
  distance_grid,
  function(distance) {
    scenario <- model_data |>
      mutate(street_distance_miles = distance)
    tibble(
      street_distance_miles = distance,
      `Linear distance` = mean(predict(model, scenario, type = "response")),
      `Natural spline (3 df)` = mean(
        predict(spline_model, scenario, type = "response")
      )
    )
  }
)
partial_curves <- standardized_predictions |>
  pivot_longer(
    -street_distance_miles,
    names_to = "model",
    values_to = "predicted_success_probability"
  )
write_csv(
  partial_curves,
  file.path(output_dir, "request_success_distance_partial_curves.csv")
)

partial_plot <- ggplot(
  partial_curves,
  aes(street_distance_miles, predicted_success_probability, colour = model)
) +
  geom_line(linewidth = 1.2) +
  scale_colour_manual(values = c("#24557A", "#B2182B")) +
  scale_y_continuous(labels = scales::percent_format(accuracy = 1)) +
  labs(
    title = "Adjusted success probability by street distance",
    subtitle = "Linear and natural-spline logistic models",
    x = "OSRM street distance (miles)",
    y = "Predicted success probability",
    colour = NULL,
    caption = str_wrap(
      paste(
        "Predictions are averaged over all observed requests at each distance and shown through the 99th percentile.",
        "These are model-standardized associations, not causal effects."
      ),
      width = 105
    )
  ) +
  plot_theme

ggsave(
  file.path(figure_dir, "request_success_distance_partial_curves.png"),
  partial_plot,
  width = 10,
  height = 6.5,
  dpi = 160,
  bg = "white"
)

message("\nDistance-model comparison:")
print(model_comparison, width = Inf)
message("\nDistance spline joint tests:")
print(spline_joint_test, width = Inf)

message("\nModel summary:")
summary_table |>
  filter(metric %in% c(
    "requests", "success_rate", "drivers", "model_parameters",
    "mcfadden_pseudo_r_squared", "tjur_r_squared", "brier_score", "roc_auc"
  )) |>
  print(width = Inf)

message("\nNon-driver model terms:")
coefficients |>
  filter(!str_detect(term, "^(\\(Intercept\\)|driver_group)")) |>
  select(
    term, odds_ratio, odds_ratio_conf_low, odds_ratio_conf_high,
    p_value, p_value_bh
  ) |>
  print(n = 100, width = Inf)
