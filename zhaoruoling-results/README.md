# Ruoling Zhao (赵若伶) — personal experiments

All contributions in this directory belong to Ruoling Zhao.

- [Experiments 31 and 32](01_cross_signal_baselines/README.md): corrected rolling PAX-calibration diagnostics, code, CSVs, figures, reports, validation and archived originals.
- Experiment 31 is completed as a local Ridge failure diagnostic.
- Experiment 32 is completed as a fixed-window refresh-cadence ablation.
- Adapter-head work remains a future research direction; no adapter implementation or successful TSFM adaptation is claimed here.

These rolling-calibration results are separate from Evan's frozen-calibration
Chronos/drift benchmark and use different information and aggregation protocols.
The historical holdout was previously examined; no pristine final-test claim
is made. Further model work requires a defined information budget and matched
evaluation protocol. No commit or push is part of this cleanup.

## Portable reproduction and local artifacts

See the [fresh Windows instructions](01_cross_signal_baselines/corrected/README.md) for pinned installation, separate output paths, portable postprocessing and independent validation. New row-level archives stay local-only; their hashes and obtain/regeneration instructions are recorded in the submission metadata. Historical files and existing result artifacts remain unchanged.
