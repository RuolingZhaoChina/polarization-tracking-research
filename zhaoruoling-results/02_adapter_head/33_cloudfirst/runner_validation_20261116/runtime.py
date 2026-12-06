"""Bounded cloud-first bindings around the existing benchmark LocalStore writer.
No training CLI. Local publication is independent of the separate backup worker.
"""
from pathlib import Path
from dataclasses import replace
import sys,json,os,shutil,time,uuid,contextlib
HERE=Path(__file__).resolve().parent;CF=HERE.parent
sys.path.insert(0,str(CF));sys.path.insert(0,str(CF.parent/'33_localfirst'));sys.path.insert(0,str(CF.parent/'33_full_benchmark'))
from cache import Config,Catalog,Guard,require,sha,process_lock,SafetyError
from local_store import Config as LocalConfig,LocalStore,safe,Ledger

class RunnerConfig(LocalConfig):
 @property
 def features(self):return self.d_root/'cache'
 @property
 def primary(self):return self.c_root/'cache'
 @property
 def database(self):return self.d_root/'state'/(self.run_id+'.sqlite3')
 @property
 def originals(self):return LocalConfig.load().originals


def config(run_id="runner-validation-20261116"):
 from storage import StorageConfig
 old=StorageConfig.load();base=Config.load()
 return RunnerConfig(base.d,base.c,base.replica,old.manifest_directory,old.manifest_lock_file,run_id=run_id,allow_training=False,features_cap=30_000_000_000,primary_c_cap=8_000_000_000)

class RunnerGuard:
 def __init__(self,cfg):
  import threading
  self.cfg=cfg;self.lock=threading.RLock();self.cf=Guard(Config.load())
 def check(self,kind='scratch',incoming=0):
  require(kind in ('features','scratch','primary','artifacts','replica','readback','originals'),'Unknown allocation kind')
  return self.cf.check('D' if kind in ('features','scratch','originals') else 'C',incoming,verification=kind=='readback')
 def manifests(self):
  from storage import StorageConfig,StorageGuard
  return StorageGuard(StorageConfig.load()).verify_manifests()
 verify_manifests=manifests
 def require_ready(self):self.check();return self.manifests()
 def local(self,p):
  p=Path(p).resolve();require(any(p.is_relative_to(r.resolve()) for r in (self.cfg.features,self.cfg.primary,self.cfg.originals)),'Local immutable read outside owned roots');return p
 def checked_hash_after_hydration(self,p):
  self.check();return sha(self.local(p)) # Compatibility name; never hydrates OneDrive.

class RunnerStore(LocalStore):
 def __init__(self,cfg=None,progress=None):
  super().__init__(cfg or config(),progress);self.guard=RunnerGuard(self.config);self.catalog=Catalog(Config.load())
 def bytes(self,category,relative,data,_fault=None):
  # Existing LocalStore.bytes is the actual immutable runner writer.
  with process_lock(self.config.d_root/'state/cloud-runner-producer.lock'):
   pending=self.catalog.db.execute('SELECT coalesce(sum(bytes),0) FROM objects WHERE proof IS NULL').fetchone()[0]
   require(pending+len(data)<=self.catalog.cfg.pending_cap,'Unverified backup queue full: pause before new publication')
   if category!='features':
    try:self.catalog.guard.check('C',2*len(data))
    except SafetyError as e:
     if 'C staging/readback cap' not in str(e):raise
     self.reclaim_verified_predictions(2*len(data))
   with self.catalog.guard.reserve('D' if category=='features' else 'C',2*len(data)):
    receipt=super().bytes(category,relative,data,_fault)
   kind='feature' if category=='features' else ('checkpoint' if category=='checkpoints' else 'output')
   key=self.catalog.register(receipt['path'],{'job':receipt['job'],'category':category,'relative':relative,'validation_only':True},kind=kind,pinned=category in ('features','checkpoints'))
   receipt['catalog_id']=key;return receipt
 def reclaim_verified_predictions(self,incoming):
  # Summaries/checkpoints remain local. Prediction values may become remote-only
  # after independent verification; their immutable receipts continue resolving.
  for row in self.catalog.db.execute("SELECT * FROM objects WHERE kind='output' AND proof IS NOT NULL AND pinned=0 AND state='REMOTE_VERIFIED' ORDER BY rowid").fetchall():
   r=dict(row);identity=json.loads(r['identity'])
   if identity.get('category')!='predictions' or not Path(r['path']).exists():continue
   try:self.catalog.evict(r['id'])
   except SafetyError as e:
    if 'Open reader' in str(e):continue
    raise
   try:self.catalog.guard.check('C',incoming);return
   except SafetyError as e:
    if 'C staging/readback cap' not in str(e):raise
  self.catalog.guard.check('C',incoming) # Safely stop if nothing verified is releasable.
 def close(self):self.catalog.close();super().close()

