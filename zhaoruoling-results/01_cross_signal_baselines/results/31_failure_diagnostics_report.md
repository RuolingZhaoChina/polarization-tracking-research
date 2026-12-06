# Experiment 31 — Preliminary Failure Diagnostics

## Purpose

This experiment evaluates a causal, local Ridge mapping from the measured control polarization (TXP) at time `t` to the target polarization (PAX) at time `t+1`. It records calibration-window conditioning and prediction error so that potentially difficult periods can be inspected.

## Run configuration

- Calibration window: 250 rows
- Calibration stride: 250 rows
- Ridge alpha: 0.01
- Evaluation origins: rows 50%–80% of each recording
- Mapping fit: paired `TXP[t] -> PAX[t+1]`
- Prediction: latest map whose complete calibration window ended before the prediction origin
- Recordings: five files, with wavelength offsets +1, -5, +5, +10, and +14 nm

## Results

| Δλ | Predictions | Mean angular error | Median | P95 |
|---:|---:|---:|---:|---:|
| +1 nm | 30,000 | 4.0318° | 3.1631° | 10.2148° |
| -5 nm | 120,000 | 2.0220° | 1.4880° | 5.6323° |
| +5 nm | 120,000 | 1.4965° | 1.0711° | 4.2936° |
| +10 nm | 120,000 | 1.7475° | 1.1735° | 5.2867° |
| +14 nm | 120,000 | 2.1053° | 1.5199° | 5.9145° |

Total: 510,000 prediction origins and 6,795 calibration windows.

## Exploratory associations

Pearson correlations between per-origin angular error and calibration age were positive in all five recordings (approximately 0.197 to 0.255). Correlations between angular error and the matched calibration Gram-matrix condition number were weak (approximately -0.114 to 0.007).

These are descriptive associations only. They do not establish causality. The age variable is mechanically determined by the 250-row calibration refresh schedule, so temporal drift or other time-dependent effects may explain the association. The +1 nm recording also differs from the other recordings in sample count and sampling rate (100k at 1 Hz versus 400k at 2.1 Hz), so its larger error cannot be attributed to wavelength alone.

## Scope and limitations

- This is a local Ridge-map diagnostic, not the Chronos + live-TXP + Drift pipeline.
- It is not a matched-information comparison against Chronos.
- Its angular-error values must not be compared directly with Advanced's 9.79° result.
- It uses the five available recordings and does not establish cross-session generalization.
- The next validation should vary calibration-window length / refresh interval while keeping prediction origins and all other settings fixed, then test whether the calibration-age association persists.

## Files

- `31_calibration_conditioning.csv`: per-window Gram eigenvalues, condition number, coverage proxy, and map norm.
- `31_failure_diagnostics_summary.csv`: per-recording summary metrics.
- `31_local_map_error_by_origin.csv.gz`: per-origin prediction errors and calibration ages (gzip-compressed to keep the repository artifact compact).
