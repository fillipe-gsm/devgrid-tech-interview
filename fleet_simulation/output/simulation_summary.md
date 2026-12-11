# Expanded fleet-simulation summary

## Experiment

The expanded baseline replayed all **5,576 observed requests** across:

- `random` and `nearest_first` dispatch;
- 20, 30, 42, and 60 active driver–vehicle units;
- one, three, or five maximum order attempts;
- five random seeds per scenario.

This gives **120 runs** across 24 scenarios, plus **60 paired random-versus-nearest comparisons**. Values below are means across five replications. They are scenario summaries, not confidence intervals for real operational effects.

## Total-fare comparison

The expanded results do **not** support a consistent total-fare advantage for random dispatch:

- Random had higher total fare in **21/60 paired runs (35.0%)**; nearest-first was higher in 39/60.
- The mean random-minus-nearest difference was **-£249.49**, or **-0.71%** on average.
- The median paired difference was **-£237.72**.
- Nearest-first had the higher scenario-mean total fare in **9 of 12** fleet/attempt combinations.

Random was higher on average at 20 units/one attempt, 60 units/one attempt, and 60 units/three attempts. Nearest-first was higher in the other nine combinations. With only five paired seeds per cell and path-dependent random draws, these results should not be interpreted as proof of superiority for either policy.

The new figure is `output/total_fare.png`. Paired details are in `output/simulation_policy_comparisons.csv` and `output/simulation_policy_comparison_summary.csv`.

## Paired statistical tests

Paired t-tests compare random minus nearest-first within matched fleet, attempt limit, and seed. BH adjustment is applied separately across the 12 cells for each response:

| Response | BH-significant Monte Carlo differences |
|---|---:|
| Fare per engaged hour | **12/12, all favoring nearest-first** |
| Fare per passenger + deadhead mile | **12/12, all favoring nearest-first** |
| Passenger-time share of engaged time | **12/12, all favoring nearest-first** |
| Total fare | 0/12 |
| Total fare per active vehicle | 0/12 |
| Fare per fleet-online hour | 0/12 |

Thus, the simulation shows no clear strategy difference in total fare or online-hour revenue after multiplicity adjustment, but consistent time-efficiency, distance-efficiency, and passenger-time-share differences. Five pairs per cell provide limited power and unreliable normality checks. Non-significance is not evidence of equivalence; an equivalence claim needs a pre-specified practical margin. These are Monte Carlo comparisons under fixed assumptions, not real-world operational inference.

See `output/simulation_strategy_statistical_tests.md` and the accompanying CSV for estimates, confidence intervals, effect sizes, and p-values.

## Fleet size and diminishing returns

`output/total_fare_per_vehicle.png` divides total fare by active fleet size. It declines throughout the tested range. `output/marginal_fare_per_additional_vehicle.png` directly shows the slope between adjacent fleet sizes and confirms diminishing marginal fare gains.

For nearest-first with five attempts, mean marginal fare per additional vehicle falls approximately from:

- **£1,038 per vehicle** when expanding from 20 to 30;
- **£685 per vehicle** when expanding from 30 to 42;
- **£238 per vehicle** when expanding from 42 to 60.

These are total amounts over the roughly six-day simulation horizon, not hourly rates.

There is no revenue-only interior optimum in this grid: total fare still increases through 60 vehicles for three/five attempts, whereas average fare per vehicle is highest at the smallest fleet. A profit optimum requires driver/vehicle costs over the same horizon. Conceptually, expansion is worthwhile while marginal fare per added vehicle exceeds its corresponding cost, subject to service constraints. Smaller fleets could be added as scenarios to locate a steeper capacity-limited region, but cost-free simulation alone cannot select an optimum.

## Full scenario results

