# Experiment 31 ? portable regenerated report

| delta_lambda_nm | n_predictions | mean_angular_error_deg | median_angular_error_deg | p95_angular_error_deg |
| --- | --- | --- | --- | --- |
| 1.000000 | 29999 | 4.031935 | 3.163244 | 10.214786 |
| -5.000000 | 119999 | 2.021997 | 1.487938 | 5.632306 |
| 5.000000 | 119999 | 1.496508 | 1.071080 | 4.293604 |
| 10.000000 | 119999 | 1.747497 | 1.173567 | 5.286673 |
| 14.000000 | 119999 | 2.105357 | 1.519951 | 5.914469 |

| delta_lambda_nm | error_age_pearson | error_gram_condition_pearson |
| --- | --- | --- |
| 1.000000 | 0.197044 | -0.113862 |
| -5.000000 | 0.243518 | 0.006915 |
| 5.000000 | 0.216247 | -0.013858 |
| 10.000000 | 0.218179 | 0.000685 |
| 14.000000 | 0.254672 | -0.022864 |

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

