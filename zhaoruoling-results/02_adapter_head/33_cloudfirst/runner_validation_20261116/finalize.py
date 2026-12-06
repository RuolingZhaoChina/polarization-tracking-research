from pathlib import Path
import sys,json,shutil,time,subprocess
HERE=Path(__file__).resolve().parent;CF=HERE.parent
sys.path.insert(0,str(CF));sys.path.insert(0,str(CF.parent/'33_full_benchmark'));sys.path.insert(0,str(CF.parent/'33_storage_readiness'))
from runtime import RunnerStore,require,sha
from storage import StorageConfig,StorageGuard
from cloud_metadata import inspect_file
import psutil

def load(name):return json.loads((HERE/name).read_text(encoding='utf-8-sig'))
def dump(name,data):
 with (HERE/name).open('x',encoding='utf-8') as f:json.dump(data,f,indent=2,allow_nan=False)

store=RunnerStore()
try:
 required=('writer_receipts.json','cloud_roundtrip.json','async_integration.json','runner_recovery.json','actual_runner_preflight.json','actual_backup_queue_binding.json','runner_cache_pressure.json','runtime_safety_guards.json','preservation_and_capacity.json','final_cloud_verification.json','post_eviction_cloud_restore.json')
 suites={name:load(name) for name in required}
 require(all(r['passed'] for r in suites.values()),'A required suite failed')
 expected=load('round2_expected.json');cloud=suites['final_cloud_verification.json']
 require(len(expected)==cloud['objects'],'Final cloud object count differs')
 require({r['catalog_id'] for r in expected}=={r['catalog_id'] for r in cloud['proofs']},'Final cloud coverage differs')
 jobs=store.ledger.db.execute('SELECT * FROM jobs').fetchall()
 require(len(jobs)==len(expected) and all(r['state']=='remote-verified' for r in jobs),'Pending/failed validation backups remain')
 for row in jobs:
  p=Path(row['path'])
  if p.exists():require(sha(p)==row['sha'],'Current local runner artifact corrupted')
  else:
   match=next(r for r in expected if r['job']==row['id']);obj=store.catalog.get(match['catalog_id'])
   require(obj['state']=='REMOTE_ONLY' and obj['proof'],'Unverified missing artifact')
 records=load('writer_receipts.json')['records'];replicas=[]
 for r in records:
  if r['role']=='feature':
   meta=inspect_file(store.catalog.cfg.replica/r['catalog_id']/Path(r['path']).name)
   require(meta.get('on_disk_bytes')==0 and meta['allocated_bytes']==0,'Feature replica rehydrated unexpectedly')
   replicas.append({'family':r['family'],'metadata':meta})
 require(store.catalog.db.execute('SELECT count(*) FROM readers').fetchone()[0]==0,'Leaked reader lease')
 # Final preservation check after all cloud operations, not merely before them.
 original=json.loads((CF.parent/'33_storage_recovery/baseline.json').read_text())
 require(len(original['original_artifacts'])==508 and all(sha(r['path'])==r['sha256'] for r in original['original_artifacts']),'Original artifacts changed during validation')
 copies=json.loads((CF.parent/'33_localfirst/validation/original_copies.json').read_text())
 require(all(sha(r['local'])==r['sha256'] for r in copies),'Original local copies changed')
 for path,digest in original['original_source_sha256'].items():require(sha(path)==digest,'Historical source changed')
 cfg=StorageConfig.load();frozen=StorageGuard(cfg).verify_manifests()
 require(frozen==suites['preservation_and_capacity.json']['frozen_manifests'],'Frozen manifests changed')
 progress=CF.parent/'33_full_benchmark/runs/2026-11-07_v1/execution/progress.json'
 require(sha(progress)==suites['preservation_and_capacity.json']['original_progress_sha256'],'Preserved benchmark progress changed')
 for name in ('33_cloudfirst','33_localfirst'):
  old=json.loads((CF.parent/name/'SHA256.json').read_text())
  require(all(sha(CF.parent/name/p)==h for p,h in old['files'].items()),'Historical evidence changed')
 running=[]
 for p in psutil.process_iter(['pid','name','cmdline']):
  try:
   args=p.info['cmdline'] or [];name=(p.info['name'] or '').lower()
   if name.startswith('python') and any(Path(a).name in ('run_benchmark.py','localfirst_runner.py','resume_20261113.py','runner_binding.py') for a in args):running.append(p.pid)
  except (psutil.NoSuchProcess,psutil.AccessDenied):pass
 require(not running,'Unexpected benchmark worker exists')
 store.catalog.guard.check();free={d:shutil.disk_usage(d+':/').free for d in ('C','D')};require(min(free.values())>=10_000_000_000,'Drive floor failed')
 cached=subprocess.check_output(['git','diff','--cached','--stat'],text=True);require(not cached.strip(),'Unexpected staged files')
 status=subprocess.check_output(['git','status','--short'],text=True)
 require(all(line[3:].startswith('zhaoruoling-results/') for line in status.splitlines() if line),'Working-tree change outside personal directory')
 checklist=[{'check':name,'status':'PASS'} for name in ('Four fresh feature families uploaded, independently downloaded and SHA-256 verified','Four feature-family synced replicas safely released; local caches restored and re-evicted with leases','Actual benchmark writer methods and concurrent independent backup handoff','Interrupted actual-file transfer resumed from retained verified prefix','Actual runner update-3900 head, AdamW and log restoration; frozen next minibatch verified','Native evaluation recovery across 45 synthetic cases / all five recordings','Training and premature real evaluation gates remain closed','Verified-only C prediction cache pressure handling and restoration','Both local drive floors and queue admission guards','508 originals, 508 preserved copies, 73 manifests, Protocol v3 and completed candidates unchanged','Final independent cloud verification covers every new validation-runner artifact','Git index untouched; no stage, commit or push')]
 result={'overall_status':'PASS','all_required_checks_passed':True,'storage_ready':True,'training_enabled':False,'training_started':False,'requires_final_user_resume_approval':True,'benchmark_worker_pids':running,'completed_candidates_preserved':2,'resume_candidate':'Raw_D50_seed123_lr0.001','resume_update':3900,'remaining_candidates':88,'remaining_registered_trajectory_updates':436100,'registered_training_method_unchanged':True,'real_deployment_labels_accessed':False,'optimizer_steps_during_this_validation':0,'new_cloud_verified_runner_artifacts':len(expected),'feature_families':replicas,'free_bytes':free,'frozen_manifests':frozen,'checklist':checklist,'scientific_results':None,'limitations':['Four actual-size 75,497,600-byte synthetic shards, one per family; full-family extraction was not executed. Full-family sizes were calculated from frozen manifests.','45 synthetic evaluation cases test recovery and metric plumbing, not predictive quality.','Historical update-3900 checkpoint has no saved RNG snapshot; original bitwise replay proof establishes deterministic Raw recovery. New RNG serialization was separately tested.','Cloud verification uses authenticated web downloads without Graph authorization. Authentication/OneDrive availability must continue to be monitored; a failed or delayed verification causes safe backpressure/stopping.','Prior failed attempts are retained: bounded exclusive-handle timeout, one-recording fixture rejected by unchanged metrics, and OneDrive bulk-folder ZIP WebException. The failed ZIP was rejected; all 291 object proofs passed using valid complete members/prior downloads plus 88 exact per-file retries. Four large shards were also freshly downloaded and restored after eviction. Use bounded per-object web transfers, not bulk folder ZIPs, for runtime verification.']}
 dump('FINAL_VALIDATION.json',result)
 cap=suites['preservation_and_capacity.json']
 lines=['# Experiment 33: final fixed-architecture storage validation','', '**PASS — storage validation complete. Training is disabled pending final user approval.**','', '| Required check | Result |','|---|---|']
 lines += ['| '+r['check']+' | PASS |' for r in checklist]
 lines += ['',f"Independently cloud-verified validation-runner artifacts: **{len(expected)}**. This includes all four separately published feature-family objects, the protected checkpoint copy, synthetic native evaluation outputs, concurrent writer/uploader canaries and the interrupted-transfer canary.",'',f"Current free storage: C **{free['C']/1e9:.2f} GB**; D **{free['D']/1e9:.2f} GB**. Both guards enforce a 10 GB floor with a small margin. Managed caps remain D 30 GB and C 8 GB (38 GB combined); C includes its 2 GB verification reservation, and the unverified queue remains capped at 4 GB / 20,000 catalog entries. These are joint admission ceilings, not simultaneously available independent allocations.",'',f"Largest full feature family from frozen row counts: **{max(x['bytes'] for x in cap['full_family_sizes'].values())/1e9:.3f} GB**. Its size plus existing D validation cache is {cap['largest_family_plus_existing_D_validation_bytes']/1e9:.3f} GB, below the 30 GB D cap. Only one family is resident at a time. Retained historical files and browser acquisition archives are separately identified provenance overhead; no 110 GB all-family cache was created.",'','## Runtime bindings and recovery','', 'RunnerStore uses the existing benchmark LocalStore immutable bytes/json/numpy/file methods and a separate durable backup queue. The independent uploader publishes only closed, hash-checked replicas. A shared short admission lock prevents observing a queued file before its catalog link is committed. Interrupted closed-stage copies retain and verify their prefix before append recovery. Publication or sync metadata never count as remote verification. Independently acquired browser bytes must match SHA-256 before release.','', 'The actual preserved runner was constructed in prepare-only mode with the new store. Its training and restore method objects remain identical to the validated implementation. All 536 preflight checks passed; real PAX supervision reads remained empty. Its real incomplete-candidate evaluation barrier and disabled execute gate were explicitly tested. The actual restore method loaded update 3900, exactly matched head and AdamW state, preserved all 3900 log rows and identified the frozen next minibatch.','', 'The native evaluation method, with only its feature-store binding substituted, completed 45 isolated synthetic selected cases across five synthetic recordings. All four family caches began cold, restored from independent downloads, passed native H/Q reads and safely returned to remote-only state after closing leases. Every family subsequently passed a new direct cloud download after both its local primary and synced replica were evicted: all four restored byte-for-byte with valid shape and finite values, then were safely evicted again. Retained old verification downloads were not used for that fresh recovery test. Protected checkpoints remained local. C admission pressure automatically evicted only a verified prediction and restoration matched its hash.','', '## Limits and retained failed attempts','']
 lines += ['- '+x for x in result['limitations']]
 lines += ['','The test fixtures and synthetic selection-lock counters are not the benchmark state. The real benchmark remains stopped with two completed candidates and the third protected checkpoint at update 3900. No scientific comparisons were run.','', 'The readback acquisition files and independent hashes are in cloud_roundtrip.json and final_cloud_verification.json. Detailed checks are in runner_recovery.json, async_integration.json, actual_runner_preflight.json, runtime_safety_guards.json, runner_cache_pressure.json and preservation_and_capacity.json. Failed attempts remain in release_timeout_attempt1.json, evaluation_fixture_attempt1.json and final_cloud_attempt1_failure.json; their outputs were not overwritten. The latter preserves OneDrive correlation ID a158bafd-ca72-4707-b585-593b66c993f3 and its incomplete archive. Bounded retries are recorded in bounded_web_retry_verification.json; fresh four-family post-eviction recovery is in post_eviction_cloud_restore.json.','', 'No original artifact, frozen manifest, protocol, contributor file or staged Git entry changed. No commit or push was made.','', '**Next action requires approval:** enable and resume Raw_D50_seed123_lr0.001 from update 3900, reuse both completed candidates, and continue the remaining 88 candidates under unchanged Protocol v3. No benchmark worker is currently running.','']
 with (HERE/'REPORT.md').open('x',encoding='utf-8') as f:f.write('\n'.join(lines))
 source={p.name:sha(p) for p in HERE.glob('*.py')};dump('source_manifest.json',{'source_sha256':source,'registered_sources':suites['actual_runner_preflight.json']['source_sha256']})
 evidence={str(p.relative_to(HERE)):sha(p) for p in HERE.rglob('*') if p.is_file() and p.name!='SHA256_FINAL.json'}
 dump('SHA256_FINAL.json',{'algorithm':'SHA-256','files':evidence});require(all(sha(HERE/p)==h for p,h in evidence.items()),'Evidence manifest verification failed')
 print(json.dumps({'status':'PASS','cloud_verified_artifacts':len(expected),'free_bytes':free,'remaining_candidates':88,'resume_update':3900,'training_enabled':False,'evidence_files_verified':len(evidence)},indent=2))
finally:store.close()
