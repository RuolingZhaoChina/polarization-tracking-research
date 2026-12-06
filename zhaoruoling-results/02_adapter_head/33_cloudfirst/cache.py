"""Cloud-first validation cache. Never owns or deletes historical artifacts."""
from pathlib import Path
from dataclasses import dataclass
import contextlib,hashlib,json,os,shutil,sqlite3,sys,time,uuid
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'33_localfirst'))
from local_store import process_lock as _try_process_lock,SafetyError
def require(ok,msg):
 if not ok:raise SafetyError(msg)
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def usage(root):return sum(p.stat().st_size for p in Path(root).rglob('*') if p.is_file()) if Path(root).exists() else 0
@contextlib.contextmanager
def process_lock(path,timeout=10):
 deadline=time.monotonic()+timeout
 while True:
  cm=_try_process_lock(path)
  try:cm.__enter__();break
  except SafetyError:
   if time.monotonic()>=deadline:raise
   time.sleep(.02)
 try:yield
 finally:cm.__exit__(None,None,None)
@dataclass(frozen=True)
class Config:
 d:Path
 c:Path
 replica:Path
 d_cap:int=30_000_000_000
 c_cap:int=8_000_000_000
 pending_cap:int=4_000_000_000
 jobs_cap:int=20000
 verification_reserve:int=2_000_000_000
 min_free:int=10_000_000_000
 @classmethod
 def load(cls):
  sys.path.insert(0,str(HERE.parent/'33_full_benchmark'));from storage import StorageConfig
  old=StorageConfig.load();x=cls(Path(os.environ.get('EX33_CF_D_ROOT',str(HERE.parent/'33_full_benchmark/.local/cloudfirst-validation-20261114'))).resolve(),Path(os.environ.get('EX33_CF_C_ROOT',str(Path(os.environ['LOCALAPPDATA'])/'FiO-Polarization-Research/Experiment-33/cloudfirst-validation-20261114'))).resolve(),Path(os.environ.get('EX33_CF_REPLICA_ROOT',str(old.artifact_root/'logs/cloudfirst-validation-20261114'))).resolve())
  require(x.d.drive.upper()=='D:' and x.c.drive.upper()=='C:','Approved D/C roots required');require(not x.d.is_relative_to(old.artifact_root) and not x.c.is_relative_to(old.artifact_root),'Primary cache must be outside OneDrive');return x
 @property
 def cache(self):return self.d/'cache'
 @property
 def aux_cache(self):return self.c/'cache'
 @property
 def state(self):return self.d/'state'
class Guard:
 def __init__(self,cfg,free=None):self.cfg=cfg;self.free=free or (lambda p:shutil.disk_usage(p).free)
 def _rows(self):
  import psutil
  p=self.cfg.state/'space_reservations.json';rows=json.loads(p.read_text()) if p.exists() else {};kept={}
  for k,r in rows.items():
   try:alive=abs(psutil.Process(r['pid']).create_time()-r['created'])<.01
   except psutil.NoSuchProcess:alive=False
   except psutil.AccessDenied:alive=True
   if alive:kept[k]=r
  return kept
 def _save(self,rows):
  p=self.cfg.state/'space_reservations.json';t=p.with_name(p.name+'.'+uuid.uuid4().hex+'.new')
  with t.open('x',encoding='utf-8') as f:json.dump(rows,f);f.flush();os.fsync(f.fileno())
  os.replace(t,p)
 def _check(self,where,incoming,rows,verification=False):
  c=self.cfg;require(c.min_free>=10_000_000_000,'Cannot lower 10 GB floor');require(incoming>=0,'Negative allocation');reserved={d:sum(r['bytes'] for r in rows.values() if r['where']==d) for d in ('C','D')}
  for disk in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):require(self.free(disk)>=c.min_free+1_048_576+reserved[disk[0]]+(incoming if disk[0]==where else 0),'10 GB reserve: '+disk)
  used_d=usage(c.d)
  if os.name=='nt':
   sys.path.insert(0,str(HERE.parent/'33_storage_readiness'))
   from cloud_metadata import inspect_file
   replica_bytes=sum(inspect_file(p)['allocated_bytes'] for p in c.replica.rglob('*') if p.is_file()) if c.replica.exists() else 0
  else:replica_bytes=usage(c.replica)
  used_c=usage(c.c)+replica_bytes
  require(used_d+reserved['D']+(incoming if where=='D' else 0)<=c.d_cap,'D cache cap')
  cap_c=c.c_cap if verification or where!='C' else c.c_cap-c.verification_reserve
  require(used_c+reserved['C']+(incoming if where=='C' else 0)<=cap_c,'C staging/readback cap or verification headroom')
 def check(self,where='D',incoming=0,verification=False):
  for disk in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):require(self.free(disk)>=self.cfg.min_free+1_048_576,'10 GB reserve: '+disk)
  self.cfg.state.mkdir(parents=True,exist_ok=True)
  with process_lock(self.cfg.state/'space.lock'):self._check(where,incoming,self._rows(),verification)
 @contextlib.contextmanager
 def reserve(self,where,incoming,verification=False):
  import psutil
  self.check(where,incoming,verification);key=uuid.uuid4().hex
  with process_lock(self.cfg.state/'space.lock'):
   rows=self._rows();self._check(where,incoming,rows,verification);rows[key]={'where':where,'bytes':incoming,'pid':os.getpid(),'created':psutil.Process().create_time()};self._save(rows)
  try:yield
  finally:
   with process_lock(self.cfg.state/'space.lock'):
    rows=self._rows();rows.pop(key,None);self._save(rows)
