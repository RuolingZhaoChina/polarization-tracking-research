"""Local-only continuation. --check is read-only; --run requires validated approval."""
from pathlib import Path
import sys,json,os,time,copy,sqlite3,csv,traceback,shutil,ctypes
from dataclasses import replace
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent));sys.path.insert(0,str(HERE.parent.parent/'33_cloudfirst/resume_20261116_v2'))
import localfirst_runner as L
from local_store import Config,LocalStore,Guard,require,sha,configuration_digest,process_lock
import metadata_io as M
B=L.B;B.write_json=M.write_json
PLAN=HERE/'recovery_plan.json'

def receipt_map(local):
 originals=json.loads((L.HERE/'validation/original_copies.json').read_text());mapping={x['source']:x['local'] for x in originals}
 receipts={(Path(x['local']).parts[-3],Path(x['local']).parts[-2]+'/'+Path(x['local']).name):x for x in []}
 c=sqlite3.connect(local.database.as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
 jobs=[dict(r) for r in c.execute('SELECT * FROM jobs')];c.close()
 return originals,mapping,jobs

def admit(plan):
 local=Config.load();guard=Guard(local);guard.require_ready()
 require(sha(B.PROTOCOL)==B.PIN==plan['protocol_sha256'],'Protocol changed')
 require(configuration_digest(local)==plan['configuration_sha256'],'Storage configuration changed')
 gate=json.loads((L.HERE/'validation/FINAL_VALIDATION.json').read_text())
 for n,h in gate['source_sha256'].items():require(sha(L.HERE/n)==h,'Historical source changed: '+n)
 for n,h in gate['dependency_sha256'].items():require(sha(Path(n))==h,'Dependency changed: '+n)
 for n,h in plan['preserved_sha256'].items():require(sha(Path(n))==h,'Preserved artifact changed: '+n)
 require(sha(HERE/'interrupted_log_through_2200.csv')==plan['interrupted_log_sha256'],'Preserved interrupted log changed')
 require(sha(Path(plan['checkpoint']))==plan['checkpoint_sha256'],'Resume checkpoint changed')
 old=json.loads((Path(plan['previous_execution'])/'completed_candidates.json').read_text());selected=json.loads((Path(plan['previous_execution'])/'selected_checkpoints.json').read_text())
 require([x['candidate'] for x in old]==plan['completed_candidates'],'Completion inventory changed')
 require(len(selected)==plan['selection_count'],'Selection inventory changed')
 free={d:shutil.disk_usage(d).free for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')}
 require(free['LOCAL_ARTIFACT/']-95_614_230_528-10_000_000_000>=local.minimum_free,'Full-retention D projection fails')
 require(free['LOCAL_ARTIFACT/']-22_879_234_000>=local.minimum_free,'Full-retention C projection fails')
 return {'passed':True,'completed_candidates':len(old),'saved_selections':len(selected),'next_candidate':plan['candidate'],'next_update':plan['update']+1,'free_bytes':free,'files_verified':len(plan['preserved_sha256']),'manifests':guard.manifests()}

class Continuation(L.LocalResume):
 def __init__(self,local):
  self.local=local;self.plan=json.loads(PLAN.read_text());admit(self.plan);self.cfg=B.StorageConfig.load();self.run=B.BASE/'runs'/self.cfg.run_id
  self.out=self.run/'execution_continuation_20261118_v1';self.out.mkdir(parents=True,exist_ok=False)
  self.start=time.perf_counter();self.process=B.psutil.Process();self.peak=self.process.memory_info().rss
  self.originals,self.pathmap,jobs=receipt_map(local)
  previous=Path(self.plan['previous_execution']);self.candidates=L.remap(json.loads((previous/'completed_candidates.json').read_text()),self.pathmap);self.selected=L.remap(json.loads((previous/'selected_checkpoints.json').read_text()),self.pathmap)
  self.done={x['candidate'] for x in self.candidates};self.checks=json.loads((previous/'validation_checks.json').read_text())
  self.state={'status':'running','stage':'continuation_preflight','registered_candidates':90,'completed_candidates':len(self.done),'completed_optimizer_updates':sum(x['updates'] for x in self.candidates)+self.plan['update'],'completed_checkpoints':sum(x['checkpoints'] for x in self.candidates)+self.plan['update']//100,'selections_locked':False,'scientific_conclusion':None,'protocol_sha256':B.PIN,'process_id':os.getpid(),'candidate':self.plan['candidate'],'update':self.plan['update'],'backup_independent':True}
  self.cache_indexes={};self.active={};self.current_log=[];self.store=LocalStore(local,self.progress);self.store.recover()
  self.store.inventory=[{'path':r['path'],'bytes':r['bytes'],'sha256':r['sha'],'job':r['id']} for r in jobs]
  self.origin=json.loads((self.cfg.manifest_directory/'data_origins.json').read_text());self.data=B.Data(self.cfg,self.origin);self.input_lock=json.loads(self.cfg.manifest_lock_file.read_text());self.registration=json.loads((B.ROOT/'evanliang-results/configs/frozen_chronos_vs_drift_v1.json').read_text())
  M.write_json(self.out/'completed_candidates.json',self.candidates);M.write_json(self.out/'selected_checkpoints.json',self.selected);self.progress(stage='continuation_ready')
 def existing_scores(self,arm,dep,seed):
  scores=[]
  for lr in B.LRS:
   name=f'{arm}_{dep}_seed{seed}_lr{lr:g}'
   limit=5000 if name in self.done else self.plan['update'] if name==self.plan['candidate'] else 0
   for step in range(100,limit+1,100):
    prefix=f'{name}/step{step:04d}';p=self.local.primary
    paths={'checkpoint':p/'checkpoints'/str(prefix+'.pt'),'development_predictions':p/'predictions'/str(prefix+'_dev_raw.npy')}
    mp=p/'logs'/str(prefix+'_dev_metrics.json')
    require(mp.is_file() and all(x.is_file() for x in paths.values()),'Missing completed score triplet: '+prefix)
    summary=json.loads(mp.read_text())['aggregate']
    scores.append({**summary,**{k:{'path':str(v),'bytes':v.stat().st_size,'sha256':sha(v)} for k,v in paths.items()}})
  return scores
 def restore(self,name,head,opt,writer):
  require(name not in self.done,'Attempt to rerun completed candidate')
  if name!=self.plan['candidate']:return 0,0,0.
  p=Path(self.plan['checkpoint']);require(sha(p)==self.plan['checkpoint_sha256'],'Checkpoint changed')
  saved=L.torch.load(p,map_location='cpu',weights_only=True);dep=name.split('_')[1];seed=int(name.split('_seed')[1].split('_')[0])
  require(saved['update']==self.plan['update'] and saved['protocol_sha256']==B.PIN and saved['minibatch_manifest_sha256']==self.input_lock['manifests'][f'{dep}_seed{seed}_minibatches.npy'],'Checkpoint origin mismatch')
  head.load_state_dict(saved['head_state_dict']);opt.load_state_dict(saved['optimizer_state_dict']);L.restore_rng(saved['rng_state'])
  rows=list(csv.DictReader((HERE/'interrupted_log_through_2200.csv').open(newline='')));rows=[r for r in rows if int(r['update'])<=saved['update']]
  require([int(r['update']) for r in rows]==list(range(1,saved['update']+1)),'Log prefix mismatch');writer.writerows(rows)
  return saved['update'],sum(float(r['gradient_norm_before_clip'])>1 for r in rows),max(float(r['gradient_norm_before_clip']) for r in rows)
 def execute(self):
  require(self.local.allow_training,'Approval required')
  gate=json.loads((HERE/'VALIDATION.json').read_text());require(gate['passed'],'Recovery validation incomplete')
  for n,h in gate['source_sha256'].items():require(sha(HERE/n)==h,'Recovery source changed since validation')
  return B.Benchmark.execute(self)

# Only orchestration skip and log routing differ from the validated local-first loop.
src=L.src
old="name=f'{arm}_{dep}_seed{seed}_lr{lr:g}'"
require(src.count(old)==1,'Candidate skip binding mismatch');src=src.replace(old,old+"\n                    if name in self.done:continue")
old="self.local.scratch/'live_logs'/str(name+'.csv')"
require(src.count(old)==1,'Log routing binding mismatch');src=src.replace(old,"self.local.scratch/'continuation_20261118_v1/live_logs'/str(name+'.csv')")
g=dict(L.g);g['write_json']=M.write_json;exec(compile(src,'<registered-continuation-training-loop>','exec'),g);Continuation.train_group=g['train_group']

NativeFeatures=B.Features
class GuardedFeatures(NativeFeatures):
 def get(self,ids,arm):
  require(not (HERE/'PAUSE_REQUESTED').exists(),'Operator pause')
  require(not (Config.load().d_root/'state/INTEGRITY_FAILURE.json').exists(),'Local integrity failure')
  for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):require(shutil.disk_usage(d).free>=10_001_048_576,'10 GB free-space guard')
  return super().get(ids,arm)
B.Features=GuardedFeatures

def main():
 plan=json.loads(PLAN.read_text());print(json.dumps(admit(plan)),flush=True)
 if '--run' not in sys.argv:return
 local=replace(Config.load(),allow_training=True)
 own={os.getpid()}|{p.pid for p in B.psutil.Process().parents()}
 for p in B.psutil.process_iter(['pid','cmdline']):
  if p.pid in own:continue
  names=[Path(a).name for a in (p.info['cmdline'] or [])]
  require(not any(n in ('continuation.py','launch_localfirst.py','run_benchmark.py','localfirst_runner.py') for n in names),'Another benchmark worker exists')
 L.torch.set_num_threads(4);L.torch.set_num_interop_threads(1);L.torch.use_deterministic_algorithms(True)
 job=None
 with process_lock(local.d_root/'state/benchmark.lock'):
  try:
   ctypes.windll.kernel32.SetThreadExecutionState(0x80000001);job=Continuation(local);job.execute()
  except BaseException:
   if job is not None:
    M.write_json(job.out/'FAILURE.json',{'traceback':traceback.format_exc(),'progress':job.state,'active':job.active,'unflushed_update_records':job.current_log,'artifact_inventory':job.store.inventory,'automatic_retry':False})
   raise
  finally:
   if job is not None:job.store.close()
   ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
if __name__=='__main__':main()