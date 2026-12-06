# Reproducibility and artifact inventory

Author: Ruoling Zhao. Final package dated 23 November 2026. This is a permanent analysis-only submission.

## Scope and execution prohibition
The original Experiment 33 stopped after 33/90 candidates. No original or reduced training worker may be resumed as part of reproduction. Do not run smoke tests, feature extraction, model training, model forward passes or dataset regeneration. No deleted-local-cache assumption is required: all originals remain present. The Baidu archive is uploaded but NOT independently hash-verified; no cloud transfer occurs in this package.

## Entry points
- 01_Research_Report.docx / .pdf: comprehensive English report.
- 02_Professor_Presentation.pptx / .pdf: eight slides with speaker notes.
- 03_Executive_Summary.docx / .pdf / .txt: concise summary.
- 04_Five_Minute_Speaking_Script.docx / .pdf / .txt: slide-aligned speaking script; five-minute pacing is estimated, not recorded.
- 05_Results_Appendix_Guide.docx / .pdf: navigation and figures.
- appendix/TABLE_CATALOG.csv: paths, row counts and schema for 41 complete source tables.

## Inputs, checksums and verification levels
EXTERNAL_ARTIFACT_INVENTORY.csv lists exact source paths, sizes, SHA-256 values and whether freshly verified during consolidation or only recorded by an earlier analysis. It consolidates source provenance from both completed analysis studies. COPIED_ARTIFACT_PROVENANCE.csv maps package copies to their scientific sources. FROZEN_MANIFESTS_73.csv and original_protocol/manifest_lock.json preserve all 73 frozen-manifest hashes without duplicating all NumPy payloads. preserved_originals_508_inventory.json records 508 historical local copies, all hash-verified during consolidation; their cloud source paths were not hydrated. The protected update 4000 checkpoint was also freshly verified. pretrained_cache_SHA256_MANIFEST.csv records 332 shards plus index.json; those payloads were not rehashed or copied for packaging.

Original Protocol v3 is copied byte-identically into original_protocol/. Its historical draft/approval wording and progress files are preserved as records; execution was authorized in project history. Current scope is the permanent stop documented by this package and the analysis-only study. Raw MAT files, credentials, account tokens and model-weight payloads are not bundled. Source paths may contain the local Windows username and are provenance, not credentials.

## Reproduce existing analyses only
Use the canonical private repository and locally available artifact dependencies listed in the inventories. The package is complete for reviewing reported tables/figures; it is not a self-contained distribution of all large input payloads. Corrected 31/32 archives total about 189 MB compressed; selected Experiment 33 predictions/labels and checkpoint-score JSONs are also external prerequisites. Missing inputs are a stop condition, not permission to train, re-extract features or download bulk data.

The scripts in analysis_source/ are exact copies of the executed analysis sources. They infer repository paths from directory depth and must NOT be run directly from this nested archive directory. Copy one into a NEW sibling folder under zhaoruoling-results/ at the same depth as the original analysis folder, then execute it with an existing Python 3.11 environment containing NumPy 1.26.4 and Matplotlib 3.11.2. They use standard-library memory counters and import no Torch/Chronos. New output folders are required; historical outputs must never be overwritten. Existing receipts reference local LOCAL_ARTIFACT/D: paths, so a relocated reproduction requires an explicit audit-only path mapping, not edits to historical receipts.

Example (repository root, new output folder name):
    New-Item -ItemType Directory zhaoruoling-results/reproduced_analysis_only
    Copy-Item zhaoruoling-results/final_submission_20261123/reproducibility/analysis_source/analyze_saved_results.py zhaoruoling-results/reproduced_analysis_only/
    python -B zhaoruoling-results/reproduced_analysis_only/analyze_saved_results.py

Repeat with audit_saved_pipeline.py in a DIFFERENT new sibling folder for Experiment 34. The 31/32 reference sources are retained for provenance only; running their experiment commands is outside this final-submission scope. No new model predictions are needed for any reported finding.

## Rebuild documents, without recomputing science
build_documents.py reads verified aggregate tables and copied figures. Document dependencies were installed into an isolated TEMP directory, not into the scientific environment: python-docx 1.2.0, python-pptx 1.0.2, lxml 5.3.0, XlsxWriter 3.2.0. PDF rendering/review additionally used ReportLab 4.2.5, pypdf 5.1.0 and PyMuPDF 1.24.14. Set RUOLING_DOC_BUILD_DEPS to an equivalent isolated dependency directory. Use a fresh copy of the submission skeleton; builder outputs are not intended to overwrite this final package. Native Office export stalled on newly created documents. render_pdf_companions.py instead typesets PDF companions from DOCX/PPTX content using ReportLab and Windows Calibri/CJK fonts; review/OFFICE_EXPORT_REVIEW.json records this limitation. Native Office pagination/visual parity is not claimed. Do not rerun export_office.ps1 as part of normal reproduction. validate_package.py verifies numerical claims, byte-identical source copies, document structures, PDF text/bounds and protected inputs without running a model.

## Final review
EVIDENCE_VALIDATION.json records consolidation checks and the protected-input snapshot. review/FINAL_REVIEW.json records numerical/text/layout checks, PDF page counts, source preservation and Git-index preservation. SHA256SUMS.csv covers final deliverables, appendix and reproducibility files. Its own digest and optional delivery-ZIP digest are supplied separately to avoid circular self-hashes.
