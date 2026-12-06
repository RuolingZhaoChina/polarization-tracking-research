# Experiment 31 ? portable regenerated report

| delta_lambda_nm | n_predictions | mean_angular_error_deg | median_angular_error_deg | p95_angular_error_deg |
| --- | --- | --- | --- | --- |
| 5.000000 | 599 | 2.261714 | 2.175205 | 4.258788 |

| delta_lambda_nm | error_age_pearson | error_gram_condition_pearson |
| --- | --- | --- |
| 5.000000 | 0.009490 | -0.046250 |

![Errors](31_per_recording_errors.png)

![Associations](31_diagnostic_associations.png)

## Protocol and limitations

Rolling historical PAX through t is available for predicting PAX[t+1].
Calibration uses 249 pairs per 250-row window, sum-squared Ridge alpha=0.01,
no intercept, and unit-normalized inputs. Every calibration label and scored
target is strictly below floor(0.8*N). These are not Chronos experiments.
No new PAX enters Evan's frozen-calibration deployment blocks, unlike these
rolling runs. Physical timing is unverified; time units are row indices.

Overall metrics pool prediction rows; pooled P95 is not average block P95.
One session per wavelength confounds session/wavelength effects. Correlations
are descriptive. Refresh cadence changes label reuse and measurement access;
this is not an equal-measurement-budget study or independent causal age test.

Original diagnostics already examined the final 20% and original scoring
included its first target row. Corrected exclusion does not restore a pristine
holdout. No independent-session/generalization success is claimed.

