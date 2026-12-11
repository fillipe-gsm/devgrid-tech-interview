# Ride-hailing analysis summary

## Executive summary

This analysis examined two complementary questions:

1. **Completed-trip economics:** which variables are associated with total fare, fare per engaged hour, and fare per passenger mile?
2. **Request success:** which dispatch-time variables are associated with a request ending as `Finished`, and where in the response–acceptance–completion funnel do failures occur?

The main conclusions are:

- Total fare is strongly associated with passenger distance and duration.
- Longer deadhead-to-pickup time is associated with lower fare per engaged hour, including after adjustment. This supports investigating shorter pickup approaches, but does not prove a causal benefit from closer-vehicle dispatching.
- Airport-related categories are associated with high total fares and high engaged-hour efficiency, but lower raw fare per passenger mile. These metrics answer different questions and should not be collapsed into one.
- Most unsuccessful requests occur before acceptance: driver nonresponse and rejection account for **85.5% of failures**.
- Response and especially acceptance are better explained by the available variables than post-acceptance completion. Category and booking hour are important; booking day also contributes to response/acceptance.
- OSRM street distance is a good approximation of recorded distance, but it has **no clear independent association with success after adjustment**, including within each funnel stage.
- Post-acceptance failure is dominated by rider cancellation and is poorly explained by the available variables.
- The data do not identify causal effects of fleet size, driver–vehicle reassignment, quoted deadhead incentives, rider-cancellation mechanisms, or operational policy changes.

These are observational associations suitable for prioritizing further investigation, not causal policy recommendations.

## Data and measurement scope

The extract contains:

- **5,576 unique requests** from **2026-08-17 to 2026-08-22**, inclusive;
- **1,608 finished trips**, an overall success rate of **28.84%**;
- 42 drivers and 41 vehicles;
- six mutually exclusive final statuses.

The business north star is driver/fleet revenue per hour. However, the dataset has no login sessions, continuous online state, or idle/repositioning time. Therefore:

- **Fare per engaged hour** is used as the observed time-efficiency proxy.
- Engaged time is deadhead-to-pickup + pickup waiting + passenger-trip duration.
- It is **not true revenue per online hour** or a direct profit measure.

Data-quality handling preserved structural missingness and anomalies rather than silently removing them. Four finished trips have zero fare, three have incomplete event histories, and 12 rejected requests have acceptance timestamps. Eligibility was applied separately for each Part 1 response. Status was used for Part 2 funnel definitions, with timestamp inconsistencies retained as review flags.

## Distance estimation for every request

Many unsuccessful requests lack realized trip distance. Haversine and local OSRM distances were therefore calculated from the requested pickup/dropoff coordinates without overwriting `distance_in_miles`.

Validation on the same 1,608 finished trips gave:

| Measure | Haversine | OSRM street |
|---|---:|---:|
| Pearson correlation | 0.955 | **0.964** |
| Spearman correlation | 0.953 | **0.961** |
| MAE | 2.278 miles | **0.749 miles** |
| Median absolute error | 1.380 miles | **0.262 miles** |
| Median recorded/estimated ratio | 1.413 | **1.037** |
| Within one recorded mile | 34.5% | **83.8%** |
| Identity R-squared | 0.772 | **0.924** |

All 5,576 requests received an OSRM route. `street_distance_miles` is therefore used as the common dispatch-time distance proxy. It describes OSRM's selected route, not the driver's realized path. Some anomalous endpoint/distance combinations remain unexplained and were flagged rather than deleted.

## Part 1: completed-trip economics

### Total fare

The strongest raw numeric associations are:

| Predictor | Spearman ρ |
|---|---:|
| Passenger-trip duration | 0.897 |
| Distance | 0.873 |
| Engaged duration | 0.864 |

The multivariable model has adjusted \(R^2 = 0.919\). Distance and passenger duration remain positive after adjustment. Deadhead is not clearly associated with total fare after adjustment: approximately **-£0.030 per minute**, with a 95% CI from -£0.066 to +£0.005.

This does not mean vehicle starting position is operationally irrelevant; it means deadhead does not materially explain the passenger fare after accounting for the other modelled variables.

### Fare per engaged hour

The strongest raw numeric associations are negative for in-route duration and deadhead-to-pickup time, both approximately \(-0.50\).

In the adjusted model:

| Predictor | Adjusted association |
|---|---:|
| Distance | +£0.783/hour per mile |
| Passenger duration | -£0.254/hour per minute |
| Deadhead-to-pickup time | **-£0.765/hour per minute** |

The deadhead 95% CI is approximately **-£0.852 to -£0.679/hour per minute**. The coefficient corresponds descriptively to about £7.65/hour lower efficiency per additional 10 deadhead minutes, holding the other variables constant. A log-response model with a natural spline preserves the smooth negative relationship.

This is the strongest Part 1 motivation for investigating shorter pickup approaches. It is not evidence of a causal dispatch effect, and actual deadhead cannot be used as a pre-acceptance predictor in Part 2.

