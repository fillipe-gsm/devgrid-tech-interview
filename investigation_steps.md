# Investigation steps

## 1. Objective and guiding principle

Use **driver/fleet revenue per hour** as the business north star, while remaining explicit about what this observational extract can measure.

The investigation has two complementary parts:

1. **Completed-trip economics:** among finished trips, investigate total fare and efficiency relative to passenger distance and observed engaged time.
2. **Request outcomes:** across all dispatched requests, investigate which request characteristics are associated with successful completion and with different stages of the request funnel.

These analyses can identify associations and generate operational hypotheses. They cannot, by themselves, establish that changing a driver or fleet policy would cause an improvement.

A later simulation can compare operational policies under explicit assumptions, but that is a separate stage.

## 2. Terminology

Use **deadhead-to-pickup time** for the empty drive from driver acceptance to arrival at the pickup point:

- `deadhead_to_pickup_duration_min` = `pickup_duration_in_min`
- `passenger_trip_duration_min` = `ride_duration_in_min`
- `pickup_waiting_duration_min` = `waiting_duration_in_min` (currently zero throughout)

“Deadhead” is standard transport terminology for movement without a passenger. The specific phrase “deadhead-to-pickup” avoids including unobserved repositioning after drop-off. Avoid the more ambiguous term “empty time”, which could also mean idle waiting.

For completed trips, define observed engaged time as:

```text
engaged_duration_min =
    deadhead_to_pickup_duration_min
    + pickup_waiting_duration_min
    + passenger_trip_duration_min
```

The waiting component is retained in the definition even though it is zero in this extract.

A sensitivity check may instead use dispatch-to-arrival time (`inroute_duration_in_min`), producing a **dispatch-to-drop-off** denominator. This must not be confused with the primary acceptance-to-drop-off denominator.

## 3. Working assumptions

Document these as assumptions rather than established facts:

1. `trip_price_in_pound` represents the driver's income associated with the request for the purpose of this analysis, regardless of whether it is gross, net of commission, or adjusted elsewhere.
2. Total fare, fare per engaged hour, and fare per passenger mile are all useful response variables. They answer different questions and none should silently replace the others.
3. The post-acceptance drive to pickup is made without a passenger.
4. Drivers may see **estimates** of pickup distance/time, passenger-trip distance/time, and expected fare before accepting a request, consistent with common ride-hailing interfaces.
5. The dataset does not contain the exact estimates quoted to drivers. For this interview exercise, observed actual values may nevertheless be used as **proxies for those pre-acceptance estimates** when this is necessary to make progress. This is a deliberate simplification: actual and quoted values can differ, and realized values are unavailable for many unsuccessful requests. Results using this proxy must be labelled exploratory, and comparable estimated features for every request are preferable when available.
6. The baseline acceptance/completion analysis will use information plausibly available at dispatch. Estimated routing features for all requests may subsequently be added under assumptions 4 and 5.
7. The operations are in London, but coordinate validity and geographic coverage still need to be checked from the data. A map of all origins and destinations can provide a useful visual confirmation after basic coordinate validation.
8. Charged cancellation/no-show fees are part of observed income. They are likely secondary here because Part 1 concerns finished-trip economics and Part 2 concerns success versus failure rather than revenue. Their materiality should still be checked, and they should not be folded into finished-trip duration metrics where their durations are not comparable.

## 4. Response variables and eligibility rules

### Completed-trip economics

| Response | Definition | Main eligibility rule |
|---|---|---|
| Total fare | `trip_price_in_pound` | `status == "Finished"`; retain and flag zero-fare anomalies |
| Fare per engaged hour | `60 * trip_price_in_pound / engaged_duration_min` | Finished, valid event history, and positive engaged duration |
| Fare per passenger mile | `trip_price_in_pound / distance_in_miles` | Finished and strictly positive passenger-trip distance |

Fare per passenger mile is a useful driver heuristic and yield diagnostic. It excludes deadhead distance and should not be interpreted as overall profitability.

