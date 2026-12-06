"""Bounded, immutable upload queue. Never deletes/releases sources or local copies.

Graph transport uses EX33_GRAPH_TOKEN from the process environment, never browser
cookies. Sync transport uses the unchanged ArtifactStore and requires a separate
authenticated browser download before a remote-verified receipt can be recorded.
The benchmark does not import or invoke this recovery tool.
"""
from pathlib import Path
from dataclasses import replace
import argparse,datetime,hashlib,json,os,shutil,sqlite3,sys,time,uuid,urllib.request,urllib.error,urllib.parse
HERE=Path(__file__).resolve().parent
FULL=HERE.parent/'33_full_benchmark'
sys.path.insert(0,str(FULL))
from storage import StorageConfig,StorageGuard,sha_stream,require

class UploadBlocked(RuntimeError):pass

def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()

def download_hash(stream,destination,expected_bytes,guard):
 """Retain the independent download; never hydrate/release the source to verify it."""
 h=hashlib.sha256();n=0
 with Path(destination).open('xb') as out:
  while True:
   block=stream.read(1024*1024)
   if not block:break
   n+=len(block);require(n<=expected_bytes,'Remote download exceeds declared size');guard(n)
   out.write(block);h.update(block)
  out.flush();os.fsync(out.fileno())
 require(n==expected_bytes,'Remote download size mismatch')
 return h.hexdigest()

class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):return None

class GraphTransport:
 """Explicit, authenticated upload and independent HTTPS download; no token logging."""
 name='graph'
 def __init__(self,drive_id,parent_id,token=None):
  self.drive=urllib.parse.quote(drive_id,safe='');self.parent=urllib.parse.quote(parent_id,safe='')
  self.token=token or os.environ.get('EX33_GRAPH_TOKEN')
  if not self.token:raise UploadBlocked('EX33_GRAPH_TOKEN is absent; authentication required; no upload attempted')
 def request(self,url,method='GET',payload=None,headers=None,authenticated=True):
  require(url.startswith('https://'),'HTTPS required')
  h=dict(headers or {})
  if authenticated:
   require(url.startswith('https://graph.microsoft.com/v1.0/'),'Refuse bearer token outside Graph')
   h['Authorization']='Bearer '+self.token
  if isinstance(payload,dict):payload=json.dumps(payload).encode();h['Content-Type']='application/json'
  try:
   with urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(url,data=payload,headers=h,method=method),timeout=60) as response:
    body=response.read();return json.loads(body) if body else {}
  except urllib.error.HTTPError as e:raise UploadBlocked('Remote HTTP status '+str(e.code)) from None
  except (urllib.error.URLError,TimeoutError):raise UploadBlocked('Remote connection failed; queue retained') from None
 def upload(self,path,name,guard):
  base='https://graph.microsoft.com/v1.0/drives/'+self.drive
  session=self.request(base+'/items/'+self.parent+':/'+urllib.parse.quote(name,safe='')+':/createUploadSession','POST',{'item':{'@microsoft.graph.conflictBehavior':'fail','name':name}})
  url=session['uploadUrl'];size=Path(path).stat().st_size;sent=0;result=None
  require(size>0,'Zero-sized Graph objects not supported by this upload-session adapter')
  with Path(path).open('rb') as source:
   while True:
    block=source.read(320*1024*16)
    if not block:break
    guard(0)
    result=self.request(url,'PUT',block,{'Content-Length':str(len(block)),'Content-Range':f'bytes {sent}-{sent+len(block)-1}/{size}'},authenticated=False)
    sent+=len(block)
  require(result is not None and 'id' in result and sent==size,'Upload has not committed a remote object')
  return {'drive_id':urllib.parse.unquote(self.drive),'item_id':result['id'],'bytes':result.get('size'),'etag':result.get('eTag'),'transport':self.name}
 def download(self,remote,destination,size,guard):
  item=urllib.parse.quote(remote['item_id'],safe='')
  obj=self.request('https://graph.microsoft.com/v1.0/drives/'+self.drive+'/items/'+item)
  require(obj.get('size')==size,'Remote metadata size mismatch')
  require(obj.get('id')==remote['item_id'],'Remote object identity mismatch')
  if remote.get('etag'):require(obj.get('eTag')==remote['etag'],'Remote object changed before verification')
  url=obj.get('@microsoft.graph.downloadUrl');require(isinstance(url,str) and url.startswith('https://'),'Missing HTTPS download URL')
  try:
   # This preauthenticated content URL receives no Graph Authorization header.
   with urllib.request.urlopen(url,timeout=60) as stream:return download_hash(stream,destination,size,guard)
  except urllib.error.HTTPError as e:raise UploadBlocked('Download HTTP status '+str(e.code)) from None
  except (urllib.error.URLError,TimeoutError):raise UploadBlocked('Remote readback failed; local copies retained') from None

