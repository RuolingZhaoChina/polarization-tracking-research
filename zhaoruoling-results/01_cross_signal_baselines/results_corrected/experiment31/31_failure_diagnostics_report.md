# Experiment 31 — corrected rolling calibration diagnostics

509,995 predictions; 5,440 first-80% calibration windows.

| delta_lambda_nm | n_predictions | mean_angular_error_deg | median_angular_error_deg | p95_angular_error_deg |
| --- | --- | --- | --- | --- |
| 1.000000 | 29999 | 4.031935 | 3.163244 | 10.214786 |
| -5.000000 | 119999 | 2.021997 | 1.487938 | 5.632306 |
| 5.000000 | 119999 | 1.496508 | 1.071080 | 4.293604 |
| 10.000000 | 119999 | 1.747497 | 1.173567 | 5.286673 |
| 14.000000 | 119999 | 2.105357 | 1.519951 | 5.914469 |

Pooled overall:

| n_predictions | mean_angular_error_deg | median_angular_error_deg | p95_angular_error_deg |
| --- | --- | --- | --- |
| 509995 | 1.971607 | 1.362499 | 5.880187 |

Matched per-origin correlations:

| delta_lambda_nm | error_age_pearson | error_gram_condition_pearson | error_coverage_pearson |
| --- | --- | --- | --- |
| 1.000000 | 0.197044 | -0.113862 | 0.082106 |
| -5.000000 | 0.243518 | 0.006915 | 0.106733 |
| 5.000000 | 0.216247 | -0.013858 | 0.060064 |
| 10.000000 | 0.218179 | 0.000685 | 0.063292 |
| 14.000000 | 0.254672 | -0.022864 | 0.028568 |

Age remains weakly positively associated with error. Gram condition associations remain weak; these are descriptive, temporally correlated observations. Condition number refers to X.T @ X, not to the fitted mapping matrix.

![Per recording](31_per_recording_errors.png)

![Associations](31_diagnostic_associations.png)

## Protocol and limitations

Author: Ruoling Zhao (赵若伶). Calibration fits row-vector TXP[u] @ M to
PAX[u+1], using 249 pairs per 250-row window, no intercept, sum-squared Ridge
penalty alpha=0.01. Both input directions are normalized. Raw predictions
are normalized only for angle evaluation; near-zero predictions receive 180°.

Let C=floor(0.80*N). Origins are floor(0.50*N) through C-2 inclusive;
targets are origin+1 and strictly less than C. Calibration windows have
exclusive end <= C and contain no labels at/after C. First-80% diagnostic
windows include one ending exactly at C even when it is too late to serve
the last scored origin; availability selection prevents its use there.
The calibration grid starts at end=250 and advances by the specified stride.
Full MAT containers are loaded, but corrected fits/diagnostics/scoring use
no reserved-tail row. Time is row index; physical sampling timing is unverified.

This is rolling PAX-assisted calibration: historical PAX through origin t
is assumed available for refitting while forecasting PAX[t+1]. It is not
Evan's three separately offline-calibrated deployments (50–60%, 60–70%,
70–80%) with no new PAX inside a block. It is not a Chronos experiment.
Do not rank these scores against Advanced's 9.79°.

Per-recording P95 is computed from its scored errors. Pooled overall P95 is
the quantile over all scored rows, not an average of block/file P95 values.
Long recordings contribute four times as many rows as the short recording
(up to the one-row boundary removal). No candidate is selected using these
results, and no statistical significance or independent-session claim is made.
One recording per wavelength confounds wavelength and session effects.

Historical holdout disclosure: the original Experiment 31 computed calibration
diagnostics throughout the complete recordings, including the final 20%.
Both original experiments scored the first target at the 80% boundary.
These accesses cannot be undone; the corrected exclusion does not create a
pristine holdout. Existing observations are development evidence only.

Related team work: Evan's Experiments 11, 12 and 19 studied PAX-assisted
calibration timing/budgets; Experiment 26 studied offline map resolution.
Experiment 32 isolates this dense rolling baseline's refresh cadence at a
fixed 250-row window and matched origins, rather than repeating their protocols.
Changing cadence also changes the set and reuse of calibration labels; no
equal-PAX-measurement-budget or isolated causal age-effect claim is made.

## Validation

See `../validation.json`: exact prediction-vector agreement with corrected Experiment 32 stride=250, independent angle/least-squares checks, matched origins, safe boundaries and historical comparisons. Only five boundary predictions are removed. The original 6,795 diagnostic windows become 5,440; later windows could not serve earlier origins, so removing them does not change retained predictions.