### Fare per passenger mile

Fare per passenger mile declines strongly with distance:

- Spearman \(\rho = -0.772\);
- a log–log sensitivity model estimates distance elasticity **-0.425**.

Thus, a 1% longer trip is associated with approximately 0.42% lower fare per passenger mile, holding category constant. The log–log specification is more suitable than the raw linear model, whose diagnostics were weaker.

### Category and airport trade-offs

Category is relevant for all three responses. Airport-related categories have positive adjusted associations with total fare and engaged-hour revenue. For example, relative to standard `Bolt [Greater London]`, Heathrow is associated with approximately:

- **+£9.75 total fare** in the raw-scale adjusted model;
- **+£8.83/hour** in the engaged-hour model;
- +35.5% total fare and +36.0% engaged-hour revenue in the log sensitivity models.

Airport trips nevertheless have lower raw fare per passenger mile, partly because they are longer. At a comparable modelled distance, airport-category coefficients become positive, but this particular interpretation remains exploratory.

Category combines product, geography, airport status, and sometimes pre-booking. These are not pure service-class or causal airport effects.

## Part 2: request success and funnel analysis

### Overall success model

A multivariable logistic model used street distance, coordinate trends, category, booking hour/day, scheduled status, payment type, and driver fixed effects. Driver-clustered uncertainty was used for non-driver coefficients. Vehicle ID/model were excluded because they are effectively absorbed by driver identity.

The overall model has:

- ROC AUC **0.736**;
- McFadden pseudo-\(R^2\) **0.123**;
- Brier score **0.176**.

McFadden's measure is not equivalent to linear-model explained variance, and these are in-sample association diagnostics rather than held-out predictive validation.

### Funnel decomposition

| Stage | Eligible | Events | Conditional rate |
|---|---:|---:|---:|
| Driver responded | 5,576 | 3,206 | **57.5%** |
| Accepted among responders | 3,206 | 2,182 | **68.1%** |
| Finished among accepted | 2,182 | 1,608 | **73.7%** |

Unsuccessful requests comprise:

| Status | Count | Share of failures |
|---|---:|---:|
| Driver did not respond | 2,370 | 59.7% |
| Driver rejected | 1,024 | 25.8% |
| Rider cancelled | 441 | 11.1% |
| Driver cancelled | 114 | 2.9% |
| Rider did not show | 19 | 0.5% |

Among the 574 post-acceptance failures, **76.8% are rider cancellations**, 19.9% driver cancellations, and 3.3% no-shows.

### Conditional model comparison

| Stage model | McFadden pseudo-\(R^2\) | ROC AUC |
|---|---:|---:|
| Driver responded | 0.198 | 0.782 |
| Accepted among responders | **0.341** | **0.864** |
| Finished among accepted | 0.053 | 0.651 |

Response and acceptance therefore show the strongest observed predictor associations. The high acceptance-stage performance also includes driver fixed effects and should not be interpreted as entirely actionable explanation.

### Main predictor findings

- **Category:** associated with response and acceptance, but not clearly with completion after acceptance.
- **Booking hour:** associated with all three stages. Hours 6, 7, and 8 have positive adjusted associations relative to hour 13.
- **Booking day:** associated with response and acceptance, but not clearly with post-acceptance completion. Friday and Saturday are positive relative to Monday in the overall model.
- **Coordinates:** simple pickup/dropoff trends show stage-specific associations, but they are not a complete spatial specification.
- **Scheduled status and payment type:** no clear adjusted associations.
- **Street distance:** no clear adjusted association overall or at any stage.

Distance odds ratios per additional mile are:

| Stage | OR | 95% CI |
|---|---:|---:|
| Driver responded | 0.997 | 0.979–1.016 |
| Accepted among responders | 0.985 | 0.933–1.040 |
| Finished among accepted | 1.010 | 0.989–1.031 |

Raw success varies by distance band, but a nonlinear distance spline did not improve the overall model. The raw pattern appears largely explained by category, geography, time, and driver composition.

## H3 spatial analysis

Resolution-6 H3 cells were added for every request. There are 82 pickup and 137 dropoff cells.

For acceptance among responders, 23 pickup and 23 dropoff cells meet the threshold of at least 30 responders, covering **88.6%** and **83.0%** of responders respectively. Reliable-cell acceptance rates vary approximately from 48% to 90% for pickup cells, with broad dropoff-cell variation as well.

These are **unadjusted descriptive spatial patterns**. Cells differ in category, booking time, driver, and trip mix, so extreme cells are not causal zone effects. Sparse cells are faded/dashed on the interactive map rather than treated as reliable evidence.

Map: `spatial_features/output/request_funnel_h3_res6_map.html`.

## Operational interpretation and leverage

Statistical importance does not imply operational control.

### Potentially useful for targeting

- Booking hour/day and category can inform staffing, dispatch review, or targeted experiments even though demand timing and rider category selection cannot be controlled directly.
- Reliable H3 cells can identify areas for qualitative review or targeted data collection.
- The deadhead/fare-efficiency relationship motivates investigation of pickup approach distance and dispatch matching.

