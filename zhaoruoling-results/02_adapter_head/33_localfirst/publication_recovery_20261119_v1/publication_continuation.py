"""Verified publication-aware continuation. No backup or browser automation."""
from pathlib import Path
import sys,json,inspect,textwrap,os,shutil,ctypes,traceback
from dataclasses import replace
HERE=Path(__file__).resolve().parent;OLD=HERE.parent/'continuation_20261118_v1';sys.path.insert(0,str(OLD));sys.path.insert(0,str(HERE))
import continuation as C
from reconciled_store import ReconciledStore,exact
from local_store import Config,Guard,require,sha,process_lock
L=C.L;B=C.B;M=C.M;PLAN=HERE/'recovery_plan.json'

def admit(plan):
 result=C.admit(plan);proof=json.loads((HERE/'REPLAY_VALIDATION.json').read_text());require(proof['passed'],'Replay validation incomplete')
 local=Config.load();c=__import__('sqlite3').connect(local.database.as_uri()+'?mode=ro',uri=True);c.row_factory=__import__('sqlite3').Row
 try:
  for key in ('prediction_receipt','metrics_receipt','checkpoint_receipt'):
   r=proof[key];p=Path(r['path']);require(p.is_file() and p.stat().st_size==r['bytes'] and sha(p)==r['sha256'],'Reconciled artifact changed: '+key)
   row=c.execute('SELECT * FROM jobs WHERE path=?',(str(p),)).fetchone();require(row is not None and row['sha']==r['sha256'] and row['bytes']==r['bytes'],'Reconciled receipt mismatch')
  for category in ('predictions','logs','checkpoints'):
   folder=local.primary/category/plan['candidate']
   expected={Path(proof[k]['path']) for k in ('prediction_receipt','metrics_receipt','checkpoint_receipt')}
   if folder.exists():
    for p in folder.iterdir():
     if 'step2200' in p.name:require(p in expected,'Additional partial update2200 artifact requires reconciliation: '+str(p))
  for r in proof['original_artifacts_audited']:require(Path(r['path']).stat().st_mtime_ns==r['mtime_ns'] and sha(Path(r['path']))==r['sha256'],'Original provenance changed')
 finally:c.close()
 require(plan['update']==2200 and plan['checkpoint_sha256']==proof['checkpoint_receipt']['sha256'],'Wrong reconciled checkpoint')
 result['publication_reconciled']=True;return result

class Continuation(C.Continuation):
 def preflight(self):
  L.LocalResume.preflight(self);self.check('reconciled_update2200_receipts',admit(self.plan)['publication_reconciled'])
 def execute(self):
  require(self.local.allow_training,'Explicit resume authorization required')
  gate=json.loads((HERE/'VALIDATION.json').read_text());require(gate['passed'],'Isolated native recovery test incomplete')
  for n,h in gate['source_sha256'].items():require(sha(HERE/n)==h,'Recovery source changed')
  require(sha(PLAN)==gate['recovery_plan_sha256'],'Recovery plan changed')
  return B.Benchmark.execute(self)

source=textwrap.dedent(inspect.getsource(C.Continuation.__init__))
require(source.count('execution_continuation_20261118_v1')==1,'Output namespace binding mismatch');source=source.replace('execution_continuation_20261118_v1','execution_publication_recovery_20261119_v1')
g=dict(C.Continuation.__init__.__globals__);g.update(HERE=HERE,PLAN=PLAN,admit=admit,LocalStore=ReconciledStore);exec(compile(source,'<publication-recovery-constructor>','exec'),g);Continuation.__init__=g['__init__']
source=textwrap.dedent(inspect.getsource(C.Continuation.restore));g=dict(C.Continuation.restore.__globals__);g['HERE']=HERE;exec(compile(source,'<publication-recovery-restore>','exec'),g);Continuation.restore=g['restore']
src=C.src;require(src.count('continuation_20261118_v1/live_logs')==1,'Live log namespace binding mismatch');src=src.replace('continuation_20261118_v1/live_logs','publication_recovery_20261119_v1/live_logs')
g=dict(C.g);exec(compile(src,'<publication-aware-registered-training-loop>','exec'),g);Continuation.train_group=g['train_group']
class GuardedFeatures(C.NativeFeatures):
 def get(self,ids,arm):
  local=Config.load();require(not (HERE/'PAUSE_REQUESTED').exists(),'Operator pause');require(not (local.d_root/'state/INTEGRITY_FAILURE.json').exists(),'Local integrity failure')
  for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):require(shutil.disk_usage(d).free>=10_001_048_576,'10 GB free-space floor')
  return super().get(ids,arm)
B.Features=GuardedFeatures

def main():
 plan=json.loads(PLAN.read_text());print(json.dumps(admit(plan)),flush=True)
 if '--run' not in sys.argv:return
 own={os.getpid()}|{p.pid for p in B.psutil.Process().parents()}
 for p in B.psutil.process_iter(['pid','cmdline']):
  if p.pid in own:continue
  names=[Path(a).name for a in (p.info['cmdline'] or [])]
  require(not any(n in ('publication_continuation.py','continuation.py','launch_localfirst.py','run_benchmark.py','localfirst_runner.py') for n in names),'Another benchmark worker exists')
 local=replace(Config.load(),allow_training=True);L.torch.set_num_threads(4);L.torch.set_num_interop_threads(1);L.torch.use_deterministic_algorithms(True)
 job=None
 with process_lock(local.d_root/'state/benchmark.lock'):
  try:ctypes.windll.kernel32.SetThreadExecutionState(0x80000001);job=Continuation(local);job.execute()
  except BaseException:
   if job is not None:M.write_json(job.out/'FAILURE.json',{'traceback':traceback.format_exc(),'progress':job.state,'active':job.active,'unflushed_update_records':job.current_log,'artifact_inventory':job.store.inventory,'automatic_retry':False})
   raise
  finally:
   if job is not None:job.store.close()
   ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
if __name__=='__main__':main()