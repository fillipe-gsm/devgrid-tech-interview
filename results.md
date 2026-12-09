# My results of the analysis

## Part 1: Completed trips

Here we focus on trips that were successfully completed. The goal is to determine which independent variables may be more associated with higher revenue values.

### Data Tidying

- 1608 of the 5576 (~29%) of the trips were considered successful, i.e., they concluded with `status` set to `Finished`
- The dataset spans 6 days, from 2026-08-17 to 2026-08-22
- Data auditing found that:
    - pickup and drop-off coordinates are all valid (all -90 <= lat <= 90 and all -180 <= lng <= 180), albeit this does not prove they are in the same city yet
    - 3 completed trips have an incomplete event history, i.e., misses one of the date for the lifecycle of a trip (dispatch time, pickup, drop-off etc.). This means it may not be possible to estimate revenue per time for these.
    - 4 completed trips have 0 in the fare value. It is unclear whether this is intended and it needs a bit more investigation.

Among the flagged data to review four trips (ids 15159907 15175320 15175325 15175385) have `trip_price_in_pound` = 0. It is not clear if this is uninteded (a missing value turned into 0?) or intended (rounding to zero? Or actual zero cost?). I tried looking for possible reasons, such as too short of trip distance. Three of them have indeed the shortest trip distances (0.00 0.01 0.13), but another has 0.72, and there are other non-zero trip fares data that are shorter.

I believe we should keep this data anyway as there are no compelling reasons to remove them, even if they may complicate the analyses later.

In any case, the 3 trips with incomplete event history should be removed anyway as they do not allow the computation of revenue per distance or per engaged hour, so we remain with only one zero fare trip.

### Pre-processing

I decided to augment the original data with more information that can (possibly) help explaining the expected revenue. The added information should be computed from the existing ones.

#### Uber h3 cells

The pickup and drop-off coordinates are used in the next section as numerical predictors to revenue. They have a bit of usefulness like "higher latitude values mean more to the north" and so on, but this may not be intuitive for us.

Hence, I proposed to make use of Uber H3 cells to define "neighborhood-like" zones. With this, _maybe_ we can explain that some pickup or drop-off regions are better for revenue.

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

For the numerical ones, we used Spearman's rho test, which is a non-parametrical version of the Person's correlation test, hence allowing us to not rely on normality assumptions. Moreover, we may assume

 - extreme airport fares and durations;
 - heavy-tailed fare-per-hour/mile ratios;
 - nonlinear but monotonic relationships;
 - influential outliers.

Spearman's rho provides robustness against all of these, at the cost of showing a monotonic relationship rather than a linear one, but which should be more than enough for our analysis.

And for the categorical ones, we used Kruskal–Wallis test with rank-based eta-squared, again non-parametric.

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

It is interesting to see that the deadhead time has a small effect (0.18677024440168244) compared to the rest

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

The correlations work in reverse here. For instance, longer trips mean smaller fare/engaged hour. This may make sense from the formula given that the response variable has the time in the denominator.

Even so, it is interesting to see that the second best predictor is the deadhead time, meaning that better revenues/time are associated with picking vehicles closer to the pickup point.

Finally, we can see that the trip distance has a much smaller effect (value 0.0660071505781954) than the time.

Among the categorical ones, we have

 - Category: eta-squared ≈ 0.143 (large effect)
 - Trip hour: ≈ 0.068 (medium effect)
 - Driver ID: ≈ 0.056 (small effect)

The category is again a good predictor or fare, and the trip hour is okay. The latter is possibly affected by traffic, which also affects trip time, but this is a hypothesis that cannot be explained by the data only.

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

Just like before, bigger trip distances mean smaller values, which also make sense given its presence in the denominator. However, it is noteworthy to see that the durations are important for this metric, differently to the fare per engaged hour where the distance was less relevant.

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

As we can see, the H3 cells are okay-ish predictors for both total fare and fare per engaged hour, but they have strong predictions for fare per passenger mile, specially the drop-off cell. It may be that some drop-off regions become more expensive to get.

#### Plots

The generated figures in ./data_analysis/output/figures/

##### Total fare

For total fare per passenger trip distance and passenger duration, a scatterplot was created, together with a line fit using LOESS (Locally Estimated Scatterplot Smoothing). As expected from the correlation analysis, both show a definitive upward pattern.

For the category, boxplots were plotted per category. We already know from the Kruskall-Wallis test that there is a significant difference between the groups, even if not which ones are the most expensive. I guess we can make pair-wise comparisons between them if this can be deemed required. From the boxplots only it may look that the airport categories fare the best.

##### Fare per engaged hour (FH)

The FH smoothed line reduces when deadhead distances increase, until a point where this flattens a bit. This may be an indication that picking vehicles closer to the pickup location can favour this metric, although we cannot prove from the data only.

In terms of book hour, it seems the cheaper prices happen between 9h and 22h, meaning London can be a busy city. Between 6h-8h we get slightly larger fares per engaged hour.

For category, we get the same conclusion of before that airport categories may be more profitable.

##### Fare per distance (FD)

Similarly to before, FD declines sharply with trip distance up to a point of flattening, meaning that increasing trip distances do not necessarily decrease this metric forever.

In terms of category, it is interesting to check that the airport ones are not the most favorable as what happened to the other two. For the point of view of drivers that may favor this metric, they may not prefer such longer trips.

One other interesting fact is that FD becomes bigger for drop-offs closer to the center and for places much farther.
