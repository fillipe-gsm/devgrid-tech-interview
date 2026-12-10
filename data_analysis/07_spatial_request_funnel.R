#!/usr/bin/env Rscript

# Descriptive Part 2 H3 analysis. H3 IDs are nominal spatial bins, not ordered
# numeric predictors. Rates use stage-eligible denominators and explicit reliability.

suppressPackageStartupMessages(library(tidyverse))

script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
if (length(script_arg) != 1) {
  stop("Run this file with Rscript so its project directory can be located.")
}
script_path <- normalizePath(sub("^--file=", "", script_arg))
project_dir <- dirname(script_path)
input_path <- file.path(project_dir, "input", "request_outcomes_h3_res6.csv")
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

minimum_eligible <- 30L
accepted_statuses <- c(
  "Finished", "Rider cancelled", "Driver cancelled", "Rider did not show"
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

summarize_cells <- function(data, location, cell_column) {
  data |>
    mutate(
      driver_responded = status != "Driver did not respond",
      driver_accepted = status %in% accepted_statuses
    ) |>
    group_by(h3_cell = .data[[cell_column]]) |>
    summarise(
      requests = n(),
      responders = sum(driver_responded),
      accepted = sum(driver_accepted),
      finished = sum(trip_succeeded),
      driver_did_not_respond = sum(status == "Driver did not respond"),
      driver_rejected = sum(status == "Driver rejected"),
      rider_cancelled = sum(status == "Rider cancelled"),
      driver_cancelled = sum(status == "Driver cancelled"),
      rider_no_show = sum(status == "Rider did not show"),
      median_street_distance_miles = median(street_distance_miles),
      .groups = "drop"
    ) |>
    mutate(
      location = location,
      response_rate = responders / requests,
      acceptance_rate = if_else(responders > 0, accepted / responders, NA_real_),
      completion_rate = if_else(accepted > 0, finished / accepted, NA_real_)
    ) |>
    select(location, h3_cell, everything())
}

cell_wide <- bind_rows(
  summarize_cells(requests, "pickup", "pickup_h3_res6"),
  summarize_cells(requests, "dropoff", "dropoff_h3_res6")
)

stage_rates <- bind_rows(
  cell_wide |>
    transmute(
      location, h3_cell,
      stage = "Driver responded",
      eligible_requests = requests,
      events = responders,
      event_rate = response_rate
    ),
  cell_wide |>
    transmute(
      location, h3_cell,
      stage = "Accepted among responders",
      eligible_requests = responders,
      events = accepted,
      event_rate = acceptance_rate
    ),
  cell_wide |>
    transmute(
      location, h3_cell,
      stage = "Finished among accepted",
      eligible_requests = accepted,
      events = finished,
      event_rate = completion_rate
    )
) |>
  filter(eligible_requests > 0) |>
  mutate(
    rate_ci_low = wilson_interval(events, eligible_requests)$low,
    rate_ci_high = wilson_interval(events, eligible_requests)$high,
    reliable_n30 = eligible_requests >= minimum_eligible
  ) |>
  arrange(location, stage, desc(eligible_requests), h3_cell)

write_csv(
  cell_wide,
  file.path(output_dir, "request_h3_cell_funnel_rates_wide.csv")
)
write_csv(
  stage_rates,
  file.path(output_dir, "request_h3_cell_funnel_rates.csv")
)

reliability_summary <- stage_rates |>
  group_by(location, stage) |>
  summarise(
    total_cells = n(),
    reliable_cells = sum(reliable_n30),
    eligible_requests_total = sum(eligible_requests),
    eligible_in_reliable_cells = sum(
      if_else(reliable_n30, eligible_requests, 0L)
    ),
    events_total = sum(events),
    events_in_reliable_cells = sum(if_else(reliable_n30, events, 0L)),
    .groups = "drop"
  ) |>
  mutate(
    eligible_coverage = eligible_in_reliable_cells / eligible_requests_total
  )
write_csv(
  reliability_summary,
  file.path(output_dir, "request_h3_reliability_summary.csv")
)

acceptance_extremes <- stage_rates |>
  filter(stage == "Accepted among responders", reliable_n30) |>
  group_by(location) |>
  group_modify(~ {
    ordered <- .x |> arrange(event_rate, desc(eligible_requests), h3_cell)
    bind_rows(
      ordered |> slice_head(n = 5) |> mutate(extreme = "Lowest acceptance"),
      ordered |> slice_tail(n = 5) |> mutate(extreme = "Highest acceptance")
    )
  }) |>
  ungroup() |>
  arrange(location, extreme, event_rate)
write_csv(
  acceptance_extremes,
  file.path(output_dir, "request_h3_reliable_acceptance_extremes.csv")
)

# H3 IDs are long; show only reliable extremes rather than pretending every cell
# has a stable rate. These remain unadjusted descriptive comparisons.
extreme_plot_data <- acceptance_extremes |>
  mutate(
    cell_label = paste0(h3_cell, " (n=", eligible_requests, ")"),
    cell_label = reorder(cell_label, event_rate)
  )

extreme_plot <- ggplot(
  extreme_plot_data,
  aes(cell_label, event_rate, colour = extreme)
) +
  geom_point(size = 2.2) +
  geom_errorbar(
    aes(ymin = rate_ci_low, ymax = rate_ci_high),
    width = 0.15
  ) +
  coord_flip() +
  facet_wrap(~location, scales = "free_y") +
  scale_colour_manual(values = c("#B2182B", "#24557A")) +
  scale_y_continuous(labels = scales::percent_format(accuracy = 1), limits = c(0, 1)) +
  labs(
    title = "Reliable-cell extremes for acceptance among responders",
    subtitle = "Five highest and lowest resolution-6 cells per location; at least 30 responders",
    x = "H3 cell (responder denominator)",
    y = "Observed acceptance rate",
    colour = NULL,
    caption = paste(
      "Unadjusted descriptive rates with 95% Wilson intervals.",
      "Cells differ in category, time, driver, and trip mix; extremes are not causal zone effects."
    )
  ) +
  theme_minimal(base_size = 11) +
  theme(
    plot.title = element_text(face = "bold", size = 14),
    plot.caption = element_text(colour = "grey45", size = 8),
    legend.position = "bottom",
    panel.grid.minor = element_blank()
  )

ggsave(
  file.path(figure_dir, "request_h3_acceptance_reliable_extremes.png"),
  extreme_plot,
  width = 14,
  height = 8,
  dpi = 160,
  bg = "white"
)

message("\nReliability summary:")
print(reliability_summary, width = Inf)
message("\nReliable acceptance extremes:")
acceptance_extremes |>
  select(
    location, h3_cell, extreme, eligible_requests,
    events, event_rate, rate_ci_low, rate_ci_high
  ) |>
  print(n = 20, width = Inf)
