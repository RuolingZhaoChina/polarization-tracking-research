"""Nonblocking independent web verifier: unavailable objects are deferred, not trusted."""
from pathlib import Path
import sys,json,time,os,urllib.parse,subprocess
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
import resilient_uploader as R
from verify_completed_batch import complete_download,DOWNLOADS
from local_store import usage
from metadata_io import write_json

def main():
 cfg=R.Config.load();u=R.ResilientUploader(cfg);plan=json.loads((HERE/'verification_plan.json').read_text());jobs=plan['jobs']
 jobs.sort(key=lambda r:(0 if r['relative'].endswith('step5000.pt') else 1 if r['relative'].endswith(('candidate_validation.json','training_updates.csv')) else 2,r['relative']))
 folder_url=json.loads((HERE.parent/'validation/download_request.json').read_text())['cloud_url'];folder=urllib.parse.parse_qs(urllib.parse.urlsplit(folder_url).query)['id'][0];site=folder_url.split('/_layouts/')[0]
 attempts={};next_due={};deferred={};done=set();started=time.time();request_dir=HERE/'web_requests_v2'
 # Reserve for every request, including timed-out requests that might finish later.
 charged=sum(json.loads(p.read_text())['expected_bytes'] for p in (HERE/'web_requests').glob('*.json'))
 charged+=json.loads((HERE/'first_download_request.json').read_text())['bytes']
 if request_dir.exists():charged+=sum(json.loads(p.read_text())['expected_bytes'] for p in request_dir.glob('*.json'))
 def status(phase,**extras):
  write_json(HERE/'verifier_v2_status.json',{'pid':os.getpid(),'heartbeat':time.time(),'phase':phase,'batch_candidates':plan['candidates_at_start'],'total_jobs':len(jobs),'verified_jobs':len(done),'deferred_jobs':len(deferred),'deferred_details':deferred,'reserved_browser_download_bytes':charged,'readback_bytes':usage(cfg.readbacks),'training_dependency':False,'all_local_copies_retained':True,'free_bytes':{d:R.shutil.disk_usage(d).free for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')},**extras})
 try:
  with R.process_lock(cfg.d_root/'state/independent-web-verifier.lock'):
   while len(done)<len(jobs):
    u.guard.check();made=False
    for item in jobs:
     jid=item['job']
     if jid in done:continue
     r=u.ledger.get(jid)
     if r['state']=='remote-verified':
      proof=json.loads(r['proof']);R.require(Path(proof['independent_download']).is_file() and R.sha(Path(proof['independent_download']))==r['sha'],'Existing independent proof changed')
      done.add(jid);deferred.pop(jid,None);continue
     if time.time()<next_due.get(jid,0):continue
     if r['state']!='awaiting-readback':
      next_due[jid]=time.time()+20;continue
     R.require(charged+usage(cfg.readbacks)+2*r['bytes']<=cfg.readback_cap,'Combined independent-download/readback cap: all copies retained')
     u.guard.check('readback',2*r['bytes'])
     before={p.name for p in DOWNLOADS.iterdir() if p.is_file()};requested=time.time();attempts[jid]=attempts.get(jid,0)+1;charged+=r['bytes']
     url=site+'/_layouts/15/download.aspx?SourceUrl='+urllib.parse.quote(folder+'/'+jid+'/'+Path(r['path']).name,safe='')
     evidence={'job':jid,'relative':r['relative'],'url':url,'requested':requested,'expected_bytes':r['bytes'],'expected_sha256':r['sha'],'attempt':attempts[jid]}
     evidence_path=request_dir/(jid+'_'+str(time.time_ns())+'.json');write_json(evidence_path,evidence)
     status('independent_download',current=r['relative'])
     subprocess.Popen(['LOCAL_ARTIFACT/Program Files (x86)/Microsoft/Edge/Application/msedge.exe','--new-tab',url],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
     download=None
     while download is None and time.time()-requested<20:
      u.guard.check('readback',r['bytes']);time.sleep(.5);download=complete_download(url,requested,before)
     if download is None:
      deferred[jid]={'relative':r['relative'],'reason':'Independent web download unavailable; no remote claim','last_attempt':requested,'attempts':attempts[jid]};next_due[jid]=time.time()+300
      status('object_deferred',current=r['relative']);made=True;continue
     R.require(download.stat().st_size==r['bytes'] and R.sha(download)==r['sha'],'Independent cloud SHA mismatch: '+r['relative'])
     with download.open('rb') as stream:proof=u.verify_stream(jid,stream,{'method':'authenticated-onedrive-web-download','cloud_url':url,'download_path':str(download),'requested_at':requested,'evidence_path':str(evidence_path),'source_attribution':'Exact download URL, requested timestamp, completed browser state=1 and fresh target path; no credentials read'})
     write_json(HERE/'cloud_proofs'/(jid+'.json'),proof);done.add(jid);deferred.pop(jid,None);status('remote_verified',current=r['relative']);made=True
    status('running' if made else 'waiting_for_cloud_or_uploader');time.sleep(3)
   status('completed_all_selected_jobs')
 except BaseException as exc:
  status('backup_verification_paused',error_type=type(exc).__name__,error=str(exc));raise
 finally:u.close()
if __name__=='__main__':main()