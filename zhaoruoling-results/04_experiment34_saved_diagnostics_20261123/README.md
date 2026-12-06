# Experiment34 — analysis-only diagnostic audit

Read REPORT.md and tables/issue_verdicts.csv. All sensitivity analyses rescore existing saved vectors; no model forward pass or new scientific prediction is permitted.

Copy audit_saved_pipeline.py into a NEW sibling experiment directory under zhaoruoling-results before reproducing. Use the existing Python3.11 environment with NumPy and Matplotlib, then run `python -B zhaoruoling-results/NEW_DIRECTORY/audit_saved_pipeline.py`. No Torch, Chronos, pandas, scipy or psutil is needed. The script refuses completed output and never downloads or regenerates missing inputs. Existing receipt paths identify local LOCAL_ARTIFACT/D: artifacts; they must be available or mapped in an audit-only copy when reproducing on another machine. Historical receipts must not be edited.

Numeric tables are descriptive selected-development diagnostics. No post-hoc label shift/permutation may be promoted into corrected scientific performance.