### Not identified by this extract

- **Fleet size:** there is no online-supply denominator, unmatched demand, session history, or post-dropoff vehicle availability.
- **Driver–vehicle reassignment:** drivers and vehicles are nearly one-to-one, so vehicle assignment is confounded with driver identity and request mix.
- **Driver-facing deadhead incentives:** actual deadhead is observed only after acceptance/arrival and is structurally missing for rejected/nonresponse requests. Quoted pickup ETA/distance is unavailable.
- **Rider-cancellation mechanisms:** rider reasons, history, quoted wait/price, and cancellation timing are unavailable.

The substantial driver heterogeneity justifies controlling for repeated driver behaviour, but does not demonstrate that changing a driver's vehicle would change success.

## Hypotheses that remain speculative

The following mechanisms are plausible but not established:

- Early bookings may be pre-planned or airport-related. However, `is_scheduled` has no clear adjusted association, so scheduled booking is not supported as the explanation.
- Weekend/public-transport differences could influence demand, but the extract covers only six days and one observation of each weekday. Day-of-week and date-specific shocks cannot be separated.
- Long recorded distances despite short geometric separation could reflect detours or wrong turns, but coordinate/mileage inconsistencies cannot be ruled out.
- Rider cancellation may depend on rider expectations, quoted wait, price, or lead time; none can be confirmed here.

## Recommended next steps for a real operational setting

1. **Prioritize response/acceptance investigation**, especially category- and hour-specific dispatch behaviour, while keeping rider cancellation as a separate problem.
2. **Collect driver-facing request information:** quoted pickup ETA/distance, quoted fare, incentives, and driver location/online state at dispatch.
3. **Collect rider-cancellation information:** reason, lead time, quoted wait/fare, cancellation timing, and rider history where appropriate and permissible.
4. **Run targeted experiments rather than inferring policy from associations.** Evaluate response, acceptance, completion, and revenue per online hour, with opportunity-cost and service-level guardrails.
5. **Do not simply maximize acceptance.** Additional low-value trips may reduce fleet revenue by occupying vehicles that could serve better subsequent demand.

A simulation could explore fleet/dispatch scenarios, but its conclusions would be assumption-driven rather than empirically identified by this extract.

## Final conclusion

The dataset supports a clear descriptive story:

- Fare mechanics and deadhead are central to completed-trip efficiency.
- Airport/category choice creates trade-offs between total fare, hourly efficiency, and distance yield.
- Most request losses occur before acceptance.
- Category and time are the strongest available non-driver request characteristics associated with response/acceptance.
- Post-acceptance completion, particularly rider cancellation, remains largely unexplained.

The appropriate interview outcome is therefore a set of prioritized operational hypotheses and data requirements—not a claim that the optimal fleet, dispatch, or acceptance policy has been identified.

## Part 3: assumption-driven fleet simulation

The `fleet_simulation/` uv/Python project uses SimPy to replay all 5,576 observed request arrivals while tracking active driver–vehicle units, vehicle positions, retries, travel times, and terminal outcomes. The expanded baseline compares random and nearest-first dispatch across 20/30/42/60 units and one/three/five maximum attempts, with five seeds per scenario (120 runs).

A separate Part 1 total-fare model without deadhead supplies passenger-fare predictions. Thus, deadhead affects efficiency through vehicle time and subsequent availability, not through a direct fare coefficient.

Baseline simulation patterns include:

- Nearest-first substantially reduces deadhead and increases fare per engaged hour, but has little effect on completion or revenue per fleet-online hour.
- Paired comparisons do not show a consistent random-dispatch total-fare advantage: random was higher in 21/60 pairs and averaged £249 less than nearest-first. After BH adjustment, total-fare and online-hour differences are not significant in any of the 12 cells, while engaged-hour revenue, fare per passenger + deadhead mile, and passenger-time share of engaged time all favor nearest-first in 12/12 cells.
- Additional attempts increase completion and total fare by construction, but can increase waiting and staleness.
- Larger fleets reduce staleness when retries are allowed, but fixed demand dilutes revenue per fleet-online hour.

These are conditional scenario results, not operational forecasts or evidence of an optimal fleet. See `fleet_simulation/README.md` and `fleet_simulation/output/simulation_summary.md` for assumptions, commands, results, and validation.

## Reproducibility

- Tidying: `data_tidying/`
- Completed-trip analysis: `data_analysis/part1_completed_trips/` (scripts 01–04)
- Request-success/funnel/H3 analysis: `data_analysis/part2_request_outcomes/` (scripts 05–07)
- Distance estimation and validation: `distance_estimation/`
- H3 features and interactive maps: `spatial_features/`
- SimPy fleet scenarios: `fleet_simulation/`
- Detailed methodology and output inventories: `data_analysis/README.md`, `data_tidying/README.md`, `distance_estimation/README.md`, `spatial_features/README.md`, and `fleet_simulation/README.md`