| Dispatch | Fleet | Max attempts | Completion | Total fare | Fare / fleet-online h | Fare / engaged h | Deadhead min | Utilization | Stale |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| nearest_first | 20 | 1 | 26.9% | £20,775 | £7.17 | £18.77 | 25.5 | 42.4% | 456 |
| nearest_first | 20 | 3 | 34.9% | £27,459 | £9.42 | £17.46 | 29.5 | 59.3% | 2,423 |
| nearest_first | 20 | 5 | 36.1% | £28,298 | £9.71 | £17.39 | 29.6 | 61.4% | 2,728 |
| nearest_first | 30 | 1 | 29.2% | £22,423 | £5.17 | £21.30 | 20.1 | 27.3% | 23 |
| nearest_first | 30 | 3 | 47.7% | £36,806 | £8.43 | £18.06 | 27.2 | 51.6% | 1,126 |
| nearest_first | 30 | 5 | 50.1% | £38,677 | £8.85 | £17.64 | 28.5 | 55.4% | 1,579 |
| nearest_first | 42 | 1 | 29.1% | £22,393 | £3.69 | £23.18 | 17.0 | 18.1% | 0 |
| nearest_first | 42 | 3 | 54.4% | £42,109 | £6.93 | £20.61 | 21.6 | 37.6% | 396 |
| nearest_first | 42 | 5 | 60.8% | £46,895 | £7.71 | £19.65 | 23.5 | 43.8% | 615 |
| nearest_first | 60 | 1 | 29.2% | £22,317 | £2.57 | £24.87 | 14.4 | 11.9% | 0 |
| nearest_first | 60 | 3 | 57.0% | £43,834 | £5.05 | £22.52 | 18.0 | 25.4% | 10 |
| nearest_first | 60 | 5 | 66.2% | £51,176 | £5.89 | £21.93 | 19.1 | 30.4% | 139 |
| random | 20 | 1 | 26.7% | £20,820 | £7.18 | £16.54 | 31.7 | 47.6% | 445 |
| random | 20 | 3 | 34.8% | £27,169 | £9.32 | £16.47 | 32.1 | 62.0% | 2,436 |
| random | 20 | 5 | 35.8% | £27,920 | £9.57 | £16.47 | 32.2 | 63.8% | 2,738 |
| random | 30 | 1 | 28.8% | £22,062 | £5.07 | £16.27 | 31.9 | 34.1% | 21 |
| random | 30 | 3 | 47.0% | £36,200 | £8.29 | £16.39 | 31.9 | 55.4% | 1,178 |
| random | 30 | 5 | 49.6% | £38,554 | £8.82 | £16.42 | 32.1 | 58.9% | 1,602 |
| random | 42 | 1 | 29.2% | £22,283 | £3.65 | £16.32 | 31.7 | 24.5% | 0 |
| random | 42 | 3 | 53.7% | £41,322 | £6.78 | £16.38 | 31.8 | 45.4% | 392 |
| random | 42 | 5 | 60.3% | £46,615 | £7.64 | £16.39 | 32.0 | 51.0% | 718 |
| random | 60 | 1 | 29.0% | £22,436 | £2.58 | £16.38 | 32.0 | 17.3% | 0 |
| random | 60 | 3 | 57.1% | £43,995 | £5.04 | £16.38 | 31.9 | 33.8% | 13 |
| random | 60 | 5 | 66.2% | £50,794 | £5.83 | £16.41 | 31.6 | 39.0% | 133 |

## Main simulation patterns

### Nearest-first primarily improves time efficiency

Nearest-first consistently reduces deadhead and fare-earning time per completed trip. For example, with 42 units and three attempts:

- mean deadhead: **31.8 minutes random versus 21.6 nearest-first**;
- fare per engaged hour: **£16.38 versus £20.61**;
- utilization: **45.4% versus 37.6%**.

Nearest-first has lower utilization partly because vehicles spend less time occupied per finished request. Lower utilization is therefore not automatically worse in this comparison.

The additional efficiency metrics show the same pattern with 42 units and three attempts:

| Metric | Random | Nearest-first |
|---|---:|---:|
| Fare per engaged hour | £16.38 | **£20.61** |
| Fare per passenger + deadhead mile | £0.734 | **£0.943** |
| Passenger time / engaged time | 37.0% | **46.5%** |

Fare per total traveled mile uses total fare ÷ (passenger miles + deadhead miles). Passenger-time share uses total passenger time ÷ (deadhead + pickup waiting + passenger time). Both are ratios of sums over finished trips.

### Additional attempts have diminishing returns and service costs

Five attempts increase total fare and completion beyond three attempts, but the marginal gain depends strongly on supply:

- At 20 nearest-first units, completion rises only from **34.9% to 36.1%**, while stale requests rise from 2,423 to 2,728.
- At 42 nearest-first units, completion rises from **54.4% to 60.8%**.
- At 60 nearest-first units, completion rises from **57.0% to 66.2%**.

More attempts also increase vehicle offer time and utilization. They mechanically provide more independent response/acceptance opportunities under the baseline assumptions; they are not evidence that a real retry policy would achieve the same gains.

### Fleet size still illustrates a denominator trade-off

Larger fleets reduce staleness and increase total fare when retries are available, but fixed demand dilutes revenue per fleet-online hour. Small fleets can show high online-hour revenue while providing poor request coverage. These scenarios therefore do not identify an optimal fleet size.

## Figures

- `output/fare_per_engaged_hour.png`
- `output/fare_per_total_traveled_mile.png`
- `output/passenger_time_share_of_engaged_time.png`
- `output/total_fare.png`
- `output/vehicle_utilization.png`
- `output/revenue_per_fleet_online_hour.png`
- `output/request_completion_rate.png`
- `output/mean_deadhead_time.png`

## Validation

- 120/120 runs completed.
- 60 one-to-one paired policy comparisons and 12 scenario summaries were generated.
- Each request has exactly one terminal outcome per run.
- Attempt caps and utilization bounds hold.
- All numeric run metrics are finite.
- No OSRM route failures or negative-fare floors occurred.
- Six deterministic tests pass, and a repeated scenario produced identical outputs.

## Interpretation boundary

The baseline assumes fixed demand, homogeneous independent driver behaviour, full-horizon availability, OSRM travel without traffic calibration, an assumed five-minute post-acceptance failure delay, and a deadhead-free fare prediction model. It ignores persistent driver heterogeneity, shifts, vehicle/category restrictions, cancellation timing data, and rider demand responses.

The defensible conclusion is that the simulator exposes **deadhead-versus-utilization and retry-versus-waiting trade-offs under explicit assumptions**. It does not establish a generally superior dispatch policy or an optimal fleet.
