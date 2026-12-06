# Ruoling Zhao (赵若伶) — cross-signal calibration diagnostics

## Corrected Experiments 31 and 32

- [Experiment 31 report](results_corrected/experiment31/31_failure_diagnostics_report.md): conditioning, coverage and age diagnostics; 509,995 predictions.
- [Experiment 32 report](results_corrected/experiment32/32_calibration_refresh_report.md): window 250; refresh strides 50/125/250/500; identical origins per arm.
- [Corrected scripts and reproduction instructions](corrected/README.md).
- [Validation record](results_corrected/validation.json) and [run provenance](results_corrected/run_manifest.json).
- [Historical originals and verified SHA-256 manifest](historical/README.md).

Corrected fits and diagnostics use only the first 80% of each recording;
every scored target is strictly below the 80% cutoff. The saved raw prediction
vectors for Experiment 31 and Experiment 32 stride=250 agree exactly.

These are rolling PAX-assisted local Ridge diagnostics, with historical PAX
through each origin permitted for calibration. They are not Chronos results,
and cannot be ranked against Evan's frozen-calibration 9.79° pipeline, which
allows no new PAX within a deployment block. Pooled P95 is not average block
P95. Physical time units are unverified row indices.

The historical final 20% was already examined by calibration diagnostics,
and original evaluations scored its first target row. Corrected exclusion
does not restore a pristine holdout. Reports describe development evidence,
not independent confirmation or cross-session/wavelength generalization.

Existing top-level script, requirements and `results/` are preserved original
artifacts for provenance. Use `corrected/` and `results_corrected/` for current
interpretation. No team notebooks or Evan files were modified.

## Portable reproduction and local artifacts

See the [fresh Windows instructions](corrected/README.md) for pinned installation, separate output paths, portable postprocessing and independent validation. New row-level archives stay local-only; their hashes and obtain/regeneration instructions are recorded in the submission metadata. Historical files and existing result artifacts remain unchanged.
