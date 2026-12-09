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

#### Linear regression

Once we have a good idea of which variables are most correlated with each response variable, we can finally create (multi-variate) linear regression models to better understand the effect of each predictor to the revenues.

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

##### Category effect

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

So your reading is correct: there is evidence of an airport/category premium beyond what distance and duration alone explain.

Important points:

- These are adjusted associations, not causal airport effects.
- The airport groups contain approximately 21–40 observations, so they are usable but still relatively small.
- Coefficients compare each category with the reference. They do not show that Heathrow differs significantly from Central London TO Airport, for example.
- Category combines product, geography, airport status, and sometimes pre-booking. We cannot identify which aspect produces the association.
- The coefficient p-values have not received a separate categorical post-hoc multiple-comparison adjustment. Effect sizes and confidence intervals are more useful here than declaring
every category “significant”.
- The pooled Other coefficient is not a meaningful product-level effect because it combines unrelated rare categories.

The per-mile model also gives positive adjusted airport coefficients despite low raw airport £/mile. That can be interpreted as:

> Airport trips have low £/mile partly because they are long; at a comparable modelled distance, their category pricing may actually be higher.

However, because the per-mile model has the weakest functional-form diagnostics, I would present that particular interpretation as exploratory.

#### Sensitivity analysis

When checking for the residual graphs for each revenue type, we see that the models show violations of normality in the residuals in the QQ plot, possible heteroscedasticity, and nonlinearity -- the latter more important.


Each final model uses 1,604 positive-fare trips. Zero exclusions are explicitly recorded.

##### Log total fare

Adjusted R² = 0.836 on the log-response scale:

- Distance: approximately +2.21% fare per mile
- Passenger duration: approximately +1.67% fare per minute
- Deadhead: effectively zero, p ≈ 0.972

This supports the original interpretation that deadhead does not materially explain total fare after adjustment.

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

Thus, a 1% longer trip is associated with approximately 0.42% lower fare per passenger mile, holding category constant. The back-transformed curve is strictly decreasing and avoids the
original model’s negative fitted values.

These R² values are on log-response scales and should not be directly compared with the raw-response models.

##### Airport associations

The airport effects also persist in multiplicative form. Relative to standard Greater London:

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

The full diagnostics are still not perfect, but even with the transformations the results remained the same. Hence, this gives a defensible stopping point for part 1.

### Conclusion

We can determine that:

#### Total fare

- There is a high correlation with trips that are longer, followed by the trip duration. It seems distance is a better predictor in this case
- The Deadhead-to-pickup time seems insignificant to the total fare, hence possibly showing that the starting position of a vehicle does not have impact on it
- Category is relevant, and it seems that airport related ones are pricier service classes and indicate a larger total fare.

#### Fare per engaged hour

- Distance is again highly positively correlated to it
- On the other had, the Deadhead-to-pickup time is negatively correlated with it, and apparently as strong as the previous one. This may be an indication that drivers are not paid to approach the customer, hence suggesting that favoring vehicles that are closer to the pickup location can be better decision
- Right after, we have passenger duration also negatively correlated with it.
- Like before, category is also relevant, with airports producing larger fares per hour

#### Fare per distance

- It is negatively associated with trip distance, which makes sense given this term is in the denominator
- Category differences also remain, even after distance adjustment
- However, this model has the weakest diagnostics and we should refrain from strong opinions on it.
