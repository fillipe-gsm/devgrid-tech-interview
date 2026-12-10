# Simulation Ideas

We could setup a fleet simulation in `simpy`.

## Main idea

We can take the original csv data with `trip_id`s and their `dispatched_datetime`.

As the simulation proceeds, for each instant we reach a trip booked time (assumed the same as the dispatch, see below), we try to assign a _free_ vehicle with a driver at its position. The vehicles must match the trip's `category`.

Each driver has 57.5% of chance of responding. And if it responded, it has a probability of accepting given by 68.1%. And if accepted, it has a probability of 73.7% of actually following suit with the trip. Finally, if that happens, it has an average time of accepting the request that we can estimate from the data. Or possibly a time range given by its confidence interval.
(Need to account for rider canceling or not showing up somehow in these probabilities)

If a trip is rejected by the rider, it is marked as such and we exclude it from the rest of the analysis.

If a driver is rejected in any of the steps, we record the step with a proper `status`, but try another free vehicle with a driver. This goes until for at most `max_order_attempts` until either the trip concludes or it becomes stale.

When accepted, the driver/vehicle must drive from its location to the pickup point, which will take a time equal to the street time between the vehicle's current position and the pickup's coordinates.

After that, the trip begins, and it proceeds for the street time between its pickup and dropoff. We can also record the street distance taken here.

When arriving at the dropoff point, the vehicle's state becomes "free" again, and it and its driver's position's are changed to the dropoff. \

This proceeds until all trips have been placed and we either got them all performed or exhausted the max attempts.

## Assumptions

- We can simplify `trip_booking_datetime` == `dispatched_datetime` and consider only the latter, hence ignoring pre-planned trips as the specifics of how planned trips work are not provided.
- We need an idea of how long each trip may take. The current data lacks this for non-`Finished` trips. Hence, we can replace them with a `street_time_min` computed via OSRM.
- Each vehicle starts randomly in one of the pickup or dropoff coordinates. This is done to prevent adding more coordinates and requiring OSRM computations along the simulation
- Each driver starts at a vehicle current position. The numbers don't need to be the same. If we have fewer drivers, some vehicles start empty, and if we have more drivers, some vehicle points have more then one driver.
- Ignore traffic as we have not enough information for it.

## Finding vehicles for trips

We can test a number of strategies here. I can think of the following:

- **Random**: sort the eligible vehicles randomly, regardless of their position. Of course, far vehicles will impact the deadhead time, which we do measure here
- **Shortest first**: sort the eligible vehicles by distance to the pickup position, and attempt them in this order until a trip is accepted or the rider cancels it somehow.

## Fixed parameters

- Probability of rejecting an order, taken from the data
- The time distribution to accept an order, taken from the data

## Adjustable parameters

- `max_order_attempts`
- `num_vehicles`
- `num_drivers`

## Response variables

For each concluded trip, we compute its revenue using the linear model obtained in Part 1. Then, we compute all three revenue types.
