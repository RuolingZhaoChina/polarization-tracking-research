"""Final storage-validation audit/report; never starts training or evicts data."""
from pathlib import Path
import sys,json,csv,ast,time,re,ctypes
import psutil
from cache import Config,Catalog,Guard,require,sha,usage
HERE=Path(__file__).resolve().parent

def dump(p,x):
 with p.open('x',encoding='utf-8') as f:json.dump(x,f,indent=2,allow_nan=False)
def write(p,x):
 with p.open('x',encoding='utf-8') as f:f.write(x)
def main():
 c=Config.load();g=Guard(c);g.check();cat=Catalog(c);records=json.loads((HERE/'validation/objects.json').read_text(encoding='utf-8'));first=json.loads((HERE/'validation/first_cloud_readback.json').read_text(encoding='utf-8'));restore=json.loads((HERE/'validation/restoration_test.json').read_text(encoding='utf-8'));evict=json.loads((HERE/'validation/eviction_test.json').read_text(encoding='utf-8'));require(first['passed'] and restore['passed'] and evict['passed'],'Core live data test failed')
 for r in records:
  require(Path(r['path']).is_file() and sha(r['path'])==r['sha256'],'Current cache bytes changed');cat.pin(r['id'],True)
 require(sha(first['archive']['download_path'])==first['archive']['archive_sha256'],'First independent archive changed');require(sha(restore['acquisition']['download_path'])==restore['acquisition']['archive_sha256'],'Restoration archive changed')
 # Historical artifacts, copies, source files and protocol remain protected.
 baseline=json.loads((HERE.parent/'33_storage_recovery/baseline.json').read_text(encoding='utf-8'));copies=json.loads((HERE.parent/'33_localfirst/validation/original_copies.json').read_text(encoding='utf-8'))
 for r in baseline['original_artifacts']:require(sha(r['path'])==r['sha256'],'Original artifact changed')
 for r in copies:require(sha(r['local'])==r['sha256'],'Historical local copy changed')
 for p,h in baseline['original_source_sha256'].items():require(sha(p)==h,'Original source/protocol changed')
 previous=json.loads((HERE.parent/'33_localfirst/SHA256.json').read_text(encoding='utf-8'))
 for p,h in previous['files'].items():require(sha(HERE.parent/'33_localfirst'/p)==h,'Previous validated implementation/evidence changed')
 sys.path.insert(0,str(HERE.parent/'33_full_benchmark'));from storage import StorageConfig,StorageGuard
 frozen=StorageGuard(StorageConfig.load()).verify_manifests()
 from cloud_metadata import inspect_file
 replicas=[{'id':r['id'],'metadata':inspect_file(Path(r['replica']))} for r in records]
 suites={n:json.loads((HERE/'validation'/n).read_text(encoding='utf-8')) for n in ('fault_tests_final.json','reader_checkpoint_tests.json','reservation_tests_final.json','verification_headroom_tests.json','mmap_reader_test.json','concurrency_checkpoint_policy_tests.json')}
 require(all(x['passed'] for x in suites.values()),'A local policy/fault suite failed')
 failures={n:json.loads((HERE/'validation'/n).read_text(encoding='utf-8')) for n in ('replica_pin_release_timeout.json','explicit_replica_dehydration_failure.json','shell_replica_release.json')}
 require(failures['shell_replica_release.json']['passed'] is False,'Review newer replica release evidence before finalizing')
 quota=json.loads((HERE/'validation/cloud_quota.json').read_text(encoding='utf-8'));text=' '.join(quota['labels']);match=re.search(r'([0-9.]+) GB 可用',text);require(match is not None,'Cloud quota label missing');cloud_gb=float(match.group(1));require(cloud_gb>121,'Insufficient reported remote quota')
 workers=[]
 for p in psutil.process_iter(['pid','cmdline']):
  args=p.info['cmdline'] or [];names=[Path(a).name for a in args]
  if p.info['pid']!=__import__('os').getpid() and (any(n in ('run_benchmark.py','resume_20261113.py') for n in names) or ('localfirst_runner.py' in names and '--run' in args)):workers.append(p.info['pid'])
 require(not workers,'Benchmark worker unexpectedly running')
 import shutil
 free={p:shutil.disk_usage(p).free for p in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')};require(min(free.values())>=10_000_000_000,'Free-space floor failed')
 measured={'D_validation_bytes':usage(c.d),'C_validation_work_bytes':usage(c.c),'C_resident_replica_bytes':sum(x['metadata']['allocated_bytes'] for x in replicas),'independent_browser_archive_bytes':sum(Path(p).stat().st_size for p in {first['archive']['download_path'],restore['acquisition']['download_path']})}
 measured['total_validation_bytes']=sum(measured.values());require(measured['total_validation_bytes']<c.d_cap+c.c_cap,'Validation footprint exceeded combined budget')
 for p in HERE.glob('*.py'):ast.parse(p.read_text(encoding='utf-8'))
 buf=ctypes.create_unicode_buffer(2048);ctypes.windll.kernel32.FormatMessageW(0x1200,None,362,0x0409,buf,2048,None)
 result={'overall_status':'PARTIAL_PASS_NOT_READY_FOR_88_CANDIDATES','can_certify_remaining_88':False,'training_restart_allowed':False,'training_started':False,'running_benchmark_pids':workers,'large_feature_shards':3,'shard_bytes':75497600,'shape':[4096,2,3,768],'dtype':'float32','live_cloud_upload_route':'Windows OneDrive sync of closed staged replicas','independent_web_download_and_sha256_passed':True,'cloud_objects_verified':4,'fresh_cloud_restore_passed':True,'one_verified_synthetic_cache_evicted_then_restored':True,'open_reader_and_numpy_mmap_protection_passed':True,'protected_update3900_recovered_bitwise':True,'protected_checkpoint_never_evicted':True,'historical_rng_state_available':False,'resumable_transfer_fault_backend':'Protocol-accurate local simulation with actual-size bytes; not live Graph','live_Graph_auth_and_test':'Not configured; user explicitly elected web transfers and local fault testing','local_fault_suite_checks':{n:x.get('count','additional policy checks') for n,x in suites.items()},'cache_caps':{'D':c.d_cap,'C':c.c_cap,'combined':c.d_cap+c.c_cap,'C_verification_reserve':c.verification_reserve,'unverified_queue':c.pending_cap,'queue_jobs':c.jobs_cap},'cross_process_space_reservations_passed':True,'free_bytes':free,'measured_validation_footprint':measured,'cloud_quota_GB_reported_available':cloud_gb,'cloud_quota_sufficient':True,'replica_release_blocker':{'HRESULT':'0x8007016A','win32_error':362,'os_english_message':buf.value.strip(),'pin_attribute_release_timed_out':True,'standard_shell_free_up_space_also_failed':True,'full_resident_replica_still_counted':True},'direct_web_upload_alternative':'Attempted, but exact file-picker acknowledgement was not confirmed. No passed direct-web-upload claim.','original_artifacts_preserved':508,'historical_local_copies_preserved':508,'frozen_manifests':frozen,'protocol_and_training_settings_changed':False,'remaining_candidates':88,'remaining_trajectory_updates_from_checkpoint':436100,'scientific_conclusions':None,'next_required_validation':['Fix verified-replica cache reclamation and demonstrate actual allocated bytes reaching zero without provider readback, OR validate a cold archive excluded from desktop sync with direct browser uploads','Revalidate the complete C-side budget across multiple family turnovers','Integrate catalog readers/pins and phase-boundary cache restoration with the registered runner before an end-to-end readiness claim'],'stage_commit_push_performed':False}
 dump(HERE/'validation/FINAL_VALIDATION.json',result)
 # Durable audit snapshot contains no upload-session URL or bearer token.
 dump(HERE/'validation/catalog_snapshot.json',{'objects':[dict(x) for x in cat.db.execute('SELECT * FROM objects')],'readers':[dict(x) for x in cat.db.execute('SELECT * FROM readers')],'events':[dict(x) for x in cat.db.execute('SELECT * FROM events')]});cat.close()
 report=f'''# Experiment 33 cloud-first storage validation

Overall: PARTIAL PASS. Do not restart training. I cannot yet certify safe operation of the remaining 88 candidates within the 35–40 GB budget.

## Passed live storage tests

Three synthetic feature shards were created with the registered cache format: 4096 rows × 2 tokens × 3 channels × 768 float32 values, exactly 75,497,600 serialized bytes each. No model was trained or invoked to generate them. The total feature payload was 226,492,800 bytes. Closed copies were staged outside the sync tree and atomically published to the isolated Northwestern OneDrive validation namespace.

All three shards plus a copy of the protected update-3900 checkpoint were independently downloaded through authenticated OneDrive web. Every full-file SHA-256 matched its local source. Acquisition records include the tenant URL, archive path/hash and member path. Sync icons, placeholder state, ETags and metadata hashes were not treated as SHA proof.

Only after that independent proof, synthetic_00.npy was unpinned from the application cache and deleted from its owned D cache directory. An open-reader lease and an active pin each correctly blocked eviction beforehand. Exactly 75,497,600 local cache bytes were released. A simulated lost metadata acknowledgement was reconciled to REMOTE_ONLY without claiming the file still existed. A second, fresh cloud download restored the shard atomically; SHA-256, shape, dtype and finiteness matched. Real NumPy mmap leases also blocked eviction while open.

The protected checkpoint was never evicted. Its independently downloaded bytes were recovered into a new local path and loaded with weights_only=True. Head tensors, AdamW state and all saved metadata matched bit for bit, and the saved update and optimizer steps were 3900. Frozen minibatch SHA matched; the next manifest row remains zero-based 3900. Historical RNG snapshots do not exist and cannot be reconstructed. The previously approved Raw replay evidence remains intact and demonstrates RNG non-consumption/independence; future snapshot round-trip evidence remains valid. No optimizer updates were executed in this storage phase.

## Local fault, concurrency and guard validation

The final transfer/guard suite passed 24 checks using actual-size bytes and protocol-accurate simulated upload-session responses. It covers durable resume after acknowledged interruption, lost response after server acceptance, outage, authentication failure, expiry requiring explicit replacement, encrypted session-URL persistence, protected checkpoints, both 10 GB floors, cache caps and queue limits. These are local simulation results, not live Graph resumption. Per user direction, no Graph authentication or unrelated model endpoint was used.

Reader/checkpoint tests passed 12 checks. Space-reservation tests passed six cross-process checks, including dead-owner reconciliation using PID plus process creation time. Four verification-headroom checks passed. Atomic two-producer admission admitted exactly one 2-byte object under a 3-byte pending limit. C-side checkpoints default to pinned/protected. NumPy mmap lease protection passed on an actual cloud-verified shard.

Concurrency validation initially exposed mixed exception classes and non-waiting metadata lock acquisition. The queue limit was never exceeded. Shared exception handling and bounded lock waiting were corrected and retested in fresh namespaces; earlier failure evidence was preserved.

Managed budgets are D cache 30 GB and C work/staging/readback 8 GB, with 2 GB on C reserved for independent verification so upload staging cannot consume the entire budget. Unverified queue payload is bounded at 4 GB and metadata at 20,000 objects. Managed writes check both drives and use cross-process reservations. Protected head checkpoints are retained locally; one feature family at a time (largest 25.03 GB) fits the D cap. External application writes remain outside this program's control and require live free-space monitoring.

The retained validation footprint is approximately {measured['total_validation_bytes']/1e9:.2f} GB, not a measured peak. Current free space: C {free['LOCAL_ARTIFACT/']/1e9:.2f} GB, D {free['LOCAL_ARTIFACT/']/1e9:.2f} GB. Authenticated school storage metrics reported {cloud_gb:.2f} GB available of 1024 GB, comfortably above the approximately 110.49 GB full-artifact estimate plus reserve. No full 25 GB family or entire 110 GB archive was allocated for validation.

## Failed readiness-critical test

C-side hydrated replica reclamation did not pass. Setting the verified replica's unpinned attribute did not reduce its allocation within 60 seconds. Explicit CfDehydratePlaceholder with an exclusive Cloud Files handle returned 0x8007016A: {buf.value.strip()}. The standard OneDrive shell Free up space action also left the 75,497,600 logical / 75,501,568 allocated bytes resident. OneDrive processes were present; their presence is not proof that the provider can service dehydration. The underlying provider/registration/session cause is unresolved.

All of these attempts occurred AFTER independent remote SHA proof, with a verified local primary retained. No cloud object or protected checkpoint was deleted. No zero-local-data provider readback was used. The C guard continues counting the full resident allocation. Resident-space counters were not reduced merely because pin attributes changed.

A direct web-upload alternative was explored, but exact native file-picker acknowledgement was not confirmed; it is not counted as a passed upload route. The successful live upload route was the OneDrive sync client; the verification and fresh restoration route was authenticated browser download. Browser operators can verify data integrity, but an unattended verifier was not demonstrated.

Because the synced replicas cannot yet be reclaimed reliably, a full multi-family run could exhaust the C work budget and pause. Safe stopping is implemented, but it is not a demonstration that all 88 candidates can finish within the requested local footprint. The new cache remains a storage-validation prototype; lease/pin/family-turnover hooks have not been validated end to end in the training runner.

## Preservation and next steps

All 508 original artifact hashes and their 508 prior D copies were rechecked. Historical scripts, the prior local-first implementation/evidence, Protocol v3 and all 73 frozen manifests remain unchanged. Both completed candidates and protected update-3900 state are preserved. No training was restarted and nothing was staged, committed or pushed.

Before restart: restore reliable verified-only replica cache release and demonstrate actual zero allocated bytes without reading the online-only replica; alternatively validate a separate cold-archive namespace excluded from desktop sync with direct browser upload/download. Then test multiple family turnovers within the C budget and integrate the cache/pin/reader lifecycle into the unchanged registered training computation. Graph access is not required by the selected web-based workflow, but live resumable API behavior is not certified.

Evidence is under validation/. Main records: first_cloud_readback.json, eviction_test.json, restoration_test.json, fault_tests_final.json, reader_checkpoint_tests.json, reservation_tests_final.json, verification_headroom_tests.json, concurrency_checkpoint_policy_tests.json, shell_replica_release.json and explicit_replica_dehydration_failure.json. FINAL_VALIDATION.json deliberately sets can_certify_remaining_88 and training_restart_allowed to false.
'''
 write(HERE/'REPORT.md',report)
 readme='''# Cloud-first storage validation — NOT READY FOR TRAINING

Read REPORT.md and validation/FINAL_VALIDATION.json. This directory contains a storage prototype and tests, not a training launcher. The previous local-first gate applies to a different retention architecture and does not approve this cloud-first replacement.

Use the existing pinned Python environment from the canonical repository root:

```powershell
$py = '.\\zhaoruoling-results\\02_adapter_head\\33_chronos2_feasibility\\.venv\\Scripts\\python.exe'
$cf = '.\\zhaoruoling-results\\02_adapter_head\\33_cloudfirst'
```

Config defaults are isolated validation roots. EX33_CF_D_ROOT and EX33_CF_C_ROOT choose D/C managed roots; EX33_CF_REPLICA_ROOT chooses the replica namespace. Do not point these at historical artifact directories. Config uses D 30 GB, C 8 GB, a 2 GB C verification reserve and 10 GB free on both drives. cache.py refuses unverified eviction, tracks reader leases and checkpoints, and uses durable admission/space reservations.

The test scripts intentionally create fixed exclusive evidence files and new namespaces. Do not rerun them over existing evidence. A new test attempt requires a reviewed new namespace. No script launches the benchmark. The OneDrive web download acquisition records contain no tokens or cookies.

transfer.py implements resumable session state with Windows DPAPI encryption. Its actual-size fault tests used simulated server responses. Graph authentication is not configured and was explicitly deferred by the user; do not use the unrelated Northwestern model endpoint for OneDrive. No secrets should be pasted or written to source files. Graph upload-session URLs are stored only encrypted outside Git.

Independent cloud verification uses full downloads, never dehydration/rehydration as proof. Only the synthetic D cache shard was successfully evicted and restored after independent verification. The C replica release methods did not reclaim space and must not be enabled as a reliable production mechanism until the provider issue is fixed and retested.

All 508 historical artifacts and 73 manifests are protected outside this cache. The protected update-3900 checkpoint remains local. The historical checkpoint contains no global RNG snapshot; prior deterministic Raw continuation tests address trajectory recovery, not reconstruction of missing RNG state. No training, stage, commit or push occurred.
'''
 write(HERE/'README.md',readme)
 source={p.name:sha(p) for p in sorted(HERE.glob('*.py'))};dump(HERE/'validation/source_manifest.json',source)
 with (HERE/'validation/created_files.csv').open('x',newline='',encoding='utf-8') as f:
  writer=csv.DictWriter(f,fieldnames=['path','bytes','scope']);writer.writeheader()
  for root,label in ((HERE,'source_and_evidence'),(c.d,'D_validation_cache_catalog'),(c.c,'C_validation_staging_and_simulations'),(c.replica,'new_cloud_test_replicas')):
   for p in sorted(root.rglob('*')):
    if p.is_file():writer.writerow({'path':str(p),'bytes':p.stat().st_size,'scope':label})
 checks={str(p.relative_to(HERE)):sha(p) for p in HERE.rglob('*') if p.is_file() and p.name!='SHA256.json'};dump(HERE/'SHA256.json',{'algorithm':'SHA-256','files':checks})
 print(json.dumps({k:v for k,v in result.items() if k not in ('replica_release_blocker',)},indent=2))
if __name__=='__main__':main()