# Completed-trip data analysis

This directory is separate from `../data_tidying/`. Its input is a copy of the tidy completed-trip data, so tidying and analysis can be rerun independently.

## Input

`input/completed_trips_tidy.csv` is the original copy from `../data_tidying/output/completed_trips_tidy.csv`.

The association screen now uses `input/completed_trips_h3_res6.csv`, copied from `../spatial_features/output/completed_trips_h3_res6.csv`. It contains the same tidy rows and fields plus `pickup_h3_res6` and `dropoff_h3_res6`. This preserves the separation between tidying, spatial enrichment, and analysis.

## Preliminary association screen

Run from the project root:

```bash
Rscript data_analysis/01_screen_completed_trip_associations.R
```

The three responses are screened separately:

- `trip_price_in_pound`: total recorded trip income;
- `fare_per_engaged_hour`: income per observed acceptance-to-drop-off engaged hour;
- `fare_per_passenger_mile`: income per recorded passenger mile.

### Numeric predictors

The screen reports **Spearman rank correlation**. The effect is `rho`, ranging from -1 to 1; absolute magnitude indicates monotonic association strength. It is less sensitive to extreme values than Pearson correlation, but it does not capture every nonlinear shape.

### Categorical predictors

The screen reports a **Kruskal-Wallis test** and rank-based eta-squared:

```text
eta_squared = max(0, (H - groups + 1) / (n - groups))
```

Eta-squared is the primary categorical screening effect size. Source levels with fewer than 20 observations are pooled into `Other (source level n < 20)` only for this preliminary screen. Group summaries provide sample sizes, means, medians, and quartiles to prevent a test result being interpreted without its underlying groups.

The resolution-6 pickup and dropoff H3 IDs are nominal categorical variables: their string order has no numerical meaning. They represent spatial bins rather than ordinal neighbourhoods. Even at resolution 6, many cells are sparse and are therefore pooled by the screening rule. H3 effect sizes should be interpreted cautiously because categorical screens with multiple spatial groups can capitalize on sample-specific cell differences; maps, cell sample sizes, and later multivariable/spatial validation remain necessary.

### Multiple testing and interpretation

P-values are adjusted with Benjamini-Hochberg within each response across all screened predictors. Effect sizes and group sizes are more useful for ranking than statistical significance alone.

Numeric and categorical effect sizes are on different scales and should not be ranked directly against one another. This is a univariate screen: it does not adjust for confounding, collinearity, driver effects, or interactions.

Distance and time variables require special care:

- distance is in the denominator of `fare_per_passenger_mile`;
- engaged duration is in the denominator of `fare_per_engaged_hour`;
- recorded distance and passenger duration also help determine total fare;
- deadhead, in-route, passenger, and engaged durations overlap by construction.

Associations involving these ratios are therefore partly mechanical and should not be presented as independent behavioural discoveries.

Coordinates receive only a rough monotonic screen. They do not replace a map or a two-dimensional spatial model.

## Outputs

- `output/completed_trips_association_screen.csv`: one row per response/predictor test, with sample size, effect size, raw/adjusted p-value, and rank within predictor type.
- `output/completed_trips_categorical_group_summaries.csv`: response summaries by screened categorical level.

The next analytical step is multivariable analysis where useful.

## Targeted association plots

Run from the project root:

```bash
Rscript data_analysis/02_plot_completed_trip_associations.R
```

The script reads the same resolution-6-enriched input and writes nine PNG files to `output/figures/`:

- `total_fare_vs_passenger_duration.png`
- `total_fare_vs_distance.png`
- `total_fare_by_category.png`
- `total_fare_by_trip_hour.png`
- `engaged_hour_vs_deadhead.png`
- `engaged_hour_by_category.png`
- `engaged_hour_by_trip_hour.png`
- `passenger_mile_vs_distance.png`
- `passenger_mile_by_category.png`

Continuous plots show partially transparent trip-level points and a LOESS line with a confidence ribbon. Their subtitles report the corresponding Spearman correlation. Category plots use sample-size-labelled horizontal boxplots and the same rare-level pooling rule as the association screen. The total-fare category axis uses a pseudo-log transformation for readability; the underlying values are unchanged. The hour plots show medians and interquartile ranges only for hours with at least 20 eligible trips.

These are descriptive visualizations. LOESS confidence ribbons quantify smoothing uncertainty, not uncertainty about a causal effect, and sparse extremes should not be over-interpreted.
