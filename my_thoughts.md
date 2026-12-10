# My results of the analysis

## Part 1: Completed trips

Here we focus on trips that were successfully completed. The goal is to determine which independent variables may be more associated with higher revenue values.

### Data Tidying

- 1608 of the 5576 requests (~29%) were considered successful, i.e., they concluded with `status` set to `Finished` and were treated as completed trips
- The dataset spans 6 days, from 2026-08-17 to 2026-08-22
- Data auditing found that:
    - pickup and drop-off coordinates are all valid (all -90 <= lat <= 90 and all -180 <= lng <= 180), albeit this does not prove they are in the same city yet
    - 3 completed trips have an incomplete event history, i.e., at least one lifecycle timestamp is missing (dispatch time, pickup, drop-off, etc.). This means it may not be possible to estimate revenue per time for these.
    - 4 completed trips have 0 in the fare value. It is unclear whether this is intended and needs a bit more investigation.

Among the flagged data to review, four trips (ids 15159907, 15175320, 15175325, and 15175385) have `trip_price_in_pound` = 0. It is not clear if this is unintended (a missing value turned into 0?) or intended (rounding to zero? Or actual zero cost?). I tried looking for possible reasons, such as a very short trip distance. Three of them indeed have the shortest trip distances (0.00, 0.01, and 0.13 miles), but another has 0.72 miles, and there are non-zero-fare trips shorter than that.

I believe we should keep this data anyway as there are no compelling reasons to remove them, even if they may complicate the analyses later.

The 3 trips with incomplete event history were not removed globally. Eligibility was applied separately to each response: 1,608 trips contribute to total fare, 1,605 to fare per engaged hour, and 1,607 to fare per passenger mile. Two incomplete-history trips still support fare per passenger mile. All zero-fare records were retained in the primary analyses and excluded only from the log-response sensitivity models.

### Pre-processing

I decided to augment the original data with more information that can (possibly) help explaining the expected revenue. The added information should be computed from the existing ones.

#### Uber H3 cells

The pickup and drop-off coordinates are used in the next section as numerical predictors to revenue. They have a bit of usefulness like "higher latitude values mean more to the north" and so on, but this may not be intuitive for us.

Hence, I used Uber H3 cells to define "neighborhood-like" zones. With this, _maybe_ we can identify pickup or drop-off regions associated with higher revenue.

### Data Analysis

There are a bunch of independent variables that could have an association with the revenues we are considering. Hence, instead of just blindly plotting a huge number of scatterplots and losing focus, we decided to do automated correlation tests and sort their results.

The independent variables were classified into:

- Numerical:
    - "distance_in_miles",
    - "deadhead_to_pickup_duration_min",
    - "passenger_trip_duration_min",
    - "engaged_duration_min",
    - "inroute_duration_in_min",
    - "pickup_lat",
    - "pickup_lon",
    - "dropoff_lat",
    - "dropoff_lon"
- Categorical:
    - "category",
    - "vehicle_model",
    - "driver_id",
    - "vehicle_id",
    - "payment_type",
    - "is_scheduled",
    - "trip_hour",
    - "booking_day_of_week"

For the numerical ones, we used Spearman's rho, a rank-based, non-parametric correlation measure, unlike Pearson's correlation on the original values. This avoids relying on normality for the association measure. Moreover, we may have

 - extreme airport fares and durations;
 - heavy-tailed fare-per-hour/mile ratios;
 - nonlinear but monotonic relationships;
 - influential outliers.

Spearman's rho reduces sensitivity to extreme values and can summarize nonlinear monotonic relationships, rather than only linear ones. This is sufficient for our initial screening, although it does not make the analysis immune to influential observations.

For the categorical ones, we used the Kruskal–Wallis test with rank-based eta-squared, again a non-parametric approach. P-values were adjusted with the Benjamini–Hochberg method, while interpretation prioritized effect sizes.

#### Results

##### Total fare

