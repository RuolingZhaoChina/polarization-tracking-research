"""Local-only immutable publication and durable asynchronous backup queue.
No API in this module evicts, releases, moves or deletes primary artifacts.
"""
from pathlib import Path
from dataclasses import dataclass
import contextlib,hashlib,io,json,os,shutil,sqlite3,threading,time,uuid
HERE=Path(__file__).resolve().parent
FULL=HERE.parent/'33_full_benchmark'
MIN_FREE=10_000_000_000
class SafetyError(RuntimeError):pass

def require(ok,message):
 if not ok:raise SafetyError(message)
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def usage(root):
 return sum(p.stat().st_size for p in Path(root).rglob('*') if p.is_file() and not p.is_symlink()) if Path(root).exists() else 0
def safe(root,relative):
 rel=Path(relative);require(not rel.is_absolute() and '..' not in rel.parts and str(rel) not in ('.',''),'Unsafe relative path')
 target=(Path(root)/rel).resolve();require(target.is_relative_to(Path(root).resolve()),'Path escapes root');return target

@dataclass(frozen=True)
class Config:
 d_root:Path
 c_root:Path
 backup_root:Path
 manifests:Path
 lock:Path
 run_id:str='2026-11-07_v1'
 minimum_free:int=MIN_FREE
 features_cap:int=97_000_000_000
 originals_cap:int=1_000_000_000
 scratch_cap:int=8_000_000_000
 primary_c_cap:int=16_000_000_000
 replica_cap:int=6_000_000_000
 readback_cap:int=2_000_000_000
 shard_cap:int=2_000_000_000
 allow_training:bool=False
 @classmethod
 def load(cls,path=HERE/'config.json'):
  x=json.loads(Path(path).read_text());env=os.environ
  d=Path(env.get('EX33_LOCAL_D_ROOT',str((FULL/x['d_root_relative']).resolve())))
  c=Path(env.get('EX33_LOCAL_C_ROOT',str(Path(env['LOCALAPPDATA'])/x['c_root_under_localappdata'])))
  import sys
  sys.path.insert(0,str(FULL));from storage import StorageConfig
  old=StorageConfig.load()
  backup=Path(env.get('EX33_LOCALFIRST_BACKUP_ROOT',str(old.artifact_root/'logs'/x['backup_namespace'])))
  cfg=cls(d.resolve(),c.resolve(),backup.resolve(),old.manifest_directory,old.manifest_lock_file,**x['limits'])
  require(cfg.minimum_free>=MIN_FREE,'Cannot lower 10 GB reserve')
  require(cfg.d_root.drive.upper()=='D:' and cfg.c_root.drive.upper()=='C:','Approved D/C layout required')
  require(not cfg.d_root.is_relative_to(old.artifact_root) and not cfg.c_root.is_relative_to(old.artifact_root),'Primary storage cannot be synced')
  require(not cfg.backup_root.is_relative_to(cfg.c_root) and not cfg.c_root.is_relative_to(cfg.backup_root),'Backup and primary must be disjoint')
  require(cfg.replica_cap+cfg.readback_cap<=8_000_000_000 and cfg.scratch_cap<=8_000_000_000,'Working-set caps exceeded')
  require(cfg.shard_cap<=cfg.readback_cap,'Cannot independently read largest shard')
  return cfg
 @property
 def features(self):return self.d_root/'features'
 @property
 def originals(self):return self.d_root/'originals'
 @property
 def scratch(self):return self.d_root/'scratch'
 @property
 def primary(self):return self.c_root/'primary'
 @property
 def readbacks(self):return self.c_root/'readbacks'
 @property
 def database(self):return self.d_root/'state/queue.sqlite3'
 def artifact(self,category,relative):
  require(category in ('features','checkpoints','predictions','logs','manifests'),'Unknown artifact category')
  return safe(self.features if category=='features' else self.primary/category,relative)

