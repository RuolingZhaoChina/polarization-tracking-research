"""Separate backup process. Never deletes or dehydrates local or replica files.
Publishing a synced-folder copy is not remote verification. Verification requires
an independent authenticated download, either a web archive or Graph content.
"""
from pathlib import Path
import argparse,hashlib,json,os,shutil,sys,time,uuid,zipfile
from local_store import Config,Guard,Ledger,SafetyError,require,sha,safe,process_lock

def integrity_failure(cfg,ledger,job,message):
 p=cfg.d_root/'state/INTEGRITY_FAILURE.json'
 if not p.exists():
  with p.open('x',encoding='utf-8') as f:json.dump({'job':job,'failure':message,'time':time.time()},f)
 ledger.db.execute("UPDATE jobs SET state='integrity-failed',error=? WHERE id=?",(message,job));ledger.event(job,'integrity-failed',message)

class Uploader:
 def __init__(self,cfg):self.cfg=cfg;self.guard=Guard(cfg);self.ledger=Ledger(cfg)
 def recover(self):
  for row in self.ledger.db.execute("SELECT * FROM jobs WHERE state='uploading'").fetchall():
   r=dict(row);p=Path(r['replica']) if r['replica'] else None
   if p and p.is_file() and p.stat().st_size==r['bytes'] and sha(p)==r['sha']:
    self.ledger.db.execute("UPDATE jobs SET state='awaiting-readback' WHERE id=?",(r['id'],));self.ledger.event(r['id'],'awaiting-readback','Recovered closed replica')
   else:
    self.ledger.db.execute("UPDATE jobs SET state='backup-blocked',error='Incomplete upload attempt retained' WHERE id=?",(r['id'],));self.ledger.event(r['id'],'backup-blocked')
 def publish_one(self,transport=None):
  row=self.ledger.db.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY rowid LIMIT 1").fetchone()
  if row is None:return None
  r=dict(row);source=Path(r['path']);target=safe(self.cfg.backup_root,r['id']+'/'+source.name)
  if not source.is_file() or source.stat().st_size!=r['bytes'] or sha(source)!=r['sha']:
   integrity_failure(self.cfg,self.ledger,r['id'],'Primary SHA-256 mismatch before backup');raise SafetyError('Primary corruption')
  # Reserve both this replica and a separate readback slot; zero source deletion.
  self.guard.check('replica',2*r['bytes']);self.guard.check('readback',r['bytes'])
  self.ledger.db.execute("UPDATE jobs SET state='uploading',replica=? WHERE id=?",(str(target),r['id']));self.ledger.event(r['id'],'uploading')
  try:
   if transport is not None:transport(source,target,self.guard)
   else:
    target.parent.mkdir(parents=True,exist_ok=True);require(not target.exists(),'Replica exists; explicit recovery required')
    temp=target.with_name(target.name+'.'+uuid.uuid4().hex+'.partial')
    with source.open('rb') as src,temp.open('xb') as dst:
     for block in iter(lambda:src.read(4*1024*1024),b''):self.guard.check('replica',len(block));dst.write(block)
     dst.flush();os.fsync(dst.fileno())
    require(sha(temp)==r['sha'],'Replica-copy SHA mismatch');os.rename(temp,target)
   require(target.is_file() and target.stat().st_size==r['bytes'] and sha(target)==r['sha'],'Replica bytes do not match')
   self.ledger.db.execute("UPDATE jobs SET state='awaiting-readback' WHERE id=?",(r['id'],));self.ledger.event(r['id'],'awaiting-readback','LOCAL replica only; no remote claim')
   return r['id']
  except Exception as exc:
   self.ledger.db.execute("UPDATE jobs SET state='backup-blocked',error=? WHERE id=?",(type(exc).__name__,r['id']));self.ledger.event(r['id'],'backup-blocked',type(exc).__name__);raise
 def verify_stream(self,job,stream,provenance):
  r=self.ledger.get(job);require(r['state']=='awaiting-readback','Not awaiting an independent download')
  self.guard.check('readback',r['bytes']);p=safe(self.cfg.readbacks,job+'-'+uuid.uuid4().hex+'-'+Path(r['path']).name);p.parent.mkdir(parents=True,exist_ok=True)
  h=hashlib.sha256();n=0
  with p.open('xb') as out:
   for block in iter(lambda:stream.read(1024*1024),b''):
    n+=len(block);require(n<=r['bytes'],'Remote read exceeds declared size');self.guard.check('readback',len(block));h.update(block);out.write(block)
   out.flush();os.fsync(out.fileno())
  if n!=r['bytes'] or h.hexdigest()!=r['sha']:
   integrity_failure(self.cfg,self.ledger,job,'Independent remote SHA-256 mismatch');raise SafetyError('Remote SHA-256 mismatch; all copies retained')
  require(sha(Path(r['path']))==r['sha'],'Primary changed after upload')
  proof={'job':job,'sha256':h.hexdigest(),'bytes':n,'independent_download':str(p),'provenance':provenance,'source_retained':True,'replica_retained':True,'eviction_performed':False,'verified_at':time.time()}
  self.ledger.db.execute("UPDATE jobs SET state='remote-verified',proof=?,error=NULL WHERE id=?",(json.dumps(proof),job));self.ledger.event(job,'remote-verified',h.hexdigest());return proof
 def verify_archive(self,download,evidence):
  download=Path(download).resolve();record=json.loads(Path(evidence).read_text())
  require(record.get('method')=='authenticated-onedrive-web-download','Missing authenticated acquisition evidence')
  require(record.get('cloud_url','').startswith('PRIVATE_CLOUD_LOCATION_REDACTED'),'Wrong tenant')
  require(Path(record['download_path']).resolve()==download and sha(download)==record['archive_sha256'],'Acquisition identity/hash mismatch')
  require(not any(download.is_relative_to(p) for p in (self.cfg.backup_root,self.cfg.features,self.cfg.primary,self.cfg.originals)),'Readback must be downloaded outside sync/primary roots')
  results=[]
  with zipfile.ZipFile(download) as z:
   files=[i for i in z.infolist() if not i.is_dir()]
   for info in files:
    parts=Path(info.filename.replace('\\','/')).parts;matches=self.ledger.db.execute("SELECT * FROM jobs WHERE state='awaiting-readback'").fetchall()
    selected=[dict(r) for r in matches if r['id'] in parts and Path(r['path']).name==parts[-1]]
    require(len(selected)==1,'Unrecognized or duplicate remote member: '+info.filename);r=selected[0];require(info.file_size==r['bytes'],'Remote member size differs')
    with z.open(info) as stream:results.append(self.verify_stream(r['id'],stream,{**record,'archive_member':info.filename}))
  require(results,'Archive contained no matching queued artifacts');return results
 def reclaim_verified(self,job,replica=False,download=False,replica_action=None,download_action=None):
  r=self.ledger.get(job);require(r['state']=='remote-verified' and r['proof'],'Unverified files cannot be reclaimed')
  proof=json.loads(r['proof']);method=proof['provenance'].get('method')
  require(method in ('authenticated-onedrive-web-download','authenticated-Graph-content-download'),'Synthetic or unauthenticated evidence is not reclaim permission')
  source=Path(r['path']);require(source.is_file() and sha(source)==r['sha'],'Primary must remain present and verified')
  p=Path(r['replica']).resolve();d=Path(proof['independent_download']).resolve()
  require(p.is_relative_to(self.cfg.backup_root.resolve()) and d.is_relative_to(self.cfg.readbacks.resolve()),'Reclaim outside owned backup/readback roots')
  require(proof['sha256']==r['sha'] and proof['bytes']==r['bytes'],'Wrong readback proof')
  if d.exists():require(sha(d)==r['sha'],'Independent download changed')
  if replica:
   require(p.is_file(),'Replica missing')
   sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'33_storage_readiness'))
   from cloud_metadata import inspect_file
   meta=inspect_file(p)
   # Never read an already online-only or partially resident replica. Remote
   # proof comes only from the prior independent web/API download.
   if meta.get('on_disk_bytes')!=0:
    require(meta.get('on_disk_bytes',-1)>=r['bytes'] and meta.get('modified_bytes')==0 and meta.get('in_sync_state')==1,'Replica is not fully resident and clean')
    require(sha(p)==r['sha'],'Resident replica changed since verification')
    if replica_action is None:
     import subprocess
     subprocess.run(['attrib','+U','-P',str(p)],check=True,capture_output=True)
    else:replica_action(p)
  if download and d.exists():
   if download_action is None:d.unlink() # Only an owned independent readback AFTER remote SHA proof.
   else:download_action(d)
  self.ledger.event(job,'verified-cache-reclaim-requested',json.dumps({'replica':replica,'download':download,'primary_retained':True}))
  return {'primary_retained':True,'replica_release_requested':replica,'verified_readback_removal_requested':download}
 def verify_graph(self,job,drive_id,item_id):
  sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'33_storage_recovery'))
  from bounded_uploader import GraphTransport
  r=self.ledger.get(job);require(r['state']=='awaiting-readback','Wrong backup state');t=GraphTransport(drive_id,'unused')
  obj=t.request('https://graph.microsoft.com/v1.0/drives/'+t.drive+'/items/'+__import__('urllib.parse',fromlist=['quote']).quote(item_id,safe=''))
  require(obj.get('webUrl','').startswith('PRIVATE_CLOUD_LOCATION_REDACTED'),'Wrong cloud tenant')
  require(obj.get('size')==r['bytes'],'Remote object size differs');url=obj.get('@microsoft.graph.downloadUrl');require(url and url.startswith('https://'),'No independent content URL')
  import urllib.request
  with urllib.request.urlopen(url,timeout=60) as stream:return self.verify_stream(job,stream,{'method':'authenticated-Graph-content-download','drive_id':drive_id,'item_id':item_id,'etag':obj.get('eTag')})
 def close(self):self.ledger.close()

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--config',type=Path,default=Path(__file__).with_name('config.json'));sub=ap.add_subparsers(dest='mode',required=True)
 sub.add_parser('status');p=sub.add_parser('publish');p.add_argument('--once',action='store_true');v=sub.add_parser('verify-archive');v.add_argument('download',type=Path);v.add_argument('evidence',type=Path)
 g=sub.add_parser('verify-graph');g.add_argument('job');g.add_argument('drive_id');g.add_argument('item_id')
 r=sub.add_parser('reclaim-verified');r.add_argument('job');r.add_argument('--replica',action='store_true');r.add_argument('--readback',action='store_true')
 a=ap.parse_args();cfg=Config.load(a.config);u=Uploader(cfg)
 try:
  if a.mode=='verify-graph':print(json.dumps(u.verify_graph(a.job,a.drive_id,a.item_id),indent=2));return
  if a.mode=='reclaim-verified':print(json.dumps(u.reclaim_verified(a.job,replica=a.replica,download=a.readback)));return
  if a.mode=='status':print(json.dumps([dict(r) for r in u.ledger.db.execute('SELECT id,category,relative,bytes,state,error FROM jobs')],indent=2));return
  if a.mode=='verify-archive':print(json.dumps(u.verify_archive(a.download,a.evidence),indent=2));return
  with process_lock(cfg.d_root/'state/uploader.lock'):
   u.recover()
   while True:
    try:job=u.publish_one()
    except SafetyError as exc:print(json.dumps({'backup_blocked':type(exc).__name__,'training_not_signaled_for_connectivity':True}),flush=True);return 2
    if job:print(json.dumps({'job':job,'state':'awaiting-readback'}),flush=True)
    if a.once:return 0
    if job is None:time.sleep(5)
 finally:u.close()
if __name__=='__main__':sys.exit(main() or 0)