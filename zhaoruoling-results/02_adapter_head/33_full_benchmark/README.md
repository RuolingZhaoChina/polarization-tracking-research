# Experiment 33 full benchmark preparation

The full Protocol-v3 benchmark is authorized, but its initial execution stopped at the storage headroom preflight before any training. See [the preparation report](runs/2026-11-07_v1/PREPARATION_REPORT.md) and [status](runs/2026-11-07_v1/status.json).

`prepare.py` freezes all data-origin and paired-minibatch manifests, validates original sources, saves derived inputs/supervision separately, and projects disk usage. It never loads a model or trains a head. It refuses to overwrite existing run directories; do not rerun it against the frozen run. The existing isolated feasibility Python environment supplies NumPy/SciPy. `.local/` is ignored and preserved with checksums in the run lock. No protocol or prior results were modified, and no full-training entry point has been launched.

Do not interpret this preparation resource failure as a model result. Resolve storage before continuing; do not reduce the registered origins or training/validation budget.