class Guard:
 def __init__(self,cfg,free_reader=None):self.cfg=cfg;self.free_reader=free_reader or (lambda drive:shutil.disk_usage(drive).free);self.lock=threading.RLock()
 def manifests(self):
  x=json.loads(self.cfg.lock.read_text());require(len(x['manifests'])==73,'Wrong frozen manifest count')
  for n,h in x['manifests'].items():require(sha(safe(self.cfg.manifests,n))==h,'Frozen manifest changed: '+n)
  return {'count':73,'lock_sha256':sha(self.cfg.lock),'protocol_sha256':x['protocol_sha256']}
 def check(self,kind='scratch',incoming=0):
  require(isinstance(incoming,int) and incoming>=0,'Invalid incoming bytes')
  c=self.cfg;roots={'features':(c.features,c.features_cap),'originals':(c.originals,c.originals_cap),'scratch':(c.scratch,c.scratch_cap),'primary':(c.primary,c.primary_c_cap),'replica':(c.backup_root,c.replica_cap),'readback':(c.readbacks,c.readback_cap)}
  # Legacy live logs remain on D and are included in temporary computation usage.
  legacy=usage(FULL/'.local/scratch'/c.run_id)
  key='primary' if kind=='artifacts' else kind
  require(key in roots,'Unknown storage allocation');root,cap=roots[key]
  if key=='replica' and os.name=='nt':
   import sys
   sys.path.insert(0,str(HERE.parent/'33_storage_readiness'))
   from cloud_metadata import inspect_file
   occupied=sum(inspect_file(p)['allocated_bytes'] for p in root.rglob('*') if p.is_file() and not p.is_symlink()) if root.exists() else 0
  else:occupied=usage(root)
  require(occupied+(legacy if key=='scratch' else 0)+incoming<=cap,'Storage cap: '+key)
  dest=root.anchor
  for drive in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):
   require(self.free_reader(drive)>=c.minimum_free+1_048_576+(incoming if Path(drive).anchor==dest else 0),'10 GB reserve: '+drive)
  flag=c.d_root/'state/INTEGRITY_FAILURE.json';require(not flag.exists(),'Backup/primary integrity failure requires review')
 def require_ready(self):self.manifests();self.check();return True
 def local(self,p):
  p=Path(p).resolve();require(any(p.is_relative_to(x.resolve()) for x in (self.cfg.features,self.cfg.originals,self.cfg.primary)),'Read outside local immutable roots');return p
 def checked_hash_after_hydration(self,p):
  # Compatibility name only: this local-only implementation never hydrates cloud files.
  self.check();return sha(self.local(p))
 def checked_release(self,*args):raise SafetyError('Local-first primary eviction is disabled')

class Ledger:
 def __init__(self,cfg):
  self.cfg=cfg;cfg.database.parent.mkdir(parents=True,exist_ok=True)
  self.db=sqlite3.connect(cfg.database,timeout=10,isolation_level=None);self.db.row_factory=sqlite3.Row
  self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA synchronous=FULL')
  self.db.executescript('''CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,category TEXT,relative TEXT,path TEXT,temp TEXT,bytes INTEGER,sha TEXT,state TEXT,replica TEXT,proof TEXT,error TEXT,UNIQUE(category,relative));CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,job TEXT,state TEXT,detail TEXT,utc TEXT);''')
 def event(self,job,state,detail=''):
  self.db.execute('INSERT INTO events(job,state,detail,utc) VALUES(?,?,?,?)',(job,state,detail,time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())))
 def get(self,job):
  x=self.db.execute('SELECT * FROM jobs WHERE id=?',(job,)).fetchone();require(x is not None,'Unknown job');return dict(x)
 def close(self):self.db.close()

@contextlib.contextmanager
def process_lock(path):
 path.parent.mkdir(parents=True,exist_ok=True);f=path.open('a+b')
 if f.seek(0,2)==0:f.write(b'0');f.flush()
 f.seek(0)
 try:
  if os.name=='nt':
   import msvcrt
   msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
  else:
   import fcntl
   fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
 except OSError:f.close();raise SafetyError('Another process owns '+path.name) from None
 try:yield
 finally:
  f.seek(0)
  if os.name=='nt':msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
  else:fcntl.flock(f.fileno(),fcntl.LOCK_UN)
  f.close()

