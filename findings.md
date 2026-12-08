# Initial findings: column meanings and what “optimise” could mean

## Scope and sources

This is an initial semantic reading of:

- `problem_statement.txt`
- `interview-take-home-dataset.csv`
- `Interview Fillipe Goulart _ Data Scient_ Transcript.txt`

No plotting or data cleaning has been done yet. The original workbook contains only one sheet, `Trips`, and no separate data dictionary.

The CSV has **5,576 rows and 28 columns**, covering bookings from **2026-08-17 to 2026-08-22**. Each `trip_id` is unique. These are not all completed rides: only **1,608** rows have status `Finished`.

## Column guide

### Identifiers and operational assignment

| Column | Likely/observed meaning | Confidence and caveats |
|---|---|---|
| `trip_id` | Unique identifier for the trip/order/request record. | All 5,576 values are unique. It does not identify a driver shift or vehicle trajectory. |
| `category` | Bolt product/service type, often combined with a service area or special trip type. | Examples include `Bolt [Central London]`, `Wait and Save`, `Bolt Priority`, `Comfort`, `Electric`, `Pet`, airport categories, and `Pre Booked`. It is not simply a vehicle-model category. |
| `vehicle_model` | Model of the assigned vehicle. | Five values: Tesla Model 3, Tesla Model Y, Tesla Model S, MG 5 EV, and Polestar 2. Distinct from the Bolt service class in `category`. |
| `driver_id` | Anonymized identifier of the driver receiving/handling the request. | 42 drivers. A few driver/vehicle combinations change, so driver and vehicle IDs should not be treated as interchangeable. |
| `vehicle_id` | Anonymized identifier of the assigned vehicle. | 41 vehicles. Two vehicles appear with more than one driver, and one driver appears with two vehicles. |

### Event timestamps

The names suggest the following request lifecycle:

`booking -> dispatch -> driver acceptance -> arrival at pickup -> passenger pickup -> drop-off -> fare finalization`

Not every request reaches every stage.

| Column | Likely/observed meaning | Confidence and caveats |
|---|---|---|
| `trip_booking_datetime` | Date/time when the rider booking/request was created. | Present for every row. For pre-booked trips this may be the time the booking was made, rather than the intended pickup time; no separate scheduled-pickup timestamp is supplied. |
| `dispatched_datetime` | Date/time when the request was dispatched/offered to the driver or fleet. | Equal to booking time for 5,545 of 5,576 rows. The 31 differing rows are scheduled trips. |
| `order_accepted_timestamp` | Date/time when the driver accepted the dispatched order. | Blank for most `Driver did not respond` and `Driver rejected` rows, but there are exceptions. Therefore status and timestamps should both be inspected rather than assuming a perfectly clean event sequence. |
| `arrived_to_pickup_datetime` | Date/time when the driver arrived at the pickup location. | Populated mainly for completed rides and a small number of no-show/cancellation cases. |
| `pickedup_trip_datetime` | Nominal passenger pickup / start of the rider trip. | Equals drop-off-to-ride-duration start for finished rides. However, it is exactly equal to arrival time in all 1,628 populated rows, including some rider-no-show cases, so it is a platform event timestamp and not always proof that a passenger entered the vehicle. |
| `dropoff_trip_datetime` | Passenger drop-off / end of the rider trip. | Present for 1,605 of the 1,608 `Finished` rows. Three finished rows lack the full pickup/drop-off history. |
| `trip_farefinalized_datetime` | Date/time when the fare was finalized. | Also appears for charged rider cancellations/no-shows, so it is not exclusively a completed-ride timestamp. |
| `trip_hour` | Hour component of `trip_booking_datetime`. | Matches that timestamp's hour in every row. Time zone is not documented. |
| `is_scheduled` | Whether this was a pre-booked/scheduled ride. | `TRUE` for 60 rows, exactly matching categories containing `Pre Booked`. |

### Locations, distance, and durations

