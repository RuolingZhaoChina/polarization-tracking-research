# Portable corrected Experiments 31 and 32 ? Ruoling Zhao (???)

## Fresh Windows setup

Prerequisites: 64-bit Python 3.11 on PATH, PowerShell, this private repository,
and the five original MAT recordings in repository-root `data/`. Open PowerShell
at the repository root. Check that `python --version` reports Python 3.11.
All commands below use repository-relative paths; no activation policy change
is needed. Package downloads require network access. Allow several GB of RAM
and disk space for the full row-level results.

```powershell
python --version
python -m venv zhaoruoling-results/01_cross_signal_baselines/.venv
$Python = '.\zhaoruoling-results\01_cross_signal_baselines\.venv\Scripts\python.exe'
& $Python -B -m pip install --no-cache-dir --disable-pip-version-check -r zhaoruoling-results/01_cross_signal_baselines/corrected/requirements-lock.txt
& $Python -B -m pip check
& $Python -B zhaoruoling-results/01_cross_signal_baselines/corrected/31_failure_diagnostics.py --help
& $Python -B zhaoruoling-results/01_cross_signal_baselines/corrected/32_calibration_refresh_ablation.py --help
& $Python -B zhaoruoling-results/01_cross_signal_baselines/corrected/postprocess_validate.py --help
```

`requirements.txt` pins the four direct scientific packages; the tested
`requirements-lock.txt` also pins their installed transitive dependencies.
The original execution environment is recorded in the unchanged
`../results_corrected/run_manifest.json`; this fresh-install verification is
recorded separately under `../submission_metadata/`.

## Reproduce corrected numeric rows, summaries, figures and reports

Choose a NEW run folder. The following paths deliberately differ from the
preserved `results_corrected/` run. All three commands refuse existing output
directories. For another run, replace `reproduced` consistently with a new name.

```powershell
& $Python -B zhaoruoling-results/01_cross_signal_baselines/corrected/31_failure_diagnostics.py --data-dir data --output-dir zhaoruoling-results/01_cross_signal_baselines/reproduced/experiment31
& $Python -B zhaoruoling-results/01_cross_signal_baselines/corrected/32_calibration_refresh_ablation.py --data-dir data --output-dir zhaoruoling-results/01_cross_signal_baselines/reproduced/experiment32
& $Python -B zhaoruoling-results/01_cross_signal_baselines/corrected/postprocess_validate.py --run-dir zhaoruoling-results/01_cross_signal_baselines/reproduced --data-dir data --output-dir zhaoruoling-results/01_cross_signal_baselines/reproduced/review
```

The first two commands write per-origin records and primary summary CSVs.
Postprocessing independently checks all saved row angles with atan2, exact
Experiment 31/stride=250 prediction-vector parity, matched origin grids, label
availability, strict 80% target bounds, diagnostic windows, raw target vectors,
summary aggregation and sampled augmented-least-squares fits. It then writes
five aggregate/correlation CSVs, four figures, two reports, `validation.json`
and `postprocess_manifest.json` to the new `review/` folder. It never writes
back into its input run. It does not run Chronos or tune any setting.

To review the preserved corrected artifacts after obtaining both local
row-level files, use this alternative command with a new output directory:

```powershell
& $Python -B zhaoruoling-results/01_cross_signal_baselines/corrected/postprocess_validate.py --run-dir zhaoruoling-results/01_cross_signal_baselines/results_corrected --data-dir data --output-dir zhaoruoling-results/01_cross_signal_baselines/reproduced/preserved_review
```

## Local-only row-level archives and checksums

All NEW `*_by_origin.csv.gz` and `*_predictions.csv.gz` archives are excluded
from submission by the scoped `../.gitignore`. The 151,099,475-byte corrected
Experiment 32 file remains local and is not deleted or converted to Git LFS.
`../submission_metadata/local_artifacts.json` lists five retained archives,
including the original Experiment 31 archive already tracked before cleanup.
Ignoring a file does not untrack that pre-existing original; it stays unchanged.

For byte-identical historical or corrected archives, request Ruoling's preserved
copies through a project-approved transfer and restore the repository-relative
paths in that manifest. No public download URL or automated transfer is
configured. Regeneration creates equivalent numeric rows under the pinned
protocol, but gzip timestamps, CSV formatting and floating-point environments
can change the bytes. Do not claim a regenerated gzip matches an old hash.

```powershell
& $Python -B zhaoruoling-results/01_cross_signal_baselines/corrected/postprocess_validate.py --verify-archives-only
```

This verifies every available historical/local archive and explicitly lists
omitted local-only archives. A missing non-local historical file is an error.
After restoring ALL recorded files, require complete availability:

```powershell
& $Python -B zhaoruoling-results/01_cross_signal_baselines/corrected/postprocess_validate.py --verify-archives-only --require-all-archives
```

The original archive manifest remains unchanged and intentionally lists
local-only files not uploaded in this submission. `changed_files.json` is a
historical cleanup inventory, not a list of committed files. Use the final
submission review list for submission scope.

## Scientific protocol and provenance

Both experiments use rolling historical PAX through t for predicting PAX[t+1].
Calibration window=250 rows (249 pairs), Ridge alpha=0.01, and refresh strides
50/125/250/500. Every fitted label and scored target is strictly below
floor(0.8*N). Unlike Evan's separately offline-calibrated deployments, these
runs allow fresh historical PAX during evaluation. Pooled overall P95 is not
average recording/block P95. These are not Chronos results.

Historical full-recording calibration diagnostics examined the final 20%, and
original scoring included its first target row. Corrected exclusion cannot
restore an untouched holdout. No independent-session generalization is claimed.

Only the two experiment module docstrings changed during portability cleanup;
their executable ASTs are identical to the executed versions. Original executed
hashes remain in `run_manifest.json`; new documentation hashes are recorded
separately in `../submission_metadata/source_provenance.json`.
The Windows-specific one-time `cleanup_and_validate.py` remains local-only.
Use `postprocess_validate.py` for portable regeneration instead.

Scoped Git attributes preserve historical/execution artifact bytes without line-ending conversion. Active portable source files and new provenance use LF. The original manifests therefore remain meaningful across checkouts.
