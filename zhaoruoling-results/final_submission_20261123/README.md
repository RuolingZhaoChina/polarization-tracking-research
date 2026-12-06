# Professor-ready research package ? Ruoling Zhao

Prepared 23 November 2026. Start with **03_Executive_Summary.pdf**, then **02_Professor_Presentation.pdf**. Read **01_Research_Report.docx** for the complete English report. Use **04_Five_Minute_Speaking_Script.txt** for oral delivery; its text also appears in the PowerPoint speaker notes.

## Scientific scope

The original Experiment 33 benchmark was permanently stopped after **33 of 90 candidates**. All completed runs and original artifacts remain preserved. The seven matched Raw/Pretrained-H comparisons are selected **development** results, not held-out deployment performance. Random-backbone and Q scientific controls are absent; no foundation-model advantage or causal explanation is claimed. Rolling PAX-assisted calibration in Experiments 31/32 has a different information budget from the offline output heads.

## Deliverables

- Comprehensive report: Word and 10-page PDF.
- Professor presentation: editable PowerPoint with notes and eight-slide PDF.
- Executive summary: Word, one-page PDF and text.
- Five-minute speaking script: Word, two-page PDF and text; 581 spoken words with estimated pacing.
- Results appendix: Word/PDF reading guide, 41 source CSV tables and 13 source PNG/SVG figure sets.
- Reproducibility: analysis sources, protected Protocol v3 copy, artifact inventories, source paths, validation records and SHA-256 checksums.
- Two additional presentation charts derived solely from saved summary tables.

Large data, features and checkpoints remain external and untouched. See reproducibility/README.md for dependencies, restoration limitations and verification levels.

## Rendering and final review

PDF companions were independently typeset from the same document/slide content using ReportLab after native Office PDF export stalled. Text, numbers, page boundaries and visual contact sheets were checked. Native Office pagination and exact DOCX/PPTX-to-PDF visual parity have not been verified; editable Office files remain included. See review/OFFICE_EXPORT_REVIEW.json and review/FINAL_REVIEW.json.

No training, feature extraction, new model predictions, cloud transfer, deletion, staging, commit or push was performed for this package.

## Checksums and delivery archive

SHA256SUMS.csv covers the delivery files, scientific appendix, reproducibility records, source scripts and review JSON/CSV. It excludes itself, its digest, delivery ZIP/digest, .plot_config and review PNG previews. SHA256SUMS.csv.sha256 authenticates the checksum inventory. The ZIP contains the listed files and both checksum-inventory files; its independent digest is in the adjacent .zip.sha256 file. Local review previews remain available outside the ZIP.