| Column | Likely/observed meaning | Confidence and caveats |
|---|---|---|
| `pickup_lat_long` | Requested pickup latitude and longitude, stored together as text. | Present even for rejected/unanswered requests. It should not be interpreted as a full history of the vehicle's location. |
| `dropoff_latlong` | Requested drop-off latitude and longitude, stored together as text. | Present for incomplete trips too, so at least for those rows it is the intended destination, not an observed final vehicle location. |
| `distance_in_miles` | Distance associated with the passenger ride, in miles. | Positive for 1,607 finished rows and zero for non-completed outcomes. It appears to exclude the empty drive to pickup, but whether it is actual, estimated, or billed distance needs confirmation. |
| `ride_duration_in_min` | Passenger in-trip time: `dropoff_trip_datetime - pickedup_trip_datetime`. | Verified against all populated timestamps, apart from tiny floating-point rounding differences. |
| `waiting_duration_in_min` | Nominally, time spent waiting at pickup: `pickedup_trip_datetime - arrived_to_pickup_datetime`. | This formula fits, but the field is **zero for every populated row**, and arrival equals pickup in every such row. Actual pickup waiting time therefore appears unavailable or unrecorded. |
| `inroute_duration_in_min` | Time from dispatch to arrival at pickup: `arrived_to_pickup_datetime - dispatched_datetime`. | Verified against the timestamps. This includes any dispatch-to-acceptance delay plus the post-acceptance approach. |
| `pickup_duration_in_min` | Despite its name, time from driver acceptance to arrival at pickup: `arrived_to_pickup_datetime - order_accepted_timestamp`. | Verified against the timestamps. It is **not** time parked/waiting at the pickup point. It is the observed approach time after acceptance. |

A useful interpretation is therefore:

- **approach after acceptance** = `pickup_duration_in_min`
- **passenger trip** = `ride_duration_in_min`
- **waiting at pickup** = apparently not captured, despite the presence of `waiting_duration_in_min`

### Payment, outcome, and money

| Column | Likely/observed meaning | Confidence and caveats |
|---|---|---|
| `payment_type` | Payment/billing arrangement. | Values are `in_app` (5,537 rows) and `business` (39 rows). `business` may indicate a business account/profile, but its exact billing meaning is not documented. |
| `status` | Final or latest recorded request outcome. | Values: `Driver did not respond` (2,370), `Finished` (1,608), `Driver rejected` (1,024), `Rider cancelled` (441), `Driver cancelled` (114), and `Rider did not show` (19). |
| `driver_cancelled_reason` | Reason supplied for a driver cancellation. | Populated exactly on the 114 `Driver cancelled` rows; examples are `traffic_jam`, `car_problems`, and `client_asked_to_cancel`. |
| `trip_price_in_pound` | Fare/price associated with the request, in pounds. | Usually zero for incomplete requests. On charged cancellation/no-show rows it equals the cancellation fee. It is not yet clear whether completed-ride prices are gross rider fares, driver earnings, or fleet revenue net of Bolt commission and other adjustments. |
| `rider_tips_in_pound` | Rider tip, in pounds. | Blank on many non-finalized records and zero on many finalized records; blank and zero should not automatically be treated as equivalent. Positive tips occur on finished rides. |
| `toll_fees_in_pound` | Toll amount associated with the trip, in pounds. | Whether this is already included in `trip_price_in_pound`, added to it, or merely a pass-through reimbursement is not documented. |
| `cancellation_fees_in_pound` | Cancellation/no-show fee, in pounds. | Positive on charged rider cancellations and rider no-shows. It appears to be included in `trip_price_in_pound` on those rows, so blindly adding both could double-count revenue. |

## What “optimise” most likely means

The statement deliberately leaves the angle open, but the transcript provides a strong business objective:

1. **Primary objective: maximize fleet/driver revenue per hour.** Aditya explicitly calls revenue per hour the key metric when discussing vehicle positioning and simulation.
2. **Secondary/proxy objective: reduce idle time.** He suggests this as an indirect first objective when moving to a city where ride prices are not yet known.

A formal version of the primary KPI would be:

\[
\text{Revenue per online hour} =
\frac{\text{revenue attributable to drivers/fleet}}
{\text{total driver online hours}}
\]

For a fleet-level KPI, this should normally be **total revenue divided by total online hours**, not an unweighted average of individual drivers' revenue-per-hour ratios.

The online-hour denominator would normally include time spent:

- available but idle;
- driving empty to pickup or repositioning;
- waiting at pickup;
- carrying a passenger.

Whether breaks and offline time belong in the denominator is a business-definition question.

The idle-time proxy could be expressed as:

\[
\text{Idle share} = \frac{\text{idle online hours}}{\text{total online hours}}
\]

or its complement, online-time utilization. Minimizing idle time is useful, but it should remain a proxy rather than the ultimate goal: keeping a vehicle busy on low-value or very distant trips need not maximize revenue per hour.

### What this file can and cannot measure directly

The file supports descriptive measures such as:

- fare per completed ride;
- passenger-trip duration and post-acceptance approach duration;
- response, rejection, cancellation, no-show, and completion rates;
- revenue relative to a clearly defined **observed engaged-time** denominator.

