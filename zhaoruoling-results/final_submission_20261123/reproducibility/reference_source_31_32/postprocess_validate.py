#!/usr/bin/env python3
"""Portable postprocessing for corrected Experiments 31/32; never overwrites inputs.

Read corrected run CSVs and raw MAT inputs, then write regenerated summaries,
figures, reports and independent validation to a NEW output directory.
--verify-archives-only verifies available historical/local archive hashes.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
BASE = Path(__file__).resolve().parent.parent
ROOT = BASE.parents[1]
os.environ.setdefault('MPLCONFIGDIR', str(BASE / '.local/matplotlib'))
import numpy as np
import pandas as pd
from scipy.io import loadmat
import scipy
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
PRED = [f'predicted_s{i}' for i in (1, 2, 3)]
ACTUAL = [f'actual_s{i}' for i in (1, 2, 3)]


def require(value, message):
    if not bool(value):
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def dump(path, value):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write('\n')


def archive_checks(require_all=False):
    historical = json.loads((BASE/'historical/sha256_manifest.json').read_text(encoding='utf-8'))
    local = json.loads((BASE/'submission_metadata/local_artifacts.json').read_text(encoding='utf-8'))
    local_paths = {e['path'] for e in local['artifacts']}
    expected = {}
    for entry in historical['files']:
        path = BASE/'historical'/entry['archived_relative_path']
        require(path.resolve().is_relative_to((BASE/'historical').resolve()), 'Unsafe historical path')
        expected[path] = entry['sha256']
    for entry in local['artifacts']:
        path = ROOT/entry['path']
        require(path.resolve().is_relative_to(ROOT.resolve()), 'Unsafe local artifact path')
        expected[path] = entry['sha256']
    present, missing = [], []
    for path, digest in expected.items():
        relative = path.relative_to(ROOT).as_posix()
        if not path.is_file():
            require(not require_all and relative in local_paths, f'Missing required archive: {relative}')
            missing.append(relative)
        else:
            require(sha(path) == digest, f'Checksum mismatch: {relative}')
            present.append(relative)
    return {'all_present_checksums_match': True, 'verified_count': len(present),
            'verified_paths': present, 'missing_local_only_paths': missing,
            'all_archives_available': not missing}


def read_csv(path):
    require(path.is_file(), f'Missing {path}; reproduce the run or obtain its local artifact (README.md).')
    return pd.read_csv(path, float_precision='round_trip')


def summarize(frame, keys):
    return frame.groupby(keys, dropna=False).agg(
        n_predictions=('angular_error_deg', 'size'),
        mean_angular_error_deg=('angular_error_deg', 'mean'),
        median_angular_error_deg=('angular_error_deg', 'median'),
        p95_angular_error_deg=('angular_error_deg', lambda x: np.percentile(x, 95)),
        mean_calibration_age_rows=('calibration_age_rows', 'mean'),
        max_calibration_age_rows=('calibration_age_rows', 'max')).reset_index()


def check_summary(actual, saved, keys):
    a, b = actual.set_index(keys).sort_index(), saved.set_index(keys).sort_index()
    require(a.index.equals(b.index), 'Summary group mismatch')
    cols = list(b.columns)
    require(set(cols).issubset(a.columns), 'Unexpected summary fields')
    require(np.allclose(a[cols], b[cols], atol=1e-10, rtol=1e-12), 'Summary values differ from row records')
    return float(np.max(np.abs(a[cols].to_numpy()-b[cols].to_numpy())))


def markdown(frame, columns):
    lines = ['| '+' | '.join(columns)+' |', '| '+' | '.join(['---']*len(columns))+' |']
    for row in frame[columns].itertuples(index=False, name=None):
        lines.append('| '+' | '.join(f'{v:.6f}' if isinstance(v, (float, np.floating)) else str(v) for v in row)+' |')
    return '\n'.join(lines)


def plots(s31, s32, overall32, matched, corr, out):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, col, title in zip(axes, ['mean_angular_error_deg', 'p95_angular_error_deg'], ['Mean', 'P95']):
        ax.bar([f'{v:+g}' for v in s31.delta_lambda_nm], s31[col])
        ax.set(xlabel='Wavelength offset (nm)', ylabel='Angular error (degrees)', title=f'Experiment 31: {title}')
    fig.tight_layout(); fig.savefig(out/'31_per_recording_errors.png', dpi=160); plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    age = matched.groupby('calibration_age_rows').angular_error_deg.mean()
    axes[0].plot(age.index, age.values)
    axes[0].set(xlabel='Calibration age (rows)', ylabel='Pooled mean angle (degrees)', title='Descriptive age association')
    axes[0].set_xticks([0, 50, 100, 150, 200, 249])
    axes[1].bar([f'{v:+g}' for v in corr.delta_lambda_nm], corr.error_gram_condition_pearson)
    axes[1].set(xlabel='Wavelength offset (nm)', ylabel='Pearson r', title='Error vs matched Gram condition')
    fig.tight_layout(); fig.savefig(out/'31_diagnostic_associations.png', dpi=160); plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, col, title in zip(axes, ['mean_angular_error_deg', 'p95_angular_error_deg'], ['Mean', 'P95']):
        for delta, group in s32.groupby('delta_lambda_nm'):
            ax.plot(group.refresh_stride_rows, group[col], marker='o', label=f'{delta:+g} nm')
        ax.set(xlabel='Refresh stride (rows)', ylabel='Angular error (degrees)', title=f'Experiment 32: {title}')
        ax.set_xticks([50, 125, 250, 500]); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(out/'32_per_recording_refresh.png', dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(overall32.refresh_stride_rows, overall32.mean_angular_error_deg, marker='o', label='Pooled mean')
    ax.plot(overall32.refresh_stride_rows, overall32.p95_angular_error_deg, marker='o', label='Pooled P95')
    ax.set(xlabel='Refresh stride (rows)', ylabel='Angular error (degrees)', title='Experiment 32: pooled errors')
    ax.set_xticks([50, 125, 250, 500]); ax.legend(); fig.tight_layout()
    fig.savefig(out/'32_pooled_refresh.png', dpi=160); plt.close(fig)


def process(args):
    require(not args.output_dir.exists(), 'Output directory exists; choose a fresh --output-dir')
    archives = archive_checks(args.require_all_archives)
    d31 = read_csv(args.run_dir/'experiment31/31_local_map_error_by_origin.csv.gz')
    d32 = read_csv(args.run_dir/'experiment32/32_calibration_refresh_predictions.csv.gz')
    maps = read_csv(args.run_dir/'experiment31/31_calibration_conditioning.csv')
    require(set(d32.refresh_stride_rows) == {50, 125, 250, 500}, 'Expected all four fixed strides')
    require(set(d32.calibration_window_rows) == {250}, 'Expected window=250')
    require(set(d31.file) == set(d32.file) == set(maps.file), 'Recording sets differ')
    for frame, keys in [(d31, ['file', 'origin_row']), (d32, ['file', 'refresh_stride_rows', 'origin_row'])]:
        require(not frame.duplicated(keys).any(), 'Duplicate prediction keys')
        require(np.isfinite(frame[PRED+ACTUAL+['angular_error_deg']].to_numpy()).all(), 'Nonfinite predictions')
        require((frame.target_row == frame.origin_row+1).all(), 'Target alignment mismatch')
        require((frame.calibration_available_after_row <= frame.origin_row).all(), 'Future PAX label')
        require((frame.calibration_age_rows == frame.origin_row-frame.calibration_available_after_row).all(), 'Age mismatch')
    a31 = d31.sort_values(['file', 'origin_row']).reset_index(drop=True)
    a250 = d32[d32.refresh_stride_rows == 250][d31.columns].sort_values(['file', 'origin_row']).reset_index(drop=True)
    pd.testing.assert_frame_equal(a31, a250, check_exact=True)
    records = {}; angle_max = fit_max = actual_max = gram_max = 0.
    for filename in sorted(d31.file.unique()):
        path = args.data_dir/filename
        require(path.is_file(), f'Missing MAT: {path}')
        raw = loadmat(path)
        x = np.column_stack([np.asarray(raw[f's{i}_txp']).ravel() for i in (1, 2, 3)]).astype(float)
        y = np.column_stack([np.asarray(raw[f's{i}_pax']).ravel() for i in (1, 2, 3)]).astype(float)
        require(len(x) == len(y), 'Unequal channel lengths')
        n = len(x); cutoff = int(.8*n); lo = int(.5*n)
        # Full MAT container read; numerical checks inspect only its permitted prefix.
        x, y = x[:cutoff], y[:cutoff]
        require(np.isfinite(x).all() and np.isfinite(y).all(), 'Nonfinite prefix')
        require((np.linalg.norm(x, axis=1)>1e-12).all() and (np.linalg.norm(y, axis=1)>1e-12).all(), 'Zero prefix direction')
        x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)
        y /= np.maximum(np.linalg.norm(y, axis=1, keepdims=True), 1e-12)
        fm = maps[maps.file == filename].sort_values('window_start')
        require(np.array_equal(fm.window_start.to_numpy(), np.arange(0, cutoff-250+1, 250)), 'Diagnostic grid mismatch')
        require((fm.window_end_exclusive == fm.window_start+250).all(), 'Window length mismatch')
        require((fm.window_end_exclusive <= cutoff).all(), 'Window enters tail')
        require((fm.available_after_row == fm.window_end_exclusive-1).all(), 'Availability mismatch')
        for row in fm.iloc[np.linspace(0, len(fm)-1, min(11, len(fm)), dtype=int)].itertuples():
            xx = x[row.window_start:row.window_end_exclusive-1]
            eigen = np.linalg.eigvalsh(xx.T@xx)
            gram_max = max(gram_max, float(np.max(np.abs(eigen-[row.gram_eig_min, row.gram_eig_median, row.gram_eig_max]))))
        for stride, group in d32[d32.file == filename].groupby('refresh_stride_rows'):
            group = group.sort_values('origin_row'); origins = group.origin_row.to_numpy()
            require(np.array_equal(origins, np.arange(lo, cutoff-1)), 'Origin grid mismatch')
            require((group.target_row < cutoff).all(), 'Target enters tail')
            ends = 249+((origins-249)//stride)*stride
            require(np.array_equal(ends, group.calibration_available_after_row), 'Refresh grid mismatch')
            a, p = group[ACTUAL].to_numpy(), group[PRED].to_numpy()
            actual_max = max(actual_max, float(np.max(np.abs(a-y[group.target_row.to_numpy()]))))
            angle = np.degrees(np.arctan2(np.linalg.norm(np.cross(a, p), axis=1), np.sum(a*p, axis=1)))
            angle[np.linalg.norm(p, axis=1)<1e-12] = 180.
            angle_max = max(angle_max, float(np.max(np.abs(angle-group.angular_error_deg.to_numpy()))))
            for row in group.iloc[np.linspace(0, len(group)-1, min(11, len(group)), dtype=int)].itertuples():
                end = row.calibration_available_after_row+1
                xx, yy = x[end-250:end-1], y[end-249:end]
                matrix = np.linalg.lstsq(np.vstack([xx, .1*np.eye(3)]), np.vstack([yy, np.zeros((3, 3))]), rcond=None)[0]
                fit_max = max(fit_max, float(np.max(np.abs(x[row.origin_row]@matrix-np.array([getattr(row, c) for c in PRED])))))
        records[filename] = {'rows': n, 'cutoff_exclusive': cutoff, 'predictions_per_stride': cutoff-1-lo, 'sha256': sha(path)}
    require(angle_max<1e-8 and fit_max<1e-9 and actual_max<1e-12 and gram_max<1e-9, 'Independent numerical validation failed')
    s31 = summarize(d31, ['file', 'delta_lambda_nm'])
    s32 = summarize(d32, ['file', 'delta_lambda_nm', 'calibration_window_rows', 'refresh_stride_rows'])
    overall32 = summarize(d32, ['refresh_stride_rows'])
    errors = [check_summary(s31, read_csv(args.run_dir/'experiment31/31_failure_diagnostics_summary.csv'), ['file', 'delta_lambda_nm']),
              check_summary(s32, read_csv(args.run_dir/'experiment32/32_calibration_refresh_summary.csv'), ['file', 'delta_lambda_nm', 'calibration_window_rows', 'refresh_stride_rows']),
              check_summary(overall32, read_csv(args.run_dir/'experiment32/32_calibration_refresh_overall.csv'), ['refresh_stride_rows'])]
    overall31 = pd.DataFrame([{'n_predictions': len(d31), 'mean_angular_error_deg': d31.angular_error_deg.mean(),
        'median_angular_error_deg': d31.angular_error_deg.median(), 'p95_angular_error_deg': np.percentile(d31.angular_error_deg, 95)}])
    matched = d31.merge(maps, left_on=['file', 'calibration_available_after_row'], right_on=['file', 'available_after_row'], validate='many_to_one', suffixes=('', '_map'))
    corr = pd.DataFrame([{'file': file, 'delta_lambda_nm': delta, 'n_predictions': len(group),
        'error_age_pearson': group.angular_error_deg.corr(group.calibration_age_rows),
        'error_gram_condition_pearson': group.angular_error_deg.corr(group.gram_condition_number),
        'error_coverage_pearson': group.angular_error_deg.corr(group.trajectory_coverage_min_eig_over_trace)}
        for (file, delta), group in matched.groupby(['file', 'delta_lambda_nm'])])
    args.output_dir.mkdir(parents=True, exist_ok=False)
    for frame, name in [(s31, '31_summary.csv'), (s32, '32_summary.csv'), (overall31, '31_overall.csv'), (overall32, '32_overall.csv'), (corr, '31_correlations.csv')]:
        frame.to_csv(args.output_dir/name, index=False)
    plots(s31, s32, overall32, matched, corr, args.output_dir)
    caveats = """\n\n## Protocol and limitations

