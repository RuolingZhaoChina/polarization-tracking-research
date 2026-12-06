"""Protocol-accurate resumable-transfer faults; NOT live Graph validation."""
from pathlib import Path
from dataclasses import replace
import json,sys,time,os
from cache import Config,Guard,Catalog,SafetyError,require,sha
from transfer import ResumableUpload,TransferError,AuthError,SessionExpired,DPAPI
HERE=Path(__file__).resolve().parent
class FakeServer:
 def __init__(self,folder,source):self.folder=folder;folder.mkdir(parents=True,exist_ok=True);self.data=folder/'received.partial';self.source=source;self.created=0;self.offsets=[];self.fail_before=False;self.lost_ack=False;self.deny=False;self.expired=False;self.finished=False
 def create(self,size,name):self.created+=1;return {'uploadUrl':'https://unit-test-upload.invalid/session','expirationDateTime':'2099-01-01T00:00:00Z'}
 def status(self,url):
  if self.deny:raise AuthError('SIMULATED 401')
  if self.expired:raise SessionExpired('SIMULATED expired session')
  if self.finished:return {'id':'SIMULATED-object','size':self.source.stat().st_size,'eTag':'test'}
  return {'nextExpectedRanges':[str(self.data.stat().st_size if self.data.exists() else 0)+'-']}
 def put(self,url,start,block,total):
  if self.fail_before:self.fail_before=False;raise TransferError('SIMULATED outage before acceptance')
  current=self.data.stat().st_size if self.data.exists() else 0;require(start==current,'Overlapping or skipped bytes');require(len(block)%327680==0 or start+len(block)==total,'Bad Graph fragment size');self.offsets.append(start)
  with self.data.open('ab') as f:f.write(block);f.flush();os.fsync(f.fileno())
  self.finished=start+len(block)==total
  if self.lost_ack:self.lost_ack=False;raise TransferError('SIMULATED server accepted bytes but response lost')
  return {'id':'SIMULATED-object','size':total,'eTag':'test'} if self.finished else {'nextExpectedRanges':[str(start+len(block))+'-']}
def main():
 c=Config.load();g=Guard(c);records=json.loads((HERE/'validation/objects.json').read_text());source=Path(records[0]['path']);checks=[]
 def ok(name,value):require(value,name);checks.append({'check':name,'passed':True})
 def denied(name,f):
  try:f()
  except SafetyError:ok(name,True)
  else:raise AssertionError(name)
 root=c.c/'simulated-transfer-final';root.mkdir(exist_ok=False)
 for case in ('interrupted','lost-ack','outage','auth','expired'):
  server=FakeServer(root/case/'server',source);up=ResumableUpload(root/case/'client',g)
  if case=='interrupted':denied('interruption_saved_durable_state',lambda:up.run('shard',source,server,stop_after=3))
  elif case=='lost-ack':server.lost_ack=True;denied('lost_ack_is_not_false_success',lambda:up.run('shard',source,server))
  elif case=='outage':server.fail_before=True;denied('outage_preserves_source_and_session',lambda:up.run('shard',source,server))
  elif case=='auth':server.deny=True;denied('authentication_failure_stops_transfer',lambda:up.run('shard',source,server));server.deny=False
  elif case=='expired':server.expired=True;denied('expired_session_requires_review',lambda:up.run('shard',source,server));server.expired=False
  state=json.loads((root/case/'client/shard.json').read_text());offset=server.data.stat().st_size if server.data.exists() else 0
  require(source.exists(),'Source deleted');require(b'https://' not in (root/case/'client/shard.dpapi').read_bytes(),'Session URL not encrypted')
  if case=='expired':
   server.expired=True;denied('expired_session_not_silently_reused',lambda:up.run('shard',source,server));server.expired=False
   resumed=ResumableUpload(root/case/'client',g).run('replacement-session',source,server)
   ok('expired_session_explicit_replacement_verified',server.created==2 and resumed['complete'] and sha(server.data)==sha(source))
   continue
  resumed=ResumableUpload(root/case/'client',g).run('shard',source,server)
  ok(case+'_resumes_original_session_without_reupload',server.created==1 and resumed['complete'] and sha(server.data)==sha(source) and (offset==0 or offset in server.offsets or server.finished))
  ok(case+'_session_url_absent_from_json','uploadUrl' not in json.dumps(state))
 cat=Catalog(c);first=records[0]['id'];cat.pin(first,False);denied('unverified_cache_cannot_be_evicted',lambda:cat.evict(first));cat.pin(first,True)
 protected=next(r for r in records if r['kind']=='protected-checkpoint');denied('protected_checkpoint_cannot_be_unpinned',lambda:cat.pin(protected['id'],False));denied('protected_checkpoint_cannot_be_evicted',lambda:cat.evict(protected['id']))
 old=g.free
 for drive in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):
  g.free=lambda p,bad=drive:9_999_999_999 if p==bad else 1_000_000_000_000;denied(drive[0]+'_10GB_guard',lambda:g.check('D',1));g.free=old
 denied('D_30GB_cache_limit',lambda:Guard(replace(c,d_cap=1)).check())
 denied('C_8GB_staging_limit',lambda:Guard(replace(c,c_cap=1)).check())
 # Queue limits tested without copying an extra large file: reuse a private
 # catalog whose metadata budget is intentionally smaller than one real shard.
 test=replace(c,d=c.d/'queue-limit',pending_cap=1);small=Catalog(test);test.cache.mkdir(parents=True,exist_ok=True);p=test.cache/'tiny';p.write_bytes(b'xx');denied('unverified_queue_byte_limit',lambda:small.register(p,{'test':True}));small.close()
 test=replace(c,d=c.d/'job-limit',jobs_cap=0);small=Catalog(test);test.cache.mkdir(parents=True,exist_ok=True);p=test.cache/'tiny';p.write_bytes(b'x');denied('queue_job_limit',lambda:small.register(p,{'test':True}));small.close()
 cat.close();report={'passed':True,'tests':checks,'count':len(checks),'real_shard_bytes':source.stat().st_size,'transfer_backend':'SIMULATED protocol responses; not live OneDrive resumable API','live_Graph_tested':False,'sources_retained':True,'cache_evictions_performed':0}
 with (HERE/'validation/fault_tests_final.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()