class AsyncBackup:
 def __init__(self,cfg=None):
  self.cfg=cfg or config();self.catalog=Catalog(Config.load());self.ledger=Ledger(self.cfg);self.guard=self.catalog.guard
 def publish_one(self,job_id=None,fail_after_bytes=None):
  # Atomic handoff: a queued writer record is usable only after its catalog link
  # is committed. The writer holds this same short admission lock.
  with process_lock(self.cfg.d_root/'state/cloud-runner-producer.lock'):
   if job_id is None:row=self.ledger.db.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY rowid LIMIT 1").fetchone()
   else:row=self.ledger.db.execute("SELECT * FROM jobs WHERE state='queued' AND id=?",(job_id,)).fetchone()
   if row is None:return None
   job=dict(row);matches=[dict(r) for r in self.catalog.db.execute('SELECT * FROM objects').fetchall() if json.loads(r['identity']).get('job')==job['id']]
   require(len(matches)==1,'Missing/ambiguous catalog linkage; retain primary and stop')
   record=matches[0]
  source=Path(job['path']);require(sha(source)==job['sha'],'Primary corrupt')
  target=self.catalog.cfg.replica/record['id']/source.name
  stage=self.catalog.cfg.c/'upload-staging'/(record['id']+'.runner-closed')
  self.ledger.db.execute("UPDATE jobs SET state='uploading',replica=? WHERE id=?",(str(target),job['id']))
  self.ledger.event(job['id'],'uploading')
  if target.exists():
   # No provider read of an online-only copy on recovery.
   sys.path.insert(0,str(CF.parent/'33_storage_readiness'));from cloud_metadata import inspect_file
   meta=inspect_file(target);require(meta.get('on_disk_bytes')==job['bytes'],'Existing cold replica requires independent readback, not hydration')
   require(sha(target)==job['sha'],'Recovered replica corrupt')
  else:
   with self.guard.reserve('C',2*job['bytes']):
    self.guard.check('C',job['bytes']);stage.parent.mkdir(parents=True,exist_ok=True);target.parent.mkdir(parents=True,exist_ok=True)
    offset=stage.stat().st_size if stage.exists() else 0
    require(offset<=job['bytes'],'Oversized retained partial stage; no overwrite')
    if offset:
     with source.open('rb') as src,stage.open('rb') as partial:
      for b in iter(lambda:partial.read(4*1024*1024),b''):
       require(src.read(len(b))==b,'Retained partial prefix mismatch; no truncate/delete')
    with source.open('rb') as src,stage.open('ab' if offset else 'xb') as out:
     src.seek(offset)
     for b in iter(lambda:src.read(4*1024*1024),b''):
      self.guard.check('C',len(b));out.write(b)
      if fail_after_bytes is not None:
       out.flush();os.fsync(out.fileno());raise RuntimeError('INJECTED validation-only interrupted closed-stage copy')
     out.flush();os.fsync(out.fileno())
    require(sha(stage)==job['sha'] and not target.exists(),'Closed replica mismatch/collision');os.rename(stage,target)
  self.ledger.db.execute("UPDATE jobs SET state='awaiting-readback' WHERE id=?",(job['id'],));self.ledger.event(job['id'],'awaiting-readback','Sync publication is not cloud verification')
  return {'job':job['id'],'catalog_id':record['id'],'target':str(target),'sha256':job['sha'],'bytes':job['bytes']}
 def recover(self):
  rows=self.ledger.db.execute("SELECT * FROM jobs WHERE state='uploading'").fetchall()
  for row in rows:
   self.ledger.db.execute("UPDATE jobs SET state='queued' WHERE id=?",(row['id'],));self.ledger.event(row['id'],'queued','Retry owns immutable closed-stage recovery')
 def close(self):self.catalog.close();self.ledger.close()

if __name__=='__main__':
 require(sys.argv[1:]==['--publish-validation-queue'],'Only storage-validation publication is enabled')
 worker=AsyncBackup();published=[]
 try:
  with process_lock(worker.cfg.d_root/'state/runner-validation-uploader.lock'):
   worker.recover()
   while True:
    record=worker.publish_one()
    if record is None:break
    published.append(record);print(json.dumps(record),flush=True)
  with (HERE/('publication_'+str(time.time_ns())+'.json')).open('x',encoding='utf-8') as f:json.dump({'worker_pid':os.getpid(),'objects':published,'remote_verified':False},f,indent=2)
 finally:worker.close()

