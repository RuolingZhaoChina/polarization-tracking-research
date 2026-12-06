# Experiment 32 ? portable regenerated report

| refresh_stride_rows | n_predictions | mean_angular_error_deg | median_angular_error_deg | p95_angular_error_deg |
| --- | --- | --- | --- | --- |
| 50 | 509995 | 1.321681 | 1.028220 | 3.367794 |
| 125 | 509995 | 1.593744 | 1.172063 | 4.410613 |
| 250 | 509995 | 1.971607 | 1.362499 | 5.880187 |
| 500 | 509995 | 2.542237 | 1.651880 | 8.054428 |

| delta_lambda_nm | refresh_stride_rows | mean_angular_error_deg | p95_angular_error_deg |
| --- | --- | --- | --- |
| 1.000000 | 50 | 3.017854 | 7.579888 |
| 1.000000 | 125 | 3.566933 | 9.247826 |
| 1.000000 | 250 | 4.031935 | 10.214786 |
| 1.000000 | 500 | 4.815480 | 11.935301 |
| -5.000000 | 50 | 1.358146 | 3.174175 |
| -5.000000 | 125 | 1.618969 | 4.123184 |
| -5.000000 | 250 | 2.021997 | 5.632306 |
| -5.000000 | 500 | 2.607802 | 7.945370 |
| 5.000000 | 50 | 1.022589 | 2.521869 |
| 5.000000 | 125 | 1.223547 | 3.219174 |
| 5.000000 | 250 | 1.496508 | 4.293604 |
| 5.000000 | 500 | 2.020087 | 6.313434 |
| 10.000000 | 50 | 1.109795 | 2.782848 |
| 10.000000 | 125 | 1.358862 | 3.728954 |
| 10.000000 | 250 | 1.747497 | 5.286673 |
| 10.000000 | 500 | 2.271074 | 7.253971 |
| 14.000000 | 50 | 1.372163 | 3.208692 |
| 14.000000 | 125 | 1.680315 | 4.321832 |
| 14.000000 | 250 | 2.105357 | 5.914469 |
| 14.000000 | 500 | 2.701690 | 8.181010 |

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

