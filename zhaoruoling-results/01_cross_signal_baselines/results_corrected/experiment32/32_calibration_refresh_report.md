# Experiment 32 — corrected calibration refresh ablation

| refresh_stride_rows | n_predictions | mean_angular_error_deg | median_angular_error_deg | p95_angular_error_deg |
| --- | --- | --- | --- | --- |
| 50 | 509995 | 1.321681 | 1.028220 | 3.367794 |
| 125 | 509995 | 1.593744 | 1.172063 | 4.410613 |
| 250 | 509995 | 1.971607 | 1.362499 | 5.880187 |
| 500 | 509995 | 2.542237 | 1.651880 | 8.054428 |

Per-recording results:

| delta_lambda_nm | refresh_stride_rows | n_predictions | mean_angular_error_deg | p95_angular_error_deg |
| --- | --- | --- | --- | --- |
| 1.000000 | 50 | 29999 | 3.017854 | 7.579888 |
| 1.000000 | 125 | 29999 | 3.566933 | 9.247826 |
| 1.000000 | 250 | 29999 | 4.031935 | 10.214786 |
| 1.000000 | 500 | 29999 | 4.815480 | 11.935301 |
| -5.000000 | 50 | 119999 | 1.358146 | 3.174175 |
| -5.000000 | 125 | 119999 | 1.618969 | 4.123184 |
| -5.000000 | 250 | 119999 | 2.021997 | 5.632306 |
| -5.000000 | 500 | 119999 | 2.607802 | 7.945370 |
| 5.000000 | 50 | 119999 | 1.022589 | 2.521869 |
| 5.000000 | 125 | 119999 | 1.223547 | 3.219174 |
| 5.000000 | 250 | 119999 | 1.496508 | 4.293604 |
| 5.000000 | 500 | 119999 | 2.020087 | 6.313434 |
| 10.000000 | 50 | 119999 | 1.109795 | 2.782848 |
| 10.000000 | 125 | 119999 | 1.358862 | 3.728954 |
| 10.000000 | 250 | 119999 | 1.747497 | 5.286673 |
| 10.000000 | 500 | 119999 | 2.271074 | 7.253971 |
| 14.000000 | 50 | 119999 | 1.372163 | 3.208692 |
| 14.000000 | 125 | 119999 | 1.680315 | 4.321832 |
| 14.000000 | 250 | 119999 | 2.105357 | 5.914469 |
| 14.000000 | 500 | 119999 | 2.701690 | 8.181010 |

All five recordings show monotonically worse mean and P95 as stride increases. Stride 50 versus 250 reduces pooled mean by 32.96% and pooled P95 by 42.73%. These describe four fixed schedules, not a deployment optimum or a Chronos gain. Faster schedules require more matrix fits and different calibration-label use.

![Per recording](32_per_recording_refresh.png)

![Pooled](32_pooled_refresh.png)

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

There are 509,995 predictions per stride and 2,039,980 total. Twenty historical boundary rows are removed. Retained historical angular errors agree within numerical tolerance; corrected stride=250 agrees exactly with all Experiment 31 saved prediction/target/error fields. See `../validation.json`.
