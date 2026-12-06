"""Independent browser-backed SHA verification of a fixed completed-candidate batch.
No cookies/tokens, source eviction, trainer IPC or protocol mutations.
"""
from pathlib import Path
import sys,os,json,time,sqlite3,urllib.parse,subprocess,hashlib
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
import resilient_uploader as R
from metadata_io import read_json,write_json
BASE=HERE.parent.parent
DOWNLOADS=Path.home()/'Downloads'

def complete_download(url,after,before):
 root=Path(os.environ['LOCALAPPDATA'])/'Microsoft/Edge/User Data';minimum=int((after+11644473600-2)*1e6)
 for profile in root.iterdir():
  if profile.name!='Default' and not profile.name.startswith('Profile '):continue
  history=profile/'History'
  if not history.is_file():continue
  try:
   c=sqlite3.connect(history.as_uri()+'?mode=ro&immutable=1',uri=True,timeout=1)
   rows=c.execute('SELECT d.target_path,d.state,d.received_bytes,d.total_bytes FROM downloads d JOIN downloads_url_chains u ON d.id=u.id WHERE u.chain_index=0 AND u.url=? AND d.start_time>=?',(url,minimum)).fetchall();c.close()
  except sqlite3.Error:continue
  for path,state,received,total in rows:
   p=Path(path)
   if state==1 and p.name not in before and p.parent.resolve()==DOWNLOADS.resolve() and p.is_file():return p
 return None

def main():
 cfg=R.Config.load();u=R.ResilientUploader(cfg);target=HERE/'batch_cloud_verification.json'
 try:
  with R.process_lock(cfg.d_root/'state/independent-web-verifier.lock'):
   execution=BASE/'33_full_benchmark/runs'/cfg.run_id/'execution_localfirst_20261114_v1'
   completed=read_json(execution/'completed_candidates.json');names=[x['candidate'] for x in completed]
   rows=[dict(r) for r in u.ledger.db.execute('SELECT * FROM jobs').fetchall() if any(r['relative'].startswith(n+'/') for n in names)]
   rows.sort(key=lambda r:(0 if r['relative'].endswith('step5000.pt') else 1 if r['relative'].endswith(('candidate_validation.json','training_updates.csv')) else 2,r['relative']))
   plan={'created':time.time(),'candidates_at_start':names,'jobs':[{'job':r['id'],'relative':r['relative'],'bytes':r['bytes'],'sha256':r['sha']} for r in rows],'historical_candidates_verified_separately':names[:2]}
   write_json(HERE/'verification_plan.json',plan)
   request=json.loads((HERE.parent/'validation/download_request.json').read_text());folder=urllib.parse.parse_qs(urllib.parse.urlsplit(request['cloud_url']).query)['id'][0];site=request['cloud_url'].split('/_layouts/')[0]
   results=[];owned_bytes=0
   for row in rows:
    r=u.ledger.get(row['id'])
    if r['state']=='remote-verified':
     proof=json.loads(r['proof']);p=Path(proof['independent_download'])
     R.require(p.is_file() and R.sha(p)==r['sha'],'Existing independent proof changed')
     results.append({'job':r['id'],'relative':r['relative'],'remote_verified':True,'reused_independent_proof':True});continue
    start=time.monotonic()
    while r['state']!='awaiting-readback':
     R.require(r['state'] in ('queued','uploading','backup-blocked'),'Unexpected job state '+r['state'])
     R.require(time.monotonic()-start<1800,'Uploader has not published selected completed artifact within 30 minutes')
     write_json(target,{'pid':os.getpid(),'status':'waiting_for_replica','current':r['relative'],'results':results,'total_jobs':len(rows),'free_bytes':{d:R.shutil.disk_usage(d).free for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')}})
     u.guard.check();time.sleep(3);r=u.ledger.get(r['id'])
    u.guard.check('readback',2*r['bytes'])
    from local_store import usage
    R.require(owned_bytes+usage(cfg.readbacks)+2*r['bytes']<=cfg.readback_cap,'Combined verifier download/readback cap reached; retain all copies')
    relative=r['id']+'/'+Path(r['path']).name;url=site+'/_layouts/15/download.aspx?SourceUrl='+urllib.parse.quote(folder+'/'+relative,safe='')
    before={p.name for p in DOWNLOADS.iterdir() if p.is_file()};requested=time.time()
    evidence={'job':r['id'],'relative':r['relative'],'url':url,'requested':requested,'expected_bytes':r['bytes'],'expected_sha256':r['sha']}
    write_json(HERE/'web_requests'/(r['id']+'.json'),evidence)
    subprocess.Popen(['LOCAL_ARTIFACT/Program Files (x86)/Microsoft/Edge/Application/msedge.exe','--new-tab',url],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    download=None
    while download is None:
     u.guard.check('readback',r['bytes'])
     R.require(time.time()-requested<120,'Independent web download timed out: '+r['relative'])
     time.sleep(.5);download=complete_download(url,requested,before)
    R.require(download.stat().st_size==r['bytes'] and R.sha(download)==r['sha'],'Independent browser download SHA mismatch: '+r['relative'])
    with download.open('rb') as stream:proof=u.verify_stream(r['id'],stream,{'method':'authenticated-onedrive-web-download','cloud_url':url,'download_path':str(download),'requested_at':requested,'evidence_path':str(HERE/'web_requests'/(r['id']+'.json')),'source_attribution':'Exact initial download URL and timestamp; completed browser state=1; fresh target name; no cookies, tokens or unrelated history read'})
    owned_bytes+=r['bytes'];write_json(HERE/'cloud_proofs'/(r['id']+'.json'),proof)
    results.append({'job':r['id'],'relative':r['relative'],'remote_verified':True,'sha256':proof['sha256']})
    write_json(target,{'pid':os.getpid(),'status':'verifying','results':results,'total_jobs':len(rows),'owned_browser_download_bytes':owned_bytes,'all_local_copies_retained':True})
   write_json(target,{'pid':os.getpid(),'status':'completed','all_selected_jobs_remote_verified':True,'results':results,'total_jobs':len(rows),'candidates':names,'all_local_copies_retained':True})
 except BaseException as exc:
  write_json(HERE/'verifier_failure.json',{'type':type(exc).__name__,'error':str(exc),'training_not_signaled':True,'all_copies_retained':True,'time':time.time()})
  raise
 finally:u.close()
if __name__=='__main__':main()