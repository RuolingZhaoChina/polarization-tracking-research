"""Isolated uploader fault tests; all fixtures retained, no benchmark writes."""
from pathlib import Path
import sys,json,io,os
from dataclasses import replace
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
import resilient_uploader as R
from local_store import LocalStore,Guard,SafetyError,sha,usage
checks=[]
def check(name,ok):
 checks.append({'check':name,'passed':bool(ok)});assert ok,name
cfg=R.Config.load();test=replace(cfg,d_root=cfg.d_root/'backup-repair-tests-20261118',c_root=cfg.c_root/'backup-repair-tests-20261118',backup_root=HERE/'isolated-fixtures/replicas')
s=LocalStore(test);u=R.ResilientUploader(test)
try:
 receipt=s.bytes('logs','interrupted.bin',b'isolated-immutable-test'*4096);source=Path(receipt['path']);h=sha(source)
 count=[0]
 def flaky(p):
  count[0]+=1
  if count[0]<3:raise FileNotFoundError(2,'Injected transient metadata miss')
  return R.NATIVE_INSPECT(p)
 check('transient_metadata_retries',R.resilient_inspect(source,reader=flaky,log=False)['logical_bytes']==source.stat().st_size and count[0]==3)
 def missing(p):raise FileNotFoundError(2,'Injected metadata missing')
 fallback=R.resilient_inspect(source,reader=missing,log=False)
 check('metadata_unknown_charged_conservatively',fallback['allocated_bytes']>=source.stat().st_size and fallback['sync_unknown'] and not fallback['cloud_info_available'])
 check('vanished_entry_not_counted_as_zero',R.resilient_inspect(HERE/'nonexistent-fixture',reader=missing,log=False)['allocated_bytes']>0)
 partial=[]
 def interrupted(src,target,guard):
  target.parent.mkdir(parents=True,exist_ok=True);p=target.with_name(target.name+'.injected.partial');p.write_bytes(b'partial-transfer');partial.append((p,sha(p)));raise ConnectionError('Injected transfer interruption')
 try:u.publish_one(transport=interrupted)
 except ConnectionError:pass
 check('interrupted_upload_recorded',u.ledger.get(receipt['job'])['state']=='backup-blocked')
 u.recover();check('interrupted_upload_requeued',u.ledger.get(receipt['job'])['state']=='queued')
 job=u.publish_one();row=u.ledger.get(job)
 check('retry_publishes_correct_immutable_copy',row['state']=='awaiting-readback' and sha(Path(row['replica']))==h)
 check('interrupted_partial_unchanged',all(p.exists() and sha(p)==ph for p,ph in partial))
 check('primary_unchanged',source.exists() and sha(source)==h)
 u.ledger.db.execute("UPDATE jobs SET state='uploading' WHERE id=?",(job,));u.recover()
 check('crash_after_rename_recovered_by_sha',u.ledger.get(job)['state']=='awaiting-readback')
 proof=u.verify_stream(job,io.BytesIO(source.read_bytes()),{'method':'isolated-test-stream-not-cloud-proof'})
 check('independent_stream_size_and_hash_logic',proof['sha256']==h and proof['source_retained'] and proof['eviction_performed'] is False)
 for drive in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):
  try:Guard(test,free_reader=lambda d:9_999_999_999 if d==drive else 100_000_000_000).check()
  except SafetyError:check('10GB_guard_'+drive,True)
  else:check('10GB_guard_'+drive,False)
 second=s.bytes('logs','authentication.bin',b'authentication-test')
 def authfailure(src,target,guard):raise PermissionError('Injected unauthenticated destination')
 try:u.publish_one(transport=authfailure)
 except PermissionError:pass
 check('authentication_failure_retains_primary',Path(second['path']).exists() and u.ledger.get(second['job'])['state']=='backup-blocked')
 u.recover();check('authentication_failure_can_requeue',u.ledger.get(second['job'])['state']=='queued')
 check('no_actual_integrity_stop_created',not (cfg.d_root/'state/INTEGRITY_FAILURE.json').exists())
 R.write_json(HERE/'fault_test_results.json',{'passed':all(x['passed'] for x in checks),'checks':checks,'test_roots':{'D':str(test.d_root),'C':str(test.c_root),'replicas':str(test.backup_root)},'fixture_evictions':0,'scientific_artifacts_modified':0,'synthetic_proof_not_cloud_verification':True})
 print(json.dumps(checks,indent=2))
finally:u.close();s.close()