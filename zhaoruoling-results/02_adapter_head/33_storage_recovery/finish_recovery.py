"""Final read-only preservation audit and additive recovery documentation."""
from pathlib import Path
import sys,json,hashlib,shutil,sqlite3,datetime,os
HERE=Path(__file__).resolve().parent;FULL=HERE.parent/'33_full_benchmark';sys.path.insert(0,str(FULL));sys.path.insert(0,str(HERE.parent/'33_storage_readiness'))
from storage import StorageConfig,StorageGuard,sha_stream,require
from cloud_metadata import inspect_file
from bounded_uploader import Queue

def save(name,obj):
 with (HERE/name).open('x',encoding='utf-8') as f:json.dump(obj,f,indent=2,allow_nan=False)
def write(name,text):
 with (HERE/name).open('x',encoding='utf-8') as f:f.write(text)
def main():
 cfg=StorageConfig.load();guard=StorageGuard(cfg);baseline=json.loads((HERE/'baseline.json').read_text());remote=json.loads((HERE/'remote_verification.json').read_text());resume=json.loads((HERE/'resume_equivalence.json').read_text());tests=json.loads((HERE/'uploader_tests_v2.json').read_text());fod=json.loads((HERE/'files_on_demand.json').read_text())
 original=baseline['original_artifacts'];require(len(original)==508,'Original count')
 for r in original:
  p=Path(r['path']);require(p.stat().st_size==r['bytes'] and sha_stream(p)==r['sha256'],'Original changed: '+str(p))
 for p,h in baseline['original_source_sha256'].items():require(sha_stream(Path(p))==h,'Original source/protocol changed: '+p)
 require(remote['passed'] and remote['original_artifacts_verified']==508 and remote['nested_canaries_verified']==5,'Cloud verification incomplete')
 require(resume['passed'] and tests['passed'] and fod['passed'],'Validation incomplete')
 metadata=[inspect_file(Path(r['path'])) for r in original];require(all(m.get('in_sync_state')==1 and m.get('modified_bytes')==0 for m in metadata),'Original has pending cloud changes')
 free={v:shutil.disk_usage(v).free for v in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')};require(min(free.values())>=10_000_000_000,'Free reserve violation')
 q=Queue(HERE/'.local/live-upload-queue')
 try:
  job=json.loads((HERE/'live_uploader_status.json').read_text())['job'];live=q.get(job);require(live['state']=='remote-verified','Uploader is not remote verified')
 finally:q.close()
 diag_path=Path(os.environ['LOCALAPPDATA'])/'Microsoft/OneDrive/logs/Business1/SyncDiagnostics.log';keys=('BytesToUpload','FilesToUpload','ChangesToSend','numFileUploads','successfulBytesUploadedTotal','numUploadErrorsReported','numHashMismatchErrorsReported')
 counters={}
 for line in diag_path.read_text(errors='replace').splitlines():
  if '=' in line:
   k,v=(x.strip() for x in line.split('=',1))
   if k in keys:counters[k]=int(v)
 require(counters.get('FilesToUpload')==0 and counters.get('BytesToUpload')==0,'Upload queue not drained')
 db=Path(os.environ['LOCALAPPDATA'])/'Microsoft/OneDrive/settings/Business1/SyncEngineDatabase.db';c=sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1',uri=True)
 counts={t:c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('od_ClientFile_Records','od_ClientFolder_Records','od_ClientFilePostponedChange_Records','od_ClientFolderPostponedChange_Records')};c.close()
 diagnostics={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'before':{'indexed_files':0,'indexed_folders':9,'bytes_to_upload_stuck':1360128,'new_run_directories_discovered':False},'after':{'database_counts':counts,'sync_counters':counters,'original_in_sync_files':508,'web_verified_files':514},'recovery_actions':['Actual-writer nested canary reproduced the failure','Graceful OneDrive-only shutdown and direct background launch; client initially remained signing in and later exited','Relaunch via interactive Windows shell; Northwestern client reconnected without account reset, unlink, credential entry or protocol change','Independent authenticated web archive download and per-file SHA-256 comparison'],'root_cause_assessment':'Operational failure: stale/unconnected sync engine did not discover/enqueue nested folders. Normal client relaunch/reconnection restored discovery and upload. The underlying low-level trigger is not established; no evidence of filename/type, local file-lock, quota or training-throughput causation.','not_claimed':'Tray sync status, Cloud Files metadata, ETags or old canary results are not substitutes for independent SHA-256 readback.'}
 save('storage_diagnostics.json',diagnostics)
 completed=json.loads((FULL/'runs'/cfg.run_id/'execution/completed_candidates.json').read_text());require(len(completed)==2,'Completed candidate count changed')
 third='Raw_D50_seed123_lr0.001';rows=__import__('csv').DictReader(cfg.scratch('live_logs/'+third+'.csv').open(newline=''));historical=[r for r in rows if int(r['update'])<=3900]
 plan={'approval_required_before_any_benchmark_resume':True,'protocol_changed':False,'frozen_manifests_regenerated':False,'completed_candidates_to_reuse':[r['candidate'] for r in completed],'resume_candidate':third,'checkpoint_update':3900,'checkpoint_sha256':resume['source_checkpoint_sha256'],'next_update':3901,'next_minibatch_manifest_row_zero_based':3900,'remaining_updates_to_registered_5000':1100,'historical_unsaved_logged_updates':[3901,3943],'interrupted_in_flight_update':3944,'historical_attempt_retained':True,'restored_training_state':['float32 head state','all AdamW first/second moments and step counts','registered optimizer groups/hyperparameters','frozen minibatch origin sequence','deterministic four-thread CPU arithmetic','training mode before every update; zeroed gradients before every update'],'other_state':{'scheduler':None,'gradient_scaler_or_mixed_precision':False,'gradient_accumulation':False,'stochastic_layers_or_augmentations':False,'rng_state':resume['rng_recovery_assessment'],'clipped_updates_through_3900':sum(float(r['gradient_norm_before_clip'])>1 for r in historical),'maximum_gradient_norm_through_3900':max(float(r['gradient_norm_before_clip']) for r in historical)},'effective_update_counter_at_resume':13900,'physical_replay_accounting':'Updates 3901..3943 must be recomputed; track this recovery overhead separately without counting them twice in the registered trajectory or changing the final 5000-update budget. Isolated tests are implementation checks outside the benchmark.','checkpoint_metrics_to_reuse':'Existing 39 checkpoints/predictions/development metric records through 3900; retain all 100 checkpoints for the two completed candidates. Preserve seed-42 completed development selection.','new_artifact_namespace_required':True,'runner_integration_status':'Original run_benchmark.py is deliberately unchanged and has no resume CLI. Do not invoke it to resume: it refuses an existing execution directory. A reviewed resume integration must use the validated restoration path and immutable uploader before actual benchmark execution.','evaluation_labels_authorized':False,'scientific_conclusions':None}
 save('resume_plan.json',plan)
 integrity={'passed':True,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'original_artifacts_count':508,'original_artifacts_bytes':sum(r['bytes'] for r in original),'all_original_local_sha256_unchanged':True,'all_original_remote_sha256_match':True,'all_original_source_hashes_unchanged':True,'protocol_unchanged':True,'frozen_manifests':guard.verify_manifests(),'completed_candidates_reused_without_rerun':2,'resume_equivalence_passed':True,'uploader_control_tests_passed':tests['count'],'uploader_live_job_state':live['state'],'live_cloud_backend_tested':'OneDrive sync publication plus independent authenticated browser archive download','Graph_backend_live_tested':False,'free_bytes':free,'original_local_copies_released':False,'benchmark_restarted':False,'git_staged_committed_or_pushed':False}
 save('final_integrity.json',integrity)
 report=f'''# Experiment 33 storage recovery and resume-equivalence report

Storage verification and the isolated resume-equivalence test passed. The benchmark remains stopped. This is implementation and integrity evidence, not a predictive-performance result.

## Storage recovery

The unchanged ArtifactStore reproduced the nested-directory failure for .npy, .pt, .csv and .json canaries across all five categories. Before recovery OneDrive indexed zero files and nine original folders; it did not discover the run directories. A normal client-only restart first remained at not connected/signing in and later exited. Relaunch through the interactive Windows shell reconnected Northwestern OneDrive; no reset, unlink, ACL change, credentials, or training restart was used.

The restored client indexed 514 files and 42 folders. Final upload queues: zero files, zero bytes, zero changes. This isolates the operational problem to the stalled/disconnected client session. Its exact internal trigger is unresolved. There is no evidence that training outran upload bandwidth.

Authenticated OneDrive web downloaded `Experiment-33.zip` outside the sync tree. Streaming SHA-256 comparison passed for every one of the 508 preserved original files (483,266,511 bytes), five nested canaries, and the uploader bundle: 514 files total. See remote_verification.json and browser_acquisition.json. The original 508 files were not evicted, moved, overwritten or deleted. A new tiny canary alone was dehydrated after remote verification, then rehydrated with an identical SHA-256.

The separate bounded uploader has explicit local-verified, uploading and remote-verified states; a single-writer lock; 1 GB pending queue cap; 512 MB default shard cap; combined 8 GB scratch/recovery and 60 GB artifact residency caps; and 10 GB reserves on both drives. It retains all copies and fails closed on missing readback, mismatched hashes, mutation, network error or capacity failure. All {tests['count']} control tests passed. A real bundle traversed all states and reached remote-verified after independent web download. Graph upload-session transport is implemented but not authenticated/live-tested. It is not claimed ready for unattended execution.

## Resume preparation

The two completed Raw/D50/seed-42 candidates are preserved. No candidate was rerun. The third candidate is recoverable from its validated update-3900 checkpoint, including full head and AdamW state. Isolated replay 3801..3900 reproduced the saved head and optimizer bit for bit. Uninterrupted and disk-restored branches 3901..3943 matched each other and all corresponding original loss/gradient records exactly. Predictions also matched bit for bit, including the original checkpoint's first development batch.

Historical RNG states were not saved. Raw uses only Linear/GELU, frozen minibatches and deterministic AdamW. The tested update path consumes no Torch/NumPy/Python RNG; deliberately different global RNG states yielded identical continuation. This conclusion is specific to this Raw candidate and is not permission to assume arbitrary stochastic models can resume without RNG capture. No scheduler, AMP/scaler, gradient accumulation, stochastic input transforms, or dropout is present.

Isolated replay: {resume['wall_seconds']:.3f} seconds for 186 diagnostic optimizer updates; end-of-test resident memory {resume['rss_bytes']/1e6:.2f} MB (not a measured peak). Only fitting labels were read; development inputs/preserved predictions were used for parity; deployment labels were never read. These tests create no scientific rankings or selection claims.

Actual resumption must begin at update 3901, frozen minibatch row 3900, run 1100 updates to reach the unchanged 5000-update target, and retain the original incomplete attempt. Log replay overhead separately. See resume_plan.json. Original runner/source remains unchanged: it has no resume CLI. Resume integration and unattended uploader orchestration remain to be reviewed before any benchmark restart.

## Preservation and current boundary

All 508 local hashes and their cloud hashes pass; original source hashes, Protocol v3, and all 73 frozen manifests remain unchanged. At final verification C: had {free['LOCAL_ARTIFACT/']/1e9:.2f} GB and D: {free['LOCAL_ARTIFACT/']/1e9:.2f} GB free. All new repository work is under this personal recovery directory. No staging, commit, push or benchmark restart was performed. Test canaries, the web download, and isolated copies are retained for audit.

Awaiting Ruoling's review before any further benchmark execution.
'''
 write('REPORT.md',report)
 readme='''# Experiment 33 recovery tools

Run commands from the canonical Git repository root in PowerShell. No new packages are needed; use the existing pinned feasibility environment. These tools do not start the benchmark. Existing protocol, 73 manifests, original scripts and results remain untouched.

```powershell
$py = '.\\zhaoruoling-results\\02_adapter_head\\33_chronos2_feasibility\\.venv\\Scripts\\python.exe'
$recovery = '.\\zhaoruoling-results\\02_adapter_head\\33_storage_recovery'
& $py -B "$recovery\\bounded_uploader.py" --help
& $py -B "$recovery\\bounded_uploader.py" --queue "$recovery\\.local\\live-upload-queue" status
```

The demonstrated job is remote-verified. `live_uploader_status.json` records its earlier pre-readback state, intentionally preserved; use remote_verification.json and the queue status for the final state.

The approved artifact/scratch roots are loaded from the unchanged storage_config.json and EX33_ARTIFACT_ROOT / EX33_SCRATCH_ROOT overrides. The queue must stay inside this personal recovery directory. Files are immutable after enqueue; no command deletes sources or releases caches. When retained copies exhaust the cap the queue stops, rather than silently removing data. This retention policy requires an approved reclamation plan before long unattended execution.

For a new closed immutable bundle, enqueue first. Publication and verification are separate commands; at most one unverified upload is active. The original 508 artifacts are never modified by this queue.

```powershell
# Substitute an existing NEW closed bundle under the recovery directory.
$job = & $py -B "$recovery\\bounded_uploader.py" enqueue "$recovery\\.local\\NEW-BUNDLE.zip"
& $py -B "$recovery\\bounded_uploader.py" publish $job --backend sync
# Download the exact cloud object via authenticated Northwestern OneDrive web.
# Record its cloud URL, exact local_publish_path, download_path and method
# 'authenticated-onedrive-web-download' in an acquisition JSON like browser_acquisition.json.
# An independently downloaded parent ZIP may be verified/streamed by verify_web_archive.py;
# extraction of a single member must retain its parent-archive provenance.
& $py -B "$recovery\\bounded_uploader.py" verify $job --backend browser --download 'PATH-TO-INDEPENDENT-DOWNLOAD' --evidence 'PATH-TO-ACQUISITION-JSON'
```

Those placeholders are templates, not instructions to rerun or overwrite the completed canary/replay tests. Recovery programs create fixed evidence paths exclusively and refuse to overwrite prior evidence. To repeat them, first create a reviewed new attempt directory/namespace; do not delete the previous evidence.

Optional Graph transport uses an explicitly supplied, short-lived EX33_GRAPH_TOKEN environment value with school-account Files.ReadWrite permission plus --drive-id and --parent-id. Never put tokens in files/CLI arguments or extract browser cookies. This backend is implemented but was not live-tested. Graph readback downloads actual bytes and computes SHA-256; it does not treat ETag/QuickXor metadata as a SHA-256 guarantee.

Files: baseline.json preserves the source receipts; remote_verification.json records every cloud file hash; files_on_demand.json tests only a new canary after remote proof; resume_equivalence.json records the isolated bitwise tests; resume_plan.json specifies the recovery state without authorizing execution; uploader_tests*.json distinguish synthetic fault tests from the real live queue proof. The original benchmark runner has no resume CLI and must not be launched as a workaround.

Large scratch/downloads are local-only audit copies. All test artifacts are retained. Full benchmark restart, runner integration, staging, commit and push require a subsequent authorized step.
'''
 write('README.md',readme)
 checksums={p.name:sha_stream(p) for p in sorted(HERE.iterdir()) if p.is_file() and p.name!='recovery_checksums.json'}
 save('recovery_checksums.json',{'algorithm':'SHA-256','files':checksums,'scope':'All top-level recovery source/report/evidence files at final audit; local mutable queue has separate append-only events and receipts'})
 print(json.dumps(integrity,indent=2))
if __name__=='__main__':main()