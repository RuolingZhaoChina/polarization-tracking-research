"""One-time, fail-closed archival, corrected execution, and review generation.

Writes only below the canonical repository's zhaoruoling-results directory.
Existing experiment artifacts are immutable. Only the two personal READMEs
are updated. Re-execution refuses existing historical/corrected output paths.
"""
from pathlib import Path
import ast
import csv
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import scipy
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(r'LOCAL_ARTIFACT/Benchmarking-TSFMs-for-Quantum-Networking-live')
OLD = Path(r'LOCAL_ARTIFACT/tu')
PERSONAL = ROOT / 'zhaoruoling-results'
BASE = PERSONAL / '01_cross_signal_baselines'
HIST = BASE / 'historical'
CODE = BASE / 'corrected'
OUT = BASE / 'results_corrected'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def new_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='\n') as f:
        f.write(content)


def new_json(path, obj):
    new_text(path, json.dumps(obj, indent=2, ensure_ascii=False) + '\n')


def replace_once(text, old, new):
    assert text.count(old) == 1, f'Replacement must be unique: {old!r}'
    return text.replace(old, new, 1)


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def table(df, columns):
    x = df[columns]
    lines = ['| ' + ' | '.join(columns) + ' |', '| ' + ' | '.join(['---'] * len(columns)) + ' |']
    for row in x.itertuples(index=False, name=None):
        lines.append('| ' + ' | '.join(f'{v:.6f}' if isinstance(v, (float, np.floating)) else str(v) for v in row) + ' |')
    return '\n'.join(lines)


