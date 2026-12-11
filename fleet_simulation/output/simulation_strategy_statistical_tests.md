# Paired strategy statistical tests

Each test compares random minus nearest-first using the same fleet size, attempt limit, and replication seed. Tests use paired t-tests with five pairs per scenario. Benjamini–Hochberg adjustment is applied separately across the 12 fleet/attempt cells for each pre-specified response.

These tests quantify Monte Carlo differences under the fixed simulation assumptions, not real-world operational uncertainty. Five pairs give low power and unreliable normality checks. A non-significant result is not evidence of equivalence; an equivalence claim would require a pre-specified practically relevant margin.

Significant Monte Carlo flags after BH adjustment:

| Response | Significant cells / 12 |
|---|---:|
| Fare per engaged hour | 12/12 |
| Fare per total traveled mile | 12/12 |
| Passenger-time share of engaged time | 12/12 |
| Total fare | 0/12 |
| Total fare per active vehicle | 0/12 |
| Fare per fleet-online hour | 0/12 |

Negative differences favor nearest-first for these higher-is-better responses. The complete estimates, confidence intervals, effect sizes, and adjusted p-values are in `simulation_strategy_statistical_tests.csv`.

| Response | Fleet | Attempts | Mean difference | 95% CI | Raw p | BH p |
|---|---:|---:|---:|---:|---:|---:|
| Passenger-time share of engaged time | 20 | 1 | -0.050 | [-0.057, -0.043] | 4.015e-05 | 4.818e-05 |
| Passenger-time share of engaged time | 20 | 3 | -0.021 | [-0.023, -0.019] | 6.212e-06 | 1.065e-05 |
| Passenger-time share of engaged time | 20 | 5 | -0.020 | [-0.025, -0.014] | 0.0005728 | 0.0005728 |
| Passenger-time share of engaged time | 30 | 1 | -0.113 | [-0.123, -0.103] | 5.703e-06 | 1.065e-05 |
| Passenger-time share of engaged time | 30 | 3 | -0.038 | [-0.042, -0.033] | 1.834e-05 | 2.752e-05 |
| Passenger-time share of engaged time | 30 | 5 | -0.026 | [-0.032, -0.020] | 0.0002897 | 0.000316 |
| Passenger-time share of engaged time | 42 | 1 | -0.156 | [-0.170, -0.143] | 5.937e-06 | 1.065e-05 |
| Passenger-time share of engaged time | 42 | 3 | -0.095 | [-0.102, -0.087] | 3.858e-06 | 1.065e-05 |
| Passenger-time share of engaged time | 42 | 5 | -0.072 | [-0.075, -0.069] | 2.062e-07 | 1.237e-06 |
| Passenger-time share of engaged time | 60 | 1 | -0.194 | [-0.218, -0.170] | 2.253e-05 | 3.004e-05 |
| Passenger-time share of engaged time | 60 | 3 | -0.139 | [-0.150, -0.128] | 3.863e-06 | 1.065e-05 |
| Passenger-time share of engaged time | 60 | 5 | -0.123 | [-0.128, -0.119] | 1.732e-07 | 1.237e-06 |
| Fare per engaged hour | 20 | 1 | -2.232 | [-2.427, -2.038] | 5.759e-06 | 1.152e-05 |
| Fare per engaged hour | 20 | 3 | -0.996 | [-1.137, -0.855] | 3.994e-05 | 4.793e-05 |
| Fare per engaged hour | 20 | 5 | -0.921 | [-1.098, -0.743] | 0.0001346 | 0.0001469 |
| Fare per engaged hour | 30 | 1 | -5.031 | [-5.555, -4.507] | 1.178e-05 | 2.019e-05 |
| Fare per engaged hour | 30 | 3 | -1.633 | [-1.862, -1.404] | 3.83e-05 | 4.793e-05 |
| Fare per engaged hour | 30 | 5 | -1.215 | [-1.476, -0.953] | 0.0002079 | 0.0002079 |
| Fare per engaged hour | 42 | 1 | -6.863 | [-7.303, -6.422] | 1.71e-06 | 6.839e-06 |
| Fare per engaged hour | 42 | 3 | -4.235 | [-4.597, -3.872] | 5.397e-06 | 1.152e-05 |
| Fare per engaged hour | 42 | 5 | -3.224 | [-3.358, -3.091] | 2.937e-07 | 1.762e-06 |
| Fare per engaged hour | 60 | 1 | -8.494 | [-9.441, -7.547] | 1.542e-05 | 2.312e-05 |
| Fare per engaged hour | 60 | 3 | -6.137 | [-6.570, -5.703] | 2.497e-06 | 7.492e-06 |
| Fare per engaged hour | 60 | 5 | -5.515 | [-5.672, -5.357] | 6.74e-08 | 8.088e-07 |
| Fare per fleet-online hour | 20 | 1 | 0.006 | [-0.205, 0.218] | 0.9405 | 0.9405 |
| Fare per fleet-online hour | 20 | 3 | -0.095 | [-0.207, 0.017] | 0.07909 | 0.2348 |
| Fare per fleet-online hour | 20 | 5 | -0.139 | [-0.271, -0.007] | 0.04332 | 0.1733 |
| Fare per fleet-online hour | 30 | 1 | -0.104 | [-0.252, 0.044] | 0.1218 | 0.2348 |
| Fare per fleet-online hour | 30 | 3 | -0.107 | [-0.267, 0.053] | 0.137 | 0.2348 |
| Fare per fleet-online hour | 30 | 5 | -0.038 | [-0.116, 0.040] | 0.2509 | 0.3345 |
| Fare per fleet-online hour | 42 | 1 | -0.033 | [-0.082, 0.016] | 0.137 | 0.2348 |
| Fare per fleet-online hour | 42 | 3 | -0.149 | [-0.280, -0.018] | 0.03441 | 0.1733 |
| Fare per fleet-online hour | 42 | 5 | -0.080 | [-0.234, 0.075] | 0.2248 | 0.3345 |
| Fare per fleet-online hour | 60 | 1 | 0.009 | [-0.024, 0.043] | 0.4868 | 0.5842 |
| Fare per fleet-online hour | 60 | 3 | -0.003 | [-0.107, 0.100] | 0.9336 | 0.9405 |
| Fare per fleet-online hour | 60 | 5 | -0.066 | [-0.117, -0.015] | 0.02316 | 0.1733 |
| Fare per total traveled mile | 20 | 1 | -0.112 | [-0.131, -0.093] | 8.299e-05 | 9.797e-05 |
| Fare per total traveled mile | 20 | 3 | -0.044 | [-0.050, -0.038] | 4.474e-05 | 5.966e-05 |
| Fare per total traveled mile | 20 | 5 | -0.047 | [-0.059, -0.036] | 0.000348 | 0.000348 |
| Fare per total traveled mile | 30 | 1 | -0.251 | [-0.276, -0.227] | 9.285e-06 | 2.31e-05 |
| Fare per total traveled mile | 30 | 3 | -0.084 | [-0.096, -0.072] | 4.213e-05 | 5.966e-05 |
| Fare per total traveled mile | 30 | 5 | -0.062 | [-0.073, -0.051] | 8.981e-05 | 9.797e-05 |
| Fare per total traveled mile | 42 | 1 | -0.353 | [-0.392, -0.315] | 1.383e-05 | 2.766e-05 |
| Fare per total traveled mile | 42 | 3 | -0.209 | [-0.229, -0.188] | 9.627e-06 | 2.31e-05 |
| Fare per total traveled mile | 42 | 5 | -0.161 | [-0.168, -0.154] | 3.416e-07 | 2.05e-06 |
| Fare per total traveled mile | 60 | 1 | -0.467 | [-0.531, -0.403] | 3.501e-05 | 5.966e-05 |
| Fare per total traveled mile | 60 | 3 | -0.314 | [-0.343, -0.285] | 6.863e-06 | 2.31e-05 |
| Fare per total traveled mile | 60 | 5 | -0.271 | [-0.276, -0.267] | 7.041e-09 | 8.449e-08 |
| Total fare | 20 | 1 | 44.373 | [-560.500, 649.245] | 0.8485 | 0.8485 |
| Total fare | 20 | 3 | -289.993 | [-649.657, 69.671] | 0.08876 | 0.2663 |
| Total fare | 20 | 5 | -378.140 | [-749.205, -7.076] | 0.04737 | 0.2663 |
| Total fare | 30 | 1 | -361.053 | [-978.968, 256.862] | 0.1801 | 0.3601 |
| Total fare | 30 | 3 | -468.942 | [-1122.467, 184.584] | 0.1171 | 0.2812 |
| Total fare | 30 | 5 | -123.233 | [-506.748, 260.281] | 0.4227 | 0.5088 |
| Total fare | 42 | 1 | -110.141 | [-421.812, 201.530] | 0.3821 | 0.5088 |
| Total fare | 42 | 3 | -787.744 | [-1592.273, 16.784] | 0.05307 | 0.2663 |
| Total fare | 42 | 5 | -301.813 | [-1243.931, 640.305] | 0.424 | 0.5088 |
| Total fare | 60 | 1 | 118.699 | [-181.025, 418.422] | 0.3333 | 0.5088 |
| Total fare | 60 | 3 | 160.782 | [-726.543, 1048.106] | 0.6413 | 0.6996 |
| Total fare | 60 | 5 | -381.615 | [-834.468, 71.239] | 0.07941 | 0.2663 |
| Total fare per active vehicle | 20 | 1 | 2.219 | [-28.025, 32.462] | 0.8485 | 0.8485 |
| Total fare per active vehicle | 20 | 3 | -14.500 | [-32.483, 3.484] | 0.08876 | 0.2663 |
| Total fare per active vehicle | 20 | 5 | -18.907 | [-37.460, -0.354] | 0.04737 | 0.2663 |
| Total fare per active vehicle | 30 | 1 | -12.035 | [-32.632, 8.562] | 0.1801 | 0.3601 |
| Total fare per active vehicle | 30 | 3 | -15.631 | [-37.416, 6.153] | 0.1171 | 0.2812 |
| Total fare per active vehicle | 30 | 5 | -4.108 | [-16.892, 8.676] | 0.4227 | 0.5088 |
| Total fare per active vehicle | 42 | 1 | -2.622 | [-10.043, 4.798] | 0.3821 | 0.5088 |
| Total fare per active vehicle | 42 | 3 | -18.756 | [-37.911, 0.400] | 0.05307 | 0.2663 |
| Total fare per active vehicle | 42 | 5 | -7.186 | [-29.617, 15.245] | 0.424 | 0.5088 |
| Total fare per active vehicle | 60 | 1 | 1.978 | [-3.017, 6.974] | 0.3333 | 0.5088 |
| Total fare per active vehicle | 60 | 3 | 2.680 | [-12.109, 17.468] | 0.6413 | 0.6996 |
| Total fare per active vehicle | 60 | 5 | -6.360 | [-13.908, 1.187] | 0.07941 | 0.2663 |