class LocalStore:
 def __init__(self,cfg,progress=None):
  self.config=cfg;self.guard=Guard(cfg);self.progress=progress or (lambda **k:None);self.ledger=Ledger(cfg);self.inventory=[]
 def recover(self):
  recovered=[]
  for row in self.ledger.db.execute("SELECT * FROM jobs WHERE state='publishing'").fetchall():
   x=dict(row);p=Path(x['path']);t=Path(x['temp'])
   if p.exists():require(sha(p)==x['sha'] and p.stat().st_size==x['bytes'],'Published primary corrupt on recovery')
   elif t.exists() and t.stat().st_size==x['bytes'] and sha(t)==x['sha']:
    self.guard.check('features' if x['category']=='features' else 'primary');os.rename(t,p)
   else:
    self.ledger.db.execute("UPDATE jobs SET state='incomplete',error='Incomplete retained temporary file' WHERE id=?",(x['id'],));self.ledger.event(x['id'],'incomplete');continue
   self.ledger.db.execute("UPDATE jobs SET state='queued' WHERE id=?",(x['id'],));self.ledger.event(x['id'],'queued','Recovered committed publication');recovered.append(x['id'])
  return recovered
 def bytes(self,category,relative,data,_fault=None):
  c=self.config;require(0<len(data)<=c.shard_cap,'Shard limit');p=c.artifact(category,relative);kind='features' if category=='features' else 'primary';digest=hashlib.sha256(data).hexdigest();job=uuid.uuid4().hex
  with self.guard.lock,process_lock(c.d_root/'state/producer.lock'):
   self.guard.check(kind,2*len(data));require(not p.exists(),'Immutable artifact already exists');p.parent.mkdir(parents=True,exist_ok=True)
   temp=p.with_name('.'+p.name+'.'+job+'.partial')
   require(self.ledger.db.execute('SELECT count(*) FROM jobs').fetchone()[0]<20000,'Queue metadata bound reached')
   self.ledger.db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?)',(job,category,relative,str(p),str(temp),len(data),digest,'publishing',None,None,None))
   with temp.open('xb') as out:
    for start in range(0,len(data),4*1024*1024):
     block=data[start:start+4*1024*1024];self.guard.check(kind,len(block));out.write(block)
     if _fault=='partial':out.flush();os.fsync(out.fileno());raise SafetyError('TEST partial write')
    out.flush();os.fsync(out.fileno())
   require(sha(temp)==digest,'Local publication hash mismatch');require(not p.exists(),'Publication collision');os.rename(temp,p)
   if _fault=='rename':raise SafetyError('TEST crash after atomic rename')
   self.ledger.event(job,'local-verified',digest);self.ledger.db.execute("UPDATE jobs SET state='queued' WHERE id=?",(job,));self.ledger.event(job,'queued')
  r={'path':str(p),'bytes':len(data),'sha256':digest,'job':job,'remote_upload_verified':False};self.inventory.append(r);return r
 def json(self,category,relative,obj):return self.bytes(category,relative,(json.dumps(obj,indent=2,allow_nan=False)+'\n').encode())
 def numpy(self,category,relative,a):
  import numpy as np
  f=io.BytesIO();np.save(f,a,allow_pickle=False);return self.bytes(category,relative,f.getvalue())
 def file(self,category,relative,path):
  require(Path(path).stat().st_size<=self.config.shard_cap,'File exceeds shard cap');return self.bytes(category,relative,Path(path).read_bytes())
 def read_array(self,path,expected_sha=None,mmap=False):
  import numpy as np
  p=self.guard.local(path);self.guard.check();require(expected_sha is None or sha(p)==expected_sha,'Local array hash mismatch');return np.load(p,mmap_mode='r' if mmap else None,allow_pickle=False)
 def verify_and_release(self,*args):raise SafetyError('Cloud-coupled cache release is not allowed in local-first mode')
 def close(self):self.ledger.close()

def configuration_digest(cfg):
 from dataclasses import asdict
 x=asdict(cfg);x.pop('allow_training',None)
 return hashlib.sha256(json.dumps(x,sort_keys=True,default=str).encode()).hexdigest()