def run():
    print('PRECHECK', flush=True)
    assert ROOT.is_dir() and (ROOT / '.git').is_dir()
    git = shutil.which('git') or r'LOCAL_ARTIFACT/Program Files\Git\cmd\git.exe'
    def git_read(*args):
        return subprocess.check_output([git, '--no-optional-locks', *args], cwd=ROOT, text=True, encoding='utf-8')
    assert not git_read('status', '--porcelain=v1', '--untracked-files=all').strip(), 'Unexpected working-tree changes; stop.'
    for p in (HIST, CODE, OUT):
        assert not p.exists(), f'Refusing existing destination: {p}'
    baseline = {str(p.relative_to(ROOT)).replace('\\', '/'): sha(p)
                for p in ROOT.rglob('*') if p.is_file() and '.git' not in p.parts}
    commit = git_read('rev-parse', 'HEAD').strip()
    started = datetime.now(timezone.utc).isoformat()

    # Archive before any experiment/script/document changes.
    entries = []
    originals31 = sorted(p for p in BASE.rglob('*') if p.is_file())
    sources = [(p, HIST / 'experiment31_original' / p.relative_to(BASE)) for p in originals31]
    sources += [(PERSONAL / 'README.md', HIST / 'personal_README_original.md')]
    sources += [(OLD / '32_calibration_refresh_ablation.py', HIST / 'experiment32_original/32_calibration_refresh_ablation.py')]
    sources += [(OLD / 'results' / name, HIST / 'experiment32_original/results' / name) for name in (
        '32_calibration_refresh_predictions.csv.gz', '32_calibration_refresh_summary.csv', '32_calibration_refresh_overall.csv')]
    for source, dest in sources:
        assert source.is_file(), f'Missing historical source: {source}'
        assert not dest.exists()
        digest = sha(source)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        assert sha(dest) == digest == sha(source), f'Archive mismatch: {source}'
        entries.append({'source': str(source), 'archived_relative_path': dest.relative_to(HIST).as_posix(),
                        'bytes': dest.stat().st_size, 'sha256': digest, 'verified_identical': True})
    new_json(HIST / 'sha256_manifest.json', {'archived_at_utc': started, 'git_head': commit,
             'files': entries, 'experiment32_original_report': 'No original report or figures existed in the source workspace; none fabricated.'})
    new_text(HIST / 'SHA256SUMS.txt', ''.join(f"{e['sha256']}  {e['archived_relative_path']}\n" for e in entries))
    new_text(HIST / 'README.md', '''# Historical artifacts — Ruoling Zhao (赵若伶)

Byte-for-byte copies verified against each source before cleanup. See
`sha256_manifest.json` for source paths, sizes, hashes and verification, and
`SHA256SUMS.txt` for portable checksums. Experiment 31 came from this Git
workspace; Experiment 32 came from `LOCAL_ARTIFACT/tu`. The personal README is
also archived. No original Experiment 32 report or figures were found.

Historical outputs are preserved evidence, not corrected results. Their
evaluation includes one target at the 80% boundary per recording. Experiment
31 also fits diagnostic matrices beyond that boundary. These historical
accesses mean the final 20% cannot be described as pristine across this work.
Do not rerun original scripts into these archive paths.
''')
    print(f'ARCHIVE VERIFIED: {len(entries)} files', flush=True)

    s31 = (HIST / 'experiment31_original/31_failure_diagnostics.py').read_text(encoding='utf-8')
    s32 = (HIST / 'experiment32_original/32_calibration_refresh_ablation.py').read_text(encoding='utf-8')
    s31 = replace_once(s31, 'for start in range(0, n - WINDOW, STRIDE):',
                        'cutoff = int(0.80 * n)\n    for start in range(0, cutoff - WINDOW + 1, STRIDE):')
    s31 = replace_once(s31, '# calibration window has already ended. No PAX at/after t is used to fit it.',
                        '# calibration window has ended. PAX through t is allowed; PAX[t+1] is excluded.')
    s31 = replace_once(s31, 'origins = np.arange(test_start, test_end)',
                        'origins = np.arange(test_start, test_end - 1)  # target t+1 must be < cutoff')
    s31 = replace_once(s31, 'default_root = Path(__file__).resolve().parents[2]',
                        'default_root = Path(__file__).resolve().parents[3]')
    s31 = replace_once(s31, 'default=Path(__file__).resolve().parent / "results"',
                        'default=Path(__file__).resolve().parent.parent / "results_corrected" / "experiment31"')
    s31 = replace_once(s31, 'args.output_dir.mkdir(parents=True, exist_ok=True)',
                        'args.output_dir.mkdir(parents=True, exist_ok=False)  # refuse overwriting any run')
    s31 = replace_once(s31, '"31_local_map_error_by_origin.csv"', '"31_local_map_error_by_origin.csv.gz"')
    s31 = replace_once(s31, 'for t, j, err in zip(origins, chosen, errors):',
                        'for t, j, err, yhat, ytrue in zip(origins, chosen, errors, pred, actual):')
    s31 = replace_once(s31, '"angular_error_deg": float(err),',
                        '"angular_error_deg": float(err),\n                    **{f"predicted_s{i+1}": float(yhat[i]) for i in range(3)},\n                    **{f"actual_s{i+1}": float(ytrue[i]) for i in range(3)},')
    s32 = replace_once(s32, 'for end in range(first_end, n, stride):',
                        'cutoff = int(TEST_END_FRAC * n)\n    for end in range(first_end, cutoff + 1, stride):')
    s32 = replace_once(s32, 'origins = np.arange(lo, min(hi, n - 1))',
                        'origins = np.arange(lo, hi - 1)  # target t+1 must be < cutoff')
    s32 = replace_once(s32, 'default=Path(__file__).resolve().parent / "results"',
                        'default=Path(__file__).resolve().parent.parent / "results_corrected" / "experiment32"')
    s32 = replace_once(s32, 'args.output_dir.mkdir(parents=True, exist_ok=True)',
                        'args.output_dir.mkdir(parents=True, exist_ok=False)  # refuse overwriting any run')
    s32 = replace_once(s32, 'for t, j, e in zip(origins, chosen, errors):',
                        'for t, j, e, yhat, ytrue in zip(origins, chosen, errors, pred, actual):')
    s32 = replace_once(s32, '"angular_error_deg": float(e),',
                        '"angular_error_deg": float(e),\n            **{f"predicted_s{i+1}": float(yhat[i]) for i in range(3)},\n            **{f"actual_s{i+1}": float(ytrue[i]) for i in range(3)},')
    note = '''# Corrected cleanup version. Author: Ruoling Zhao (赵若伶).
# Rolling historical-PAX calibration is allowed through each origin t.
# Every scored target and fitted calibration label is strictly below floor(.8*N).
# The complete MAT container is loaded; no reserved-tail row is fitted or scored.
# See ../README.md and ../historical/ for protocol and original artifacts.
'''
    for filename, source in [('31_failure_diagnostics.py', s31), ('32_calibration_refresh_ablation.py', s32)]:
        source = source.replace('from __future__ import annotations', note + '\nfrom __future__ import annotations', 1)
        ast.parse(source)
        new_text(CODE / filename, source)
    new_text(CODE / 'cleanup_and_validate.py', Path(__file__).read_text(encoding='utf-8'))

    def execute(script, output):
        print('EXECUTING', script.name, flush=True)
        r = subprocess.run([sys.executable, '-B', str(script), '--data-dir', str(ROOT/'data'), '--output-dir', str(output)],
                           cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        new_text(OUT / (script.stem + '.log'), r.stdout + r.stderr)
        print(r.stdout, flush=True)
        if r.returncode:
            raise RuntimeError(f'{script.name} failed; see log. Stopping without protocol changes.\n{r.stderr}')
    execute(CODE/'31_failure_diagnostics.py', OUT/'experiment31')
    execute(CODE/'32_calibration_refresh_ablation.py', OUT/'experiment32')

    print('VALIDATING vectors, boundaries, history, independent scores', flush=True)
    d31 = pd.read_csv(OUT/'experiment31/31_local_map_error_by_origin.csv.gz', float_precision='round_trip')
    d32 = pd.read_csv(OUT/'experiment32/32_calibration_refresh_predictions.csv.gz', float_precision='round_trip')
    maps = pd.read_csv(OUT/'experiment31/31_calibration_conditioning.csv', float_precision='round_trip')
    summary31 = pd.read_csv(OUT/'experiment31/31_failure_diagnostics_summary.csv', float_precision='round_trip')
    summary32 = pd.read_csv(OUT/'experiment32/32_calibration_refresh_summary.csv', float_precision='round_trip')
    overall32 = pd.read_csv(OUT/'experiment32/32_calibration_refresh_overall.csv', float_precision='round_trip')
    assert len(d31) == 509995 and len(d32) == 2039980 and len(maps) == 5440
    common = list(d31.columns)
    baseline32 = d32[d32.refresh_stride_rows == 250][common].reset_index(drop=True)
    pd.testing.assert_frame_equal(d31, baseline32, check_exact=True)
    predcols = [f'predicted_s{i}' for i in (1,2,3)]
    actualcols = [f'actual_s{i}' for i in (1,2,3)]
    for df in (d31, d32):
        assert np.isfinite(df[predcols+actualcols+['angular_error_deg']].to_numpy()).all()
        assert (df.target_row == df.origin_row + 1).all()
        assert (df.calibration_available_after_row <= df.origin_row).all()
        assert (df.calibration_age_rows == df.origin_row-df.calibration_available_after_row).all()
    assert not d31.duplicated(['file','origin_row']).any()
    assert not d32.duplicated(['file','refresh_stride_rows','origin_row']).any()
    limits = {}
    independent_max = 0.
    fit_max = 0.
    m31 = module('corrected31', CODE/'31_failure_diagnostics.py')
    m32 = module('corrected32', CODE/'32_calibration_refresh_ablation.py')
    for path in sorted((ROOT/'data').glob('*.mat')):
        x,y,delta = m31.load_pair(path)
        n = len(x); cutoff = int(.8*n)
        limits[path.name] = {'n_rows': n, 'cutoff_row_exclusive': cutoff,
                             'first_origin': int(.5*n), 'last_origin': cutoff-2, 'last_target': cutoff-1,
                             'predictions_per_stride': cutoff-1-int(.5*n), 'source_sha256': sha(path)}
        gmaps = maps[maps.file == path.name]
        assert (gmaps.window_start >= 0).all()
        assert (gmaps.window_end_exclusive <= cutoff).all()
        assert (gmaps.available_after_row == gmaps.window_end_exclusive-1).all()
        assert (gmaps.window_end_exclusive-gmaps.window_start == 250).all()
        for stride,g in d32[d32.file == path.name].groupby('refresh_stride_rows'):
            assert np.array_equal(g.origin_row.to_numpy(), np.arange(int(.5*n),cutoff-1))
            assert (g.target_row < cutoff).all()
            assert np.array_equal(g.calibration_available_after_row.to_numpy(),249+((g.origin_row.to_numpy()-249)//stride)*stride)
            a=g[actualcols].to_numpy(); p=g[predcols].to_numpy()
            # Independent atan2 angle, rather than production arccos.
            angle=np.degrees(np.arctan2(np.linalg.norm(np.cross(a,p),axis=1),np.sum(a*p,axis=1)))
            angle[np.linalg.norm(p,axis=1)<1e-12]=180.
            independent_max=max(independent_max,float(np.max(np.abs(angle-g.angular_error_deg.to_numpy()))))
            for r in g.iloc[np.linspace(0,len(g)-1,11,dtype=int)].itertuples():
                end=r.calibration_available_after_row+1
                xx=x[end-250:end-1]; yy=y[end-249:end]
                # Independent augmented least squares instead of normal equations.
                mm=np.linalg.lstsq(np.vstack([xx,.1*np.eye(3)]), np.vstack([yy,np.zeros((3,3))]),rcond=None)[0]
                fit_max=max(fit_max,float(np.max(np.abs(x[r.origin_row]@mm-np.array([getattr(r,c) for c in predcols])))))
        del x,y
    assert independent_max < 1e-8, independent_max
    assert fit_max < 1e-9, fit_max

    # Check historical predictions retained numerically; only boundary targets removed.
    comparisons = []
    for label,oldpath,current,keys in [
        ('31',HIST/'experiment31_original/results/31_local_map_error_by_origin.csv.gz',d31,['file','origin_row']),
        ('32',HIST/'experiment32_original/results/32_calibration_refresh_predictions.csv.gz',d32,['file','refresh_stride_rows','origin_row'])]:
        before=pd.read_csv(oldpath, float_precision='round_trip')
        merged=current.merge(before,on=keys,suffixes=('_new','_old'),validate='one_to_one')
        assert len(merged)==len(current)
        max_diff=float(np.max(np.abs(merged.angular_error_deg_new-merged.angular_error_deg_old)))
        assert max_diff < 1e-8
        assert (merged.calibration_available_after_row_new==merged.calibration_available_after_row_old).all()
        comparisons.append({'experiment':label,'historical_rows':len(before),'corrected_rows':len(current),
                            'removed_boundary_rows':len(before)-len(current),'max_retained_angle_difference_deg':max_diff})

    aggregate_max=0.
    def validate_aggregate(df, summary, keys):
        nonlocal aggregate_max
        for key,g in df.groupby(keys):
            key=(key,) if len(keys)==1 else key
            expected=summary
            for col,value in zip(keys,key): expected=expected[expected[col]==value]
            assert len(expected)==1
            r=expected.iloc[0]
            for col,value in [('n_predictions',len(g)),('mean_angular_error_deg',g.angular_error_deg.mean()),
                              ('median_angular_error_deg',g.angular_error_deg.median()),
                              ('p95_angular_error_deg',np.percentile(g.angular_error_deg,95)),
                              ('mean_calibration_age_rows',g.calibration_age_rows.mean())]:
                aggregate_max=max(aggregate_max,abs(float(r[col])-value))
    validate_aggregate(d31,summary31,['file','delta_lambda_nm'])
    validate_aggregate(d32,summary32,['file','delta_lambda_nm','calibration_window_rows','refresh_stride_rows'])
    validate_aggregate(d32,overall32,['refresh_stride_rows'])
    assert aggregate_max<1e-10

    matched=d31.merge(maps,left_on=['file','calibration_available_after_row'],right_on=['file','available_after_row'],validate='many_to_one',suffixes=('','_map'))
    corr=[]
    for (file,delta),g in matched.groupby(['file','delta_lambda_nm']):
        corr.append({'file':file,'delta_lambda_nm':delta,'n_predictions':len(g),
                     'error_age_pearson':g.angular_error_deg.corr(g.calibration_age_rows),
                     'error_gram_condition_pearson':g.angular_error_deg.corr(g.gram_condition_number),
                     'error_coverage_pearson':g.angular_error_deg.corr(g.trajectory_coverage_min_eig_over_trace)})
    corr=pd.DataFrame(corr)
    corr.to_csv(OUT/'experiment31/31_correlations.csv',index=False)
    overall31=pd.DataFrame([{'n_predictions':len(d31),'mean_angular_error_deg':d31.angular_error_deg.mean(),
                             'median_angular_error_deg':d31.angular_error_deg.median(),
                             'p95_angular_error_deg':np.percentile(d31.angular_error_deg,95)}])
    overall31.to_csv(OUT/'experiment31/31_overall.csv',index=False)

    # Tail counterfactual: replacing all reserved-tail directions cannot affect
    # either corrected fitting/evaluation function. Synthetic inputs exercise the
    # same production functions without rereading any real held-out labels.
    rng=np.random.default_rng(31)
    tx=m31.unit_rows(rng.normal(size=(2000,3))); py=m31.unit_rows(rng.normal(size=(2000,3)))
    changed=py.copy();changed[1600:]=m31.unit_rows(rng.normal(size=(400,3)))
    for stride in (50,125,250,500):
        assert m32.run_one(Path('synthetic.mat'),tx,py,0.,stride)==m32.run_one(Path('synthetic.mat'),tx,changed,0.,stride)
    original_loader=m31.load_pair
    try:
        m31.load_pair=lambda _: (tx,py,0.)
        map_a,pred_a=m31.diagnose_file(Path('synthetic.mat'))
        m31.load_pair=lambda _: (tx,changed,0.)
        map_b,pred_b=m31.diagnose_file(Path('synthetic.mat'))
        assert map_a==map_b and pred_a==pred_b
    finally:
        m31.load_pair=original_loader

    for e in entries:
        assert sha(HIST/e['archived_relative_path'])==e['sha256']
    validation={'passed':True,'archived_files_identical':len(entries),'experiment31_rows':len(d31),
                'experiment32_rows':len(d32),'calibration_windows_31':len(maps),
                'stride250_exact_all_saved_columns':True,'stride250_exact_prediction_vectors':True,
                'max_stride250_prediction_difference':float(np.max(np.abs(d31[predcols].to_numpy()-baseline32[predcols].to_numpy()))),
                'targets_strictly_before_80_percent':True,'diagnostic_windows_within_first80':True,
                'calibration_labels_no_later_than_origin':True,'same_origins_all_strides':True,
                'no_duplicate_keys':True,'finite_predictions_and_errors':True,
                'max_independent_atan2_angle_difference_deg':independent_max,
                'max_independent_augmented_lstsq_vector_difference':fit_max,
                'max_summary_reaggregation_difference':aggregate_max,
                'synthetic_reserved_PAX_tail_perturbation_invariant':True,'historical_comparisons':comparisons}
    new_json(OUT/'validation.json',validation)
    new_json(OUT/'run_manifest.json',{'author':'Ruoling Zhao (赵若伶)','started_utc':started,
        'completed_utc':datetime.now(timezone.utc).isoformat(),'source_git_head':commit,
        'python':sys.version,'python_executable':sys.executable,'numpy':np.__version__,
        'pandas':pd.__version__,'scipy':scipy.__version__,'matplotlib':matplotlib.__version__,
        'window_rows':250,'ridge_alpha':.01,'refresh_strides':[50,125,250,500],
        'map_end_grid':'250 + k*stride, inclusive end bound floor(.8*N); last label end-1',
        'origin_grid':'range(floor(.5*N), floor(.8*N)-1)',
        'PAX_access':'rolling historical PAX through t; complete MAT container loaded; no tail fitted/scored',
        'historical_holdout_previously_examined':True,'records':limits,
        'corrected_script_sha256':{p.name:sha(p) for p in CODE.glob('*.py')}})

    # Figures: per-recording summaries and pooled results are kept distinct.
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    labels=[f'{v:+g}' for v in summary31.delta_lambda_nm]
    axes[0].bar(labels,summary31.mean_angular_error_deg,label='Mean')
    axes[1].bar(labels,summary31.p95_angular_error_deg,color='tab:orange',label='P95')
    for ax,name in zip(axes,['Mean','P95']):
        ax.set(xlabel='Wavelength offset (nm)',ylabel='Angular error (degrees)',title=f'Experiment 31: {name}')
    fig.tight_layout();fig.savefig(OUT/'experiment31/31_per_recording_errors.png',dpi=160);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    age=matched.groupby('calibration_age_rows').angular_error_deg.mean()
    axes[0].plot(age.index,age.values);axes[0].set(xlabel='Calibration age (rows)',ylabel='Pooled mean angle (degrees)',title='Descriptive age association')
    axes[1].bar([f'{v:+g}' for v in corr.delta_lambda_nm],corr.error_gram_condition_pearson)
    axes[1].set(xlabel='Wavelength offset (nm)',ylabel='Pearson r',title='Error vs matched Gram condition')
    fig.tight_layout();fig.savefig(OUT/'experiment31/31_diagnostic_associations.png',dpi=160);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    for ax,col,title in zip(axes,['mean_angular_error_deg','p95_angular_error_deg'],['Mean','P95']):
        for delta,g in summary32.groupby('delta_lambda_nm'):
            ax.plot(g.refresh_stride_rows,g[col],marker='o',label=f'{delta:+g} nm')
        ax.set(xlabel='Refresh stride (rows)',ylabel='Angular error (degrees)',title=f'Experiment 32: {title}')
        ax.set_xticks([50,125,250,500]);ax.legend(fontsize=8)
    fig.tight_layout();fig.savefig(OUT/'experiment32/32_per_recording_refresh.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,4))
    ax.plot(overall32.refresh_stride_rows,overall32.mean_angular_error_deg,marker='o',label='Pooled mean')
    ax.plot(overall32.refresh_stride_rows,overall32.p95_angular_error_deg,marker='o',label='Pooled P95')
    ax.set(xlabel='Refresh stride (rows)',ylabel='Angular error (degrees)',title='Experiment 32: pooled errors')
    ax.set_xticks([50,125,250,500]);ax.legend();fig.tight_layout()
    fig.savefig(OUT/'experiment32/32_pooled_refresh.png',dpi=160);plt.close(fig)

    protocol='''## Protocol and limitations

Author: Ruoling Zhao (赵若伶). Calibration fits row-vector TXP[u] @ M to
PAX[u+1], using 249 pairs per 250-row window, no intercept, sum-squared Ridge
penalty alpha=0.01. Both input directions are normalized. Raw predictions
are normalized only for angle evaluation; near-zero predictions receive 180°.

Let C=floor(0.80*N). Origins are floor(0.50*N) through C-2 inclusive;
targets are origin+1 and strictly less than C. Calibration windows have
exclusive end <= C and contain no labels at/after C. First-80% diagnostic
windows include one ending exactly at C even when it is too late to serve
the last scored origin; availability selection prevents its use there.
The calibration grid starts at end=250 and advances by the specified stride.
Full MAT containers are loaded, but corrected fits/diagnostics/scoring use
no reserved-tail row. Time is row index; physical sampling timing is unverified.

This is rolling PAX-assisted calibration: historical PAX through origin t
is assumed available for refitting while forecasting PAX[t+1]. It is not
Evan's three separately offline-calibrated deployments (50–60%, 60–70%,
70–80%) with no new PAX inside a block. It is not a Chronos experiment.
Do not rank these scores against Advanced's 9.79°.

Per-recording P95 is computed from its scored errors. Pooled overall P95 is
the quantile over all scored rows, not an average of block/file P95 values.
Long recordings contribute four times as many rows as the short recording
(up to the one-row boundary removal). No candidate is selected using these
results, and no statistical significance or independent-session claim is made.
One recording per wavelength confounds wavelength and session effects.

Historical holdout disclosure: the original Experiment 31 computed calibration
diagnostics throughout the complete recordings, including the final 20%.
Both original experiments scored the first target at the 80% boundary.
These accesses cannot be undone; the corrected exclusion does not create a
pristine holdout. Existing observations are development evidence only.

Related team work: Evan's Experiments 11, 12 and 19 studied PAX-assisted
calibration timing/budgets; Experiment 26 studied offline map resolution.
Experiment 32 isolates this dense rolling baseline's refresh cadence at a
fixed 250-row window and matched origins, rather than repeating their protocols.
Changing cadence also changes the set and reuse of calibration labels; no
equal-PAX-measurement-budget or isolated causal age-effect claim is made.
'''
    report31='# Experiment 31 — corrected rolling calibration diagnostics\n\n'
    report31+=f'{len(d31):,} predictions; {len(maps):,} first-80% calibration windows.\n\n'
    report31+=table(summary31,['delta_lambda_nm','n_predictions','mean_angular_error_deg','median_angular_error_deg','p95_angular_error_deg'])+'\n\n'
    report31+='Pooled overall:\n\n'+table(overall31,list(overall31.columns))+'\n\n'
    report31+='Matched per-origin correlations:\n\n'+table(corr,['delta_lambda_nm','error_age_pearson','error_gram_condition_pearson','error_coverage_pearson'])+'\n\n'
    report31+='Age remains weakly positively associated with error. Gram condition associations remain weak; these are descriptive, temporally correlated observations. Condition number refers to X.T @ X, not to the fitted mapping matrix.\n\n'
    report31+='![Per recording](31_per_recording_errors.png)\n\n![Associations](31_diagnostic_associations.png)\n\n'+protocol
    report31+='\n## Validation\n\nSee `../validation.json`: exact prediction-vector agreement with corrected Experiment 32 stride=250, independent angle/least-squares checks, matched origins, safe boundaries and historical comparisons. Only five boundary predictions are removed. The original 6,795 diagnostic windows become 5,440; later windows could not serve earlier origins, so removing them does not change retained predictions.\n'
    new_text(OUT/'experiment31/31_failure_diagnostics_report.md',report31)
    report32='# Experiment 32 — corrected calibration refresh ablation\n\n'
    report32+=table(overall32,['refresh_stride_rows','n_predictions','mean_angular_error_deg','median_angular_error_deg','p95_angular_error_deg'])+'\n\n'
    report32+='Per-recording results:\n\n'+table(summary32,['delta_lambda_nm','refresh_stride_rows','n_predictions','mean_angular_error_deg','p95_angular_error_deg'])+'\n\n'
    ss=overall32.set_index('refresh_stride_rows')
    mean_gain=100*(1-ss.loc[50,'mean_angular_error_deg']/ss.loc[250,'mean_angular_error_deg'])
    tail_gain=100*(1-ss.loc[50,'p95_angular_error_deg']/ss.loc[250,'p95_angular_error_deg'])
    report32+=f'All five recordings show monotonically worse mean and P95 as stride increases. Stride 50 versus 250 reduces pooled mean by {mean_gain:.2f}% and pooled P95 by {tail_gain:.2f}%. These describe four fixed schedules, not a deployment optimum or a Chronos gain. Faster schedules require more matrix fits and different calibration-label use.\n\n'
    report32+='![Per recording](32_per_recording_refresh.png)\n\n![Pooled](32_pooled_refresh.png)\n\n'+protocol
    report32+='\n## Validation\n\nThere are 509,995 predictions per stride and 2,039,980 total. Twenty historical boundary rows are removed. Retained historical angular errors agree within numerical tolerance; corrected stride=250 agrees exactly with all Experiment 31 saved prediction/target/error fields. See `../validation.json`.\n'
    new_text(OUT/'experiment32/32_calibration_refresh_report.md',report32)
    new_text(CODE/'README.md','''# Corrected scripts

Run from the canonical repository root using an environment with NumPy,
Pandas and SciPy:

```powershell
python -B zhaoruoling-results/01_cross_signal_baselines/corrected/31_failure_diagnostics.py --data-dir data
python -B zhaoruoling-results/01_cross_signal_baselines/corrected/32_calibration_refresh_ablation.py --data-dir data
```

The default output directories already contain the reviewed run. Scripts
refuse an existing output directory; supply a new `--output-dir` below
`zhaoruoling-results/` for any authorized rerun. No old outputs are overwritten.

`cleanup_and_validate.py` preserves the one-time complete orchestration source,
including archival, exact script transformations, execution, independent
validation, plots and reports. Its configured canonical/source paths are
explicit; it refuses a dirty tree or existing cleanup destinations and is
not a command to run casually after this cleanup. See the run manifest for
the actual Python environment used. No dependencies were installed or updated.
''')
    new_readme='''# Ruoling Zhao (赵若伶) — cross-signal calibration diagnostics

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
'''
    (BASE/'README.md').write_text(new_readme,encoding='utf-8',newline='\n')
    (PERSONAL/'README.md').write_text('''# Ruoling Zhao (赵若伶) — personal experiments

All contributions in this directory belong to Ruoling Zhao.

- [Experiments 31 and 32](01_cross_signal_baselines/README.md): corrected rolling PAX-calibration diagnostics, code, CSVs, figures, reports, validation and archived originals.
- Experiment 31 is completed as a local Ridge failure diagnostic.
- Experiment 32 is completed as a fixed-window refresh-cadence ablation.
- Adapter-head work remains a future research direction; no adapter implementation or successful TSFM adaptation is claimed here.

These rolling-calibration results are separate from Evan's frozen-calibration
Chronos/drift benchmark and use different information and aggregation protocols.
The historical holdout was previously examined; no pristine final-test claim
is made. Further model work requires a defined information budget and matched
evaluation protocol. No commit or push is part of this cleanup.
''',encoding='utf-8',newline='\n')

    allowed_modified={'zhaoruoling-results/README.md','zhaoruoling-results/01_cross_signal_baselines/README.md'}
    for relative,digest in baseline.items():
        if relative not in allowed_modified:
            assert sha(ROOT/relative)==digest, f'Unexpected existing-file modification: {relative}'
    for p in ROOT.rglob('*'):
        if p.is_file() and '.git' not in p.parts and p.relative_to(ROOT).as_posix() not in baseline:
            assert p.is_relative_to(PERSONAL), f'Unexpected new file outside personal directory: {p}'
    new_json(OUT/'scope_verification.json',{'passed':True,'existing_files_checked':len(baseline),
             'only_modified_existing_files':sorted(allowed_modified),'all_other_existing_files_sha256_unchanged':True,
             'all_created_files_within_zhaoruoling_results':True,'historical_archives_still_verified':True})
    # A reviewable patch includes untracked text sources/reports but excludes
    # bulk CSV/vector artifacts, images, and historical copies; inventory lists all.
    patch=git_read('diff','--','zhaoruoling-results')
    for folder in (CODE,OUT):
        for p in sorted(folder.rglob('*')):
            if p.is_file() and p.suffix in {'.py','.md','.json'}:
                r=subprocess.run([git,'--no-optional-locks','diff','--no-index','--','NUL',str(p.relative_to(ROOT))],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
                assert r.returncode in (0,1)
                patch+=r.stdout
    new_text(OUT/'review.patch',patch)
    inventory=[]
    for p in sorted(PERSONAL.rglob('*')):
        if p.is_file():
            relative=p.relative_to(ROOT).as_posix()
            if relative not in baseline or relative in allowed_modified:
                inventory.append({'path':relative,'change':'modified' if relative in baseline else 'created','bytes':p.stat().st_size,'sha256':sha(p)})
    new_json(OUT/'changed_files.json',inventory)
    print('ALL VALIDATION CHECKS PASSED',json.dumps(validation,indent=2),flush=True)
    print('EXPERIMENT31',summary31.to_string(index=False),flush=True)
    print('EXPERIMENT32',overall32.to_string(index=False),flush=True)
    print('GIT STATUS\n'+git_read('status','--short','--untracked-files=all'),flush=True)


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    run()
