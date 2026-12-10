# Fleet simulation

An assumption-driven **SimPy** replay of the observed request stream. It compares random and nearest-first dispatch under different active-fleet and retry scenarios.

This is Part 3 of the analysis. It explores mechanical trade-offs; it does **not** validate behavioural mechanisms, estimate causal policy effects, or identify an optimal fleet size.

## Project layout

```text
fleet_simulation/
├── input/
│   ├── requests.csv             # copied Part 2 request snapshot
│   └── fare_model.json          # exported no-deadhead Part 1 model
├── cache/
│   └── osrm_routes.csv          # street duration + distance, no geometry
├── models.py                    # coordinates, haversine ranking, fare prediction
├── routing.py                   # persistent OSRM client and route cache
├── prepare_routes.py            # concurrent passenger-route preparation
├── simulation.py                # SimPy vehicle/request state machines
├── run_scenarios.py             # factorial experiment, tables, and figures
├── test_simulation.py           # deterministic no-network tests
└── output/                      # current experiment results
```

The project uses an isolated uv environment. The original CSV and earlier analysis outputs are not modified by simulation runs.

## Baseline assumptions

- Each observed `dispatched_datetime` is an exogenous request-arrival time. Booking lead time and pre-dispatch queues are ignored.
- Demand remains fixed when service improves; there is no induced or suppressed demand.
- `fleet_size` means active driver–vehicle units. Every unit is online for the full simulation horizon.
- Every unit is eligible for every category. Category is a request/fare attribute, not an observed vehicle-compatibility constraint.
- Initial positions are sampled from observed pickup/dropoff coordinates.
- Driver response, conditional acceptance, and conditional completion probabilities are homogeneous and independent across attempts:
  - response: `3206 / 5576 = 57.5%`;
  - acceptance given response: `2182 / 3206 = 68.1%`;
  - completion given acceptance: `1608 / 2182 = 73.7%`.
- Nonresponse and rejection release the unit and permit another attempt. Post-acceptance failures terminate the request without retrying.
- Conditional post-acceptance outcomes preserve the observed finished/rider-cancellation/driver-cancellation/no-show composition.
- Nonresponse timeout is 2 minutes; rejection delay is 0.1 minutes; post-acceptance failure releases the unit after an assumed 5 minutes.
- Requests become stale after 30 pre-acceptance minutes. Time with no available unit counts toward this deadline but is not an attempt.
- Acceptance delays are sampled from observed nonnegative dispatch-to-acceptance durations. Pickup waiting uses the observed empirical values, all zero here.
- Passenger and selected-vehicle deadhead routes use local OSRM duration and distance. No route geometry is retained.
- `nearest_first` ranks currently free units by haversine distance to avoid an exhaustive OSRM matrix at every arrival. OSRM supplies the selected unit's simulated deadhead time/distance. Haversine never silently replaces a failed route.
- Travel-time multiplier is 1.0 in the baseline; no historical traffic calibration is claimed.
- Successful vehicles move to the dropoff and then become free. Rejected/nonresponding vehicles stay at their current positions.

## Fare calculation

Passenger fare uses the separately exported `total_fare_no_deadhead` linear specification:

```text
trip_price_in_pound
    ~ distance_in_miles + passenger_trip_duration_min
    + category_group + trip_hour_group
```

The model uses 1,605 completed trips, with adjusted R-squared 0.919 and RMSE £3.31. In simulation, OSRM passenger distance/duration proxy the two numeric inputs. Rare levels are pooled using the exported R levels, and predictions are floored at £0.

**Deadhead has no direct fare contribution.** It affects efficiency only by occupying vehicle time and affecting subsequent availability.

To regenerate and copy the specification:

```bash
Rscript data_analysis/part1_completed_trips/03_model_completed_trip_revenue.R
cp data_analysis/part1_completed_trips/output/simulation_total_fare_no_deadhead_spec.json \
  fleet_simulation/input/fare_model.json
```

## Setup and routing