Fare per engaged hour is the primary observed time-efficiency proxy. It is not true revenue per online hour because it excludes unobserved idle, offline, and repositioning time.

### Request outcome

Define the initial binary outcome as:

```text
trip_succeeded = (status == "Finished")
trip_failed = not trip_succeeded
```

All finished rows have an acceptance timestamp, so this also implements the proposed “accepted and finished” definition. The binary outcome is useful for a broad comparison, but `trip_failed` is heterogeneous and must not be interpreted as driver rejection.

Retain the component outcomes for a funnel analysis:

- driver did not respond;
- driver rejected;
- driver accepted;
- rider cancelled;
- driver cancelled;
- rider did not show;
- finished.

Acceptance flags must be defined carefully because a small number of status/timestamp inconsistencies already exist.

## 5. Step-by-step plan

### Step 1 — Tidy and audit without hiding data problems

Work from a parsed copy while preserving the original CSV unchanged.

1. Parse timestamps, booleans, and numeric columns.
2. Keep `trip_id` as an identifier rather than a continuous numeric variable.
3. Split pickup and drop-off coordinates into latitude/longitude fields.
4. Validate coordinate ranges and inspect implausible or repeated locations.
5. Check timestamp ordering and revalidate the duration formulas.
6. Distinguish structural missingness caused by request stage from unexpected missingness.
7. Do not convert all blank numeric values to zero or impute unfinished-trip distance/duration.
8. Flag the finished rows with missing event history, zero distance, or zero fare.
9. Check duplicate identifiers and repeated driver/vehicle assignments.
10. Keep monetary components separate until inclusion rules are explicit; in particular, do not blindly add cancellation fees to a price that already appears to contain them.
11. Round floating-point artefacts for presentation, not as a substitute for documenting anomalies.

Produce a short audit table showing row counts and eligibility for each subsequent analysis.

### Step 2 — Create the baseline derived fields

Create only fields with clear definitions:

- `trip_succeeded` and funnel/outcome flags;
- booking date, hour, and day of week;
- `deadhead_to_pickup_duration_min`;
- `engaged_duration_min`;
- `fare_per_engaged_hour`;
- `fare_per_passenger_mile`;
- straight-line pickup-to-drop-off distance for every request;
- analysis eligibility flags for each response variable.

Keep dispatch-to-drop-off time and its corresponding fare rate only as sensitivity fields if needed.

### Step 3 — Validate the straight-line distance baseline

Calculate haversine (great-circle) distance between requested pickup and drop-off coordinates for all requests.

For finished trips:

1. Compare straight-line distance with `distance_in_miles` using distributions, error summaries, and a scatter plot.
2. Inspect cases where recorded distance is zero, implausibly small, or far larger than straight-line distance.
3. Check whether ratios and errors differ systematically for airport trips, very short trips, or particular areas.
4. Use this comparison to assess coordinate plausibility, not to replace actual recorded distance.

Straight-line distance is only a baseline. London's road network, one-way streets, river crossings, and routing restrictions can make it a poor approximation of driven distance.

### Step 4 — Add local OSRM estimates if the coordinate audit supports them

If coordinates are usable and straight-line estimates prove inadequate:

1. Use an appropriate OpenStreetMap extract for London and run OSRM locally.
2. Calculate routed pickup-to-drop-off distance and estimated driving duration for **all** requests.
3. Record the OSM extract date, OSRM version/profile, and routing settings for reproducibility.
4. Validate routed distance against recorded `distance_in_miles` on finished trips.
5. Treat OSRM duration as an estimate, not actual traffic-aware trip duration.
6. Investigate snapped-coordinate errors and failed routes rather than silently discarding them.

These routed features can approximate information available to a driver at dispatch. They still must not be described as the exact quotes shown by Bolt.

H3 is optional rather than part of the baseline. Add it only if spatial aggregation proves necessary; continuous coordinates or simpler zones may be sufficient. Any zones require minimum-sample-size checks because the extract covers only six days.