Rolling historical PAX through t is available for predicting PAX[t+1].
Calibration uses 249 pairs per 250-row window, sum-squared Ridge alpha=0.01,
no intercept, and unit-normalized inputs. Every calibration label and scored
target is strictly below floor(0.8*N). These are not Chronos experiments.
No new PAX enters Evan's frozen-calibration deployment blocks, unlike these
rolling runs. Physical timing is unverified; time units are row indices.

Overall metrics pool prediction rows; pooled P95 is not average block P95.
One session per wavelength confounds session/wavelength effects. Correlations
are descriptive. Refresh cadence changes label reuse and measurement access;
this is not an equal-measurement-budget study or independent causal age test.

Original diagnostics already examined the final 20% and original scoring
included its first target row. Corrected exclusion does not restore a pristine
holdout. No independent-session/generalization success is claimed.
"""
    cols = ['delta_lambda_nm', 'n_predictions', 'mean_angular_error_deg', 'median_angular_error_deg', 'p95_angular_error_deg']
    report31 = '# Experiment 31 ? portable regenerated report\n\n'+markdown(s31, cols)
    report31 += '\n\n'+markdown(corr, ['delta_lambda_nm', 'error_age_pearson', 'error_gram_condition_pearson'])
    report31 += '\n\n![Errors](31_per_recording_errors.png)\n\n![Associations](31_diagnostic_associations.png)'+caveats
    report32 = '# Experiment 32 ? portable regenerated report\n\n'+markdown(overall32, ['refresh_stride_rows']+cols[1:])
    report32 += '\n\n'+markdown(s32, ['delta_lambda_nm', 'refresh_stride_rows', 'mean_angular_error_deg', 'p95_angular_error_deg'])
    report32 += '\n\n![Per recording](32_per_recording_refresh.png)\n\n![Pooled](32_pooled_refresh.png)'+caveats
    for name, text in [('31_report.md', report31), ('32_report.md', report32)]:
        with (args.output_dir/name).open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(text+'\n')
    result = {'passed': True, 'experiment31_rows': len(d31), 'experiment32_rows': len(d32),
        'diagnostic_windows': len(maps), 'stride250_exact_predictions_targets_errors': True,
        'targets_and_calibration_windows_strictly_before80': True, 'all_strides_identical_origins': True,
        'all_calibration_labels_available_by_origin': True, 'max_independent_angle_difference_deg': angle_max,
        'max_independent_augmented_lstsq_prediction_difference': fit_max, 'max_actual_vs_raw_target_difference': actual_max,
        'max_gram_eigenvalue_difference': gram_max, 'max_summary_reaggregation_difference': max(errors), 'archive_checks': archives}
    dump(args.output_dir/'validation.json', result)
    dump(args.output_dir/'postprocess_manifest.json', {'created_utc': datetime.now(timezone.utc).isoformat(),
        'python': sys.version, 'versions': {'numpy': np.__version__, 'pandas': pd.__version__, 'scipy': scipy.__version__, 'matplotlib': matplotlib.__version__},
        'postprocess_source_sha256': sha(Path(__file__)), 'raw_inputs': records,
        'run_input_sha256': {p.relative_to(args.run_dir).as_posix(): sha(p) for p in sorted(args.run_dir.rglob('*')) if p.is_file() and p.suffix in {'.csv', '.gz'}},
        'output_sha256': {p.name: sha(p) for p in sorted(args.output_dir.iterdir()) if p.is_file()}})
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir', type=Path, help='Contains experiment31/ and experiment32/ run CSVs')
    parser.add_argument('--data-dir', type=Path, help='Raw MAT directory; only the permitted prefix is numerically checked')
    parser.add_argument('--output-dir', type=Path, help='New directory for regenerated outputs')
    parser.add_argument('--verify-archives-only', action='store_true', help='Hash available archives and report omitted local-only files')
    parser.add_argument('--require-all-archives', action='store_true', help='Fail if any recorded archive is unavailable')
    args = parser.parse_args()
    if args.verify_archives_only:
        print(json.dumps(archive_checks(args.require_all_archives), indent=2))
    else:
        if not all([args.run_dir, args.data_dir, args.output_dir]):
            parser.error('--run-dir, --data-dir and --output-dir are required for postprocessing')
        process(args)


if __name__ == '__main__':
    main()
