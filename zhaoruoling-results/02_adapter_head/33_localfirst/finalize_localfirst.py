"""Final additive audit/report. Does not launch training, upload or reclaim."""
from pathlib import Path
from dataclasses import asdict
import sys,json,csv,datetime,shutil,hashlib,inspect,textwrap,difflib,ast
from local_store import Config,Guard,Ledger,sha,require,configuration_digest,usage
HERE=Path(__file__).resolve().parent;FULL=HERE.parent/'33_full_benchmark';sys.path.insert(0,str(FULL))
import localfirst_runner as L
import psutil

def dump(path,obj):
 with path.open('x',encoding='utf-8') as f:json.dump(obj,f,indent=2,allow_nan=False)
def write(path,text):
 with path.open('x',encoding='utf-8') as f:f.write(text)
def main():
 cfg=Config.load();guard=Guard(cfg);require(not cfg.allow_training,'Training permission unexpectedly enabled');guard.require_ready()
 baseline=json.loads((HERE.parent/'33_storage_recovery/baseline.json').read_text());copies=json.loads((HERE/'validation/original_copies.json').read_text());require(len(copies)==508,'Wrong copy count')
 for r in copies:
  require(Path(r['source']).stat().st_size==r['bytes'] and sha(r['source'])==r['sha256'],'Original artifact changed')
  require(Path(r['local']).stat().st_size==r['bytes'] and sha(r['local'])==r['sha256'],'Local original copy changed')
 for path,h in baseline['original_source_sha256'].items():require(sha(path)==h,'Historical source changed')
 evidence=json.loads((HERE.parent/'33_storage_recovery/recovery_checksums.json').read_text())
 for n,h in evidence['files'].items():require(sha(HERE.parent/'33_storage_recovery'/n)==h,'Historical recovery evidence changed')
 proof=json.loads((HERE/'validation/live_backup_verification.json').read_text());require(proof['passed'] and proof['verified_canaries']==5 and proof['evictions_performed'] is False,'Missing live independent readback')
 require(sha(proof['independent_archive']['download_path'])==proof['independent_archive']['archive_sha256'],'Independent archive changed')
 replay=json.loads((HERE/'validation/resume_equivalence.json').read_text());require(replay['passed'] and replay['future_rng_roundtrip_passed'] and replay['actual_local_restore_helper_checked'],'Resume failed')
 suites=[json.loads((HERE/'validation'/n).read_text()) for n in ('store_tests.json','extra_tests.json','final_safety_tests.json')];require(all(x['passed'] for x in suites),'Safety suite failed');count=sum(x['count'] for x in suites);require(count==43,'Unexpected test count')
 for n in ('source_gate_tests.json','no_hydration_tests.json'):require(json.loads((HERE/'validation'/n).read_text())['passed'],'Final gate test failed')
 ledger=Ledger(cfg);rows=[dict(r) for r in ledger.db.execute('SELECT * FROM jobs')];ledger.close();require(len(rows)==5 and all(r['state']=='remote-verified' for r in rows),'Live queue verification incomplete')
 for r in rows:require(Path(r['path']).is_file() and Path(r['replica']).is_file() and sha(r['path'])==r['sha']==sha(r['replica']),'Live source/replica missing or changed')
 free={v:shutil.disk_usage(v).free for v in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')};require(min(free.values())>=10_000_000_000,'10 GB guard failed')
 projection={'D_registered_feature_bytes':95_614_230_528,'D_scratch_reserve_bytes':8_000_000_000,'D_other_allowance_bytes':2_000_000_000,'D_expected_remaining_free_bytes':free['LOCAL_ARTIFACT/']-95_614_230_528-8_000_000_000-2_000_000_000,'C_prediction_bytes':11_016_000_000,'C_checkpoint_allowance_bytes':1_863_234_000,'C_backup_plus_readback_cap_bytes':8_000_000_000,'C_other_allowance_bytes':2_000_000_000,'C_expected_remaining_free_bytes':free['LOCAL_ARTIFACT/']-11_016_000_000-1_863_234_000-8_000_000_000-2_000_000_000,'original_copies_already_allocated_bytes':sum(r['bytes'] for r in copies)}
 require(min(projection['D_expected_remaining_free_bytes'],projection['C_expected_remaining_free_bytes'])>=10_000_000_000,'Full retention projection failed')
 workers=[]
 for p in psutil.process_iter(['pid','cmdline']):
  args=p.info['cmdline'] or [];names=[Path(a).name for a in args]
  if p.info['pid']!=__import__('os').getpid() and (any(n in ('run_benchmark.py','resume_20261113.py') for n in names) or ('localfirst_runner.py' in names and '--run' in args)):workers.append(p.info['pid'])
 require(not workers,'Benchmark worker unexpectedly active')
 dependencies=[FULL/'run_benchmark.py',FULL/'resume_20261113.py',FULL/'storage.py',FULL/'storage_config.json',L.B.SMOKE/'33_training_smoke.py',L.B.ROOT/'evanliang-results/configs/frozen_chronos_vs_drift_v1.json']
 for p in HERE.glob('*.py'):ast.parse(p.read_text(encoding='utf-8'))
 source_hashes={p.name:sha(p) for p in sorted(HERE.glob('*.py'))}
 result={'implementation_validation_passed':True,'restart_ready':True,'training_authorized':False,'training_started':False,'allow_training_config':False,'running_benchmark_pids':workers,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'roots':{'D':str(cfg.d_root),'C':str(cfg.c_root),'backup':str(cfg.backup_root)},'source_sha256':source_hashes,'dependency_sha256':{str(p):sha(p) for p in dependencies},'configuration_sha256':configuration_digest(cfg),'original_artifacts_preserved_and_copied':508,'original_artifacts_bytes':sum(r['bytes'] for r in copies),'original_historical_sources_unchanged':True,'historical_recovery_evidence_unchanged':True,'frozen_manifests':guard.manifests(),'completed_candidates_preserved':2,'verified_resume_candidate':'Raw_D50_seed123_lr0.001','verified_checkpoint_update':3900,'next_update':3901,'next_minibatch_row_zero_based':3900,'remaining_registered_candidates_including_partial':88,'remaining_trajectory_updates_from_checkpoint':436100,'checkpoint_validations_preserved':139,'safety_checks_passed':count,'additional_rng_source_and_no_hydration_tests_passed':True,'independently_verified_cloud_canaries':5,'all_sources_replicas_and_readbacks_retained':True,'zero_local_data_readback_used':False,'actual_reclaims':0,'graph_backend_live_tested':False,'free_bytes':free,'projection':projection,'historical_rng_state_saved':False,'historical_rng_limitation':'Historical global RNG state is unrecoverable. Raw continuation consumes no RNG and matches bitwise under different global RNG states. Future RNG snapshots round-trip exactly.','resume_test_seconds':replay['wall_seconds'],'resume_test_end_rss_bytes':replay['rss_bytes'],'isolated_diagnostic_updates':186,'benchmark_updates_executed_this_task':0,'scientific_conclusions':None,'git_staged_committed_pushed':False}
 dump(HERE/'validation/FINAL_VALIDATION.json',result)
 # Keep earlier review diffs and write the exact final diffs separately.
 for name,a,b in [('final_training_loop.patch',textwrap.dedent(inspect.getsource(L.B.Benchmark.train_group)),L.src),('final_evaluation_loop.patch',textwrap.dedent(inspect.getsource(L.B.Benchmark.evaluate_locked)),L.esrc)]:write(HERE/'validation'/name,''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='registered',tofile='localfirst')))
 report=f'''# Experiment 33 split-drive implementation and validation

Status: implementation and validation passed; benchmark training remains disabled pending Ruoling's final approval. No scientific-performance claim is made. Current benchmark workers: zero. No registered candidate was rerun.

## Architecture and paths

D root: `{cfg.d_root}`. Feature artifacts use `features/`; 508 byte-identical copies of preserved artifacts use `originals/`; mutable live logs and bounded computation use `scratch/`; queue and append-only events use `state/queue.sqlite3`.

C root outside OneDrive: `{cfg.c_root}`. Checkpoints, predictions, reports and manifests use `primary/<category>/`. Independent downloads use `readbacks/`.

School OneDrive backup namespace: `{cfg.backup_root}`. This is a replica, never the source of feature/checkpoint reads for training or evaluation. All roots are configurable through config.json and EX33_LOCAL_D_ROOT, EX33_LOCAL_C_ROOT and EX33_LOCALFIRST_BACKUP_ROOT; actual validation is bound to resolved roots and exact storage settings.

The producer closes/fsyncs a temporary local file, checks SHA-256, atomically renames it, and queues a reference in SQLite with synchronous FULL transactions. It never calls OneDrive or waits for a backup. A separate single-consumer uploader stages immutable artifacts independently. Synced-folder copies are only `awaiting-readback`; they are not considered remotely verified. An independent authenticated web/API download must match size and SHA-256 before a remote-verified receipt is written. Queue entries refer to primary files rather than duplicating the whole dataset. The metadata queue has a 20,000-job bound (above the registered workload); replica and readback allocations are bounded.

Cloud connectivity/quota failures stop the affected backup attempt and record a durable warning; local training can continue while local integrity/capacity remains safe. Primary corruption or independent-download hash mismatch writes an integrity-failure marker, preventing subsequent publications. No automatic retry or silent replacement occurs. Process interruptions after local rename or closed replica publication are reconciled from the ledger; incomplete temporaries are retained, never accepted as valid artifacts.

Local primary eviction is disabled. Optional explicit cache reclamation is restricted to already independently verified backup/readback copies, validates ownership and primary retention, and refuses synthetic, missing or unverified proof. It never reads an online-only/partially resident replica to obtain proof. No reclamation was executed during this task. No zero-local-data readback was used.

## Capacity and guards

Current free space: C {free['LOCAL_ARTIFACT/']/1e9:.2f} GB; D {free['LOCAL_ARTIFACT/']/1e9:.2f} GB. The 483.27 MB original-copy allocation is already reflected in current free space.

D future projection reserves 95.61 GB registered float32 features, 8 GB scratch, and 2 GB other allowance, leaving {projection['D_expected_remaining_free_bytes']/1e9:.2f} GB. C reserves 11.02 GB development predictions, 1.86 GB head/optimizer checkpoints, 2 GB other allowance, and 8 GB combined replica/readback working set, leaving {projection['C_expected_remaining_free_bytes']/1e9:.2f} GB. No compression, unverified deletion or cloud availability is assumed to fit the local-retention budget.

Runtime caps: features 97 GB; originals 1 GB; D scratch 8 GB including legacy live logs; C immutable primary 16 GB; hydrated backup replicas 6 GB plus independent readbacks 2 GB. Both drives must retain at least 10 GB plus a small guard margin before allocations/chunks. Original training-loop per-update free-space checks remain active. External disk use can consume the narrow D margin; guards stop safely rather than reduce data, checkpoint frequency, precision or budgets. Initial projections do not reserve space against unrelated applications.

## Validation evidence

- 43 fault/control tests passed across store_tests.json, extra_tests.json and final_safety_tests.json. They cover D/C routing, immutability, path traversal, both drive guards, each storage cap, bounded queue metadata, partial writes, simulated interruption after rename, uploader recovery, independent hash mismatch, source corruption, retention and training-disable gates.
- In a real separate-process simulated outage, primary publication completed in {suites[0]['async_publication_seconds']*1000:.1f} ms while the uploader remained blocked. The producer and both primary files remained usable. This is an implementation timing sample, not benchmark throughput.
- Five real .npy/.pt/.csv/.json canaries passed independently downloaded Northwestern OneDrive web SHA-256 checks. Every source, replica and independent download was retained. Source/replica logical byte totals are only 3,875 bytes; this is not a large-file throughput or full-cloud-quota test.
- Source/configuration binding and two additional no-hydration tests passed. Graph verification is implemented with a school-tenant check but is not authenticated/live-tested. The live-tested verification route is browser download. The verifier is a separate authenticated step; the uploader may pause at its bounded cache until verified cache space is explicitly reclaimed. This does not block the fully retained local primary dataset.
- All 508 original source files and their D copies match recorded hashes; original source scripts, previous recovery evidence, Protocol v3 and all 73 frozen manifests remain unchanged.

## Exact resume and RNG

The actual local restore helper loads the verified D copy of Raw_D50_seed123_lr0.001 update 3900, including all AdamW moments, steps and optimizer groups. Frozen minibatch SHA matches; next update 3901 uses zero-based manifest row 3900. Both completed seed-42 LR candidates, all 139 prior checkpoint validations and the completed development selection are reused. Prior files and incomplete logs are retained.

Replay from 3800 reproduced the saved 3900 head/AdamW state bit for bit. Uninterrupted and disk-restored branches 3901..3943 matched each other and corresponding original losses/gradient records bit for bit. Predictions matched, including the original checkpoint's saved development prediction batch. The rerun executed 186 isolated diagnostic updates in {replay['wall_seconds']:.3f} seconds; end-of-test resident memory was {replay['rss_bytes']/1e6:.2f} MB, not a measured peak. Only fitting labels were consumed by this diagnostic; development inputs/saved predictions were used for parity. Prepared-file hashes are integrity checks, not deployment model selection or predictive evaluation.

Important limitation: the historical checkpoint never saved global Torch/NumPy/Python RNG states, so they cannot be reconstructed. The tested Raw head has only Linear/GELU, a frozen minibatch sequence, deterministic CPU AdamW, no scheduler, no stochastic transforms, no dropout, no accumulation or mixed precision. It consumes no RNG, and deliberately different RNG states yield identical continuation. This supports exact model/optimizer/output trajectory recovery for this specific candidate; it does not claim historical global RNG restoration. New checkpoints add Torch, NumPy and Python RNG snapshots; their safe weights-only serialization/restoration was tested exactly.

Remaining workload from retained checkpoints: 88 unfinished candidates and 436100 effective trajectory updates, including 1100 in the partial candidate. Logged-but-unsaved steps 3901..3943 must be recomputed; update 3944 was interrupted. Recovery overhead and isolated diagnostics are separate from the unchanged 5000-update candidate trajectory.

## Scope and approval boundary

All five arms, deployment splits, seeds, learning rates, frozen Chronos-2 weights, CPU float32 precision, coordinate loss, sampling, training/checkpoint budgets, metrics and development-selection rules remain unchanged. The reviewed loop diffs only add completion skipping, old-score reuse, local paths, restoration, RNG checkpoint metadata and local retention in place of cloud-coupled release. All selections still lock before deployment evaluation. No internal adapters/LoRA are introduced.

The original runner and historical source are untouched. New sources and audit records are under zhaoruoling-results/02_adapter_head/33_localfirst; new prepared-state records are under the personal full-benchmark run. Large local C/D copies and tiny OneDrive replicas use the approved external artifact locations. `config.json` still has `allow_training: false`; `--run` was tested to refuse execution. Restart additionally checks final source/dependency hashes, roots and configuration fingerprint. There is no running benchmark worker or persistent uploader left by validation. No staging, commit or push occurred.

Awaiting final approval. Large-file backup performance, authentication longevity and a full 90-candidate run have not been tested by these implementation checks.
'''
 write(HERE/'REPORT.md',report)
 readme='''# Experiment 33 local-first storage

Read REPORT.md and validation/FINAL_VALIDATION.json first. Training is DISABLED and was not started. Keep the original protocol and manifests untouched.

From the canonical Git repository root, use the existing pinned environment (no new dependencies installed):

```powershell
$py = '.\\zhaoruoling-results\\02_adapter_head\\33_chronos2_feasibility\\.venv\\Scripts\\python.exe'
$lf = '.\\zhaoruoling-results\\02_adapter_head\\33_localfirst'
& $py -B "$lf\\localfirst_runner.py" --help
& $py -B "$lf\\backup_worker.py" status
```

The environment reuses Torch 2.4.1+cpu, NumPy, psutil and the pinned Chronos source/checkpoint already verified by the project. No model downloads are performed.

config.json defines portable default paths. EX33_LOCAL_D_ROOT overrides D feature/original/scratch/state storage. EX33_LOCAL_C_ROOT overrides the local C checkpoint/prediction/report/readback directory outside OneDrive. EX33_LOCALFIRST_BACKUP_ROOT overrides the school sync replica namespace. Changing resolved roots or storage limits invalidates the final gate and requires revalidation. The allow_training permission alone is excluded from the storage fingerprint so it can be enabled after explicit final approval. Do not change it yet.

After authorization, the independent backup-only worker can run separately from the benchmark:

```powershell
# Backup only: no head/backbone training. Stop with Ctrl+C; ledger is durable.
& $py -B "$lf\\backup_worker.py" publish
# To publish at most one queued artifact instead:
& $py -B "$lf\\backup_worker.py" publish --once
```

A synced local replica is awaiting-readback, never remotely verified. Download the exact queued object(s) from authenticated Northwestern OneDrive web into an independent directory. Keep batches within the configured 2 GB readback allowance and check free space first. Acquisition JSON must record method authenticated-onedrive-web-download, cloud_url, download_path and archive_sha256, as demonstrated in validation/browser_acquisition.json.

```powershell
# Template: substitute actual independently downloaded paths; do not rerun
# against the already verified test objects merely to create duplicate proof.
& $py -B "$lf\\backup_worker.py" verify-archive 'DOWNLOADED-ZIP' 'ACQUISITION-JSON'
```

Optional verify-graph JOB DRIVE_ID ITEM_ID uses a short-lived EX33_GRAPH_TOKEN supplied in the process environment. Do not put tokens in files/arguments or extract browser cookies. This route was not live-tested. Current successful proof uses an authenticated browser download.

The explicit reclaim-verified command is opt-in, requires an independent remote-verified receipt and a valid retained primary, and can affect only owned replica/readback caches. Primary eviction is disabled. No reclaim command was executed for validation. Without verified cache reclamation the uploader pauses at its cache cap; the benchmark's complete local dataset remains safe and independent.

Do not restart with the original cloud-coupled runner. The new localfirst_runner.py --run currently refuses because allow_training is false. After final approval, it also requires matching source/dependency hashes, roots, capacity and final validation. A file lock and process check prevent duplicate workers. No automatic retry follows failures.

The validator scripts create unique fixed evidence paths and intentionally refuse overwrites. The original 508-file copy manifest is validation/original_copies.json. Older attempts, reports and results were not overwritten. To rerun validation use a reviewed new test namespace, not deletion of existing evidence. Exact final computation/storage diffs are validation/final_training_loop.patch and final_evaluation_loop.patch. Model settings have not changed.

Runtime backup states: publishing -> local-verified event -> queued -> uploading -> awaiting-readback -> remote-verified. Connectivity/capacity failures produce backup-blocked; integrity failures produce integrity-failed and an integrity stop marker. Queue events and state are in the D state directory. Live logs remain on D even after their immutable C copy is published.
'''
 write(HERE/'README.md',readme)
 # Complete created-file inventory: source/evidence, D copies/state and local C artifacts.
 paths=set()
 for root in (HERE,cfg.d_root,cfg.c_root,cfg.backup_root):
  paths.update(p.resolve() for p in root.rglob('*') if p.is_file())
 inventory=HERE/'validation/created_files.csv'
 with inventory.open('x',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=['path','bytes','scope']);w.writeheader()
  for p in sorted(paths):
   scope='personal_source_and_evidence' if p.is_relative_to(HERE) else 'D_local_original_copy' if p.is_relative_to(cfg.originals) else 'isolated_validation' if 'tests' in p.parts or 'simulated-server' in p.parts else 'OneDrive_replica' if p.is_relative_to(cfg.backup_root) else 'local_artifact_or_queue'
   w.writerow({'path':str(p),'bytes':p.stat().st_size,'scope':scope})
 checks={str(p.relative_to(HERE)):sha(p) for p in HERE.rglob('*') if p.is_file() and p.name!='SHA256.json'}
 dump(HERE/'SHA256.json',{'algorithm':'SHA-256','files':checks,'scope':'Personal implementation, report and validation evidence; queue has its own durable hashes'})
 print(json.dumps({k:v for k,v in result.items() if k not in ('source_sha256','dependency_sha256')},indent=2))
if __name__=='__main__':main()