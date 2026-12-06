"""Prepared cloud-first binding of the actual preserved benchmark runner.
Only --prepare-only exists. Training requires a subsequent explicit approval.
"""
from pathlib import Path
import sys,inspect,textwrap,types,json
HERE=Path(__file__).resolve().parent;CF=HERE.parent
sys.path.insert(0,str(CF.parent/'33_localfirst'));sys.path.insert(0,str(CF/'final_validation_20261116'))
from runtime import RunnerStore,config,require,sha
import localfirst_runner as L
from runner_storage_hooks import FamilyTurnover

class BoundFeatures:
 def __init__(self,runner):self.runner=runner;self.coordinator=FamilyTurnover(runner.store.catalog)
 def __call__(self,data,store,tag=None,index=None):
  if tag is None:return L.B.Features(data,store)
  keys=[]
  for receipt in index['shards']:
   key=receipt['catalog_id'];row=store.catalog.get(key)
   if not Path(row['path']).exists():
    proof=json.loads(row['proof']);require(Path(proof['download']).is_file(),'A bounded independent cloud restore download is required; retain checkpoint and stop')
    store.catalog.restore(key,proof['download'],proof['acquisition'])
   require(store.catalog.get(key)['state']=='REMOTE_VERIFIED','Family backup verification barrier: retain local cache and pause before training')
   keys.append(key)
  feature=self.coordinator.open(L.B.Features,data,tag,index,keys)
  # Training closes maps before archive_cache; evaluation closes and archives here.
  if not self.runner.state['selections_locked']:return feature
  coordinator=self.coordinator
  class EvaluationLease:
   def get(self,ids,arm):return feature.get(ids,arm)
   def close(self):coordinator.finish(tag)
  return EvaluationLease()

class CloudResume(L.LocalResume):
 def archive_cache(self,tag):
  result=self.features.coordinator.finish(tag)
  L.B.write_json(self.out/(tag+'_cloud_turnover.json'),result)
 def build_cache(self,tag):
  method=L.B.Benchmark.build_cache
  g=dict(method.__globals__);g['Features']=self.features
  return types.FunctionType(method.__code__,g,method.__name__,method.__defaults__,method.__closure__)(self,tag)
 def evaluate_locked(self):
  method=L.LocalResume.evaluate_locked
  g=dict(method.__globals__);g['Features']=self.features
  return types.FunctionType(method.__code__,g,method.__name__,method.__defaults__,method.__closure__)(self)
 def execute(self):raise RuntimeError('Training remains disabled pending final validation and explicit user approval')

# Change constructor routing only. Inherited train_group and restore are the exact
# preserved validated implementations, including all registered numerical settings.
source=textwrap.dedent(inspect.getsource(L.LocalResume.__init__))
require(source.count('execution_localfirst_20261114_v1')==1,'Constructor namespace binding mismatch')
require(source.count('self.store=LocalStore(local,self.progress)')==1,'Constructor store binding mismatch')
source=source.replace('execution_localfirst_20261114_v1','execution_cloudfirst_20261116').replace('self.store=LocalStore(local,self.progress)','self.store=RunnerStore(local,self.progress)')
g=dict(L.LocalResume.__init__.__globals__);g['RunnerStore']=RunnerStore
exec(compile(source,'<storage-only-runner-constructor-binding>','exec'),g);CloudResume.__init__=g['__init__']

def main():
 require(sys.argv[1:]==['--prepare-only'],'Only prepare-only validation is allowed')
 runner=CloudResume(config('cloudfirst-runtime-20261116'),prepared_only=True)
 try:
  runner.features=BoundFeatures(runner)
  runner.preflight()
  require(runner.train_group.__func__ is L.LocalResume.train_group,'Training method changed')
  require(runner.restore.__func__ is L.LocalResume.restore,'Recovery method changed')
  require(runner.data.supervision_reads==[],'Prepare unexpectedly accessed PAX labels')
  try:runner.evaluate_locked()
  except RuntimeError as e:require('Incomplete registered candidate matrix' in str(e),'Wrong evaluation isolation barrier')
  else:raise AssertionError('Premature real evaluation was allowed')
  try:runner.execute()
  except RuntimeError as e:require('disabled' in str(e),'Wrong training gate')
  else:raise AssertionError('Training started unexpectedly')
  result={'passed':True,'actual_runner_constructed':True,'training_method_object_unchanged':True,'restore_method_object_unchanged':True,'real_PAX_supervision_reads':runner.data.supervision_reads,'completed_candidates':len(runner.candidates),'completed_checkpoint_count':runner.state['completed_checkpoints'],'resume_update':runner.state['update'],'run_output':str(runner.out),'training_disabled':True,'premature_real_evaluation_rejected':True,'preflight_checks':len(runner.checks),'source_sha256':{'registered_training_source':sha(L.HERE/'localfirst_runner.py'),'benchmark_source':sha(L.FULL/'run_benchmark.py')}}
  with (HERE/'actual_runner_preflight.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
  print(json.dumps(result,indent=2))
 finally:runner.store.close()
if __name__=='__main__':main()
