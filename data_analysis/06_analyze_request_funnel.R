#!/usr/bin/env Rscript

# Part 2 funnel: response -> acceptance among responders -> completion among accepted.
# Status defines stages because a small number of acceptance timestamps conflict with status.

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

accepted_statuses <- c(
  "Finished", "Rider cancelled", "Driver cancelled", "Rider did not show"
)
responded_statuses <- c(
  accepted_statuses, "Driver rejected"
)

model_data <- requests |>
  mutate(
    driver_responded = status %in% responded_statuses,
    driver_accepted = status %in% accepted_statuses,
    finished_given_acceptance = trip_succeeded,
    distance_band = cut(
      street_distance_miles,
      breaks = c(-.Machine$double.eps, 1, 2, 5, 10, 20, Inf),
      labels = c("0–1", "1–2", "2–5", "5–10", "10–20", ">20"),
      include.lowest = TRUE
    )
  )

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

rate_row <- function(stage, eligible, events) {
  interval <- wilson_interval(events, eligible)
  tibble(
    stage = stage,
    eligible_requests = eligible,
    events = events,
    event_rate = events / eligible,
    rate_ci_low = interval$low,
    rate_ci_high = interval$high
  )
}

n_requests <- nrow(model_data)
n_responded <- sum(model_data$driver_responded)
n_accepted <- sum(model_data$driver_accepted)
n_finished <- sum(model_data$trip_succeeded)

stage_summary <- bind_rows(
  rate_row("Driver responded", n_requests, n_responded),
  rate_row("Accepted among responders", n_responded, n_accepted),
  rate_row("Finished among accepted", n_accepted, n_finished),
  rate_row("Finished overall", n_requests, n_finished)
)
write_csv(
  stage_summary,
  file.path(output_dir, "request_funnel_stage_summary.csv")
)

status_summary <- model_data |>
  group_by(status) |>
  summarise(
    requests = n(),
    share_of_all_requests = n() / n_requests,
    .groups = "drop"
  ) |>
  mutate(
    share_of_failures = if_else(
      status == "Finished",
      NA_real_,
      requests / sum(requests[status != "Finished"])
    )
  ) |>
  arrange(desc(requests))
write_csv(
  status_summary,
  file.path(output_dir, "request_funnel_status_composition.csv")
)

# Raw conditional rates for arbitrary grouping variables.
funnel_rates_for_variable <- function(data, variable, group_type = variable) {
  data |>
    mutate(group_value = as.character(.data[[variable]])) |>
    group_by(group_value) |>
    summarise(
      requests = n(),
      responded = sum(driver_responded),
      accepted = sum(driver_accepted),
      finished = sum(trip_succeeded),
      rider_cancelled = sum(status == "Rider cancelled"),
      driver_cancelled = sum(status == "Driver cancelled"),
      rider_no_show = sum(status == "Rider did not show"),
      .groups = "drop"
    ) |>
    transmute(
      group_type = group_type,
      group_value,
      requests,
      stage = "Driver responded",
      eligible_requests = requests,
      events = responded,
      event_rate = responded / requests
    ) |>
    bind_rows(
      data |>
        mutate(group_value = as.character(.data[[variable]])) |>
        group_by(group_value) |>
        summarise(
          responders = sum(driver_responded),
          accepted = sum(driver_accepted),
          .groups = "drop"
        ) |>
        transmute(
          group_type = group_type,
          group_value,
          requests = responders,
          stage = "Accepted among responders",
          eligible_requests = responders,
          events = accepted,
          event_rate = accepted / responders
        )
    ) |>
    bind_rows(
      data |>
        mutate(group_value = as.character(.data[[variable]])) |>
        group_by(group_value) |>
        summarise(
          accepted = sum(driver_accepted),
          finished = sum(trip_succeeded),
          .groups = "drop"
        ) |>
        transmute(
          group_type = group_type,
          group_value,
          requests = accepted,
          stage = "Finished among accepted",
          eligible_requests = accepted,
          events = finished,
          event_rate = finished / accepted
        )
    ) |>
    filter(eligible_requests > 0) |>
    mutate(
      rate_ci_low = wilson_interval(events, eligible_requests)$low,
      rate_ci_high = wilson_interval(events, eligible_requests)$high
    )
}