### Step 5 — Analyze completed-trip economics

Among eligible finished trips:

1. Start with total fare and its relationship to passenger distance and passenger-trip duration.
2. Examine how deadhead-to-pickup time is associated with fare per engaged hour.
3. Analyze all three response variables: total fare, fare per engaged hour, and fare per passenger mile.
4. Compare service category, booking time, scheduled status, location, driver, and vehicle model descriptively.
5. Check whether apparent vehicle effects are actually category, driver, geography, or assignment effects.
6. Inspect short-trip ratio instability and high-leverage outliers such as airport trips.
7. Where useful, move from group summaries to regression or another multivariable association model.
8. Use “associated with” or “predicts”, not “causes” or “affects”.

Check the materiality of cancellation/no-show income and report it separately if relevant; it is not a central response in either main analysis.

### Step 6 — Analyze success and the request funnel

Begin with `trip_succeeded` versus `trip_failed`, then separate the funnel stages so rider behaviour is not mistaken for driver rejection.

The baseline feature set should be plausibly available at dispatch:

- service category;
- booking hour/day and scheduled status;
- pickup and drop-off coordinates or robust spatial summaries;
- straight-line distance, later replaced or supplemented by OSRM estimates;
- driver/vehicle identifiers where appropriate.

Additional guidelines:

1. Establish driver-specific baselines because requests from the same driver are not independent and acceptance behaviour may vary substantially.
2. Use minimum sample sizes for category, time, and spatial breakdowns.
3. Do not use actual post-acceptance deadhead time, actual passenger-trip duration, final fare, or other realized outcomes as **baseline** predictors of acceptance. Under assumption 5, an exploratory sensitivity analysis may treat them as proxies for the estimates shown to drivers, but their absence on unsuccessful requests must be handled explicitly rather than silently dropping or imputing those requests.
4. If dispatch-only features provide little insight, add OSRM-derived expected distance/duration under the stated driver-information assumption.
5. If expected fare is explored, prefer an explicitly labelled estimate available for every request. Any alternative use of realized fares as quote proxies is an exploratory simplification and requires special care because those fares are largely confined to finished/charged requests.
6. Treat findings as associations and hypotheses about driver/rider behaviour, not proof of motivation.

### Step 7 — Synthesize operational opportunities

Bring the two parts together by looking for segments with combinations of:

- low success or acceptance;
- high rider/driver cancellation;
- long deadhead-to-pickup time;
- low fare per engaged hour;
- high total fare despite lower distance-based yield;
- unusually attractive or unattractive time/location/category patterns.

Distinguish clearly between:

- an observed pattern;
- a proposed explanation;
- a recommended operational experiment.

Do not claim that accepting more trips necessarily increases total revenue. Additional low-value trips may create opportunity costs by preventing better subsequent trips.

### Step 8 — Reserve policy trade-offs for the simulation stage

The hypothesis that accepting more trips increases total revenue is better explored in a simulation where policies can be compared on the same demand stream.

A future simulation should explicitly model or assume:

- request arrivals and destinations;
- driver/vehicle availability and online hours;
- expected and realized travel times;
- quoted and realized fares;
- acceptance/rejection policies;
- cancellation behaviour;
- vehicle state after drop-off;
- the opportunity cost of committing a vehicle to a trip.

Compare policies using total revenue and revenue per online hour, with completion/service measures as secondary outcomes. Simulation results will still depend on these assumptions; they will explore the hypothesis rather than empirically prove it from this extract.

## 6. Immediate implementation order

The next concrete work should remain deliberately simple:

1. Build the tidy/audit table.
2. Add baseline derived fields and eligibility flags.
3. Validate haversine distance against finished-trip distance.
4. Explore the three completed-trip responses.
5. Explore success and funnel outcomes using dispatch-time features.
6. Add local OSRM only if the coordinate validation supports it and the baseline shows a need.
7. Synthesize hypotheses before considering simulation.
