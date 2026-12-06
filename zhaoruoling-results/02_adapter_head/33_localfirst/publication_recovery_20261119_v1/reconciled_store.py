"""Immutable, provenance-recorded replay adoption. No browser or training launcher."""
from pathlib import Path
import sys,os,json,hashlib,io,time,uuid
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent))
from local_store import LocalStore,process_lock,require,sha,SafetyError

def exact(a,b):
 import torch
 if isinstance(a,torch.Tensor):return isinstance(b,torch.Tensor) and a.dtype==b.dtype and a.shape==b.shape and torch.equal(a,b)
 if isinstance(a,dict):return isinstance(b,dict) and a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
 if isinstance(a,(tuple,list)):return type(a)==type(b) and len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
 return type(a)==type(b) and a==b

class ReconciledStore(LocalStore):
 def __init__(self,*a,evidence_root=HERE/'adoptions',**kw):
  super().__init__(*a,**kw);self.evidence_root=Path(evidence_root)
 def bytes(self,category,relative,data,_fault=None):
  p=self.config.artifact(category,relative)
  if not p.exists():return super().bytes(category,relative,data,_fault)
  digest=hashlib.sha256(data).hexdigest();kind='features' if category=='features' else 'primary'
  with self.guard.lock,process_lock(self.config.d_root/'state/producer.lock'):
   self.guard.check(kind)
   require(p.is_file() and not p.is_symlink(),'Invalid existing publication target')
   before=p.stat();actual=sha(p)
   row=self.ledger.db.execute('SELECT * FROM jobs WHERE category=? AND relative=?',(category,relative)).fetchone()
   require(row is not None,'Untracked existing artifact: requires explicit provenance reconciliation')
   r=dict(row);require(Path(r['path']).resolve()==p.resolve() and r['bytes']==before.st_size and r['sha']==actual,'Existing publication does not match receipt')
   equal=(before.st_size==len(data) and actual==digest);method='exact-serialized-bytes'
   if not equal and category=='checkpoints':
    import torch
    old=torch.load(p,map_location='cpu',weights_only=True);new=torch.load(io.BytesIO(data),map_location='cpu',weights_only=True)
    equal=exact(old,new);method='exact-recursive-tensors-and-all-metadata'
   record={'category':category,'relative':relative,'original_path':str(p),'original_job':r,'original_size':before.st_size,'original_sha256':actual,'original_mtime_ns':before.st_mtime_ns,'replay_sha256':digest,'comparison':method,'identical':equal,'time':time.time(),'overwritten':False,'remote_verification_claimed':False}
   self.evidence_root.mkdir(parents=True,exist_ok=True);e=self.evidence_root/(r['id']+'_'+uuid.uuid4().hex+'.json')
   if not equal:
    # Store the conflicting incoming version separately. Never overwrite either copy.
    self.guard.check(kind,len(data));conflict=self.evidence_root/(r['id']+'_'+uuid.uuid4().hex+'.replay-conflict')
    with conflict.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    record['replay_conflict_path']=str(conflict)
    with e.open('x',encoding='utf-8') as f:json.dump(record,f,indent=2)
    raise SafetyError('Replay conflict; both versions retained: '+relative)
   with e.open('x',encoding='utf-8') as f:json.dump(record,f,indent=2)
   self.ledger.event(r['id'],'adopted-existing',json.dumps({'evidence':str(e),'original_sha256':actual,'replay_sha256':digest,'comparison':method}))
   require(sha(p)==actual and p.stat().st_mtime_ns==before.st_mtime_ns,'Existing artifact changed during adoption')
  receipt={'path':str(p),'bytes':before.st_size,'sha256':actual,'job':r['id'],'adopted_existing':True,'provenance':str(e),'remote_upload_verified':r['state']=='remote-verified'}
  self.inventory.append(receipt);return receipt