"""Synchronous bounded immutable publication with backed-up remote readback."""
from pathlib import Path
import sys,os,time,json,sqlite3,subprocess,uuid
from benchmark_io import ArtifactStore
from storage import require,sha_stream
from cloud_metadata import inspect_file
class VerifiedStore(ArtifactStore):
 def __init__(self,cfg,progress,out,namespace,originals):
  super().__init__(cfg,progress);self.out=out;self.namespace=namespace;self.inventory=list(originals)
  self.db=sqlite3.connect(out/'publication.sqlite3');self.db.execute('CREATE TABLE jobs(path TEXT PRIMARY KEY,source TEXT,bytes INTEGER,sha TEXT,state TEXT,proof TEXT)');self.db.commit()
 def wait(self,path,condition,label):
  deadline=time.monotonic()+180;last=0
  while True:
   self.guard.check('artifacts',0);m=inspect_file(path)
   if condition(m):return m
   require(time.monotonic()<deadline,'Remote verification timeout: '+label+' '+str(path))
   if time.monotonic()-last>15:self.progress(stage='remote_verification',artifact=path.name,verification_stage=label);last=time.monotonic()
   time.sleep(1)
 def bytes(self,category,relative,data):
  require(0<len(data)<=self.config.maximum_shard_bytes,'Invalid shard')
  # One synchronous shard in flight; its backup remains until actual readback succeeds.
  require(not self.db.execute("SELECT 1 FROM jobs WHERE state!='remote-verified'").fetchone(),'Unverified publication pending')
  require(len(data)<=1_000_000_000,'Pending upload cap')
  stage=self.guard.checked_write_scratch('resume-backups/'+uuid.uuid4().hex+'.part',(data[i:i+8*1024*1024] for i in range(0,len(data),8*1024*1024)),len(data))
  source=Path(stage['path']);key=category+'/'+relative
  self.db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?)',(key,str(source),len(data),stage['sha256'],'local-verified',None));self.db.commit()
  r=self.guard.checked_copy(source,category,self.namespace+'/'+relative)
  self.db.execute("UPDATE jobs SET state='uploading' WHERE path=?",(key,));self.db.commit()
  p=Path(r['path']);initial=self.wait(p,lambda m:m.get('in_sync_state')==1 and m.get('modified_bytes')==0 and m.get('validated_bytes',0)>=len(data),'upload')
  require(sha_stream(source)==r['sha256'],'Backup changed')
  subprocess.run(['attrib','+U','-P',str(p)],check=True,capture_output=True)
  zero=self.wait(p,lambda m:m.get('on_disk_bytes')==0,'zero-local-data')
  actual=self.guard.checked_hash_after_hydration(p)
  require(actual==r['sha256']==sha_stream(source),'Remote readback SHA-256 mismatch')
  proof={'local_path':str(p),'bytes':r['bytes'],'sha256':actual,'authenticated_remote_verified':True,'verification_method':'OneDrive zero-local-data authenticated provider download with separate retained scratch backup','initial_upload_metadata':initial,'zero_local_data_metadata':zero,'independent_browser_download':False}
  self.db.execute("UPDATE jobs SET state='remote-verified',proof=? WHERE path=?",(json.dumps(proof),key));self.db.commit()
  r.update(remote_upload_verified=True,remote_proof=proof);self.inventory.append(r)
  require(source.is_relative_to(self.config.scratch_root/self.config.run_id),'Unsafe new scratch cleanup')
  source.unlink() # Only this new closed backup, after remote SHA verification; never originals.
  return r
 def verify_and_release(self,r):
  proof=r.get('remote_proof')
  require(proof and proof['authenticated_remote_verified'],'No remote proof for release')
  self.guard.checked_release(Path(r['path']),proof)
  self.wait(Path(r['path']),lambda m:m.get('on_disk_bytes')==0,'verified-cache-release')
  return proof