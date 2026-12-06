"""Verify the independent OneDrive web archive without extracting original files."""
from pathlib import Path
import json,sys,time,datetime,hashlib,shutil,zipfile,io
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent/'33_full_benchmark'))
from storage import StorageConfig,StorageGuard,require,sha_stream
from bounded_uploader import Queue,BrowserReadback

def main():
 start=time.monotonic();cfg=StorageConfig.load();guard=StorageGuard(cfg)
 before=json.loads((HERE/'web_download_before.json').read_text());folder=Path(before['DownloadDirectory']);old={x['Name'] for x in before['Before']};since=datetime.datetime.fromisoformat(before['Utc'].replace('Z','+00:00')).timestamp();last=-100
 while True:
  free={x:shutil.disk_usage(x).free for x in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')};require(min(free.values())>=10_000_000_000,'Drive reserve breached while downloading')
  candidates=[p for p in folder.glob('*.zip') if p.name not in old and p.stat().st_mtime>=since and (p.name.startswith('Experiment-33') or p.name.startswith('OneDrive_'))]
  if candidates:
   require(len(candidates)==1,'Ambiguous independent download');download=candidates[0];break
  if time.monotonic()-last>=30:
   partial=[{'name':p.name,'bytes':p.stat().st_size} for p in folder.glob('*.crdownload') if p.stat().st_mtime>=since]
   progress={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'elapsed_seconds':time.monotonic()-start,'partial_downloads':partial,'free_bytes':free}
   with (HERE/'download_progress.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(progress)+'\n')
   print(json.dumps(progress),flush=True);last=time.monotonic()
  require(time.monotonic()-start<1800,'Independent web download timed out; originals retained')
  time.sleep(2)
 baseline=json.loads((HERE/'baseline.json').read_text());canary=json.loads((HERE/'nested_canary.json').read_text());live=json.loads((HERE/'live_uploader_status.json').read_text())
 bundle={'path':live['remote_publication']['local_publish_path'],'bytes':live['remote_publication']['bytes'],'sha256':live['bundle_sha256']}
 receipts=baseline['original_artifacts']+canary['receipts']+[bundle];proof=[]
 with zipfile.ZipFile(download) as archive:
  names=[i.filename for i in archive.infolist() if not i.is_dir()];used=set()
  for r in receipts:
   relative=Path(r['path']).relative_to(cfg.artifact_root).as_posix();matches=[n for n in names if n.replace('\\','/')==relative or n.replace('\\','/').endswith('/'+relative)]
   require(len(matches)==1,'Missing/ambiguous cloud member: '+relative);member=matches[0];used.add(member)
   require(archive.getinfo(member).file_size==r['bytes'],'Cloud member size mismatch: '+relative)
   h=hashlib.sha256();size=0
   with archive.open(member) as f:
    for block in iter(lambda:f.read(1024*1024),b''):
     require(min(shutil.disk_usage(x).free for x in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'))>=10_000_000_000,'Reserve failure during verification');h.update(block);size+=len(block)
   require(size==r['bytes'] and h.hexdigest()==r['sha256'],'Cloud SHA-256 mismatch: '+relative)
   proof.append({'relative_path':relative,'archive_member':member,'bytes':size,'sha256':h.hexdigest(),'passed':True})
  require(set(names)==used,'Unexpected files in cloud archive; inspect before claiming complete verification')
  readback=HERE/'.local/web-readbacks'/Path(bundle['path']).name;readback.parent.mkdir(parents=True,exist_ok=True)
  with archive.open(proof[-1]['archive_member']) as src,readback.open('xb') as dst:shutil.copyfileobj(src,dst)
 acquisition={'method':'authenticated-onedrive-web-download','cloud_url':'PRIVATE_CLOUD_LOCATION_REDACTED
 evidence=HERE/'browser_acquisition.json'
 with evidence.open('x',encoding='utf-8') as f:json.dump(acquisition,f,indent=2)
 q=Queue(HERE/'.local/live-upload-queue')
 try:upload_receipt=q.verify(live['job'],BrowserReadback(readback,evidence))
 finally:q.close()
 report={'passed':True,'verification_method':'Authenticated OneDrive web current-folder download; streamed SHA-256 of every archive member against original local receipts','original_artifacts_verified':508,'nested_canaries_verified':5,'uploader_bundles_verified':1,'archive_members':len(proof),'archive':acquisition,'files':proof,'uploader_receipt':upload_receipt,'free_bytes':{x:shutil.disk_usage(x).free for x in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')},'frozen_manifests':guard.verify_manifests(),'originals_released_or_deleted':False}
 with (HERE/'remote_verification.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
 print(json.dumps({k:v for k,v in report.items() if k!='files'},indent=2),flush=True)
if __name__=='__main__':main()