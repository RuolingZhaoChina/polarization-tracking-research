"""Independent backup publication and authenticated per-object web verification."""
from common import *
import subprocess,traceback


def uploader():
 service=R.AsyncBackup(CFG)
 try:
  with process_lock(CFG.d_root/'state/live-uploader.lock'):
   service.recover();status('uploader',phase='ready')
   while True:
    check_stop();status('uploader',phase='publishing_or_waiting')
    try:record=service.publish_one()
    except SafetyError as e:
     if 'Another process owns cloud-runner-producer.lock' in str(e):
      status('uploader',phase='waiting_for_writer_lock');time.sleep(1);continue
     raise
    if record:
     write_json(HERE/'last_upload.json',record);status('uploader',phase='published_not_verified',last_job=record['job'])
    else:time.sleep(2)
 finally:service.close()


def download_verified(service,key,job=None,restore_request=None):
 row=service.catalog.get(key);primary=Path(row['path']);target=service.catalog.cfg.replica/key/primary.name
 start=time.monotonic()
 from cloud_metadata import inspect_file
 while True:
  check_stop();status('verifier',phase='awaiting_sync_metadata',object_id=key)
  if target.exists():
   meta=inspect_file(target)
   if meta.get('in_sync_state')==1 and meta.get('modified_bytes')==0:break
  R.require(time.monotonic()-start<600,'OneDrive failed to synchronize object '+key);time.sleep(2)
 downloads=Path(os.environ['USERPROFILE'])/'Downloads';before={p.name for p in downloads.iterdir() if p.is_file()}
 url=cloud_url(key,primary.name);requested=time.time()
 evidence_path=HERE/'web_requests'/(key+'_'+str(time.time_ns())+'.json')
 write_json(evidence_path,{'object_id':key,'cloud_url':url,'requested':requested,'before_names':sorted(before),'bytes':row['bytes'],'restore_request':bool(restore_request)})
 with service.guard.reserve('C',2*row['bytes'],verification=True):
  subprocess.Popen(['LOCAL_ARTIFACT/Program Files (x86)/Microsoft/Edge/Application/msedge.exe','--new-tab',url],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  while True:
   check_stop();status('verifier',phase='independent_web_readback',object_id=key,wait_seconds=time.time()-requested)
   downloaded=completed_download(url,requested,before)
   if downloaded is not None:break
   R.require(time.time()-requested<600,'Independent web readback timed out: '+key);time.sleep(2)
  R.require(downloaded.resolve().parent==downloads.resolve(),'Unowned download destination')
  R.require(downloaded.stat().st_size==row['bytes'] and R.sha(downloaded)==row['sha'],'Independent cloud SHA-256 mismatch: '+key)
  # Only this newly acquired, already SHA-verified download is renamed. All old
  # user downloads, historical artifacts and unverified copies remain untouched.
  owned=service.catalog.cfg.c/'readbacks/live-resume-20261116'/key/(str(time.time_ns())+'_'+primary.name)
  owned.parent.mkdir(parents=True,exist_ok=True);R.require(not owned.exists(),'Readback collision');os.rename(downloaded,owned)
  proof=service.catalog.independently_verify(key,owned,{'method':'authenticated-onedrive-web-download','cloud_url':url,'download_path':str(owned),'requested_at':requested,'source_attribution':'Exact initial URL, new completed target path and start time from read-only project download records; no cookies or redirect tokens read','request_record':str(evidence_path)})
  identity=json.loads(row['identity']);jid=job['id'] if job else identity.get('job')
  if jid:
   service.ledger.db.execute("UPDATE jobs SET state='remote-verified',proof=? WHERE id=?",(json.dumps(proof),jid));service.ledger.event(jid,'remote-verified',row['sha'])
  write_json(HERE/'last_remote_verification.json',{'object_id':key,'job':jid,'bytes':row['bytes'],'sha256':row['sha'],'verified_at':time.time(),'cloud_url':url,'download_path':str(owned),'restore_request':bool(restore_request)})
 if restore_request:
  write_json(restore_request,{'catalog_id':key,'state':'ready','download':str(owned),'verified_at':time.time()})
 else:
  # Protected checkpoint primaries and replicas remain local. Every other
  # replica is released only AFTER independent cloud proof, via metadata polling.
  if row['kind']!='checkpoint':
   status('verifier',phase='releasing_verified_synced_replica',object_id=key)
   service.catalog.release_verified_replica(key)
  # Retain fresh restore downloads until the worker has restored the D primary.
  service.catalog.discard_verified_readback(key,dry_run=False)
 write_json(HERE/'verified_jobs'/((jid or key)+'.json'),{'job':jid,'object_id':key,'sha256':row['sha'],'bytes':row['bytes'],'verified_at':time.time(),'independent_cloud':True,'post_verification_cleanup_complete':True,'restore_request':bool(restore_request)})
 status('verifier',phase='remote_verified',last_job=jid,object_id=key,sha256=row['sha'])


def cleanup_restored_readbacks(service):
 directory=HERE/'restore_requests'
 if not directory.exists():return
 for path in directory.glob('*.json'):
  request=json.loads(path.read_text(encoding='utf-8'))
  if request['state']!='ready':continue
  row=service.catalog.get(request['catalog_id']);download=Path(request['download'])
  if Path(row['path']).is_file() and download.exists():
   service.catalog.discard_verified_readback(row['id'],dry_run=False)
   write_json(path,{**request,'state':'consumed','consumed_at':time.time()})


def verifier():
 service=R.AsyncBackup(CFG)
 try:
  with process_lock(CFG.d_root/'state/live-verifier.lock'):
   status('verifier',phase='ready')
   while True:
    check_stop();cleanup_restored_readbacks(service)
    requests=[]
    if (HERE/'restore_requests').exists():
     requests=[p for p in (HERE/'restore_requests').glob('*.json') if json.loads(p.read_text(encoding='utf-8'))['state']=='requested']
    if requests:
     request=requests[0];key=json.loads(request.read_text(encoding='utf-8'))['catalog_id'];download_verified(service,key,restore_request=request);continue
    job=service.ledger.db.execute("SELECT * FROM jobs WHERE state='awaiting-readback' ORDER BY rowid LIMIT 1").fetchone()
    if job is not None:
     job=dict(job);matches=[dict(r) for r in service.catalog.db.execute('SELECT * FROM objects').fetchall() if json.loads(r['identity']).get('job')==job['id']]
     R.require(len(matches)==1,'Missing independent verification catalog linkage')
     download_verified(service,matches[0]['id'],job);continue
    status('verifier',phase='ready');time.sleep(2)
 finally:service.close()

if __name__=='__main__':
 role=sys.argv[1];R.require(role in ('uploader','verifier'),'Unknown service')
 try:(uploader if role=='uploader' else verifier)()
 except BaseException as error:
  fail(role,error);write_json(HERE/(role+'_failure.json'),{'error':str(error),'traceback':traceback.format_exc(),'pid':os.getpid(),'time':time.time()});raise
