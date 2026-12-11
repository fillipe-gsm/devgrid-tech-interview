# Data analysis

The analysis is separated into two independent projects:

```text
data_analysis/
├── part1_completed_trips/   # scripts 01–04, input/, output/
└── part2_request_outcomes/  # scripts 05–07, input/, output/
```

Each part has copied inputs and its own figures/tables, so tidying and analysis can be rerun independently. In the sections below, `input/` and `output/` refer to the corresponding part folder. Original filenames are unchanged.

## Part 1 input

`part1_completed_trips/input/completed_trips_tidy.csv` is the original copy from `data_tidying/output/completed_trips_tidy.csv`.

The association screen uses `part1_completed_trips/input/completed_trips_h3_res6.csv`, copied from `spatial_features/output/completed_trips_h3_res6.csv`. It contains the same tidy rows and fields plus `pickup_h3_res6` and `dropoff_h3_res6`. This preserves the separation between tidying, spatial enrichment, and analysis.

## Preliminary association screen

Run from the project root:

```bash
Rscript data_analysis/part1_completed_trips/01_screen_completed_trip_associations.R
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
Rscript data_analysis/part1_completed_trips/02_plot_completed_trip_associations.R
```

The script reads the same resolution-6-enriched input and writes ten PNG files to `output/figures/`:

- `total_fare_vs_passenger_duration.png`
- `total_fare_vs_distance.png`
- `total_fare_vs_engaged_time.png`
- `total_fare_by_category.png`
- `total_fare_by_trip_hour.png`
- `engaged_hour_vs_deadhead.png`
- `engaged_hour_by_category.png`
- `engaged_hour_by_trip_hour.png`
- `passenger_mile_vs_distance.png`
- `passenger_mile_by_category.png`

Continuous plots show partially transparent trip-level points and a LOESS line with a confidence ribbon. Their subtitles report the corresponding Spearman correlation. The total-fare/engaged-time plot uses 1,605 trips with complete engaged-time histories and has Spearman rho 0.864.

For each of the five continuous plots, `output/plot_data/` also contains `_points.csv`, `_smooth.csv`, and `_metadata.csv`. The point and smooth layers are extracted from the rendered ggplot object, so downstream native plots can reproduce the same LOESS estimate and 95% confidence ribbon without refitting it. Metadata records predictor, response, eligible sample size, Spearman rho, and filenames.

The three category plots additionally export `_boxplot.csv`, `_boxes.tex`, and `_metadata.csv`. These retain median ordering, sample-size labels, raw statistics, plotting coordinates, and native `pgfplots` prepared-boxplot commands. Total-fare plotting coordinates use the same pseudo-log transformation as the R figure. Outliers remain excluded only from display, not from the whisker calculations. `slides/figures_data/part1_correlation/` contains the presentation copies used by `pgfplots`. Category plots use sample-size-labelled horizontal boxplots and the same rare-level pooling rule as the association screen. The total-fare category axis uses a pseudo-log transformation for readability; the underlying values are unchanged. The hour plots show medians and interquartile ranges only for hours with at least 20 eligible trips.

These are descriptive visualizations. LOESS confidence ribbons quantify smoothing uncertainty, not uncertainty about a causal effect, and sparse extremes should not be over-interpreted.

## Multivariable linear models

Run from the project root:

```bash
Rscript data_analysis/part1_completed_trips/03_model_completed_trip_revenue.R
```

The script fits the three pre-specified models plus a deadhead-free total-fare variant for simulation:

```text
trip_price_in_pound
    ~ distance_in_miles + passenger_trip_duration_min
    + deadhead_to_pickup_duration_min + category_group + trip_hour_group

trip_price_in_pound  [model = total_fare_no_deadhead]
    ~ distance_in_miles + passenger_trip_duration_min
    + category_group + trip_hour_group

fare_per_engaged_hour
    ~ distance_in_miles + passenger_trip_duration_min
    + deadhead_to_pickup_duration_min + category_group + trip_hour_group

fare_per_passenger_mile
    ~ distance_in_miles + category_group
```

