# Polarization Tracking Research
**Ruoling Zhao (赵若伶)** · Personal research archive · Northwestern FiO project

This private repository records my individual research on predicting target polarization (PAX) from the history of a measurable classical control signal (TXP). Each row has three Stokes coordinates. The prediction objective is TXP history → PAX at the next row; row spacing is not assumed to be a verified physical time interval.

## Start here
Read the [research report](zhaoruoling-results/final_submission_20261123/01_Research_Report.pdf), [professor presentation](zhaoruoling-results/final_submission_20261123/02_Professor_Presentation.pdf), and [executive summary](zhaoruoling-results/final_submission_20261123/03_Executive_Summary.pdf). Editable Word/PowerPoint versions, a five-minute script and the full results appendix are alongside them.

## Experiments and individual contribution
| Study | My contribution | Status and evidence |
|---|---|---|
| 31 | Local Ridge TXP→PAX mapping reliability, calibration age, trajectory/conditioning diagnostics; corrected boundary review | Completed corrected diagnostics |
| 32 | Matched calibration refresh-rate ablation, strides 50/125/250/500 with 250-row windows | Completed corrected analysis |
| 33 | Chronos-2 representation-study design, external frozen-backbone head implementation validation and partial benchmark execution | **Permanently stopped after 33/90 candidates: 18 Raw and 15 Pretrained-H** |
| Analysis-only synthesis | Saved-result audit, 14 CSV tables and eight figure sets | Completed; no new training/predictions |
| 34 | Saved-artifact alignment, normalization, scoring, indexing and model-selection diagnostics | Completed analysis-only diagnostic audit |

Team notebooks, Evan's methods and other contributors' unpublished work are not included as personal contributions. This archive is separate from the [team repository](https://github.com/ben-jamin-li/Benchmarking-TSFMs-for-Quantum-Networking).

## Main findings
In Experiment 32, pooled mean/P95 angular errors were 1.3217°/3.3678° at stride 50, 1.5937°/4.4106° at 125, 1.9716°/5.8802° at 250 and 2.5422°/8.0544° at 500. These are matched saved-origin results under **rolling access to historical PAX for calibration**. They do not establish measurement-free deployment performance or a causal calibration-age mechanism.

Experiment 33 has seven complete matched Raw/Pretrained-H selected-development comparisons. Pretrained-H was worse in all seven, with macro-mean differences of 27.03–30.45°. These are development scores used in checkpoint and learning-rate selection, not held-out deployment results. Random-H/Q and Pretrained-Q scientific controls were not completed. No foundation-model advantage, causal pretraining effect or general failure of Chronos-2 can be inferred.

Experiment 34 reconstructed all 14 matched selections from 1,400 saved scores. Tested angular calculations, normalization, subset accounting and selection logic do not explain the large gap. Tested label shifts and channel permutations do not resolve it. Cached representation semantics/native checkpoint-to-prediction parity remain incompletely verified; the mechanism is unresolved. No new model predictions were generated.

## Structure
The original personal hierarchy is retained under zhaoruoling-results/:
- 01_cross_signal_baselines/: Experiments 31/32 source, corrected results, historical versions and diagnostic/validation records.
- 02_adapter_head/: Protocol, feasibility/implementation records, partial benchmark code and available scientific/operational records. Historical launchers must not be run.
- 03_analysis_only_20261122/: completed synthesis, CSVs and figures.
- 04_experiment34_saved_diagnostics_20261122/: preserved interrupted audit.
- 04_experiment34_saved_diagnostics_20261123/: completed diagnostic code, tables and reports.
- final_submission_20261123/: English report, slides, summaries, script, appendix, figures and reproducibility documentation.

## Limitations and reproduction
The rolling PAX-assisted protocol in 31/32 and offline-supervised, no-online-PAX protocol in 33 have different information budgets. Their numerical errors must not be ranked against one another. Results also have temporal dependence, overlapping prefixes, single-session-per-wavelength confounding, historical-data inspection and incomplete controls. Seven groups are not seven independent physical replications.

This is a reviewable research archive, not a self-contained distribution of raw measurements or large compute artifacts. Model weights, checkpoints and feature caches remain external and unchanged. The Baidu backup was uploaded but not independently hash-verified. Native Office-to-PDF visual parity was not established; PDF companions were independently rendered and reviewed.

See [ARCHIVE_POLICY.md](ARCHIVE_POLICY.md), [EXCLUDED_ARTIFACTS.csv](EXCLUDED_ARTIFACTS.csv), [SANITIZATION_PROVENANCE.csv](SANITIZATION_PROVENANCE.csv) and [SHA256SUMS.csv](SHA256SUMS.csv). Historical checksum receipts refer to source bytes; the root inventory verifies these sanitized archive bytes. The repository must remain PRIVATE until my review. No new model training or extraction is authorized.