funnel_rates <- bind_rows(
  funnel_rates_for_variable(model_data, "distance_band"),
  funnel_rates_for_variable(model_data, "category"),
  funnel_rates_for_variable(model_data, "trip_hour"),
  funnel_rates_for_variable(model_data, "booking_day_of_week"),
  funnel_rates_for_variable(model_data, "driver_id")
)
write_csv(
  funnel_rates,
  file.path(output_dir, "request_funnel_rates_by_group.csv")
)

# Use the same global pooling/references as the overall-success model so stage
# coefficients can be compared descriptively without changing category definitions.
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

model_data <- model_data |>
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

predictor_terms <- c(
  "street_distance_miles",
  "pickup_lat_0_1deg", "pickup_lon_0_1deg",
  "dropoff_lat_0_1deg", "dropoff_lon_0_1deg",
  "category_group", "trip_hour_group", "booking_day_of_week",
  "is_scheduled", "payment_type", "driver_group"
)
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

binary_auc <- function(probability, outcome) {
  n_event <- sum(outcome)
  n_nonevent <- length(outcome) - n_event
  probability_rank <- rank(probability, ties.method = "average")
  (
    sum(probability_rank[outcome == 1]) - n_event * (n_event + 1) / 2
  ) / (n_event * n_nonevent)
}

