# Experiment 33 progress report (not final findings)

Observed: 2026-11-08 22:28:27 Asia/Shanghai. Full Protocol-v3 execution is running in a background worker.

- Worker PID: 52848; launcher PID: 30196.
- Registered matrix: 90 candidates, 450,000 optimizer updates, 4,500 checkpoints; 45 locked selections and deployment evaluations after training.
- Completed candidates: 0/90.
- Completed optimizer updates: 2200/450,000.
- Completed checkpoint validations: 21/4,500.
- Current candidate: `Raw_D50_seed42_lr0.001`, update 2200.
- Current stage: `development_inference`.
- Named execution validations passed so far: 177. All 70 runner checks passed before training.
- Selections locked: False. No scientific conclusion is available; development diagnostics are not final predictive findings.
- Current free C: 104.97 GB; D: 110.98 GB, with the 10 GB runtime guard.

Large immutable artifacts use the approved Northwestern OneDrive category/run-ID folders. All 73 original manifests remain in place with verified OneDrive copies. Storage/integrity/leakage/numerical failures stop the worker and create FAILURE.json without automatic retry or protocol changes.

`progress.json` is authoritative live status. This Markdown is a point-in-time progress snapshot. `FINAL_REPORT.md` and final comparison CSVs are generated only after the registered matrix and deployment evaluations finish and pass validation. CPU extraction is expected to take several days, plus cloud verification time.

No stage, commit or push. See `../../../RUN_BENCHMARK.md` for monitoring instructions.
