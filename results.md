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

In any case, the 3 trips with incomplete event history should be removed anyway as they do not allow the computation of revenue per distance or per online time, so we remain with only one zero fare trip.