Start the same local England OSRM service documented in `distance_estimation/README.md`, then run:

```bash
uv sync --project fleet_simulation
uv run --project fleet_simulation python fleet_simulation/prepare_routes.py --workers 4
```

The default OSRM URL is `http://localhost:5000`. Preparation retrieves all 5,215 unique passenger routes and is idempotent. Valid cached routes are reused; cached failures are retried. Persistent HTTP connections are intentional because high-concurrency short-lived connections stalled the local OSRM container during development.

Dynamic deadhead routes are added to the same cache during simulation. Failed routes remain explicit in outputs and are never silently replaced with haversine.

## Run the baseline experiment

From the repository root:

```bash
uv run --project fleet_simulation python fleet_simulation/run_scenarios.py \
  --fleet-sizes 20 30 42 60 \
  --max-attempts 1 3 5 \
  --policies random nearest_first \
  --replications 5
```

This runs 120 simulation runs (24 scenarios × 5 replications) over all 5,576 requests, plus 60 paired random-versus-nearest comparisons. The seed is `20260817 + replication`, so policies see the same demand stream and replication seeds. Five replications are enough for an exploratory comparison, not precise Monte Carlo uncertainty estimates.

Optional request-level audit output:

```bash
uv run --project fleet_simulation python fleet_simulation/run_scenarios.py \
  --replications 1 --save-details --output-dir fleet_simulation/output/details
```

Example sensitivity run without overwriting the baseline:

```bash
uv run --project fleet_simulation python fleet_simulation/run_scenarios.py \
  --post-acceptance-failure-delay-min 0 \
  --travel-time-multiplier 1.25 \
  --output-dir fleet_simulation/output/sensitivity_example
```

## Outputs

- `output/simulation_run_metrics.csv`: one row per run with terminal counts, revenue, time, utilization, routing, and service metrics.
- `output/simulation_scenario_summary.csv`: mean, standard deviation, 5th, and 95th percentile across replications.
- `output/simulation_run_metadata.json`: arguments, behavioural assumptions, versions, and input hashes.
- `output/simulation_policy_comparisons.csv`: random-minus-nearest total fare for matched fleet, attempt limit, and seed.
- `output/simulation_policy_comparison_summary.csv`: paired mean differences and random-higher shares by scenario.
- `output/simulation_summary.md`: interpretation of the current baseline.
- `output/total_fare.png`
- `output/vehicle_utilization.png`
- `output/revenue_per_fleet_online_hour.png`
- `output/request_completion_rate.png`
- `output/mean_deadhead_time.png`

Revenue per fleet-online hour is total fare divided by `fleet_size × horizon hours`. Revenue per engaged hour and per passenger mile are **ratios of sums**, not averages of trip-level ratios. Engaged time includes deadhead, pickup waiting, and passenger time for finished trips.

## Tests and validation

```bash
uv run --project fleet_simulation python -m unittest discover \
  -s fleet_simulation -p 'test_*.py' -v
```

The six tests cover successful completion, retry exhaustion, post-acceptance failure, nearest-first selection, the no-deadhead fare specification, and the rider-deadline floating-point boundary.

The expanded baseline also passed accounting checks: every request has exactly one terminal outcome, attempts respect their caps, utilization is within `[0, 1]`, metrics are finite, and no route failures or negative-fare floors occurred. All 60 policy pairs match one-to-one on fleet, attempt limit, and seed, and a repeated scenario produced identical outputs.

## Interpretation boundary

The simulation deliberately holds behaviour fixed. Therefore:

- More retries mechanically create more opportunities for completion.
- Nearest-first can change travel time and subsequent availability, but not acceptance probabilities.
- Under fixed demand, adding online units eventually dilutes revenue per fleet-online hour.
- Observed driver heterogeneity, category/time-dependent behaviour, cancellation timing, traffic, shifts, and rider responses to waiting are not identified.
- Scenario rankings are conditional on these assumptions and should not be presented as operational forecasts.
