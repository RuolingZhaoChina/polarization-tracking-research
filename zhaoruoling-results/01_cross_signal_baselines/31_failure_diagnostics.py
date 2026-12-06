#!/usr/bin/env python3
"""Failure-focused diagnostics for TXP -> next-row PAX mapping.

This is a transparent, lightweight diagnostic baseline. It does NOT reproduce
Evan's Chronos pipeline or its 9.79-degree result. It measures whether local
250-row calibration windows have enough TXP trajectory coverage, how stable
the fitted 3x3 maps are, and where a causal local-map predictor fails.

Expected MAT variables: s1_txp/s2_txp/s3_txp and s1_pax/s2_pax/s3_pax.
Run from the repository root:
    python zhaoruoling-results/01_cross_signal_baselines/31_failure_diagnostics.py
Or pass a data directory and output directory explicitly.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import loadmat

WINDOW = 250
STRIDE = 250
RIDGE_ALPHA = 0.01
EPS = 1e-12


def unit_rows(values: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    safe = np.maximum(norms, EPS)
    return values / safe


def angular_error_deg(actual: np.ndarray, predicted: np.ndarray) -> np.ndarray:
    a = unit_rows(actual)
    p = unit_rows(predicted)
    cosine = np.sum(a * p, axis=1)
    # A near-zero prediction has no meaningful direction: score it as 180 deg.
    invalid = np.linalg.norm(predicted, axis=1) < EPS
    angles = np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0)))
    angles[invalid] = 180.0
    return angles


def load_pair(path: Path) -> tuple[np.ndarray, np.ndarray, float]:
    raw = loadmat(path)
    required = [f"s{i}_{channel}" for channel in ("txp", "pax") for i in (1, 2, 3)]
    missing = [key for key in required if key not in raw]
    if missing:
        raise KeyError(f"{path.name}: missing MAT variables: {missing}")

    txp = np.column_stack([np.asarray(raw[f"s{i}_txp"]).ravel() for i in (1, 2, 3)]).astype(float)
    pax = np.column_stack([np.asarray(raw[f"s{i}_pax"]).ravel() for i in (1, 2, 3)]).astype(float)
    if len(txp) != len(pax):
        raise ValueError(f"{path.name}: TXP/PAX lengths differ")

    txp, pax = unit_rows(txp), unit_rows(pax)
    match = re.search(r"pax_([0-9]+(?:\.[0-9]+)?)", path.name)
    target_nm = float(match.group(1)) if match else float("nan")
    delta_nm = target_nm - 1551.5 if np.isfinite(target_nm) else float("nan")
    return txp, pax, delta_nm


def fit_map(x: np.ndarray, y_next: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Fit row-vector map x @ M ~= y_next; return M and Gram eigenvalues."""
    gram = x.T @ x
    matrix = np.linalg.solve(gram + RIDGE_ALPHA * np.eye(3), x.T @ y_next)
    eig = np.linalg.eigvalsh(gram)
    return matrix, eig


def diagnose_file(path: Path) -> tuple[list[dict], list[dict]]:
    txp, pax, delta_nm = load_pair(path)
    n = len(txp)
    map_rows: list[dict] = []
    maps: list[tuple[int, np.ndarray]] = []

    # Every map uses only within-window pairs TXP[t] -> PAX[t+1].
    for start in range(0, n - WINDOW, STRIDE):
        end = start + WINDOW
        x = txp[start : end - 1]
        y_next = pax[start + 1 : end]
        matrix, eig = fit_map(x, y_next)
        center = (start + end - 2) / 2.0
        trace = float(np.sum(eig))
        condition = float(eig[-1] / max(eig[0], EPS))
        coverage = float(eig[0] / max(trace, EPS))
        maps.append((end - 1, matrix))  # available only after this window's labels
        map_rows.append({
            "file": path.name,
            "delta_lambda_nm": delta_nm,
            "window_start": start,
            "window_end_exclusive": end,
            "map_center_row": center,
            "available_after_row": end - 1,
            "gram_eig_min": float(eig[0]),
            "gram_eig_median": float(eig[1]),
            "gram_eig_max": float(eig[2]),
            "gram_condition_number": condition,
            "trajectory_coverage_min_eig_over_trace": coverage,
            "map_frobenius_norm": float(np.linalg.norm(matrix, ord="fro")),
        })

    # Causal diagnostic: at each row t, use the most recent map whose complete
    # calibration window has already ended. No PAX at/after t is used to fit it.
    pred_rows: list[dict] = []
    if maps:
        map_ends = np.array([item[0] for item in maps])
        map_mats = [item[1] for item in maps]
        test_start = int(0.50 * n)
        test_end = int(0.80 * n)
        origins = np.arange(test_start, test_end)
        chosen = np.searchsorted(map_ends, origins, side="right") - 1
        valid = chosen >= 0
        origins, chosen = origins[valid], chosen[valid]
        if len(origins):
            pred = np.vstack([txp[t] @ map_mats[j] for t, j in zip(origins, chosen)])
            actual = pax[origins + 1]
            errors = angular_error_deg(actual, pred)
            for t, j, err in zip(origins, chosen, errors):
                pred_rows.append({
                    "file": path.name,
                    "delta_lambda_nm": delta_nm,
                    "origin_row": int(t),
                    "target_row": int(t + 1),
                    "calibration_available_after_row": int(map_ends[j]),
                    "calibration_age_rows": int(t - map_ends[j]),
                    "angular_error_deg": float(err),
                })
    return map_rows, pred_rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    default_root = Path(__file__).resolve().parents[2]
    parser.add_argument("--data-dir", type=Path, default=default_root / "data")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent / "results")
    args = parser.parse_args()

    files = sorted(args.data_dir.glob("*.mat"))
    if not files:
        raise SystemExit(f"No .mat files found in {args.data_dir}")

    all_maps: list[dict] = []
    all_predictions: list[dict] = []
    for path in files:
        print(f"Diagnosing {path.name} ...")
        maps, predictions = diagnose_file(path)
        all_maps.extend(maps)
        all_predictions.extend(predictions)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    maps_df = pd.DataFrame(all_maps)
    pred_df = pd.DataFrame(all_predictions)
    maps_path = args.output_dir / "31_calibration_conditioning.csv"
    pred_path = args.output_dir / "31_local_map_error_by_origin.csv"
    summary_path = args.output_dir / "31_failure_diagnostics_summary.csv"
    maps_df.to_csv(maps_path, index=False)
    pred_df.to_csv(pred_path, index=False)

    if len(pred_df):
        summary = pred_df.groupby(["file", "delta_lambda_nm"], dropna=False).agg(
            n_predictions=("angular_error_deg", "size"),
            mean_angular_error_deg=("angular_error_deg", "mean"),
            median_angular_error_deg=("angular_error_deg", "median"),
            p95_angular_error_deg=("angular_error_deg", lambda x: np.percentile(x, 95)),
            mean_calibration_age_rows=("calibration_age_rows", "mean"),
        ).reset_index()
        summary.to_csv(summary_path, index=False)
        print("\nPer-recording diagnostic summary:")
        print(summary.to_string(index=False))

    print("\nSaved:")
    print(f"  {maps_path}")
    print(f"  {pred_path}")
    if len(pred_df):
        print(f"  {summary_path}")
    print("\nInterpretation: this is a local Ridge-map diagnostic, NOT the Chronos/Drift pipeline.")
    print("Use it to locate poorly conditioned calibration windows and error-heavy periods;")
    print("do not compare its scores directly with Advanced's 9.79-degree result as a matched arm.")


if __name__ == "__main__":
    main()
