"""Reader/ownership and checkpoint state tests; no model training or evictions."""
from pathlib import Path
import sys,json,subprocess,time,os
from cache import Config,Catalog,require,SafetyError,sha
HERE=Path(__file__).resolve().parent

def main():
 c=Config.load();cat=Catalog(c);records=json.loads((HERE/'validation/objects.json').read_text());first=records[0];cp=next(x for x in records if x['kind']=='protected-checkpoint');checks=[]
 def ok(n,v):require(v,n);checks.append({'check':n,'passed':True})
 cat.pin(first['id'],False)
 with cat.reader(first['id']) as f:
  ok('reader_returns_expected_header',f.read(6)==b'\x93NUMPY')
  try:cat.evict(first['id'])
  except SafetyError as e:ok('open_reader_blocks_eviction_before_proof_check','Open reader' in str(e))
  else:raise AssertionError('Open reader was not protected')
 ok('reader_lease_released',cat.db.execute('SELECT count(*) FROM readers').fetchone()[0]==0)
 # Crash only a storage-test child by deliberate normal os._exit, never a
 # benchmark process. The persistent reader lease must be reconciled by PID.
 child="from cache import Config,Catalog;import os;c=Catalog(Config.load());r=c.reader('"+first['id']+"');r.__enter__();os._exit(0)"
 p=subprocess.run([sys.executable,'-B','-c',child],cwd=HERE,timeout=30,capture_output=True);ok('own_storage_reader_child_exited',p.returncode==0)
 ok('dead_reader_lease_reconciled',cat.clear_dead_readers()==1)
 cat.pin(first['id'],True)
 import torch,numpy as np
 protected=Path(cp['path']);require(sha(protected)=='834a37f46f7405b2210a87605dce94696ef06fce4b744da7eadac150b915b4b1','Protected copy changed')
 x=torch.load(protected,map_location='cpu',weights_only=True)
 ok('checkpoint_update_3900',x['update']==3900)
 ok('head_all_finite',all(torch.isfinite(t).all() for t in x['head_state_dict'].values()))
 ok('all_AdamW_steps_3900',all(int(s['step'])==3900 for s in x['optimizer_state_dict']['state'].values()))
 ok('AdamW_moments_finite',all(torch.isfinite(t).all() for s in x['optimizer_state_dict']['state'].values() for t in s.values() if isinstance(t,torch.Tensor)))
 full=HERE.parent/'33_full_benchmark';man=full/'runs/2026-11-07_v1/manifests';batches=man/'D50_seed123_minibatches.npy'
 ok('frozen_minibatch_SHA_matches_checkpoint',sha(batches)==x['minibatch_manifest_sha256'])
 nextbatch=np.load(batches,mmap_mode='r',allow_pickle=False)[3900];ok('next_batch_has_128_origins',nextbatch.shape==(128,))
 previous=HERE.parent/'33_localfirst/validation/resume_equivalence.json';p=json.loads(previous.read_text());ok('prior_local_exact_resume_proof_passed',p['passed'] and p['head_state_bitwise_equal'] and p['adamw_state_bitwise_equal'] and p['future_rng_roundtrip_passed'])
 report={'passed':True,'checks':checks,'count':len(checks),'historical_rng_saved':False,'historical_rng_note':'Not recoverable; prior bitwise Raw replay proves RNG non-consumption and independence. New checkpoints capture all RNG states.','protected_checkpoint_sha256':sha(protected),'benchmark_updates_executed':0,'cache_evictions_performed':0}
 with (HERE/'validation/reader_checkpoint_tests.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
 cat.close();print(json.dumps(report,indent=2))
if __name__=='__main__':main()