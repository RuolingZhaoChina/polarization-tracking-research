"""Exercise actual runner methods with isolated synthetic evaluation fixtures.
No training loop, optimizer step or real deployment labels are permitted here.
"""
from pathlib import Path
import sys,json,io,types,inspect,textwrap,time,os,subprocess,shutil
from types import SimpleNamespace
HERE=Path(__file__).resolve().parent;CF=HERE.parent
sys.path.insert(0,str(CF.parent/'33_full_benchmark'));sys.path.insert(0,str(CF.parent/'33_localfirst'));sys.path.insert(0,str(CF/'final_validation_20261116'))
from runtime import RunnerStore,require,sha,config
import localfirst_runner as L
B=L.B
import numpy as np
import torch
from runner_storage_hooks import FamilyTurnover
from cache import SafetyError


def equal(a,b):
 if isinstance(a,torch.Tensor):return torch.equal(a,b)
 if isinstance(a,dict):return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
 if isinstance(a,(list,tuple)):return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
 return a==b

def dump(name,x):
 with (HERE/name).open('x',encoding='utf-8') as f:json.dump(x,f,indent=2,allow_nan=False)

def main():
 require((HERE/'cloud_roundtrip.json').is_file(),'Fresh independent cloud verification must pass first')
 start=time.perf_counter();store=RunnerStore();checks=[];restorations=[];turnovers=[]
 receipts=json.loads((HERE/'writer_receipts.json').read_text())['records'];families={r['family']:r for r in receipts if r['role']=='feature'}
 def check(name,ok):checks.append({'name':name,'passed':bool(ok)});require(ok,name)
 try:
  # C replicas release only after independently downloaded SHA proof; primary retained.
  release=[]
  for tag,r in families.items():
   row=store.catalog.get(r['catalog_id']);proof=json.loads(row['proof'])
   if not Path(row['path']).exists():store.catalog.restore(r['catalog_id'],proof['download'],proof['acquisition'])
   target=store.catalog.cfg.replica/r['catalog_id']/Path(r['path']).name
   subprocess.run(['attrib','+U','-P',str(target)],check=True,capture_output=True)
   outcome=store.catalog.release_verified_replica(r['catalog_id'])
   check(tag+'_verified_replica_release',outcome.get('released') or outcome.get('already_released'))
   release.append({'family':tag,'result':outcome})
   store.catalog.pin(r['catalog_id'],False);store.catalog.evict(r['catalog_id'])
   check(tag+'_cold_before_runner_evaluation',not Path(r['path']).exists())
  dump('family_releases_v2.json',release)
  # The actual current runner restore method reads the preserved source checkpoint,
  # optimizer and frozen update-log prefix. No optimizer step occurs.
  restored=object.__new__(L.LocalResume);restored.local=L.Config.load();restored.cfg=B.StorageConfig.load()
  restored.input_lock=json.loads(restored.cfg.manifest_lock_file.read_text())
  head=B.initial_head('Raw',123)
  optimizer=torch.optim.AdamW(head.parameters(),lr=.001,betas=(.9,.999),eps=1e-8,weight_decay=1e-4,foreach=False,fused=False)
  output=io.StringIO();writer=B.csv.DictWriter(output,fieldnames=['update','coordinate_mse','gradient_norm_before_clip','gradient_norm_after_clip']);writer.writeheader()
  step,clipped,maxnorm=L.LocalResume.restore(restored,'Raw_D50_seed123_lr0.001',head,optimizer,writer)
  cp=restored.local.originals/'checkpoints/2026-11-07_v1/Raw_D50_seed123_lr0.001/step3900.pt';saved=torch.load(cp,map_location='cpu',weights_only=True)
  check('actual_runner_restore_update3900',step==3900)
  check('actual_runner_head_restore_bitwise',equal(head.state_dict(),saved['head_state_dict']))
  check('actual_runner_optimizer_restore_bitwise',equal(optimizer.state_dict(),saved['optimizer_state_dict']))
  rows=list(B.csv.DictReader(io.StringIO(output.getvalue())))
  check('actual_runner_log_prefix_3900',len(rows)==3900 and [int(r['update']) for r in rows]==list(range(1,3901)))
  batches=np.load(restored.cfg.manifest_directory/'D50_seed123_minibatches.npy',mmap_mode='r',allow_pickle=False)
  next_batch=np.array(batches[3900]);check('next_frozen_minibatch_128',next_batch.shape==(128,))
  check('minibatch_manifest_SHA_pinned',sha(restored.cfg.manifest_directory/'D50_seed123_minibatches.npy')==saved['minibatch_manifest_sha256'])
  rng=L.capture_rng();torch.rand(4);np.random.rand(4);L.random.random();L.restore_rng(rng)
  check('new_checkpoint_RNG_roundtrip',equal(L.capture_rng(),rng))
  rngblob=io.BytesIO();torch.save({'rng_state':rng},rngblob)
  rngrec=store.bytes('checkpoints','runner-validation-20261116/rng_recovery_v2.pt',rngblob.getvalue())
  reloaded=torch.load(rngrec['path'],map_location='cpu',weights_only=True);check('RNG_weights_only_load_supported',equal(reloaded['rng_state'],rng))
  # Native evaluation path, synthetic targets ONLY. The counters below belong
  # solely to this isolated mock runner, never to preserved benchmark progress.
  fixture=store.config.d_root/'runner-evaluation-fixtures-20261116-v2';fixture.mkdir(exist_ok=False)
  ids=np.arange(128,dtype=np.int64)
  for tag in families:np.save(fixture/(tag+'_cache_ids.npy'),np.arange(4096,dtype=np.int64),allow_pickle=False)
  out=HERE/'synthetic_evaluation_v2';out.mkdir(exist_ok=False)
  mock=object.__new__(L.LocalResume);mock.cfg=B.StorageConfig.load();mock.out=out;mock.store=store;mock.checks=[]
  class PrefixStore:
   guard=store.guard
   def __getattr__(self,name):
    fn=getattr(store,name)
    return (lambda category,relative,*args,**kw:fn(category,'eval-v2/'+relative,*args,**kw)) if name in ('bytes','numpy','json','file') else fn
  mock.store=PrefixStore()
  mock.state={'completed_optimizer_updates':450000,'completed_checkpoints':4500,'selections_locked':False}
  mock.candidates=[{'updates':5000} for _ in range(90)];mock.selected=[];mock.active={}
  mock.progress=lambda **changes:mock.state.update(changes)
  mock.check=lambda name,ok,**details:check('native_evaluation_'+name,ok)
  labels_read=[]
  def labels(dep,region,allow_evaluation=False):
   require(region=='eval' and allow_evaluation and mock.state['selections_locked'],'Synthetic evaluation accessed before lock')
   labels_read.append((dep,region));return np.tile(np.array([1.,0.,0.],np.float32),(128,1))
  mock.data=SimpleNamespace(man=fixture,ids={(d,'eval'):ids for d in B.DEPS},labels=labels,rid=lambda x:np.asarray(x,dtype=np.int64)%5,contexts=lambda x:np.zeros((len(x),64,3),np.float32),deltas=lambda x:torch.zeros((len(x),1),dtype=torch.float32))
  for arm in B.ARMS:
   for dep in B.DEPS:
    for seed in B.SEEDS:
     h=B.initial_head(arm,seed);buf=io.BytesIO();torch.save({'head_state_dict':h.state_dict(),'validation_fixture':True},buf)
     receipt=store.bytes('checkpoints',f'runner-validation-20261116/evaluation_v2/{arm}_{dep}_{seed}.pt',buf.getvalue())
     mock.selected.append({'arm':arm,'deployment':dep,'seed':seed,'lr':.001,'update':100,'checkpoint':receipt})
  mock.cache_indexes={tag:{'shards':[r]} for tag,r in families.items()}
  coordinator=FamilyTurnover(store.catalog)
  class EvaluationFeatures:
   def __init__(self,data,unused_store,tag=None,index=None):
    self.tag=tag
    if tag is None:self.inner=B.Features(data,store)
    else:
     receipt=families[tag];key=receipt['catalog_id'];row=store.catalog.get(key);proof=json.loads(row['proof'])
     require(not Path(row['path']).exists(),'Cold restoration test requires missing local shard')
     store.catalog.restore(key,proof['download'],proof['acquisition']);restorations.append({'family':tag,'sha256':sha(row['path']),'download_proof':proof['sha256']})
     self.inner=coordinator.open(B.Features,data,tag,index,[key])
   def get(self,ids,arm):return self.inner.get(ids,arm)
   def close(self):
    if self.tag is None:self.inner.close()
    else:turnovers.append(coordinator.finish(self.tag))
  finalized=[]
  mock.finalize=lambda metrics,per_record,arrays:finalized.append({'metrics':len(metrics),'per_recording':len(per_record),'arrays':len(arrays)})
  # Run the actual validated native evaluation method, changing only its Features
  # global to the lease/restoration wrapper. Computation and label gates unchanged.
  fn=L.LocalResume.evaluate_locked;globals_copy=dict(fn.__globals__);globals_copy['Features']=EvaluationFeatures
  native_eval=types.FunctionType(fn.__code__,globals_copy,fn.__name__,fn.__defaults__,fn.__closure__)
  native_eval(mock)
  check('all45_synthetic_evaluations_finalized',finalized==[{'metrics':45,'per_recording':225,'arrays':45}])
  check('no_label_reads_before_selection_lock',len(labels_read)==45 and mock.state['selections_locked'])
  check('all_four_families_restored_in_native_evaluation',len(restorations)==4 and all(r['sha256']==r['download_proof'] for r in restorations))
  check('all_four_eval_caches_safely_released',len(turnovers)==4 and all(store.catalog.get(r['catalog_id'])['state']=='REMOTE_ONLY' for r in families.values()))
  check('no_open_reader_leases',store.catalog.db.execute('SELECT count(*) FROM readers').fetchone()[0]==0)
  check('protected_checkpoint_not_evicted',all(Path(r['path']).exists() for r in receipts if r['role']=='protected-checkpoint'))
  # Recover an evicted output through the same catalog callback, without reading
  # any online-only synced replica. Checkpoints remain pinned and local.
  pred=next(r for r in receipts if r['role']=='prediction');row=store.catalog.get(pred['catalog_id']);proof=json.loads(row['proof'])
  store.catalog.evict(pred['catalog_id']);store.catalog.restore(pred['catalog_id'],proof['download'],proof['acquisition'])
  check('prediction_restoration_bitwise',np.array_equal(np.load(pred['path']),np.zeros((128,3),np.float32)))
  store.catalog.guard.check()
  dump('runner_recovery.json',{'passed':True,'validation_only':True,'actual_methods':['LocalStore.bytes/json/numpy/file','LocalResume.restore','LocalResume.evaluate_locked','Benchmark.predict','Features.get/close'],
    'checks':checks,'eval_feature_restorations':restorations,'eval_turnovers':turnovers,'synthetic_selected_evaluations':45,'real_deployment_labels_accessed':False,'optimizer_steps':0,
    'protected_checkpoint_update':step,'historical_RNG_saved':False,'new_checkpoint_RNG_serialization_passed':True,
    'next_frozen_minibatch_SHA256':B.hashlib.sha256(next_batch.tobytes()).hexdigest(),'free_bytes':{d:shutil.disk_usage(d+':/').free for d in ('C','D')},'seconds':time.perf_counter()-start,
    'scope_limit':'One actual-size synthetic shard per family; real full-family peak capacity checked separately from frozen row counts. No predictive findings or training benchmark execution.'})
  print('PASS: actual runner restoration and all45 synthetic native evaluations; zero optimizer steps',flush=True)
 finally:store.close()
if __name__=='__main__':main()
