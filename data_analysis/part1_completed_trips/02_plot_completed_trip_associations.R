#!/usr/bin/env Rscript

# Targeted plots for the strongest completed-trip associations found in Step 1.

suppressPackageStartupMessages(library(tidyverse))

script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
if (length(script_arg) != 1) {
  stop("Run this file with Rscript so its project directory can be located.")
}
script_path <- normalizePath(sub("^--file=", "", script_arg))
project_dir <- dirname(script_path)
input_path <- file.path(project_dir, "input", "completed_trips_h3_res6.csv")
output_dir <- file.path(project_dir, "output", "figures")
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

completed_trips <- read_csv(
  input_path,
  na = c("", "NA"),
  progress = FALSE,
  show_col_types = FALSE,
  col_types = cols(trip_id = col_character())
)

plot_theme <- theme_minimal(base_size = 12) +
  theme(
    plot.title = element_text(face = "bold", size = 15),
    plot.subtitle = element_text(colour = "grey30"),
    plot.caption = element_text(colour = "grey45", size = 9),
    panel.grid.minor = element_blank()
  )

save_plot <- function(plot, filename, width = 11, height = 7) {
  path <- file.path(output_dir, filename)
  ggsave(path, plot, width = width, height = height, dpi = 160, bg = "white")
  message("Wrote ", path)
}

scatter_with_loess <- function(
  data, predictor, response, title, x_label, y_label, log_x = FALSE
) {
  plot_data <- data |>
    select(all_of(c(predictor, response))) |>
    filter(if_all(everything(), ~ !is.na(.x)))
  rho <- cor(
    plot_data[[predictor]],
    plot_data[[response]],
    method = "spearman"
  )

  plot <- ggplot(
    plot_data,
    aes(x = .data[[predictor]], y = .data[[response]])
  ) +
    geom_point(alpha = 0.22, size = 0.9, colour = "#24557A") +
    geom_smooth(
      method = "loess",
      formula = y ~ x,
      se = TRUE,
      colour = "#B2182B",
      fill = "#EF8A62",
      linewidth = 1
    ) +
    labs(
      title = title,
      subtitle = sprintf("Spearman rho = %.3f; red line = LOESS", rho),
      x = x_label,
      y = y_label,
      caption = sprintf(
        "n = %s. Points are partially transparent to reduce overplotting.",
        format(nrow(plot_data), big.mark = ",")
      )
    ) +
    plot_theme

  if (log_x) {
    plot <- plot + scale_x_log10()
  }
  plot
}

prepare_category <- function(data, response, minimum_level_size = 20L) {
  other_level <- "Other (source level n < 20)"
  plot_data <- tibble(
    source_level = as.character(data$category),
    response_value = data[[response]]
  ) |>
    filter(!is.na(source_level), !is.na(response_value))

  rare_levels <- plot_data |>
    count(source_level) |>
    filter(n < minimum_level_size) |>
    pull(source_level)

  plot_data |>
    mutate(level = if_else(
      source_level %in% rare_levels,
      other_level,
      source_level
    )) |>
    group_by(level) |>
    mutate(
      n = n(),
      level_with_n = sprintf("%s (n = %d)", level, n)
    ) |>
    ungroup()
}

category_boxplot <- function(data, response, title, x_label, pseudo_log = FALSE) {
  plot_data <- prepare_category(data, response)

  plot <- ggplot(
    plot_data,
    aes(
      x = response_value,
      y = reorder(level_with_n, response_value, FUN = median)
    )
  ) +
    geom_boxplot(
      fill = "#91BFDB",
      colour = "#24557A",
      outlier.shape = NA,
      width = 0.68
    ) +
    labs(
      title = title,
      subtitle = "Categories ordered by median; labels include sample sizes",
      x = x_label,
      y = NULL,
      caption = paste(
        "Source categories with fewer than 20 observations are pooled.",
        "Outlier points are hidden for readability, not removed from boxplot statistics."
      )
    ) +
    plot_theme

  if (pseudo_log) {
    plot <- plot + scale_x_continuous(trans = scales::pseudo_log_trans())
  }
  plot
}

