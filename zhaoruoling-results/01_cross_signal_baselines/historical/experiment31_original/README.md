# Cross-Signal Baselines and Failure Diagnostics

## Experiment 31 — Calibration conditioning and local-map failure diagnostics

This contribution provides a reproducible, causal local-Ridge diagnostic for the TXP-to-next-row-PAX mapping problem.

### Contents

- `31_failure_diagnostics.py`: executable diagnostic script.
- `requirements.txt`: Python dependencies.
- `results/31_failure_diagnostics_report.md`: configuration, results, interpretation, and limitations.
- `results/31_calibration_conditioning.csv`: per-window conditioning diagnostics.
- `results/31_failure_diagnostics_summary.csv`: per-recording summary metrics.
- `results/31_local_map_error_by_origin.csv.gz`: per-origin errors and calibration ages.

### Run

From the repository root:

```bash
python zhaoruoling-results/01_cross_signal_baselines/31_failure_diagnostics.py \
  --data-dir data \
  --output-dir zhaoruoling-results/01_cross_signal_baselines/results
```

Install dependencies with:

```bash
python -m pip install -r zhaoruoling-results/01_cross_signal_baselines/requirements.txt
```

### Important scope

This experiment is **not** a reproduction of the Chronos + live-TXP + Drift pipeline and is **not** the matched-information Chronos control. Do not compare its scores directly with Advanced's 9.79° result. See the report in `results/` for limitations and the next validation step.