fit_stage <- function(stage_name, data, outcome) {
  stage_data <- data |>
    mutate(across(where(is.factor), droplevels))
  stage_formula <- reformulate(predictor_terms, response = outcome)
  fit <- glm(stage_formula, data = stage_data, family = binomial(link = "logit"))
  if (!fit$converged) {
    stop(stage_name, " did not converge")
  }
  fit_matrix <- model.matrix(fit)
  if (qr(fit_matrix)$rank < ncol(fit_matrix)) {
    stop(stage_name, " has a rank-deficient model matrix")
  }

  outcome_values <- as.integer(stage_data[[outcome]])
  probabilities <- predict(fit, type = "response")
  estimates <- coef(fit)
  covariance <- sandwich::vcovCL(fit, cluster = stage_data$driver_id)
  standard_errors <- sqrt(diag(covariance))
  cluster_df <- n_distinct(stage_data$driver_id) - 1L
  critical_value <- qt(0.975, df = cluster_df)

  coefficients <- tibble(
    stage = stage_name,
    term = names(estimates),
    log_odds_estimate = estimates,
    std_error_driver_clustered = standard_errors,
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
    driver_clusters = n_distinct(stage_data$driver_id)
  ) |>
    mutate(
      p_value_bh = {
        adjusted <- rep(NA_real_, length(p_value))
        eligible <- !str_detect(term, "^driver_group") & !is.na(p_value)
        adjusted[eligible] <- p.adjust(p_value[eligible], method = "BH")
        adjusted
      },
      across(
        c(
          std_error_driver_clustered, p_value,
          conf_low_log_odds, conf_high_log_odds,
          odds_ratio_conf_low, odds_ratio_conf_high
        ),
        ~ if_else(str_detect(term, "^driver_group"), NA_real_, .x)
      )
    )

  group_tests <- map_dfr(
    names(predictor_group_patterns),
    function(group_name) {
      indices <- grep(predictor_group_patterns[[group_name]], names(estimates))
      beta <- estimates[indices]
      vcov <- covariance[indices, indices]
      chi_square <- as.numeric(t(beta) %*% solve(vcov, beta))
      degrees_freedom <- length(indices)
      f_statistic <- chi_square / degrees_freedom
      tibble(
        stage = stage_name,
        predictor_group = group_name,
        terms = degrees_freedom,
        wald_chi_square = chi_square,
        f_statistic = f_statistic,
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
    mutate(p_value_bh = p.adjust(p_value, method = "BH"))

  summary <- tibble(
    stage = stage_name,
    requests = nrow(stage_data),
    events = sum(outcome_values),
    non_events = nrow(stage_data) - sum(outcome_values),
    event_rate = mean(outcome_values),
    drivers = n_distinct(stage_data$driver_id),
    parameters = length(estimates),
    aic = AIC(fit),
    bic = BIC(fit),
    mcfadden_pseudo_r_squared = 1 - fit$deviance / fit$null.deviance,
    tjur_r_squared = mean(probabilities[outcome_values == 1]) -
      mean(probabilities[outcome_values == 0]),
    brier_score = mean((probabilities - outcome_values)^2),
    roc_auc = binary_auc(probabilities, outcome_values)
  )

  calibration <- stage_data |>
    transmute(
      trip_id,
      observed = outcome_values,
      probability = probabilities
    ) |>
    mutate(probability_bin = ntile(probability, 10L)) |>
    group_by(probability_bin) |>
    summarise(
      n = n(),
      mean_predicted_probability = mean(probability),
      events = sum(observed),
      observed_event_rate = mean(observed),
      .groups = "drop"
    ) |>
    mutate(stage = stage_name)

  list(
    coefficients = coefficients,
    group_tests = group_tests,
    summary = summary,
    calibration = calibration
  )
}

stage_fits <- list(
  fit_stage("Driver responded", model_data, "driver_responded"),
  fit_stage(
    "Accepted among responders",
    model_data |> filter(driver_responded),
    "driver_accepted"
  ),
  fit_stage(
    "Finished among accepted",
    model_data |> filter(driver_accepted),
    "finished_given_acceptance"
  )
)

funnel_coefficients <- map_dfr(stage_fits, "coefficients")
funnel_group_tests <- map_dfr(stage_fits, "group_tests") |>
  arrange(stage, p_value)
funnel_model_summaries <- map_dfr(stage_fits, "summary")
funnel_calibration <- map_dfr(stage_fits, "calibration") |>
  mutate(
    rate_ci_low = wilson_interval(events, n)$low,
    rate_ci_high = wilson_interval(events, n)$high
  )

write_csv(
  funnel_coefficients,
  file.path(output_dir, "request_funnel_logistic_coefficients.csv")
)
write_csv(
  funnel_group_tests,
  file.path(output_dir, "request_funnel_predictor_group_tests.csv")
)
write_csv(
  funnel_model_summaries,
  file.path(output_dir, "request_funnel_model_summaries.csv")
)
write_csv(
  funnel_calibration,
  file.path(output_dir, "request_funnel_calibration_by_decile.csv")
)

stage_order <- c(
  "Driver responded", "Accepted among responders", "Finished among accepted"
)
plot_theme <- theme_minimal(base_size = 12) +
  theme(
    plot.title = element_text(face = "bold", size = 15),
    plot.subtitle = element_text(colour = "grey30"),
    plot.caption = element_text(colour = "grey45", size = 9),
    panel.grid.minor = element_blank()
  )

funnel_plot_data <- stage_summary |>
  filter(stage != "Finished overall") |>
  mutate(
    stage = factor(stage, levels = rev(stage_order)),
    label = paste0(
      format(events, big.mark = ","),
      " (", scales::percent(event_rate, accuracy = 0.1), ")"
    )
  )

funnel_plot <- ggplot(funnel_plot_data, aes(stage, event_rate)) +
  geom_col(fill = "#24557A", width = 0.65) +
  geom_text(aes(label = label), hjust = -0.1, size = 4) +
  coord_flip(clip = "off") +
  scale_y_continuous(
    labels = scales::percent_format(accuracy = 1),
    limits = c(0, 1.12),
    expand = expansion(mult = c(0, 0))
  ) +
  labs(
    title = "Request funnel by conditional stage",
    subtitle = "Percentages use the preceding stage as denominator",
    x = NULL,
    y = "Conditional event rate",
    caption = "Status-based stages; 12 rejected requests with acceptance timestamps remain flagged separately."
  ) +
  plot_theme +
  theme(plot.margin = margin(10, 75, 10, 10))

ggsave(
  file.path(figure_dir, "request_funnel_stage_rates.png"),
  funnel_plot,
  width = 10,
  height = 6,
  dpi = 160,
  bg = "white"
)

failure_plot_data <- status_summary |>
  filter(status != "Finished") |>
  mutate(status = reorder(status, share_of_failures))

failure_plot <- ggplot(failure_plot_data, aes(status, share_of_failures)) +
  geom_col(fill = "#24557A", width = 0.65) +
  geom_text(
    aes(label = paste0(format(requests, big.mark = ","), " requests")),
    hjust = -0.1,
    size = 3.7
  ) +
  coord_flip(clip = "off") +
  scale_y_continuous(
    labels = scales::percent_format(accuracy = 1),
    limits = c(0, 0.72)
  ) +
  labs(
    title = "Composition of unsuccessful requests",
    subtitle = "Failure is heterogeneous; nonresponse and rejection dominate",
    x = NULL,
    y = "Share of all unsuccessful requests",
    caption = "There are 3,968 unsuccessful requests in total."
  ) +
  plot_theme +
  theme(plot.margin = margin(10, 75, 10, 10))

ggsave(
  file.path(figure_dir, "request_funnel_failure_composition.png"),
  failure_plot,
  width = 10,
  height = 6,
  dpi = 160,
  bg = "white"
)

distance_stage_rates <- funnel_rates |>
  filter(group_type == "distance_band") |>
  mutate(
    distance_band = factor(
      group_value,
      levels = c("0–1", "1–2", "2–5", "5–10", "10–20", ">20")
    ),
    stage = factor(stage, levels = stage_order)
  )

distance_stage_plot <- ggplot(
  distance_stage_rates,
  aes(distance_band, event_rate, colour = stage, group = stage)
) +
  geom_line(linewidth = 1) +
  geom_point(size = 2.3) +
  scale_colour_manual(values = c("#24557A", "#E69F00", "#B2182B")) +
  scale_y_continuous(labels = scales::percent_format(accuracy = 1), limits = c(0, 1)) +
  labs(
    title = "Conditional funnel rates by street distance",
    subtitle = "Each line uses its own stage-eligible denominator",
    x = "OSRM street-distance band (miles)",
    y = "Observed conditional event rate",
    colour = NULL,
    caption = "Raw unadjusted associations; group tables contain denominators and Wilson intervals."
  ) +
  plot_theme +
  theme(legend.position = "bottom")

ggsave(
  file.path(figure_dir, "request_funnel_rates_by_distance.png"),
  distance_stage_plot,
  width = 11,
  height = 7,
  dpi = 160,
  bg = "white"
)

distance_or <- funnel_coefficients |>
  filter(term == "street_distance_miles") |>
  mutate(stage = factor(stage, levels = rev(stage_order)))

distance_or_plot <- ggplot(distance_or, aes(stage, odds_ratio)) +
  geom_hline(yintercept = 1, linetype = "dashed", colour = "grey45") +
  geom_point(colour = "#24557A", size = 2.5) +
  geom_errorbar(
    aes(ymin = odds_ratio_conf_low, ymax = odds_ratio_conf_high),
    width = 0.15,
    colour = "#24557A"
  ) +
  coord_flip() +
  scale_y_log10() +
  labs(
    title = "Adjusted street-distance association by funnel stage",
    subtitle = "Odds ratio per additional mile with driver-clustered 95% confidence intervals",
    x = NULL,
    y = "Odds ratio per mile (log scale)",
    caption = "Conditional associations from separate logistic models; not causal effects of distance."
  ) +
  plot_theme

ggsave(
  file.path(figure_dir, "request_funnel_distance_odds_ratios.png"),
  distance_or_plot,
  width = 10,
  height = 6,
  dpi = 160,
  bg = "white"
)

calibration_plot <- funnel_calibration |>
  mutate(stage = factor(stage, levels = stage_order)) |>
  ggplot(aes(mean_predicted_probability, observed_event_rate)) +
  geom_abline(intercept = 0, slope = 1, linetype = "dashed", colour = "grey45") +
  geom_line(colour = "#24557A") +
  geom_point(colour = "#24557A", size = 1.8) +
  facet_wrap(~stage, scales = "free") +
  scale_x_continuous(labels = scales::percent_format(accuracy = 1)) +
  scale_y_continuous(labels = scales::percent_format(accuracy = 1)) +
  labs(
    title = "Stage-model calibration by predicted-probability decile",
    subtitle = "In-sample calibration; axes vary by stage",
    x = "Mean predicted event probability",
    y = "Observed conditional event rate",
    caption = "Conditional models are for association analysis, not held-out prediction claims."
  ) +
  plot_theme

ggsave(
  file.path(figure_dir, "request_funnel_model_calibration.png"),
  calibration_plot,
  width = 13,
  height = 6,
  dpi = 160,
  bg = "white"
)

message("\nFunnel stages:")
print(stage_summary, width = Inf)
message("\nStage model summaries:")
print(funnel_model_summaries, width = Inf)
message("\nStreet-distance coefficients:")
funnel_coefficients |>
  filter(term == "street_distance_miles") |>
  select(
    stage, odds_ratio, odds_ratio_conf_low, odds_ratio_conf_high,
    p_value, p_value_bh
  ) |>
  print(width = Inf)
message("\nPredictor-group tests:")
funnel_group_tests |>
  select(stage, predictor_group, p_value, p_value_bh) |>
  print(n = 30, width = Inf)
