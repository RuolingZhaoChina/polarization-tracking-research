"""Uploader-only resilience patch. No primary deletion, eviction or training signals."""
from pathlib import Path
import sys,os,json,time,shutil,stat,traceback,ctypes
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent));sys.path.insert(0,str(HERE.parent.parent/'33_storage_readiness'))
sys.path.insert(0,str(HERE.parent.parent/'33_cloudfirst/resume_20261116_v2'))
import cloud_metadata
from metadata_io import write_json
from local_store import Config,Guard,require,sha,SafetyError,process_lock
from backup_worker import Uploader
NATIVE_INSPECT=cloud_metadata.inspect_file
EVENTS=HERE/'metadata_events.jsonl'

def event(**record):
 record['time']=time.time()
 with EVENTS.open('a',encoding='utf-8') as f:f.write(json.dumps(record)+'\n');f.flush()

def extended(path):
 p=str(Path(path).absolute())
 if os.name!='nt' or p.startswith('\\\\?\\'):return Path(p)
 return Path('\\\\?\\UNC\\'+p[2:] if p.startswith('\\\\') else '\\\\?\\'+p)

def resilient_inspect(path,reader=None,log=True):
 reader=reader or NATIVE_INSPECT;errors=[]
 for attempt in range(3):
  try:
   result=reader(extended(path))
   if errors and log:event(path=str(path),action='metadata-retry-succeeded',attempt=attempt)
   return result
  except OSError as exc:
   errors.append({'winerror':getattr(exc,'winerror',None),'errno':exc.errno})
   if attempt<2:time.sleep(.025*(attempt+1))
 # Never read contents or claim sync/hash validity from a metadata fallback.
 try:
  s=Path(path).stat()
  if not stat.S_ISREG(s.st_mode):raise SafetyError('Unresolved metadata for non-regular file: '+str(path))
  result={'logical_bytes':s.st_size,'allocated_bytes':((s.st_size+65535)//65536)*65536+65536,'cloud_info_available':False,'metadata_fallback':'conservative-logical-size','sync_unknown':True}
 except FileNotFoundError:
  # A transient enumeration entry is conservatively charged, never counted as 0.
  result={'logical_bytes':None,'allocated_bytes':65536,'cloud_info_available':False,'metadata_fallback':'vanished-entry-conservative-charge','sync_unknown':True}
 if log:event(path=str(path),action='metadata-fallback',errors=errors,metadata=result)
 return result

# Process-local binding; no changes to cloud_metadata.py, Guard or worker 51400.
cloud_metadata.inspect_file=resilient_inspect

class ResilientUploader(Uploader):
 def recover(self):
  rows=self.ledger.db.execute("SELECT * FROM jobs WHERE state IN ('uploading','backup-blocked')").fetchall()
  results=[]
  for row in rows:
   r=dict(row);source=Path(r['path'])
   require(source.is_file() and source.stat().st_size==r['bytes'] and sha(source)==r['sha'],'Recovery primary integrity failure: '+r['id'])
   target=Path(r['replica']) if r['replica'] else self.cfg.backup_root/r['id']/source.name
   if target.exists():
    meta=resilient_inspect(target)
    if meta.get('cloud_info_available') and meta.get('on_disk_bytes',0)<r['bytes']:
     results.append({'job':r['id'],'state':'backup-blocked','reason':'Existing replica not fully resident; retained without hydration'});continue
    if target.stat().st_size==r['bytes'] and sha(target)==r['sha']:
     self.ledger.db.execute("UPDATE jobs SET state='awaiting-readback',replica=?,error=NULL WHERE id=?",(str(target),r['id']))
     self.ledger.event(r['id'],'awaiting-readback','Recovered immutable replica by local SHA; remote proof pending')
     results.append({'job':r['id'],'state':'awaiting-readback'});continue
    self.ledger.db.execute("UPDATE jobs SET state='backup-blocked',error='Conflicting replica retained; no overwrite' WHERE id=?",(r['id'],))
    results.append({'job':r['id'],'state':'backup-blocked','reason':'Conflicting replica retained'});continue
   # Incomplete transfer files stay untouched. A fresh attempt uses a new temp name.
   partials=list(target.parent.glob(target.name+'.*.partial')) if target.parent.exists() else []
   self.ledger.db.execute("UPDATE jobs SET state='queued',error=NULL WHERE id=?",(r['id'],))
   self.ledger.event(r['id'],'queued','Interrupted backup requeued; all partials retained')
   results.append({'job':r['id'],'state':'queued','partials_retained':len(partials)})
  return results

def state(u,**extra):
 rows=[dict(r) for r in u.ledger.db.execute('SELECT state,count(*) AS count,sum(bytes) AS bytes FROM jobs GROUP BY state')]
 write_json(HERE/'uploader_status.json',{'pid':os.getpid(),'heartbeat':time.time(),'training_dependency':False,'local_eviction':False,'free_bytes':{d:shutil.disk_usage(d).free for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')},'queue':rows,**extra})

def main():
 cfg=Config.load();u=ResilientUploader(cfg)
 try:
  with process_lock(cfg.d_root/'state/uploader.lock'):
   write_json(HERE/'recovery.json',{'results':u.recover(),'time':time.time()})
   while True:
    try:
     u.guard.check();job=u.publish_one()
     state(u,status='running',last_job=job)
     if job is None:time.sleep(5)
    except (OSError,SafetyError) as exc:
     state(u,status='backup_paused',error_type=type(exc).__name__,error=str(exc),retry_seconds=30)
     event(action='backup-paused',error_type=type(exc).__name__,error=str(exc))
     # No trainer IPC, process signalling, source modifications, or source eviction.
     time.sleep(30)
     try:u.recover()
     except (OSError,SafetyError) as recovery:state(u,status='backup_paused',error=str(recovery))
 finally:u.close()
if __name__=='__main__':main()