Strongest numerical predictors are, as shown below, related to the trip's duration and distance.

 ┌─────────────────────────┬────────────┐
 │ Predictor               │ Spearman ρ │
 ├─────────────────────────┼────────────┤
 │ Passenger-trip duration │ 0.897      │
 ├─────────────────────────┼────────────┤
 │ Distance                │ 0.873      │
 ├─────────────────────────┼────────────┤
 │ Engaged duration        │ 0.864      │
 └─────────────────────────┴────────────┘

To be fair, the first two may be related in a way that longer distance trips normally take more time to conclude. This is not always true as there can be, e.g., highways that are long but allow larger speeds, thus reducing time. On the other spectrum, we could have short routes but with high traffic, hence increasing the time.

It is interesting to see that deadhead time has a comparatively small association (Spearman ρ ≈ 0.187) with total fare.

Among the categorical ones, the biggest predictor is `category` with eta squared value of 0.19912893071730195. According to [this reference](https://search.r-project.org/CRAN/refmans/rstatix/html/kruskal_effsize.html), values >= 0.14 are said to have large effect. The `category` is followed by driver and vehicle ids (both ~0.13, now with medium effect).

The `category` likely means a service class. For instance, Uber in Brazil has UberX, Comfort, Black etc., and they have different prices. Hence, it could be that some categories have a bigger revenue because they are in a pricier service class.

##### Fare per engaged hour

 Strongest numeric associations:

 ┌─────────────────────────────┬────────────┐
 │ Predictor                   │ Spearman ρ │
 ├─────────────────────────────┼────────────┤
 │ In-route duration           │ -0.499     │
 ├─────────────────────────────┼────────────┤
 │ Deadhead-to-pickup duration │ -0.498     │
 ├─────────────────────────────┼────────────┤
 │ Engaged duration            │ -0.243     │
 ├─────────────────────────────┼────────────┤
 │ Passenger-trip duration     │ -0.131     │
 └─────────────────────────────┴────────────┘

The correlations work in reverse here. For instance, longer durations are associated with smaller fare per engaged hour. This may make sense given that the response variable has time in the denominator.

Even so, it is interesting to see that the second-strongest numeric association is with deadhead time: higher revenue per engaged hour is associated with shorter deadhead-to-pickup times. This supports investigating dispatch policies with shorter pickup approaches, but does not itself establish their causal benefit.

Finally, trip distance has a much smaller raw association (Spearman ρ ≈ 0.066) than the duration variables.

Among the categorical ones, we have

 - Category: eta-squared ≈ 0.143 (large effect)
 - Trip hour: ≈ 0.068 (medium effect)
 - Driver ID: ≈ 0.056 (small effect)

Category again shows a substantial association with fare efficiency, and trip hour shows a moderate one. The latter could reflect traffic, which also affects trip time, but that hypothesis cannot be established from this dataset alone.

##### Fare per passenger distance

 Strongest numeric associations:

 ┌─────────────────────────┬────────────┐
 │ Predictor               │ Spearman ρ │
 ├─────────────────────────┼────────────┤
 │ Distance                │ -0.772     │
 ├─────────────────────────┼────────────┤
 │ Passenger-trip duration │ -0.496     │
 ├─────────────────────────┼────────────┤
 │ Engaged duration        │ -0.485     │
 └─────────────────────────┴────────────┘

Just like before, larger trip distances are associated with smaller values, which also makes sense given distance's presence in the denominator. However, it is noteworthy that durations are important for this metric, unlike fare per engaged hour, where raw distance was less relevant.

Strongest categorical association:

 - Category: eta-squared ≈ 0.274 (large effect)

##### H3 cells association results

 ┌─────────────────────────┬──────────────┬─────────────┬───────────────────────────────────┐
 │ Response                │ H3 predictor │ Eta-squared │ Rank among categorical predictors │
 ├─────────────────────────┼──────────────┼─────────────┼───────────────────────────────────┤
 │ Total fare              │ Dropoff cell │ 0.101       │ 4                                 │
 ├─────────────────────────┼──────────────┼─────────────┼───────────────────────────────────┤
 │ Total fare              │ Pickup cell  │ 0.081       │ 5                                 │
 ├─────────────────────────┼──────────────┼─────────────┼───────────────────────────────────┤
 │ Fare per engaged hour   │ Dropoff cell │ 0.055       │ 5                                 │
 ├─────────────────────────┼──────────────┼─────────────┼───────────────────────────────────┤
 │ Fare per engaged hour   │ Pickup cell  │ 0.051       │ 6                                 │
 ├─────────────────────────┼──────────────┼─────────────┼───────────────────────────────────┤
 │ Fare per passenger mile │ Dropoff cell │ 0.194       │ 2                                 │
 ├─────────────────────────┼──────────────┼─────────────┼───────────────────────────────────┤
 │ Fare per passenger mile │ Pickup cell  │ 0.177       │ 3                                 │
 └─────────────────────────┴──────────────┴─────────────┴───────────────────────────────────┘

At resolution 6, the H3 cells have modest associations with total fare and fare per engaged hour, but stronger associations with fare per passenger mile, especially the drop-off cell. Some drop-off regions may therefore have higher fare per passenger mile. These comparisons remain exploratory because many cells contain few trips.

#### Plots

The generated figures are in `data_analysis/part1_completed_trips/output/figures/`.

##### Total fare

For total fare against passenger-trip distance and passenger duration, scatterplots were created, together with lines fitted using LOESS (Locally Estimated Scatterplot Smoothing). As expected from the correlation analysis, both show a clear upward pattern.

For category, boxplots were plotted per category. We already know from the Kruskal–Wallis test that there is a difference across groups, even if it does not identify which specific groups differ. Pairwise comparisons could be added if needed, with an appropriate multiple-comparison adjustment. From the boxplots alone, airport categories appear to have the highest fares.

##### Fare per engaged hour (FH)

The FH smoothed line decreases as deadhead-to-pickup time increases, before flattening somewhat. This is consistent with shorter pickup approaches being associated with higher fare efficiency, although a causal benefit of closer-vehicle dispatching cannot be established from this dataset alone.

In terms of booking hour, fare per engaged hour appears lower between 9h and 22h, while slightly higher values occur between 6h and 8h. This is consistent with time-varying traffic or demand, but the dataset does not identify the mechanism.

For category, airport trips again appear favourable, this time in terms of fare per engaged hour. This is not a direct measure of profit because driver costs and unobserved online time are unavailable.

##### Fare per distance (FD)

Similarly to before, FD declines sharply with trip distance before the slope becomes less steep. The log–log sensitivity model still estimates a continued decline at longer distances, but with diminishing percentage changes.

In terms of category, airport trips are not the most favourable for FD, unlike the other two responses. Drivers prioritizing this particular metric may therefore find longer airport trips less attractive, although this does not measure total hourly profit.

One other interesting pattern is that FD becomes larger for drop-offs closer to the centre and in some places much farther away. The distant-cell pattern is based on sparse observations and should be treated as exploratory rather than evidence of a general spatial association.

#### Linear regression

Once we have a good idea of which variables are most associated with each response, we can create multivariable linear regression models to better understand each predictor's adjusted association with revenue.

##### Total fare

Adjusted R² = 0.919, RMSE ≈ £3.30.

Holding category, hour, and other numeric predictors constant:

┌─────────────────────────┬──────────────────────┐
│ Predictor               │ Adjusted association │
├─────────────────────────┼──────────────────────┤
│ Distance                │ +£0.836 per mile     │
├─────────────────────────┼──────────────────────┤
│ Passenger duration      │ +£0.201 per minute   │
├─────────────────────────┼──────────────────────┤
│ Deadhead-to-pickup time │ -£0.030 per minute   │
└─────────────────────────┴──────────────────────┘

Distance and duration have strong positive adjusted associations. Deadhead is not clearly associated with total fare after adjustment: 95% CI approximately -£0.066 to +£0.005 per minute, p ≈ 0.093.

That distinction makes sense: deadhead consumes time but does not directly determine the passenger fare.

##### Fare per engaged hour

Adjusted R² = 0.537, RMSE ≈ £6.07/hour.

┌─────────────────────────┬─────────────────────────┐
│ Predictor               │ Adjusted association    │
├─────────────────────────┼─────────────────────────┤
│ Distance                │ +£0.783/hour per mile   │
├─────────────────────────┼─────────────────────────┤
│ Passenger duration      │ -£0.254/hour per minute │
├─────────────────────────┼─────────────────────────┤
│ Deadhead-to-pickup time │ -£0.765/hour per minute │
└─────────────────────────┴─────────────────────────┘

The deadhead association remains strongly negative after adjustment, with a 95% CI of approximately -£0.852 to -£0.679/hour per minute.

Operationally, the coefficient corresponds to roughly £7.65/hour lower fare efficiency per additional 10 deadhead minutes, holding the other modelled variables constant. This is the strongest evidence so far for investigating closer-vehicle dispatching, although it remains observational rather than causal.

##### Fare per passenger mile

Adjusted R² = 0.316, RMSE ≈ £0.844/mile.

Distance remains negatively associated after category adjustment:

- -£0.103/mile per additional mile
- 95% CI approximately -£0.121 to -£0.084

Category differences also persist after distance adjustment. For example, relative to standard Bolt [Greater London], Heathrow has a positive adjusted coefficient. This contrasts with its lower raw £/mile and illustrates why adjustment matters. However, this model has the weakest diagnostics and should be interpreted cautiously.

##### Category associations

I noticed that, for both the first two revenues, the coefficients of the categories are large and most confidence intervals do not touch zero. Here is an explanation about them.

Yes—many are substantial and their driver-clustered confidence intervals exclude zero. But they are contrasts against the reference category, not standalone fares or direct airport-versus-airport comparisons.

The reference is:

- Bolt [Greater London]
- hour 17 in the models containing hour

So a Heathrow coefficient of £9.75 means:

> At the same modelled distance, passenger duration, deadhead duration, and booking hour, Heathrow trips are associated with approximately £9.75 higher total fare than otherwise equivalent standard Greater London trips.

Selected airport coefficients are:

┌─────────────────────────────────────┬───────────────────────┬──────────────────────┐
│ Category vs standard Greater London │ Total fare difference │ Fare/hour difference │
├─────────────────────────────────────┼───────────────────────┼──────────────────────┤
│ Bolt [Heathrow]                     │ +£9.75                │ +£8.83/hour          │
├─────────────────────────────────────┼───────────────────────┼──────────────────────┤
│ Bolt [Central London TO Airport]    │ +£8.84                │ +£7.19/hour          │
├─────────────────────────────────────┼───────────────────────┼──────────────────────┤
│ Bolt [Greater London TO Airport]    │ +£4.03                │ +£5.69/hour          │
└─────────────────────────────────────┴───────────────────────┴──────────────────────┘

The corresponding 95% confidence intervals all exclude zero. For example:

- Heathrow total fare: £6.93 to £12.57
- Heathrow engaged-hour rate: £5.32 to £12.35/hour
- Greater London TO Airport total fare: £1.51 to £6.55
- Greater London TO Airport engaged-hour rate: £2.89 to £8.50/hour

This indicates an airport/category premium in the observed data beyond what distance and duration alone explain.

Important points:

- These are adjusted associations, not causal airport effects.
- The airport groups contain approximately 21–40 observations, so they are usable but still relatively small.
- Coefficients compare each category with the reference. They do not show that Heathrow differs significantly from Central London TO Airport, for example.
- Category combines product, geography, airport status, and sometimes pre-booking. We cannot identify which aspect produces the association.
- The coefficient p-values have not received a separate categorical post-hoc multiple-comparison adjustment. Effect sizes and confidence intervals are more useful here than declaring every category “significant”.
- The pooled Other coefficient is not a meaningful product-level association because it combines unrelated rare categories.

The per-mile model also gives positive adjusted airport coefficients despite low raw airport £/mile. That can be interpreted as:

> Airport trips have low £/mile partly because they are long; at a comparable modelled distance, their category pricing may actually be higher.

However, because the per-mile model has the weakest functional-form diagnostics, I would present that particular interpretation as exploratory.

#### Sensitivity analysis

When checking the residual graphs for each revenue type, the Q–Q plots show departures from normality, Scale–Location plots suggest heteroscedasticity, and Residuals-vs-Fitted plots show remaining nonlinear patterns. The latter are the most important concern for the mean specification.

Each final model uses 1,604 positive-fare trips. Zero exclusions are explicitly recorded.

##### Log total fare

Adjusted R² = 0.836 on the log-response scale:

- Distance: approximately +2.21% fare per mile
- Passenger duration: approximately +1.67% fare per minute
- Deadhead: no clear adjusted association, p ≈ 0.972

This supports the original interpretation that deadhead is not materially associated with total fare after adjustment.

##### Log engaged-hour revenue with deadhead spline

Adjusted R² = 0.581:

- Distance: approximately +2.53% per mile
- Passenger duration: approximately -0.80% per minute
- Deadhead: smooth, consistently negative adjusted curve

The spline curve declines steeply initially and then more gradually, without an implausible reversal.

##### Log fare per mile with log-distance

Adjusted R² = 0.756:

- Distance elasticity: -0.425
- 95% CI: approximately -0.445 to -0.406

Thus, a 1% longer trip is associated with approximately 0.42% lower fare per passenger mile, holding category constant. The back-transformed curve is strictly decreasing and avoids the original model’s negative fitted values.

These R² values are on log-response scales and should not be directly compared with the raw-response models.

##### Airport associations

The airport-category associations also persist in multiplicative form. Relative to standard Greater London:

┌─────────────────────────┬───────────────────────────────┐
│ Response                │ Heathrow adjusted association │
├─────────────────────────┼───────────────────────────────┤
│ Total fare              │ approximately +35.5%          │
├─────────────────────────┼───────────────────────────────┤
│ Engaged-hour revenue    │ approximately +36.0%          │
├─────────────────────────┼───────────────────────────────┤
│ Fare per passenger mile │ approximately +57.9%          │
└─────────────────────────┴───────────────────────────────┘

The other airport-category coefficients are also generally positive, although the total-fare confidence interval for Greater London TO Airport now just crosses zero.

The full diagnostics are still not perfect, but the main directions and conclusions remained consistent after the transformations. Hence, this gives a defensible stopping point for Part 1.

### Conclusion

The main conclusions are:

#### Total fare

- Total fare is strongly associated with both passenger-trip duration and distance. Spearman's ρ is slightly higher for duration (0.897) than distance (0.873), and both remain positive after adjustment; their coefficients should not be ranked directly because they have different units.
- Deadhead-to-pickup time is not clearly associated with total fare after adjustment. This does not imply that vehicle starting position has no operational impact, particularly on fare per engaged hour.
- Category is relevant, and airport-related categories are associated with larger total fares even after adjustment. Category bundles product and geography, so this is not necessarily a pure service-class effect.

#### Fare per engaged hour

- Distance has a weak raw Spearman correlation (ρ ≈ 0.066), but a positive adjusted association after controlling for passenger duration, deadhead time, category, and hour.
- Deadhead-to-pickup time has a strong negative raw and adjusted association. This is consistent with drivers not being directly paid for the pickup approach and supports investigating shorter-approach dispatching, without claiming a proven causal benefit.
- Passenger-trip duration is also negatively associated with fare per engaged hour after adjustment.
- Category is relevant here as well, with airport-related categories associated with larger fares per engaged hour.

#### Fare per distance

- It is negatively associated with trip distance, which makes sense given this term is in the denominator.
- Category differences also remain, even after distance adjustment.
- The raw-scale model has the weakest diagnostics, so its individual coefficients require caution. The log–log sensitivity model provides a more suitable functional form and preserves the negative distance association, but the analysis remains observational.

## Part 2: All trips

The goal of this part is to try to infer which parameters produce a better chance of getting a `Finished` trip. We _believe_ that getting more trips may increase the revenue types. Keep in mind that this hypothesis cannot be proven by the data and we may need simulations next to confirm it.

### Pre-processing

The not-`Finished` trips do not get a `distance_in_miles` parameter filled, likely because they lack the path followed by the car. However, given the previous results, we believe this to be an important variable to be known, hence we'll try to supply it with distance calculations here.

#### Great circle distance

(Note from Kimicode)

Implemented a separate Python project in distance_estimation/, with haversine distance calculated for every request and validated against finished trips.

##### Results

All 5,576 requests received an estimate. Validation included all 1,608 finished trips, retaining anomalous records.

┌────────────────────────────────────┬─────────────┐
│ Measure                            │ Result      │
├────────────────────────────────────┼─────────────┤
│ Pearson correlation                │ 0.955       │
├────────────────────────────────────┼─────────────┤
│ Spearman correlation               │ 0.953       │
├────────────────────────────────────┼─────────────┤
│ Pearson after log1p transformation │ 0.944       │
├────────────────────────────────────┼─────────────┤
│ MAE                                │ 2.278 miles │
├────────────────────────────────────┼─────────────┤
│ Median absolute error              │ 1.380 miles │
├────────────────────────────────────┼─────────────┤
│ RMSE                               │ 3.831 miles │
├────────────────────────────────────┼─────────────┤
│ Median recorded/haversine ratio    │ 1.413       │
├────────────────────────────────────┼─────────────┤
│ Absolute error within 1 mile       │ 34.5%       │
└────────────────────────────────────┴─────────────┘

The descriptive relationship is:

```text
recorded_miles = 0.410 + 1.355 × haversine_miles
```

##### Interpretation

Haversine captures the broad trip-length ordering very well, but it systematically underestimates recorded distance. The typical recorded trip is approximately 40% longer than its straight-line counterpart.

Correlation is also weaker within distance bands, particularly for short trips. Therefore, I would not use haversine as a direct substitute for road miles or apply a single correction multiplier. It remains useful as a geometric feature and fallback.

The validation also identified 13 comparison-review flags:

- Six nearly coincident-endpoint trips with more than two recorded miles.
- Two exactly coincident-endpoint trips with positive recorded distances.
- Seven trips whose recorded distance was more than one mile below haversine.

These records were retained and flagged, not removed. OSRM cannot repair inconsistencies between supplied endpoints and recorded distances.

Overall: the results justify trying local OSRM for more realistic distance and duration features in Part 2.

##### Anomalies

- Some records have a too much greater `distance_in_miles` when the haversine is < 0.1 mile. My belief is that the driver may have taken roundabout paths or took wrong tours, hence increasing it. Of course, this cannot be proven as I don't even know if the `distance_in_miles` measures the car mileage between the start and end with sensors or whatever, hence it is plain speculation.

- Some distances are below haversine, which I honestly cannot explain

### OSRM estimation

As the absolute error per mile is incredibly large for haversine, another attempt is to compute street distances. Here, I use the Open Source Routing Machine (OSRM) with data taken from geofabrik.


Retrieval

 - 5,576/5,576 requests have street distances.
 - 5,215 unique coordinate pairs were queried and cached.
 - No failed routes.
 - Fields added:
     - street_distance_meters
     - street_distance_miles
     - street_distance_status
 - Route geometry and duration were not retained.
 - Recorded distance_in_miles remains unchanged.

 Main output:

 distance_estimation/output/request_street_distances.csv

 Validation

 Both providers were evaluated on the same 1,608 finished trips:

 ┌─────────────────────────────────┬─────────────┬─────────────┐
 │ Measure                         │ Haversine   │ OSRM street │
 ├─────────────────────────────────┼─────────────┼─────────────┤
 │ Pearson correlation             │ 0.955       │ 0.964       │
 ├─────────────────────────────────┼─────────────┼─────────────┤
 │ Spearman correlation            │ 0.953       │ 0.961       │
 ├─────────────────────────────────┼─────────────┼─────────────┤
 │ MAE                             │ 2.278 miles │ 0.749 miles │
 ├─────────────────────────────────┼─────────────┼─────────────┤
 │ Median absolute error           │ 1.380 miles │ 0.262 miles │
 ├─────────────────────────────────┼─────────────┼─────────────┤
 │ RMSE                            │ 3.831 miles │ 2.210 miles │
 ├─────────────────────────────────┼─────────────┼─────────────┤
 │ Median recorded/estimated ratio │ 1.413       │ 1.037       │
 ├─────────────────────────────────┼─────────────┼─────────────┤
 │ Within 1 recorded mile          │ 34.5%       │ 83.8%       │
 ├─────────────────────────────────┼─────────────┼─────────────┤
 │ Identity R²                     │ 0.772       │ 0.924       │
 └─────────────────────────────────┴─────────────┴─────────────┘

 OSRM reduced MAE by approximately 67%. The remaining differences are consistent with a routing proxy rather than exact realized mileage, especially for airport trips and anomalous short
 trips.

 Decision: proceed with street_distance_miles in Part 2. No further calibration is necessary.

 Anomaly interpretation

 The README now documents your hypotheses carefully:

 - Much longer recorded distances could reflect detours, wrong turns, or other longer paths, but inconsistent coordinates or unknown mileage semantics cannot be ruled out.
 - Distances below haversine cannot be explained by normal road-network circuity between identical endpoints. Coordinate/data semantics remain possible explanations.
 - Modest differences below OSRM are less concerning because drivers may choose different valid routes.

Data analysis

I decided to move on to a (logistic) regression at once and check the effect of pertaining independent variables directly.

Approach

I used logistic regression rather than ordinary linear regression because the response is binary:

```text
trip_succeeded = Finished versus any other status
```

The model uses only dispatch-time features:

- OSRM street distance
- Pickup/dropoff coordinate trends
- Service category
- Booking hour/day
- Scheduled status
- Payment type
- Driver fixed effects

Vehicle ID/model were excluded because they are effectively properties of the driver and cannot be separately identified alongside driver fixed effects.

I did not use iterative p-value deletion. Instead, I checked rank/convergence, numeric VIFs, joint predictor-group tests, effect sizes, calibration, and a nonlinear distance sensitivity
model.

Actual deadhead was excluded. Its missingness directly reflects funnel progression: it is unavailable for all rejected/nonresponse/driver-cancelled requests. An NA indicator would
therefore reveal the outcome rather than estimate a driver-facing deadhead incentive.

Main results

All 5,576 requests were included, with 1,608 successes and 42 driver clusters.

Model diagnostics:

- ROC AUC: 0.736
- McFadden pseudo-R²: 0.123
- Brier score: 0.176
- Numeric VIFs: 1.04–1.60
- Full-rank model; both primary and sensitivity models converged

Strongest adjusted predictor groups

1. Booking hour
2. Service category
3. Booking day
4. Pickup/dropoff coordinate trends

Driver-specific raw success rates also vary considerably, supporting their inclusion as controls. These are not interpreted as causal driver effects.

Street distance

The adjusted linear association is small and uncertain:

- OR 0.993 per mile
- 95% CI 0.966–1.020
- p ≈ 0.634

Raw success is U-shaped across distance bands, but the three-df spline model did not improve meaningfully:

- AIC: 6,052, versus 6,050 for linear distance
- Joint spline p ≈ 0.657

Therefore, the simpler model was retained. Distance’s raw pattern appears largely explained by category, geography, time, and driver composition.

Category examples

Relative to Bolt [Greater London]:

┌───────────────────────────┬─────────────┬───────────┐
│ Category                  │ Adjusted OR │ 95% CI    │
├───────────────────────────┼─────────────┼───────────┤
│ Comfort Central London    │ 4.34        │ 2.51–7.49 │
├───────────────────────────┼─────────────┼───────────┤
│ Central London TO Airport │ 2.25        │ 1.22–4.14 │
├───────────────────────────┼─────────────┼───────────┤
│ Central London            │ 1.33        │ 1.07–1.66 │
├───────────────────────────┼─────────────┼───────────┤
│ Comfort Greater London    │ 2.11        │ 1.18–3.80 │
└───────────────────────────┴─────────────┴───────────┘

These are odds ratios, not probability multipliers, and category groups remain relatively small.

Hours 6, 7, and 8 have positive adjusted associations relative to hour 13. Friday and Saturday also have positive associations relative to Monday.

Scheduled status and payment type show no clear adjusted associations.

---

Observed funnel

┌───────────────────────────┬──────────┬────────┬───────┐
│ Stage                     │ Eligible │ Events │ Rate  │
├───────────────────────────┼──────────┼────────┼───────┤
│ Driver responded          │ 5,576    │ 3,206  │ 57.5% │
├───────────────────────────┼──────────┼────────┼───────┤
│ Accepted among responders │ 3,206    │ 2,182  │ 68.1% │
├───────────────────────────┼──────────┼────────┼───────┤
│ Finished among accepted   │ 2,182    │ 1,608  │ 73.7% │
└───────────────────────────┴──────────┴────────┴───────┘

Failure composition:

- Driver did not respond: 2,370 — 59.7%
- Driver rejected: 1,024 — 25.8%
- Rider cancelled: 441 — 11.1%
- Driver cancelled: 114 — 2.9%
- Rider did not show: 19 — 0.5%

Thus, nonresponse and rejection account for 85.5% of failures. Among the 574 post-acceptance failures, 76.8% are rider cancellations.

Conditional model results

┌───────────────────────────┬────────────────────┬─────────┐
│ Stage model               │ McFadden pseudo-R² │ ROC AUC │
├───────────────────────────┼────────────────────┼─────────┤
│ Driver responded          │ 0.198              │ 0.782   │
├───────────────────────────┼────────────────────┼─────────┤
│ Accepted among responders │ 0.341              │ 0.864   │
├───────────────────────────┼────────────────────┼─────────┤
│ Finished among accepted   │ 0.053              │ 0.651   │
└───────────────────────────┴────────────────────┴─────────┘

The strongest observed predictor associations are therefore in response and especially acceptance, not post-acceptance completion.

### Predictor patterns

- Category: associated with response and acceptance, but not clearly with completion after acceptance.
- Booking hour: associated with all three stages.
- Booking day: associated with response and acceptance, but not clearly with completion.
- Scheduled status and payment type: no clear adjusted association at any stage.
- Street distance: no clear adjusted association at any stage.

Distance results per additional mile:

┌───────────────────────────┬───────┬─────────────┐
│ Stage                     │ OR    │ 95% CI      │
├───────────────────────────┼───────┼─────────────┤
│ Driver responded          │ 0.997 │ 0.979–1.016 │
├───────────────────────────┼───────┼─────────────┤
│ Accepted among responders │ 0.985 │ 0.933–1.040 │
├───────────────────────────┼───────┼─────────────┤
│ Finished among accepted   │ 1.010 │ 0.989–1.031 │
└───────────────────────────┴───────┴─────────────┘

This strengthens the earlier interpretation: raw distance-band differences do not translate into clear independent distance associations after adjustment.

Interpretation

The most defensible operational hypothesis is to prioritize investigation of response and acceptance processes, including category/time-specific dispatch behaviour and driver-facing
request information. Post-acceptance failure should be treated separately because it is dominated by rider cancellation and is less explained by the available variables.

These remain conditional observational associations, not causal transition effects or evidence that a specific dispatch/incentive change will work.
