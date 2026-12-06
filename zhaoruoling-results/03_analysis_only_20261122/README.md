# Experiments31–33: analysis-only synthesis

Owner: Ruoling Zhao. Read [REPORT.md](REPORT.md) and [STUDY_SCOPE.md](STUDY_SCOPE.md).

All original artifacts remain unchanged. This directory contains only a new analysis script, provenance, validation, aggregate CSV tables and figures. Exp33 scores are selected DEVELOPMENT scores. No new scientific predictions or features were generated.

Reproduce with Python3.11 and NumPy1.26.4, Matplotlib3.11.2 and the standard library. No Torch, Chronos, psutil, scipy or pandas is imported. Windows memory monitoring uses standard-library Win32 counters. No package installation is performed here. Copy this analysis script into a NEW sibling analysis directory under zhaoruoling-results, retaining its depth, then run it with the existing environment. It refuses an existing RESULT.json and exclusively creates new output tables. The local corrected31/32 row archives and33 saved prediction/label artifacts must be available at their recorded paths; it never downloads missing files or regenerates them. Existing33 receipts include machine-local absolute paths; see SOURCE_PROVENANCE.json for exact inputs and relocate an audit-only receipt mapping before reproducing elsewhere, without editing historical receipts.

Example, from repository root, after copying the script into a new directory:

    python -B zhaoruoling-results/NEW_ANALYSIS_DIRECTORY/analyze_saved_results.py

The script caps RSS at512MiB and enforces10GB disk reserves on Windows. These are analysis limits, not a training-readiness test. It does not ask to free RAM or restart any experiment.
