# OSRM street-distance validation

## Coverage

- ok: **5,576**

Street distance comes from the local OSRM `route/v1/driving` endpoint. Only route distance is used in the request table; OSRM duration and geometry are not retained. Distances are converted from metres using 1 mile = 1,609.344 metres. Failed routes remain missing and are not silently replaced with haversine.

## Provider comparison on eligible finished trips

| Measure | Haversine | OSRM street |
|---|---:|---:|
| Validation trips | 1,608 | 1,608 |
| Pearson correlation | 0.955 | 0.964 |
| Spearman correlation | 0.953 | 0.961 |
| MAE, miles | 2.278 | 0.749 |
| Median absolute error, miles | 1.380 | 0.262 |
| RMSE, miles | 3.831 | 2.210 |
| Mean signed error, miles | 2.228 | 0.485 |
| Median recorded/estimated ratio | 1.413 | 1.037 |
| Absolute error within 1 mile | 34.5% | 83.8% |
| Identity R-squared | 0.772 | 0.924 |

OSRM MAE is **67.1% lower** than haversine MAE. Both providers are evaluated on the same eligible finished trips.

The descriptive OSRM line is:

```text
recorded_miles = 0.167 + 1.046 * street_miles
```

## Interpretation

A routed estimate can still differ from realized mileage because drivers may take different routes, make detours, or experience GPS/data issues. Conversely, a recorded distance below both geometric and routed estimates is difficult to reconcile with an ordinary driven path and warrants review. Neither explanation is proven by these data.

The anomaly hypotheses are therefore deliberately limited: large positive recorded-minus-geometric errors could reflect longer actual paths or inconsistent location/mileage data; recorded distances below haversine cannot be explained by normal road-network circuity alone. OSRM does not fix inconsistent supplied endpoints.

If OSRM does not provide near-perfect correspondence, that is not grounds for endless tuning. Inspect the errors and anomalies, disclose the approximation, and use street distance as the common dispatch-time proxy in Part 2 if it is fit for that purpose.
