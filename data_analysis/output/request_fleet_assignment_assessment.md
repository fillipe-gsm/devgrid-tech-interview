# Fleet size and driver–vehicle assignment: identifiability assessment

## Question

Can the current data show whether changing the number of drivers/vehicles, or reassigning vehicles to drivers, changes request success?

## Short answer

**Not causally or independently with this extract.** The data can describe driver-specific outcome variation, but they do not identify the effect of fleet size or driver–vehicle reassignment.

## What the data contain

- 42 drivers and 41 vehicles, with 43 observed driver–vehicle pairs across 5,576 requests.
- Almost every driver has one observed vehicle and one observed vehicle model.
- Driver fixed effects therefore absorb vehicle ID/model; these effects cannot be interpreted separately in the same model.
- Driver-specific raw success rates vary substantially. Fixed effects also contribute to response/acceptance model performance.

This variation can mix driver behaviour, experience, acceptance policy, working hours, geography, category/request mix, and vehicle assignment. It is not evidence that changing the assigned vehicle would change success.

## Fleet size

The request table contains requests after dispatch to a driver. It does not contain:

- all online/available drivers and vehicles;
- driver sessions or supply hours;
- requests that could not be dispatched;
- unmatched demand or waiting riders;
- vehicle availability after dropoff.

Consequently, there is no supply denominator or counterfactual showing what would happen with more/fewer vehicles. Fleet-size effects cannot be estimated from success rates alone.

## Reassignment

A reassignment analysis would need variation in vehicle assignment within the same driver, ideally randomized or otherwise plausibly exogenous, together with enough requests per assignment period. The nearly one-to-one driver–vehicle mapping here does not provide that variation.

Vehicle model can be analysed descriptively in a model that omits driver fixed effects, but that would confound model with driver and request assignment; it would not identify a reassignment effect.

## Defensible interview conclusion

Driver heterogeneity is an important observed pattern and a reason to control for repeated driver behaviour. However, the current data do not show how to optimize fleet size or driver–vehicle pairing. Those questions require supply/session data and assignment variation, or a simulation explicitly labelled as assumption-driven rather than empirically identified.
