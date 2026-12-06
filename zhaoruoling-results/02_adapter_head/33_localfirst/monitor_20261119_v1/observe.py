"""Independent observation only; no worker restart, browser, upload or protocol edits."""
from pathlib import Path
import sys,json,time,os,sqlite3,shutil,psutil
HERE=Path(__file__).resolve().parent;BASE=HERE.parent.parent;sys.path.insert(0,str(HERE.parent));sys.path.insert(0,str(BASE/'33_cloudfirst/resume_20261116_v2'))
from local_store import Config,Guard,require,sha,process_lock
from metadata_io import read_json,write_json
CFG=Config.load();WORKER=52112;RUN=BASE/'33_full_benchmark/runs'/CFG.run_id/'execution_publication_recovery_20261119_v1';CONTROL=HERE.parent/'publication_recovery_20261119_v1'

def queue_rows():
 c=sqlite3.connect(CFG.database.as_uri()+'?mode=ro',uri=True,timeout=10);c.row_factory=sqlite3.Row
 try:return [dict(r) for r in c.execute('SELECT * FROM jobs')]
 finally:c.close()
def snapshot():
 p=read_json(RUN/'progress.json');checks=read_json(RUN/'validation_checks.json');free={d:shutil.disk_usage(d).free for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')};jobs=queue_rows();states={}
 for r in jobs:
  state=r['state'];states.setdefault(state,{'files':0,'bytes':0});states[state]['files']+=1;states[state]['bytes']+=r['bytes']
 validations={r['check']:r['passed'] for r in checks};latest=None
 for r in sorted([r for r in jobs if r['category']=='checkpoints' and r['relative'].startswith(p['candidate']+'/step')],key=lambda r:r['relative'],reverse=True):
  step=Path(r['path']).stem;prefix=p['candidate']+'/'+step
  if not all(validations.get(prefix+'_'+x) is True for x in ('independent_metrics','reload_prediction_parity','head_changed')):continue
  require(Path(r['path']).is_file() and sha(Path(r['path']))==r['sha'],'Validated checkpoint hash failure: '+r['relative'])
  latest={'candidate':p['candidate'],'update':int(step[4:]),'path':r['path'],'sha256':r['sha']};break
 alive=psutil.pid_exists(WORKER)
 if alive:require('publication_continuation.py' in ' '.join(psutil.Process(WORKER).cmdline()),'Worker PID identity changed')
 return {'time':time.time(),'monitor_pid':os.getpid(),'worker_pid':WORKER,'worker_alive':alive,'completed_candidates':p['completed_candidates'],'candidate':p['candidate'],'update':p['update'],'stage':p['stage'],'status':p['status'],'latest_validated_checkpoint':latest,'backup_verification':states,'free_bytes':free,'failed_checks':[r for r in checks if not r['passed']],'failure_record_exists':(RUN/'FAILURE.json').exists()},jobs

def request_pause(reason):
 marker=CONTROL/'PAUSE_REQUESTED'
 if not marker.exists():
  with marker.open('x',encoding='utf-8') as f:f.write(reason+'\n')
 # The existing worker owns its cooperative stop and storage/integrity guards.
 # No suspend, kill, restart, browser or mutation of experimental records here.
 write_json(HERE/'SAFETY_ALERT.json',{'time':time.time(),'reason':reason,'cooperative_pause_requested':True,'worker_pid':WORKER,'automatic_restart':False})

def main():
 last=15;Guard(CFG).require_ready()
 with process_lock(CFG.d_root/'state/independent-monitor.lock'):
  try:
   while True:
    s,jobs=snapshot();write_json(HERE/'status.json',s)
    require(not s['failed_checks'],'Numerical/checkpoint validation failed')
    require(min(s['free_bytes'].values())>=10_001_048_576,'10 GB free-space guard')
    require(not (CFG.d_root/'state/INTEGRITY_FAILURE.json').exists(),'Local integrity failure flag')
    if s['completed_candidates']>last:
     done=read_json(RUN/'completed_candidates.json')
     for number in range(last+1,len(done)+1):
      cand=done[number-1];name=cand['candidate'];rows=[r for r in jobs if r['relative'].startswith(name+'/')]
      for r in rows:require(Path(r['path']).is_file() and sha(Path(r['path']))==r['sha'],'Completed artifact hash failure: '+r['relative'])
      require(cand['updates']==5000 and cand['checkpoints']==50,'Completed candidate budget mismatch')
      Guard(CFG).manifests()
      event={**s,'event':'candidate_complete','completed_candidates':number,'finished_candidate':name,'finished_checkpoint_update':5000,'finished_artifacts_verified':len(rows)}
      write_json(HERE/f'candidate_{number:03d}.json',event)
      with (HERE/'events.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(event)+'\n')
     last=len(done)
    if s['status']=='complete':
     require(s['completed_candidates']==90,'Incomplete benchmark marked complete');Guard(CFG).manifests();write_json(HERE/'FINAL_STATUS.json',{**s,'all_90_completed':True,'worker_final_validation_stage':s['stage']});return
    if not s['worker_alive'] or s['failure_record_exists']:
     write_json(HERE/'WORKER_STOPPED.json',{**s,'automatic_restart':False});return
    time.sleep(30)
  except BaseException as exc:
   request_pause(type(exc).__name__+': '+str(exc));raise
if __name__=='__main__':main()