class Queue:
 def __init__(self,directory,cfg=None,pending_cap=1_000_000_000,shard_cap=512_000_000,free_reader=None):
  self.cfg=cfg or StorageConfig.load();self.root=Path(directory).resolve()
  require(self.root.is_relative_to(HERE.resolve()),'Queue must remain under personal recovery directory')
  require(0<shard_cap<=self.cfg.maximum_shard_bytes and shard_cap<=pending_cap<=self.cfg.maximum_scratch_bytes,'Unsafe queue bounds')
  self.pending_cap=pending_cap;self.shard_cap=shard_cap;self.free_reader=free_reader or (lambda p:shutil.disk_usage(p).free)
  self.guard=StorageGuard(self.cfg);self.guard.require_ready();self.root.mkdir(parents=True,exist_ok=True)
  self.lockfile=(self.root/'writer.lock').open('a+b')
  if self.lockfile.seek(0,2)==0:self.lockfile.write(b'0');self.lockfile.flush()
  self.lockfile.seek(0)
  try:
   if os.name=='nt':
    import msvcrt
    msvcrt.locking(self.lockfile.fileno(),msvcrt.LK_NBLCK,1)
   else:
    import fcntl
    fcntl.flock(self.lockfile.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
  except OSError:
   self.lockfile.close();raise UploadBlocked('Another uploader owns this queue') from None
  self.db=sqlite3.connect(self.root/'queue.sqlite3');self.db.row_factory=sqlite3.Row
  self.db.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,source TEXT NOT NULL,snapshot TEXT NOT NULL,bytes INTEGER NOT NULL,sha256 TEXT NOT NULL,state TEXT NOT NULL CHECK(state IN (\'local-verified\',\'uploading\',\'remote-verified\')),created_utc TEXT NOT NULL,remote TEXT,receipt TEXT,last_error TEXT)')
  self.db.commit()
  try:self.capacity(0)
  except BaseException:self.close();raise
 def capacity(self,incoming):
  require(incoming>=0,'Negative capacity request')
  for drive in {self.cfg.artifact_root.anchor,self.cfg.repository_root.anchor,self.root.anchor}:
   require(self.free_reader(drive)>=self.cfg.minimum_free_bytes+incoming+1_048_576,'10 GB free-space guard: '+drive)
  # Metadata-only accounting for own recovery tree and existing managed scratch.
  recovery=sum(p.stat().st_size for p in HERE.rglob('*') if p.is_file())
  scratch=sum(p.stat().st_size for p in (self.cfg.scratch_root/self.cfg.run_id).rglob('*') if p.is_file())
  require(recovery+scratch+incoming<=self.cfg.maximum_scratch_bytes,'8 GB local scratch/recovery cap')
  self.guard.check('artifacts',0)
  recovery_cfg=replace(self.cfg,run_id='2026-11-09-recovery-v1')
  usage=self.guard._metadata_usage()
  recovery_usage=StorageGuard(recovery_cfg)._metadata_usage()
  require(usage['artifacts']+recovery_usage['artifacts']+incoming<=self.cfg.maximum_local_artifact_bytes,'60 GB combined artifact-residency cap')
  require(recovery+scratch+recovery_usage['scratch']+incoming<=self.cfg.maximum_scratch_bytes,'8 GB combined scratch/recovery cap')
 def event(self,job,state,**details):
  self.capacity(4096)
  with (self.root/'events.jsonl').open('a',encoding='utf-8') as f:
   f.write(json.dumps({'utc':utc(),'job':job,'state':state,**details},allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())
 def get(self,job):
  x=self.db.execute('SELECT * FROM jobs WHERE id=?',(job,)).fetchone();require(x is not None,'Unknown upload job');return dict(x)
 def enqueue(self,source):
  source=Path(source).resolve();require(source.is_file(),'Source missing')
  allowed=source.is_relative_to(HERE.resolve()) or any(source.is_relative_to((self.cfg.artifact_root/c/self.cfg.run_id).resolve()) for c in ('features','checkpoints','predictions','logs','manifests'))
  require(allowed and not source.is_relative_to(self.root),'Source outside permitted immutable recovery/run roots')
  n=source.stat().st_size;require(0<n<=self.shard_cap,'Shard limit or empty input')
  pending=self.db.execute("SELECT coalesce(sum(bytes),0) FROM jobs WHERE state!='remote-verified'").fetchone()[0]
  require(pending+n<=self.pending_cap,'Backpressure: pending-byte cap reached')
  self.capacity(n*2);digest=sha_stream(source);job=uuid.uuid4().hex;snapshot=self.root/(job+source.suffix)
  with source.open('rb') as src,snapshot.open('xb') as dst:
   for block in iter(lambda:src.read(1024*1024),b''):self.capacity(len(block));dst.write(block)
   dst.flush();os.fsync(dst.fileno())
  require(snapshot.stat().st_size==n and sha_stream(snapshot)==digest and sha_stream(source)==digest,'Source changed while staging')
  self.db.execute('INSERT INTO jobs(id,source,snapshot,bytes,sha256,state,created_utc) VALUES(?,?,?,?,?,?,?)',(job,str(source),str(snapshot),n,digest,'local-verified',utc()));self.db.commit();self.event(job,'local-verified',bytes=n,sha256=digest)
  return job
 def publish(self,job,transport):
  row=self.get(job);require(row['state']=='local-verified','Refuse duplicate/restarted publication; reconcile existing remote object first')
  require(self.db.execute("SELECT count(*) FROM jobs WHERE state='uploading'").fetchone()[0]==0,'Backpressure: another unverified upload is active')
  self.capacity(row['bytes']);require(sha_stream(Path(row['snapshot']))==row['sha256'],'Snapshot changed')
  self.db.execute("UPDATE jobs SET state='uploading' WHERE id=?",(job,));self.db.commit();self.event(job,'uploading',transport=transport.name)
  try:
   remote=transport.upload(Path(row['snapshot']),job+Path(row['snapshot']).suffix,self.capacity)
   self.db.execute('UPDATE jobs SET remote=? WHERE id=?',(json.dumps(remote),job));self.db.commit()
   return remote
  except Exception as e:
   # Avoid storing potentially sensitive transport exception strings/URLs.
   self.db.execute('UPDATE jobs SET last_error=? WHERE id=?',(type(e).__name__,job));self.db.commit();self.event(job,'uploading',blocked=True,error_type=type(e).__name__);raise
 def verify(self,job,transport):
  row=self.get(job);require(row['state']=='uploading' and row['remote'],'No committed remote object to verify')
  self.capacity(row['bytes']);destination=self.root/(job+'-download-'+uuid.uuid4().hex+Path(row['snapshot']).suffix)
  actual=transport.download(json.loads(row['remote']),destination,row['bytes'],self.capacity)
  require(actual==row['sha256'] and sha_stream(destination)==row['sha256'],'Remote SHA-256 mismatch; all copies retained')
  require(sha_stream(Path(row['snapshot']))==row['sha256'] and sha_stream(Path(row['source']))==row['sha256'],'Local bytes changed during transfer')
  receipt={'utc':utc(),'authenticated_remote_verified':True,'sha256':actual,'bytes':row['bytes'],'remote':json.loads(row['remote']),'download_path':str(destination),'local_source_retained':True,'snapshot_retained':True,'release_performed':False}
  self.db.execute("UPDATE jobs SET state='remote-verified',receipt=?,last_error=NULL WHERE id=?",(json.dumps(receipt),job));self.db.commit();self.event(job,'remote-verified',sha256=actual)
  return receipt
 def close(self):
  self.db.close()
  if os.name=='nt':
   import msvcrt
   self.lockfile.seek(0);msvcrt.locking(self.lockfile.fileno(),msvcrt.LK_UNLCK,1)
  else:
   import fcntl
   fcntl.flock(self.lockfile.fileno(),fcntl.LOCK_UN)
  self.lockfile.close()

class SyncTransport:
 """Publication only. Verification requires an actual authenticated web download."""
 name='onedrive-sync-plus-browser'
 def __init__(self,cfg=None):self.cfg=cfg or StorageConfig.load()
 def upload(self,path,name,guard):
  from benchmark_io import ArtifactStore
  store=ArtifactStore(replace(self.cfg,run_id='2026-11-09-recovery-v1'),lambda **x:None)
  guard(path.stat().st_size);r=store.file('logs','immutable-uploader/'+name,path)
  return {'transport':self.name,'local_publish_path':r['path'],'sha256':r['sha256'],'bytes':r['bytes'],'remote_upload_verified':False}
 def download(self,remote,destination,size,guard):
  raise UploadBlocked('Authenticated browser readback is required; local sync metadata is insufficient')

class BrowserReadback:
 name='authenticated-browser-readback'
 def __init__(self,download,evidence):
  self.download_path=Path(download).resolve();self.evidence=json.loads(Path(evidence).read_text())
  require(self.evidence.get('method')=='authenticated-onedrive-web-download','Missing browser acquisition record')
  require(self.evidence.get('cloud_url','').startswith('PRIVATE_CLOUD_LOCATION_REDACTED'),'Wrong tenant')
  require(Path(self.evidence.get('download_path','')).resolve()==self.download_path,'Acquisition path mismatch')
 def download(self,remote,destination,size,guard):
  require(self.evidence.get('local_publish_path')==remote.get('local_publish_path'),'Acquisition belongs to a different object')
  require(self.download_path.is_file() and self.download_path.stat().st_size==size,'Web download missing or wrong size')
  with self.download_path.open('rb') as src:return download_hash(src,destination,size,guard)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--queue',type=Path,default=HERE/'.local/upload-queue')
 sub=p.add_subparsers(dest='command',required=True)
 e=sub.add_parser('enqueue');e.add_argument('source',type=Path)
 s=sub.add_parser('status')
 u=sub.add_parser('publish');u.add_argument('job');u.add_argument('--backend',choices=('graph','sync'),required=True);u.add_argument('--drive-id');u.add_argument('--parent-id')
 v=sub.add_parser('verify');v.add_argument('job');v.add_argument('--backend',choices=('graph','browser'),required=True);v.add_argument('--drive-id');v.add_argument('--parent-id');v.add_argument('--download',type=Path);v.add_argument('--evidence',type=Path)
 a=p.parse_args();q=Queue(a.queue)
 try:
  if a.command=='enqueue':print(q.enqueue(a.source))
  elif a.command=='status':print(json.dumps([dict(x) for x in q.db.execute('SELECT id,bytes,sha256,state,last_error FROM jobs')],indent=2))
  elif a.command=='publish':
   t=SyncTransport(q.cfg) if a.backend=='sync' else GraphTransport(a.drive_id or '',a.parent_id or '');print(json.dumps(q.publish(a.job,t),indent=2))
  else:
   t=BrowserReadback(a.download,a.evidence) if a.backend=='browser' else GraphTransport(a.drive_id or '',a.parent_id or '');print(json.dumps(q.verify(a.job,t),indent=2))
 finally:q.close()
if __name__=='__main__':main()