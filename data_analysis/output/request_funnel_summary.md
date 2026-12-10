# Request funnel summary

## Stage definitions

Stages are based on mutually exclusive `status` values because 12 `Driver rejected` rows also contain acceptance timestamps and remain flagged for review.

1. **Driver responded:** any status other than `Driver did not respond`.
2. **Accepted among responders:** `Finished`, `Rider cancelled`, `Driver cancelled`, or `Rider did not show`, rather than `Driver rejected`.
3. **Finished among accepted:** `Finished` rather than one of the other accepted statuses.

## Observed funnel

| Stage | Eligible | Events | Conditional rate |
|---|---:|---:|---:|
| Driver responded | 5,576 | 3,206 | 57.5% |
| Accepted among responders | 3,206 | 2,182 | 68.1% |
| Finished among accepted | 2,182 | 1,608 | 73.7% |
| Finished overall | 5,576 | 1,608 | 28.8% |

There are 3,968 unsuccessful requests:

| Status | Count | Share of failures |
|---|---:|---:|
| Driver did not respond | 2,370 | 59.7% |
| Driver rejected | 1,024 | 25.8% |
| Rider cancelled | 441 | 11.1% |
| Driver cancelled | 114 | 2.9% |
| Rider did not show | 19 | 0.5% |

Nonresponse and rejection together account for **85.5% of failures**. Among the 574 failures after acceptance, rider cancellations account for 76.8%, driver cancellations 19.9%, and no-shows 3.3%.

## Conditional logistic models

Each model uses the same dispatch-time predictors, global rare-level pooling, and driver fixed effects as the overall-success model. Inference for non-driver coefficients is clustered by original driver. Driver fixed-effect coefficients themselves do not receive cluster-robust p-values.

| Stage model | Requests | McFadden pseudo-R² | ROC AUC |
|---|---:|---:|---:|
| Driver responded | 5,576 | 0.198 | 0.782 |
| Accepted among responders | 3,206 | 0.341 | 0.864 |
| Finished among accepted | 2,182 | 0.053 | 0.651 |

These are in-sample association diagnostics, not held-out predictive performance.

### Predictor patterns

- **Category:** strong adjusted association with response and acceptance among responders, but no clear association with completion among accepted requests.
- **Booking hour:** associated with all three stages.
- **Booking day:** associated with response and acceptance, but not clearly with completion after acceptance.
- **Coordinates:** simple coordinate trends have stage-specific associations; they are not a complete spatial specification.
- **Scheduled status and payment type:** no clear adjusted association at any stage.
- **Street distance:** no clear adjusted association at any stage.

### Street-distance odds ratios per mile

| Stage | OR | 95% CI |
|---|---:|---:|
| Driver responded | 0.997 | 0.979–1.016 |
| Accepted among responders | 0.985 | 0.933–1.040 |
| Finished among accepted | 1.010 | 0.989–1.031 |

The raw distance-band patterns therefore do not translate into clear independent distance associations after accounting for the other dispatch-time variables and driver baselines.

## Interpretation

Most unsuccessful requests occur before acceptance, and the acceptance-stage model shows the strongest observed predictor associations. This supports prioritizing investigation of response/acceptance processes, category/time-specific dispatch behaviour, and driver-facing information at those stages.

It does not show that changing dispatch, incentives, or category assignment will causally improve completion. Post-acceptance completion is less explained by the available variables and has a different failure composition, dominated by rider cancellation. Conditional stage models also describe only requests reaching that stage and should not be interpreted as population-average causal transitions.
