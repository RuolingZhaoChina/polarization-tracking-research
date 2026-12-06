# Experiment 32 ? portable regenerated report

| refresh_stride_rows | n_predictions | mean_angular_error_deg | median_angular_error_deg | p95_angular_error_deg |
| --- | --- | --- | --- | --- |
| 50 | 599 | 2.258524 | 2.162744 | 4.296866 |
| 125 | 599 | 2.262800 | 2.167100 | 4.247010 |
| 250 | 599 | 2.261714 | 2.175205 | 4.258788 |
| 500 | 599 | 2.252509 | 2.118366 | 4.300588 |

| delta_lambda_nm | refresh_stride_rows | mean_angular_error_deg | p95_angular_error_deg |
| --- | --- | --- | --- |
| 5.000000 | 50 | 2.258524 | 4.296866 |
| 5.000000 | 125 | 2.262800 | 4.247010 |
| 5.000000 | 250 | 2.261714 | 4.258788 |
| 5.000000 | 500 | 2.252509 | 4.300588 |

![Per recording](32_per_recording_refresh.png)

![Pooled](32_pooled_refresh.png)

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

