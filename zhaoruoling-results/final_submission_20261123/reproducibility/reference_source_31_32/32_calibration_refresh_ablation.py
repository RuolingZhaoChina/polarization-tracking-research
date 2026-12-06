"""Corrected Experiment 32: rolling historical-PAX calibration.

From the repository root (PowerShell; Python 3.11 environment activated):
    python -B zhaoruoling-results/01_cross_signal_baselines/corrected/32_calibration_refresh_ablation.py --data-dir data --output-dir zhaoruoling-results/01_cross_signal_baselines/reproduced/experiment32

Use a fresh output directory: existing run outputs are never overwritten.
See corrected/README.md for exact Windows setup and portable postprocessing.
This is a local Ridge diagnostic, not the frozen Chronos/drift protocol.
"""
# Corrected cleanup version. Author: Ruoling Zhao (赵若伶).
# Rolling historical-PAX calibration is allowed through each origin t.
# Every scored target and fitted calibration label is strictly below floor(.8*N).
# The complete MAT container is loaded; no reserved-tail row is fitted or scored.
# See ../README.md and ../historical/ for protocol and original artifacts.

from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import loadmat

WINDOW = 250
REFRESH_STRIDES = (50, 125, 250, 500)
RIDGE_ALPHA = 0.01
EPS = 1e-12
TEST_START_FRAC = 0.50
TEST_END_FRAC = 0.80


def normalize_rows(a: np.ndarray) -> np.ndarray:
    return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), EPS)


def angular_error_deg(actual: np.ndarray, pred: np.ndarray) -> np.ndarray:
    a, p = normalize_rows(actual), normalize_rows(pred)
    cos = np.clip(np.sum(a * p, axis=1), -1.0, 1.0)
    bad = np.linalg.norm(pred, axis=1) < EPS
    err = np.degrees(np.arccos(cos))
    err[bad] = 180.0
    return err


def load_recording(path: Path):
    d = loadmat(path)
    txp = np.column_stack([np.asarray(d[f"s{i}_txp"]).ravel() for i in (1, 2, 3)]).astype(float)
    pax = np.column_stack([np.asarray(d[f"s{i}_pax"]).ravel() for i in (1, 2, 3)]).astype(float)
    if len(txp) != len(pax):
        raise ValueError(f"{path.name}: TXP and PAX lengths differ")
    m = re.search(r"pax_([0-9]+(?:\.[0-9]+)?)", path.name)
    delta = float(m.group(1)) - 1551.5 if m else float("nan")
    return normalize_rows(txp), normalize_rows(pax), delta


def fit_map(txp: np.ndarray, pax: np.ndarray) -> np.ndarray:
    # Training pairs are TXP[t] -> PAX[t+1].
    x, y = txp[:-1], pax[1:]
    gram = x.T @ x
    return np.linalg.solve(gram + RIDGE_ALPHA * np.eye(3), x.T @ y)


def run_one(path: Path, txp: np.ndarray, pax: np.ndarray, delta: float, stride: int):
    n = len(txp)
    # Refit at fixed cadence. Each fit uses only the preceding WINDOW rows.
    map_end_rows: list[int] = []
    maps: list[np.ndarray] = []
    first_end = WINDOW
    cutoff = int(TEST_END_FRAC * n)
    for end in range(first_end, cutoff + 1, stride):
        start = end - WINDOW
        maps.append(fit_map(txp[start:end], pax[start:end]))
        map_end_rows.append(end - 1)  # last row whose PAX label entered calibration

    lo, hi = int(TEST_START_FRAC * n), int(TEST_END_FRAC * n)
    origins = np.arange(lo, hi - 1)  # target t+1 must be < cutoff
    ends = np.asarray(map_end_rows)
    chosen = np.searchsorted(ends, origins, side="right") - 1
    valid = chosen >= 0
    origins, chosen = origins[valid], chosen[valid]
    if len(origins) == 0:
        return []

    pred = np.vstack([txp[t] @ maps[j] for t, j in zip(origins, chosen)])
    actual = pax[origins + 1]
    errors = angular_error_deg(actual, pred)
    rows = []
    for t, j, e, yhat, ytrue in zip(origins, chosen, errors, pred, actual):
        rows.append({
            "file": path.name,
            "delta_lambda_nm": delta,
            "calibration_window_rows": WINDOW,
            "refresh_stride_rows": stride,
            "origin_row": int(t),
            "target_row": int(t + 1),
            "calibration_available_after_row": int(ends[j]),
            "calibration_age_rows": int(t - ends[j]),
            "angular_error_deg": float(e),
            **{f"predicted_s{i+1}": float(yhat[i]) for i in range(3)},
            **{f"actual_s{i+1}": float(ytrue[i]) for i in range(3)},
        })
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent.parent / "results_corrected" / "experiment32")
    ap.add_argument("--strides", type=int, nargs="+", default=list(REFRESH_STRIDES))
    args = ap.parse_args()
    files = sorted(args.data_dir.glob("*.mat"))
    if not files:
        raise SystemExit(f"No .mat files found in {args.data_dir}")

    all_rows = []
    for path in files:
        print(f"Loading {path.name} ...")
        txp, pax, delta = load_recording(path)
        for stride in args.strides:
            print(f"  refresh stride={stride} rows (calibration window={WINDOW})")
            all_rows.extend(run_one(path, txp, pax, delta, stride))

    args.output_dir.mkdir(parents=True, exist_ok=False)  # refuse overwriting any run
    detail = pd.DataFrame(all_rows)
    detail_path = args.output_dir / "32_calibration_refresh_predictions.csv.gz"
    detail.to_csv(detail_path, index=False, compression="gzip")

    summary = detail.groupby(["file", "delta_lambda_nm", "calibration_window_rows", "refresh_stride_rows"], dropna=False).agg(
        n_predictions=("angular_error_deg", "size"),
        mean_angular_error_deg=("angular_error_deg", "mean"),
        median_angular_error_deg=("angular_error_deg", "median"),
        p95_angular_error_deg=("angular_error_deg", lambda x: np.percentile(x, 95)),
        mean_calibration_age_rows=("calibration_age_rows", "mean"),
        max_calibration_age_rows=("calibration_age_rows", "max"),
    ).reset_index()
    summary_path = args.output_dir / "32_calibration_refresh_summary.csv"
    summary.to_csv(summary_path, index=False)
    overall = detail.groupby("refresh_stride_rows").agg(
        n_predictions=("angular_error_deg", "size"),
        mean_angular_error_deg=("angular_error_deg", "mean"),
        median_angular_error_deg=("angular_error_deg", "median"),
        p95_angular_error_deg=("angular_error_deg", lambda x: np.percentile(x, 95)),
        mean_calibration_age_rows=("calibration_age_rows", "mean"),
    ).reset_index()
    overall_path = args.output_dir / "32_calibration_refresh_overall.csv"
    overall.to_csv(overall_path, index=False)

    print("\nOverall refresh-rate comparison:")
    print(overall.to_string(index=False))
    print("\nSaved:")
    print(detail_path)
    print(summary_path)
    print(overall_path)
    print("\nInterpretation: this tests calibration refresh cadence with a fixed 250-row fit window.")
    print("It is a local Ridge diagnostic, not a reproduction of the Chronos/Drift pipeline.")
    print("Compare within the same recording; recordings differ in sampling rate and duration.")

if __name__ == "__main__":
    main()