class Catalog:
 def __init__(self,cfg):
  self.cfg=cfg;self.guard=Guard(cfg);self.guard.check();cfg.state.mkdir(parents=True,exist_ok=True)
  self.db=sqlite3.connect(cfg.state/'catalog.sqlite3',timeout=10,isolation_level=None);self.db.row_factory=sqlite3.Row;self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA synchronous=FULL')
  self.db.executescript('''CREATE TABLE IF NOT EXISTS objects(id TEXT PRIMARY KEY,path TEXT,bytes INTEGER,sha TEXT,identity TEXT,kind TEXT,pinned INTEGER,protected INTEGER,state TEXT,proof TEXT);CREATE TABLE IF NOT EXISTS readers(id TEXT PRIMARY KEY,object_id TEXT,pid INTEGER,created REAL);CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,object_id TEXT,event TEXT,detail TEXT,stamp REAL);''')
 def event(self,key,name,detail=''):self.db.execute('INSERT INTO events(object_id,event,detail,stamp) VALUES(?,?,?,?)',(key,name,detail,time.time()))
 def get(self,key):
  row=self.db.execute('SELECT * FROM objects WHERE id=?',(key,)).fetchone();require(row is not None,'Unknown object');return dict(row)
 def register(self,path,identity,kind='feature',pinned=True,protected=False):
  with process_lock(self.cfg.state/'registration.lock'):
   p=Path(path).resolve();require(kind in ('feature','checkpoint','output'),'Unknown artifact kind')
   require(p.is_file() and any(p.is_relative_to(root.resolve()) for root in (self.cfg.cache,self.cfg.aux_cache)),'Only new owned cache files may be registered')
   if kind=='feature':require(p.is_relative_to(self.cfg.cache.resolve()),'Feature cache belongs on D')
   if kind=='checkpoint':protected=True;pinned=True
   require(self.db.execute('SELECT count(*) FROM objects').fetchone()[0]<self.cfg.jobs_cap,'Queue job limit')
   pending=self.db.execute('SELECT coalesce(sum(bytes),0) FROM objects WHERE proof IS NULL').fetchone()[0];size=p.stat().st_size;require(pending+size<=self.cfg.pending_cap,'Unverified queue byte limit');self.guard.check()
   key=uuid.uuid4().hex;h=sha(p);self.db.execute('INSERT INTO objects VALUES(?,?,?,?,?,?,?,?,?,?)',(key,str(p),size,h,json.dumps(identity,sort_keys=True),kind,int(pinned),int(protected),'LOCAL_UNVERIFIED',None));self.event(key,'registered',h);return key
 def pin(self,key,pinned):
  r=self.get(key);require(not r['protected'] or pinned,'Protected checkpoints cannot be unpinned');self.db.execute('UPDATE objects SET pinned=? WHERE id=?',(int(pinned),key))
 def independently_verify(self,key,download,acquisition):
  r=self.get(key);p=Path(download).resolve();require(p.is_file(),'Independent download missing')
  require(not p.is_relative_to(self.cfg.cache.resolve()) and not p.is_relative_to(self.cfg.replica.resolve()),'Readback cannot be cache or synced replica')
  require(acquisition.get('method') in ('authenticated-onedrive-web-download','authenticated-Graph-content-download'),'No real cloud acquisition evidence')
  require(acquisition.get('cloud_url','').startswith('PRIVATE_CLOUD_LOCATION_REDACTED'),'Wrong school tenant')
  require(p.stat().st_size==r['bytes'] and sha(p)==r['sha'],'Independent cloud SHA-256 mismatch')
  proof={'bytes':r['bytes'],'sha256':r['sha'],'download':str(p),'acquisition':acquisition,'verified_at':time.time(),'independent_cloud':True}
  self.db.execute('UPDATE objects SET state=?,proof=? WHERE id=?',('REMOTE_VERIFIED',json.dumps(proof),key));self.event(key,'remote-verified',r['sha']);return proof
 @contextlib.contextmanager
 def reader(self,key):
  import psutil
  token=uuid.uuid4().hex
  with process_lock(self.cfg.state/(key+'.lock')):
   r=self.get(key);p=Path(r['path']);require(p.is_file() and sha(p)==r['sha'],'Cache missing/corrupt; verified restore required')
   f=p.open('rb');self.db.execute('INSERT INTO readers VALUES(?,?,?,?)',(token,key,os.getpid(),psutil.Process().create_time()))
  try:yield f
  finally:
   f.close()
   with process_lock(self.cfg.state/(key+'.lock')):self.db.execute('DELETE FROM readers WHERE id=?',(token,))
 @contextlib.contextmanager
 def array_reader(self,key):
  import numpy as np
  with self.reader(key):
   a=np.load(self.get(key)['path'],mmap_mode='r',allow_pickle=False)
   try:yield a
   finally:
    if getattr(a,'_mmap',None) is not None:a._mmap.close()
 def clear_dead_readers(self):
  import psutil
  cleared=0
  for row in self.db.execute('SELECT * FROM readers').fetchall():
   try:dead=abs(psutil.Process(row['pid']).create_time()-row['created'])>.01
   except psutil.NoSuchProcess:dead=True
   except psutil.AccessDenied:dead=False
   if dead:self.db.execute('DELETE FROM readers WHERE id=?',(row['id'],));cleared+=1
  return cleared
 def evict(self,key):
  with process_lock(self.cfg.state/(key+'.lock')):
   r=self.get(key);p=Path(r['path']);require(not r['protected'],'Protected checkpoint eviction forbidden');require(not r['pinned'],'Active/pinned object cannot be evicted')
   require(self.db.execute('SELECT count(*) FROM readers WHERE object_id=?',(key,)).fetchone()[0]==0,'Open reader prevents eviction')
   require(r['proof'] and json.loads(r['proof']).get('independent_cloud') is True,'Independent verification required before deletion');require(r['state']=='REMOTE_VERIFIED','Invalid eviction state')
   require(any(p.is_relative_to(root.resolve()) for root in (self.cfg.cache,self.cfg.aux_cache)) and p.is_file() and sha(p)==r['sha'],'Owned cache integrity failure')
   p.unlink();self.db.execute('UPDATE objects SET state=? WHERE id=?',('REMOTE_ONLY',key));self.event(key,'evicted-after-independent-verification',r['sha'])
 def restore(self,key,independent_download,acquisition):
  with process_lock(self.cfg.state/(key+'.lock')):
   r=self.get(key);p=Path(r['path']);require(not p.exists() and r['proof'],'Refuse overwrite or unverified restore');src=Path(independent_download).resolve();require(not src.is_relative_to(self.cfg.replica.resolve()),'Restore cannot hydrate a synced copy')
   require(acquisition.get('method') in ('authenticated-onedrive-web-download','authenticated-Graph-content-download'),'Independent restore required');require(acquisition.get('cloud_url','').startswith('PRIVATE_CLOUD_LOCATION_REDACTED'),'Wrong tenant')
   require(src.stat().st_size==r['bytes'] and sha(src)==r['sha'],'Restoration download hash mismatch');self.guard.check(p.drive[0],r['bytes'])
   with self.guard.reserve(p.drive[0],r['bytes']):
    temp=p.with_name('.'+p.name+'.'+uuid.uuid4().hex+'.restore')
    with src.open('rb') as f,temp.open('xb') as out:
     for b in iter(lambda:f.read(4*1024*1024),b''):self.guard.check(p.drive[0],len(b));out.write(b)
     out.flush();os.fsync(out.fileno())
    require(sha(temp)==r['sha'] and not p.exists(),'Restoration race/hash failure');os.rename(temp,p);self.db.execute('UPDATE objects SET state=? WHERE id=?',('REMOTE_VERIFIED',key));self.event(key,'restored-and-verified',r['sha'])
 def release_verified_replica(self,key):
  r=self.get(key);require(r['proof'] and json.loads(r['proof']).get('independent_cloud') is True,'Independent cloud proof required before replica release');require(r['kind']!='checkpoint','Checkpoint replicas remain retained conservatively')
  target=(self.cfg.replica/key/Path(r['path']).name).resolve();require(target.is_relative_to(self.cfg.replica.resolve()) and target.is_file(),'Replica ownership/missing file')
  sys.path.insert(0,str(HERE.parent/'33_storage_readiness'));from cloud_metadata import inspect_file
  meta=inspect_file(target);require(meta.get('in_sync_state')==1 and meta.get('modified_bytes')==0,'Replica not clean/in sync')
  if meta.get('on_disk_bytes')==0:return {'already_released':True,'content_read':False}
  require(meta.get('on_disk_bytes',-1)>=r['bytes'] and sha(target)==r['sha'],'Resident replica bytes changed')
  import subprocess
  subprocess.run(['attrib','+U','-P',str(target)],check=True,capture_output=True)
  deadline=time.monotonic()+60
  while inspect_file(target).get('on_disk_bytes')!=0:
   require(time.monotonic()<deadline,'Verified replica release timed out');self.guard.check();time.sleep(1)
  self.event(key,'verified-replica-cache-released','Cloud object retained; no provider content readback used')
  return {'released':True,'independent_verification_preceded_release':True,'zero_local_data_readback_used':False,'cloud_deleted':False,'allocated_bytes_after':inspect_file(target)['allocated_bytes']}
 def discard_verified_readback(self,key,dry_run=True):
  r=self.get(key);require(r['proof'],'Unverified readback cannot be discarded');proof=json.loads(r['proof']);require(proof.get('independent_cloud') is True,'No independent cloud proof')
  p=Path(proof['download']).resolve();require(p.is_relative_to((self.cfg.c/'readbacks').resolve()) and p.is_file(),'Not an owned readback cache file')
  require(p.stat().st_size==r['bytes'] and sha(p)==r['sha'],'Readback changed since verification')
  if r['protected']:require(Path(r['path']).is_file() and sha(r['path'])==r['sha'],'Protected recovery source must remain local')
  if not dry_run:p.unlink();self.event(key,'verified-readback-cache-discarded',r['sha'])
  return {'authorized':True,'dry_run':dry_run,'bytes':r['bytes'],'primary_and_cloud_untouched':True}
 def reconcile(self):
  for row in self.db.execute('SELECT * FROM objects').fetchall():
   r=dict(row)
   if not Path(r['path']).exists():require(r['proof'],'Lost unverified primary');self.db.execute('UPDATE objects SET state=? WHERE id=?',('REMOTE_ONLY',r['id']))
  return self.clear_dead_readers()
 def close(self):self.db.close()