It does **not** directly provide driver login/logout sessions, continuous vehicle states, or a complete record of idle/repositioning periods. Consequently:

- true revenue per **online** hour is not directly calculable;
- true idle time and utilization are not directly calculable;
- gaps between consecutive bookings must not automatically be labelled idle time;
- summing only trip/approach durations gives engaged time, not total working time.

There is also no counterfactual record of what would have happened under a different vehicle-positioning or ride-selection policy. This dataset can diagnose observed patterns and suggest opportunities, but by itself it cannot prove that a proposed operational policy would improve revenue per hour.

## Questions to ask Odyssey

1. **Revenue definition:** Is `trip_price_in_pound` the gross amount paid by the rider, the driver's pre-cost earnings, or the fleet's net revenue after Bolt commission and other adjustments?
2. **Fare components:** Are tips and tolls included in `trip_price_in_pound`, or should either be added? Is it correct that cancellation fees are already included? Should toll reimbursements count toward the revenue-per-hour KPI?
3. **Objective boundary:** Is the primary objective driver gross revenue per hour, fleet revenue per hour, or profit/contribution margin after vehicle, energy, toll, and other operating costs?
4. **Time denominator:** Do you have driver online/offline or shift-session data? Should online hours include repositioning, pickup approach, pickup waiting, and breaks?
5. **Request grain:** Does each row represent a unique passenger request to this fleet, or an offer/dispatch to one driver? Could the same underlying passenger request have been offered to another driver outside this dataset and completed there?
6. **Duration semantics:** Can you confirm that `inroute_duration_in_min` is dispatch-to-arrival and `pickup_duration_in_min` is acceptance-to-arrival?
7. **Missing waiting time:** Why are `waiting_duration_in_min` and the difference between pickup and arrival always zero? Is pickup waiting genuinely unrecorded?
8. **Distance/location semantics:** Is `distance_in_miles` actual, estimated, or billed passenger-trip distance? Is empty approach distance available elsewhere? Are coordinates requested locations or final actual locations for completed rides?
9. **Operational levers:** For this exercise, are recommendations welcome on vehicle repositioning only, or also on ride acceptance/rejection, driver scheduling, fleet sizing, and product/airport-trip selection?
10. **Time zone:** Are timestamps in London local time, UTC, or another timezone?

## Tentative direction

The most defensible initial direction is to use the transcript's **revenue-per-hour** objective as the north star, then be explicit that this extract only permits proxy denominators and operational diagnostics. Any proxy should be named precisely—for example, “fare per observed engaged hour”—and not presented as true driver revenue per online hour.

## Suggested direction

### Assumptions

* We consider `trip_price_in_pound` the main response variable we want to maximize. We can consider it the "driver's income from the trip", regardless if is liquid, there is a commission sent to Bolt etc.
* I talked with some Uber drivers in Brazil, and the indicator they value the most is actually "price per distance". Some even had a heuristic in mind such that, if a trip was paying lower than, say, R$2,00/km, they would ignore or reject the request.
    * We can create a new column `trip_price_per_mile_in_pound` dividing it by the `distance_in_miles`. I am aware this excludes the idle trip between the current location and the pickup point, but I am not sure if they are paid for this anyway.
    * We can still add a `trip_price_per_duration_in_pound` to get a closer "revenue per online hour" using the `inroute_duration_in_min` plus the `ride_duration_in_min`, which takes the idle trip time. We could have both for analysis.
* Vehicle idle time can be considered in a second analysis as you said.

### Analyses

I think we can try to answer two different questions:

* among the `Finished` trips, which independent variable(s) seems to affect the revenue (all three defined above) the most? Like `category`, `vehicle_model`, or (my main beliefs) trip distance or duration and idle trip time (`inroute_duration_in_min`)?
* While trying to maximize revenue of completed trips is fun, we may try to investigate what parameters affect a trip's conclusion or not. I believe with more accepted trips the total revenue is bigger, even if the revenue per distance/duration may be smaller.
    * We can create a new response variable "trip_concluded" (or use the `status` as response variable)
    * My suspicions are (i) too short trips are not worth the idle trip time, (ii) depending on the time, traffic may be worse and some drivers may reject specific locations, (iii) or even the drop-off locations, as this one may be related to desolate places. The latter is harder to analyze as it is a continuous variable given as a string, so we would likely need some extra processing like dividing the map into "zones" (Uber hexagon h3 maybe?)
    * I realize the trip distance/time is not provided for unfinished trips. We may be able to overcome this by picking these metrics elsewhere, say, from an Open Source Routing Machine distance calculator. I realize this excludes traffic time, but it is better than nothing.
