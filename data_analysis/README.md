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

## Multivariable linear models

Run from the project root:

```bash
Rscript data_analysis/03_model_completed_trip_revenue.R
```

The script fits three pre-specified models:

```text
trip_price_in_pound
    ~ distance_in_miles + passenger_trip_duration_min
    + deadhead_to_pickup_duration_min + category_group + trip_hour_group

fare_per_engaged_hour
    ~ distance_in_miles + passenger_trip_duration_min
    + deadhead_to_pickup_duration_min + category_group + trip_hour_group

fare_per_passenger_mile
    ~ distance_in_miles + category_group
```

Engaged duration and in-route duration are deliberately excluded because they overlap with component durations. Category levels and hours with fewer than 20 observations are pooled within each model dataset. The most frequent category/hour is the reference level; references and group counts are included in the outputs.

The total-fare and engaged-hour models each use 1,605 complete trips across 40 drivers. The per-mile model uses 1,607 trips with positive distance. Zero fares are retained. Numeric coefficients remain in their original units.

Standard errors and confidence intervals use `sandwich::vcovCL()` clustered by driver, with `G - 1` degrees of freedom for 40 driver clusters. This addresses within-driver dependence and heteroscedasticity in coefficient uncertainty, but does not correct functional-form misspecification.

### Model outputs

- `output/completed_trips_model_coefficients.csv`: estimates, driver-clustered standard errors, confidence intervals, and p-values.
- `output/completed_trips_model_summaries.csv`: sample sizes, references, R-squared, adjusted R-squared, RMSE, MAE, and AIC.
- `output/completed_trips_model_numeric_vif.csv`: numeric-only VIFs; categorical terms are excluded, so this is a limited collinearity diagnostic.
- `output/completed_trips_model_influential_observations.csv`: ten largest Cook's-distance observations per model.
- `output/completed_trips_model_predictor_groups.csv`: pooled group sizes and reference levels.
- `output/figures/model_total_fare_diagnostics.png`
- `output/figures/model_engaged_hour_diagnostics.png`
- `output/figures/model_passenger_mile_diagnostics.png`

Diagnostics show non-normal tails, heteroscedasticity, and remaining nonlinear patterns. The per-mile linear model also produces some negative fitted values. Therefore these are **interpretable baseline association models**, not finalized predictive models. Coefficients describe adjusted associations, not causal effects. Nonlinear or ratio-aware models would be needed for more reliable prediction, especially for fare per passenger mile.

## Log-response and nonlinear sensitivity models

Run from the project root:

```bash
Rscript data_analysis/04_sensitivity_models.R
```

This script fits the pragmatic sensitivity variants:

```text
log(trip_price_in_pound)
    ~ distance_in_miles + passenger_trip_duration_min
    + deadhead_to_pickup_duration_min + category_group + trip_hour_group

log(fare_per_engaged_hour)
    ~ splines::ns(deadhead_to_pickup_duration_min, df = 3)
    + passenger_trip_duration_min + distance_in_miles
    + category_group + trip_hour_group

log(fare_per_passenger_mile)
    ~ log(distance_in_miles) + category_group
```

Zero-fare rows are excluded only for these log-response models. Each final model uses 1,604 positive-fare trips. The output records that four zero rows were excluded from total fare, one from engaged-hour revenue, and three from per-mile revenue; the differing original totals reflect each response's missingness rules.

Driver-clustered covariance and `G - 1` inference are retained. Coefficient outputs include back-transformed percentage associations where meaningful. The per-mile log–log coefficient is an elasticity: a 1% distance increase is associated with approximately `beta` percent change in fare per mile. Spline basis coefficients are deliberately not interpreted individually.

### Sensitivity outputs

- `output/completed_trips_sensitivity_model_coefficients.csv`
- `output/completed_trips_sensitivity_model_summaries.csv`
- `output/figures/sensitivity_total_fare_log_diagnostics.png`
- `output/figures/sensitivity_engaged_hour_log_spline_diagnostics.png`
- `output/figures/sensitivity_passenger_mile_log_log_diagnostics.png`
- `output/figures/sensitivity_engaged_hour_deadhead_partial.png`
- `output/figures/sensitivity_passenger_mile_distance_partial.png`

The partial plots back-transform predictions at reference categories/hours and median numeric predictors. They represent adjusted central tendencies, not causal effects or arithmetic-mean predictions. R-squared and RMSE values from raw-response and log-response models are on different scales and must not be compared directly.

The sensitivity models preserve the principal conclusions: negligible deadhead association with total fare, a smooth negative deadhead relationship with engaged-hour revenue, positive distance elasticity in the engaged-hour model, and negative distance elasticity in fare per mile. Airport category associations also remain positive. Diagnostics improve in important respects but are not treated as perfect.