# Total fare: strongest numerical predictors and category.
save_plot(
  scatter_with_loess(
    completed_trips,
    "passenger_trip_duration_min",
    "trip_price_in_pound",
    "Total fare versus passenger-trip duration",
    "Passenger-trip duration (minutes)",
    "Trip price (£)"
  ),
  "total_fare_vs_passenger_duration.png"
)

save_plot(
  scatter_with_loess(
    completed_trips,
    "distance_in_miles",
    "trip_price_in_pound",
    "Total fare versus passenger-trip distance",
    "Passenger-trip distance (miles)",
    "Trip price (£)"
  ),
  "total_fare_vs_distance.png"
)

save_plot(
  category_boxplot(
    completed_trips,
    "trip_price_in_pound",
    "Total fare by Bolt category",
    "Trip price (£; pseudo-log axis)",
    pseudo_log = TRUE
  ),
  "total_fare_by_category.png",
  width = 12,
  height = 8
)

# Fare per engaged hour: deadhead, category, and hour.
save_plot(
  scatter_with_loess(
    completed_trips,
    "deadhead_to_pickup_duration_min",
    "fare_per_engaged_hour",
    "Fare per engaged hour versus deadhead-to-pickup time",
    "Deadhead-to-pickup time (minutes)",
    "Fare per engaged hour (£/hour)"
  ),
  "engaged_hour_vs_deadhead.png"
)

save_plot(
  category_boxplot(
    completed_trips,
    "fare_per_engaged_hour",
    "Fare per engaged hour by Bolt category",
    "Fare per engaged hour (£/hour)"
  ),
  "engaged_hour_by_category.png",
  width = 12,
  height = 8
)

hourly_median_plot <- function(data, response, title, y_label) {
  hourly_summary <- data |>
    filter(!is.na(.data[[response]]), !is.na(trip_hour)) |>
    group_by(trip_hour) |>
    summarise(
      n = n(),
      median_fare = median(.data[[response]]),
      q1_fare = quantile(.data[[response]], 0.25),
      q3_fare = quantile(.data[[response]], 0.75),
      .groups = "drop"
    ) |>
    filter(n >= 20)

  ggplot(hourly_summary, aes(x = trip_hour, y = median_fare)) +
    geom_ribbon(
      aes(ymin = q1_fare, ymax = q3_fare),
      fill = "#91BFDB",
      alpha = 0.35
    ) +
    geom_line(colour = "#24557A", linewidth = 0.8) +
    geom_point(aes(size = n), colour = "#B2182B") +
    scale_x_continuous(breaks = hourly_summary$trip_hour) +
    scale_size_continuous(range = c(2.5, 7), guide = "none") +
    labs(
      title = title,
      subtitle = "Line = median; ribbon = interquartile range; point size = trip count",
      x = "Booking hour",
      y = y_label,
      caption = "Only hours with at least 20 eligible finished trips are shown."
    ) +
    plot_theme
}

save_plot(
  hourly_median_plot(
    completed_trips,
    "fare_per_engaged_hour",
    "Fare per engaged hour by booking hour",
    "Fare per engaged hour (£/hour)"
  ),
  "engaged_hour_by_trip_hour.png"
)

save_plot(
  hourly_median_plot(
    completed_trips,
    "trip_price_in_pound",
    "Total fare by booking hour",
    "Trip price (£)"
  ),
  "total_fare_by_trip_hour.png"
)

# Fare per passenger mile: distance and category.
save_plot(
  scatter_with_loess(
    completed_trips,
    "distance_in_miles",
    "fare_per_passenger_mile",
    "Fare per passenger mile versus trip distance",
    "Passenger-trip distance (miles)",
    "Fare per passenger mile (£/mile)"
  ),
  "passenger_mile_vs_distance.png"
)

save_plot(
  category_boxplot(
    completed_trips,
    "fare_per_passenger_mile",
    "Fare per passenger mile by Bolt category",
    "Fare per passenger mile (£/mile)"
  ),
  "passenger_mile_by_category.png",
  width = 12,
  height = 8
)
