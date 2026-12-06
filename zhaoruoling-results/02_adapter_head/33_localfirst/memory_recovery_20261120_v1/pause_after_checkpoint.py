"""Request existing cooperative pause only after a newly validated checkpoint."""
from pathlib import Path
import sys,json,time,os,hashlib,sqlite3,psutil,ctypes
from ctypes import wintypes as W
HERE=Path(__file__).resolve().parent;BASE=HERE.parent.parent;sys.path.insert(0,str(BASE/'33_cloudfirst/resume_20261116_v2'))
from metadata_io import read_json,write_json
CONTROL=HERE.parent/'publication_recovery_20261119_v1';RUN=BASE/'33_full_benchmark/runs/2026-11-07_v1/execution_publication_recovery_20261119_v1';QUEUE=BASE/'33_full_benchmark/.local/localfirst/2026-11-07_v1/state/queue.sqlite3';WORKER=52112
p=read_json(RUN/'progress.json');candidate=p['candidate'];checks=read_json(RUN/'validation_checks.json');validated={r['check']:r['passed'] for r in checks};prior=[]
for r in checks:
 k=r['check']
 if k.startswith(candidate+'/step') and k.endswith('_reload_prediction_parity') and r['passed']:prior.append(int(k.split('/step')[1].split('_')[0]))
last=max(prior,default=0);target=max(((p['update']+99)//100)*100,last+100)
rows=[]
for proc in psutil.process_iter(['pid','name','memory_info']):
 try:
  m=proc.info['memory_info']
  if m:rows.append({'pid':proc.pid,'name':proc.info['name'],'working_set_bytes':m.rss,'private_committed_bytes':m.private})
 except (psutil.NoSuchProcess,psutil.AccessDenied):pass
record={'time':time.time(),'worker_pid':WORKER,'candidate':candidate,'target_checkpoint_update':target,'previous_validated_checkpoint':last,'initial_progress':p,'memory':psutil.virtual_memory()._asdict(),'pagefile':psutil.swap_memory()._asdict(),'largest_working_sets':sorted(rows,key=lambda x:x['working_set_bytes'],reverse=True)[:12],'previous_sustained_samples_available_bytes':[294096896,248774656,199122944,255717376,182009856,816881664],'reason':'Sustained physical RAM pressure: all six recent samples <1 GiB, five <0.5 GiB. No process termination or training-setting change.'}
write_json(HERE/'DIAGNOSIS.json',record);print(json.dumps({'waiting_for_validated_checkpoint':target,'candidate':candidate}),flush=True)
start=time.monotonic()
while True:
 if not psutil.pid_exists(WORKER):write_json(HERE/'WORKER_ALREADY_EXITED.json',{'time':time.time(),'worker_pid':WORKER});sys.exit(0)
 p=read_json(RUN/'progress.json');checks=read_json(RUN/'validation_checks.json');v={r['check']:r['passed'] for r in checks}
 if p['candidate']!=candidate:raise RuntimeError('Candidate changed; no pause marker written')
 prefix=f'{candidate}/step{target:04d}'
 if all(v.get(prefix+'_'+s) is True for s in ('independent_metrics','reload_prediction_parity','head_changed')):
  c=sqlite3.connect(QUEUE.as_uri()+'?mode=ro',uri=True,timeout=5);c.row_factory=sqlite3.Row
  row=c.execute("SELECT * FROM jobs WHERE category='checkpoints' AND relative=?",(prefix+'.pt',)).fetchone();c.close()
  if row:
   r=dict(row);cp=Path(r['path']);digest=hashlib.sha256(cp.read_bytes()).hexdigest();assert digest==r['sha']
   marker=CONTROL/'PAUSE_REQUESTED';reason=f'Sustained critical physical memory pressure. Cooperative pause requested after validated {prefix}; checkpoint SHA256 {digest}. Do not restart automatically.'
   if not marker.exists():
    with marker.open('x',encoding='utf-8') as f:f.write(reason+'\n');f.flush();os.fsync(f.fileno())
   result={'time':time.time(),'cooperative_pause_requested':True,'marker':str(marker),'checkpoint':r,'checkpoint_sha256_matches':True,'native_save_reload_validation_passed':True,'forced_process_signal':False,'memory_at_request':psutil.virtual_memory()._asdict()}
   write_json(HERE/'PAUSE_REQUESTED.json',result);print(json.dumps(result),flush=True);break
 if time.monotonic()-start>600:raise RuntimeError('No new validated checkpoint within ten minutes; no forced termination attempted')
 time.sleep(.1)
# Observe existing worker's own exception/finally path; never signal its process.
end=time.monotonic()+120
while psutil.pid_exists(WORKER) and time.monotonic()<end:time.sleep(.5)
s={'time':time.time(),'worker_alive':psutil.pid_exists(WORKER),'latest_progress':read_json(RUN/'progress.json'),'memory_after':psutil.virtual_memory()._asdict(),'failure_record_exists':(RUN/'FAILURE.json').exists(),'checkpoint_preserved':Path(r['path']).is_file() and hashlib.sha256(Path(r['path']).read_bytes()).hexdigest()==r['sha'],'automatic_restart':False}
write_json(HERE/'PAUSE_OBSERVED.json',s);print(json.dumps(s),flush=True)