Engaged duration and in-route duration are deliberately excluded because they overlap with component durations. Category levels and hours with fewer than 20 observations are pooled within each model dataset. The most frequent category/hour is the reference level; references and group counts are included in the outputs.

Both total-fare variants and the engaged-hour model each use 1,605 complete trips across 40 drivers. The no-deadhead variant has adjusted R-squared 0.919 and RMSE £3.31. It prevents simulated dispatch time from mechanically changing predicted passenger fare; it is a scenario specification, not a causal fare model. The per-mile model uses 1,607 trips with positive distance. Zero fares are retained. Numeric coefficients remain in their original units.

Standard errors and confidence intervals use `sandwich::vcovCL()` clustered by driver, with `G - 1` degrees of freedom for 40 driver clusters. This addresses within-driver dependence and heteroscedasticity in coefficient uncertainty, but does not correct functional-form misspecification.

### Model outputs

- `output/completed_trips_model_coefficients.csv`: estimates, driver-clustered standard errors, confidence intervals, and p-values.
- `output/completed_trips_model_summaries.csv`: sample sizes, references, R-squared, adjusted R-squared, RMSE, MAE, and AIC.
- `output/completed_trips_model_numeric_vif.csv`: numeric-only VIFs; categorical terms are excluded, so this is a limited collinearity diagnostic.
- `output/completed_trips_model_influential_observations.csv`: ten largest Cook's-distance observations per model.
- `output/completed_trips_model_predictor_groups.csv`: pooled group sizes and reference levels.
- `output/figures/model_total_fare_diagnostics.png`
- `output/figures/model_total_fare_no_deadhead_diagnostics.png`
- `output/simulation_total_fare_no_deadhead_spec.json`: coefficients, factor levels, references, and prediction floor exported for `fleet_simulation/`.
- `output/figures/model_engaged_hour_diagnostics.png`
- `output/figures/model_passenger_mile_diagnostics.png`

Diagnostics show non-normal tails, heteroscedasticity, and remaining nonlinear patterns. The per-mile linear model also produces some negative fitted values. Therefore these are **interpretable baseline association models**, not finalized predictive models. Coefficients describe adjusted associations, not causal effects. Nonlinear or ratio-aware models would be needed for more reliable prediction, especially for fare per passenger mile.

## Log-response and nonlinear sensitivity models

Run from the project root:

```bash
Rscript data_analysis/part1_completed_trips/04_sensitivity_models.R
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

## Part 2: request success logistic regression

Run from the project root:

```bash
Rscript data_tidying/03_append_request_distances.R
Rscript data_analysis/part2_request_outcomes/05_model_request_success.R
```

The appended tidy input is `input/request_outcomes_tidy_with_distances.csv`, copied from the Part 2 tidying output. The response is `trip_succeeded`: `Finished` versus every other status. All 5,576 requests and 42 drivers are used; 1,608 requests succeeded (28.84%).

Logistic regression is used rather than ordinary linear regression because the response is binary. The primary pre-specified model is:

```text
trip_succeeded ~
    street_distance_miles
    + pickup_lat_0_1deg + pickup_lon_0_1deg
    + dropoff_lat_0_1deg + dropoff_lon_0_1deg
    + category_group + trip_hour_group + booking_day_of_week
    + is_scheduled + payment_type + driver_group
