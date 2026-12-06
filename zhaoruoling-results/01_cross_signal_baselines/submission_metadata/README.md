# Submission provenance supplement

- `pre_portability_sha256.json`: byte hashes immediately before the portability pass; not a committed-file inventory.
- `source_provenance.json`: original executed-source provenance remains intact; only module examples changed in the corrected experiment scripts.
- `local_artifacts.json`: paths, bytes and SHA-256 for all five local row-level archives; four newly archived/generated copies are excluded, while one original was already tracked.
- `portable_validation.json`: independent full-data validation in the freshly installed environment.
- `command_checks.json`: installation, CLI smoke, failure-guard and documentation verification.
- `preservation_verification.json`: historical/results/scope immutability checks after this pass.

The original `results_corrected/run_manifest.json` and `validation.json` are
preserved execution records, not silently updated to represent this later pass.
The final proposed staging list/diff under `../submission_review/` are review
artifacts and stay local-only. Reports and figures under results_corrected are
preserved originals; the portable tool generates new outputs to fresh paths.
