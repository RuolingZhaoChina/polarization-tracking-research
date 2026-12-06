"""Recovery-specific fault tests; simulated transports are NOT cloud evidence."""
from pathlib import Path
import io,json,sys,hashlib,os
from bounded_uploader import Queue,UploadBlocked,GraphTransport,download_hash
HERE=Path(__file__).resolve().parent

def main():
 root=HERE/'.local/uploader-tests-v2';root.mkdir(parents=True,exist_ok=False)
 source=root/'source.bin';source.write_bytes(b'closed immutable shard\n'*16);checks=[]
 def check(name,ok):
  checks.append({'check':name,'passed':bool(ok)});assert ok,name
 def blocked(name,f):
  try:f()
  except (RuntimeError,AssertionError,ValueError,TypeError):check(name,True)
  else:check(name,False)
 class MemoryTransport:
  name='SIMULATED-NOT-CLOUD'
  def __init__(self,bad=False):self.bad=bad
  def upload(self,path,name,guard):guard(0);self.bytes=path.read_bytes();return {'test_only':True,'object_id':name,'bytes':len(self.bytes)}
  def download(self,remote,destination,size,guard):return download_hash(io.BytesIO((b'X'+self.bytes[1:]) if self.bad else self.bytes),destination,size,guard)
 n=source.stat().st_size;original=source.read_bytes();q=Queue(root/'success',pending_cap=n*2,shard_cap=n)
 try:
  job=q.enqueue(source);check('initial_state_local_verified',q.get(job)['state']=='local-verified')
  blocked('exclusive_queue_writer',lambda:Queue(root/'success',pending_cap=n*2,shard_cap=n))
  blocked('reject_oversized_shard',lambda:q.enqueue(HERE/'bounded_uploader.py'))
  blocked('no_remote_verification_before_publication',lambda:q.verify(job,MemoryTransport()))
  t=MemoryTransport();q.publish(job,t);check('published_state_uploading',q.get(job)['state']=='uploading')
  blocked('no_duplicate_publication',lambda:q.publish(job,t))
  second=q.enqueue(source);blocked('one_active_unverified_upload',lambda:q.publish(second,MemoryTransport()))
  blocked('bounded_pending_queue',lambda:q.enqueue(source))
  receipt=q.verify(job,t);check('readback_marks_remote_verified',q.get(job)['state']=='remote-verified')
  check('source_and_snapshot_retained',source.exists() and Path(q.get(job)['snapshot']).exists() and source.read_bytes()==original)
  check('readback_sha_is_actual_bytes',receipt['sha256']==hashlib.sha256(original).hexdigest())
  check('release_never_performed',receipt['release_performed'] is False)
  q.publish(second,t)
  before=source.stat().st_size;q.free_reader=lambda p:9_999_999_999
  blocked('C_D_free_space_guard',lambda:q.verify(second,t));check('guard_keeps_uploading_state',q.get(second)['state']=='uploading')
 finally:q.close()
 q=Queue(root/'mismatch',pending_cap=n*2,shard_cap=n)
 try:
  job=q.enqueue(source);t=MemoryTransport(bad=True);q.publish(job,t)
  blocked('reject_remote_sha_mismatch',lambda:q.verify(job,t));check('mismatch_keeps_local_copies',source.read_bytes()==original and Path(q.get(job)['snapshot']).exists() and q.get(job)['state']=='uploading')
 finally:q.close()
 q=Queue(root/'tamper',pending_cap=n*2,shard_cap=n)
 try:
  job=q.enqueue(source);snapshot=Path(q.get(job)['snapshot']);snapshot.write_bytes(b'T'+original[1:])
  blocked('reject_changed_snapshot',lambda:q.publish(job,MemoryTransport()))
 finally:q.close()
 class FailTransport:
  name='SIMULATED-FAILURE'
  def upload(self,*args):raise UploadBlocked('test network failure')
 q=Queue(root/'network',pending_cap=n*2,shard_cap=n)
 try:
  job=q.enqueue(source);blocked('network_failure_fails_closed',lambda:q.publish(job,FailTransport()));check('failure_preserves_snapshot_and_state',Path(q.get(job)['snapshot']).exists() and q.get(job)['state']=='uploading')
 finally:q.close()
 blocked('queue_path_confinement',lambda:Queue(HERE.parent/'outside-recovery'))
 saved=os.environ.pop('EX33_GRAPH_TOKEN',None)
 try:blocked('Graph_requires_explicit_authentication',lambda:GraphTransport('test-drive','test-parent'))
 finally:
  if saved is not None:os.environ['EX33_GRAPH_TOKEN']=saved
 report={'passed':all(x['passed'] for x in checks),'checks':checks,'count':len(checks),'transport':'SIMULATED ONLY; no live cloud claim','existing_artifacts_modified':False}
 with (HERE/'uploader_tests_v2.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()