```

Category, hour, and driver levels with fewer than 20 requests are pooled. Coordinate coefficients represent simple linear trends per 0.1 degree, not a complete spatial specification. Driver fixed effects control repeated driver behaviour. Vehicle ID/model are excluded because each driver effectively has one vehicle/model, so those effects are not separately identifiable alongside driver fixed effects.

Realized passenger duration, actual deadhead, final fare, and other post-dispatch outcomes are excluded. Actual deadhead is present for nearly all finished trips but absent for all driver-rejected, nonresponse, and driver-cancelled requests; it is only sporadically present for other accepted failures. An NA indicator would therefore encode the funnel/outcome rather than a quoted deadhead incentive. The current data cannot identify whether longer driver-facing pickup estimates cause rejection.

### Inference and model checking

- Driver-clustered covariance and 41 cluster degrees of freedom are used for non-driver coefficients.
- Cluster-robust inference is deliberately not reported for driver fixed-effect coefficients themselves, because each belongs to one driver cluster.
- The model matrix is full rank and both primary/spline models converge.
- Numeric VIFs range from 1.04 to 1.60.
- Pre-specified joint Wald tests compare predictor groups; variables are not iteratively deleted because of small p-values.
- BH-adjusted p-values are supplied alongside effect sizes and confidence intervals.
- Calibration, grouped rates, influential observations, and model-standardized distance curves are included.

The primary model has ROC AUC 0.736, McFadden pseudo-R-squared 0.123, Tjur R-squared 0.144, and Brier score 0.176. These are in-sample association diagnostics, not evidence of held-out predictive performance.

### Main adjusted findings

- Street distance has little linear association after adjustment: OR 0.993 per mile (95% CI 0.966–1.020). Raw success is U-shaped by distance band, but a three-df distance spline does not improve fit (AIC 6,052 versus 6,050; joint clustered Wald p = 0.657). The simpler model is therefore retained.
- Booking hour and category are the clearest non-driver predictor groups. Booking day and simple coordinate trends also show adjusted associations.
- Scheduled status and payment type do not show clear adjusted associations.
- Examples relative to `Bolt [Greater London]` include Comfort Central London OR 4.34 (95% CI 2.51–7.49), Central London TO Airport OR 2.25 (1.22–4.14), and Central London OR 1.33 (1.07–1.66). Category groups remain modest in size and combine product/geography, so these are not causal category premiums.
- Relative to hour 13, hours 6, 7, and 8 have positive adjusted associations. Early-morning raw rates require care because some adjacent hours have small counts.
- Driver-specific raw success baselines vary substantially. Driver fixed effects are controls, not operational recommendations.

All results are observational associations. Overall success also combines nonresponse, rejection, rider cancellation, driver cancellation, and no-show; the funnel should be separated before assigning behavioural mechanisms.

### Part 2 outputs

- `output/request_success_logistic_coefficients.csv`
- `output/request_success_logistic_model_summary.csv`
- `output/request_success_predictor_group_tests.csv`
- `output/request_success_numeric_vif.csv`
- `output/request_success_driver_vehicle_structure.csv`
- `output/request_success_predictions.csv`
- `output/request_success_influential_observations.csv`
- `output/request_success_rates_by_group.csv`
- `output/request_success_status_summary.csv`
- `output/request_success_post_dispatch_missingness.csv`
- `output/request_success_calibration_by_decile.csv`
- `output/request_success_logistic_spline_coefficients.csv`
- `output/request_success_model_comparison.csv`
- `output/request_success_distance_spline_joint_test.csv`
- `output/request_success_distance_partial_curves.csv`
- `output/figures/request_success_by_street_distance.png`
- `output/figures/request_success_by_category.png`
- `output/figures/request_success_by_trip_hour.png`
- `output/plot_data/request_success_by_street_distance_points.csv`
- `output/plot_data/request_success_by_category_points.csv`
- `output/plot_data/request_success_by_trip_hour_points.csv`
- `output/figures/request_success_logistic_calibration.png`
- `output/figures/request_success_distance_partial_curves.png`

The distance curves average predictions over all observed requests at each distance through the 99th percentile. They are model-standardized associations, not causal effects.

## Part 2: request funnel stages

Run from the project root:

```bash
Rscript data_analysis/part2_request_outcomes/06_analyze_request_funnel.R
```

This separates overall success into three status-based conditional outcomes:

1. Driver response versus `Driver did not respond`;
2. acceptance versus explicit rejection among responders;
3. `Finished` versus rider cancellation, driver cancellation, or rider no-show among accepted requests.

Status is used because 12 rejected rows have acceptance timestamps and remain separately flagged. The same dispatch-time predictor specification and global pooling are used at every stage, allowing descriptive comparison of coefficients.

Observed conditional rates are 57.5% response, 68.1% acceptance among responders, and 73.7% completion among accepted requests. Nonresponse/rejection account for 85.5% of all failures. Rider cancellation accounts for 76.8% of post-acceptance failures.

The acceptance-stage model has the strongest observed associations (AUC 0.864, McFadden pseudo-R-squared 0.341), followed by response (0.782 and 0.198). Completion among accepted requests is much less explained (0.651 and 0.053). Category and booking day are associated mainly with response/acceptance, while booking hour is associated with all stages. Scheduled status, payment type, and street distance have no clear adjusted association at any stage. Distance ORs per mile are 0.997 for response, 0.985 for acceptance, and 1.010 for completion, with all confidence intervals crossing one.

These are conditional observational associations among requests reaching each stage, not causal transition effects. The operational interpretation is to prioritize investigation of response/acceptance processes while keeping rider cancellation separate.

### Funnel outputs

- `output/request_funnel_summary.md`
- `output/request_funnel_stage_summary.csv`
- `output/request_funnel_status_composition.csv`
- `output/request_funnel_rates_by_group.csv`
- `output/request_funnel_logistic_coefficients.csv`
- `output/request_funnel_predictor_group_tests.csv`
- `output/request_funnel_model_summaries.csv`
- `output/request_funnel_calibration_by_decile.csv`
- `output/figures/request_funnel_stage_rates.png`
- `output/figures/request_funnel_failure_composition.png`
- `output/figures/request_funnel_rates_by_distance.png`
- `output/figures/request_funnel_distance_odds_ratios.png`
- `output/figures/request_funnel_model_calibration.png`

## Part 2: H3 spatial funnel analysis

Generate cells and run the descriptive analysis with:

```bash
uv run --project spatial_features python spatial_features/add_request_h3_cells.py
Rscript data_analysis/part2_request_outcomes/07_spatial_request_funnel.R
uv run --project spatial_features python spatial_features/plot_request_funnel_maps.py
```

Resolution 6 is used for all 5,576 requests. H3 IDs are treated as nominal spatial bins. The analysis is descriptive rather than adding dozens of sparse cell coefficients to the stage regressions.

There are 82 pickup and 137 dropoff cells. Response, acceptance, and completion rates use their respective eligible denominators, with Wilson intervals and a primary reliability threshold of 30 eligible requests. For acceptance among responders, 23 pickup and 23 dropoff cells meet the threshold, covering 88.6% and 83.0% of responders respectively.

Reliable-cell acceptance extremes range from approximately 48% to 90% for pickup cells, with broad variation for dropoff cells as well. These are unadjusted differences and may reflect category, time, driver, and trip mix; they are not causal zone effects.

### H3 outputs

- `output/request_h3_cell_funnel_rates_wide.csv`
- `output/request_h3_cell_funnel_rates.csv`
- `output/request_h3_reliability_summary.csv`
- `output/request_h3_reliable_acceptance_extremes.csv`
- `output/figures/request_h3_acceptance_reliable_extremes.png`
- `spatial_features/output/request_funnel_h3_res6_map.html`
- `spatial_features/output/request_funnel_h3_res6_preview.png`

## Fleet size and driver–vehicle assignment

`output/request_fleet_assignment_assessment.md` documents why fleet-size and reassignment effects are not identifiable here. There are 42 drivers, 41 vehicles, and almost one vehicle per driver, so driver fixed effects absorb vehicle/model. Driver-specific outcome variation mixes behaviour, assignment, working time, geography, and request mix.

The extract also lacks online supply, sessions, unmatched demand, and post-dropoff availability. It therefore cannot estimate the effect of changing fleet size. Reassignment would require within-driver assignment variation or an experiment. Simulation could explore these questions only under explicitly assumption-driven scenarios.
