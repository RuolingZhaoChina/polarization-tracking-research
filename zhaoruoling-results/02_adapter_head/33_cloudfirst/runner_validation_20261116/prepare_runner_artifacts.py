from pathlib import Path
import sys,json,io,os
HERE=Path(__file__).resolve().parent;CF=HERE.parent
sys.path.insert(0,str(CF.parent/'33_full_benchmark'))
from runtime import RunnerStore,require,sha
import run_benchmark as B
sys.path.insert(0,str(CF/'final_validation_20261116'))
from runner_storage_hooks import FAMILIES
import numpy as np
store=RunnerStore();records=[]
try:
 old=json.loads((CF/'validation/objects.json').read_text())
 for i,tag in enumerate(FAMILIES):
  if i<3:a=np.load(old[i]['path'],allow_pickle=False)
  else:a=np.random.default_rng(2026111604).standard_normal((4096,2,3,768),dtype=np.float32)
  receipt=store.numpy('features','runner-validation-20261116/'+tag+'/shard_00000.npy',a)
  require(receipt['bytes']==75497600,'Actual-size feature shard mismatch');records.append({'family':tag,'role':'feature',**receipt});del a
 checkpoint=Path(old[3]['path']);receipt=store.file('checkpoints','runner-validation-20261116/protected_step3900.pt',checkpoint)
 require(receipt['sha256']==old[3]['sha256'],'Checkpoint bytes changed');records.append({'role':'protected-checkpoint',**receipt})
 # All writer methods used by the benchmark: numpy, bytes/torch, json, file/log.
 records.append({'role':'prediction',**store.numpy('predictions','runner-validation-20261116/synthetic_predictions.npy',np.zeros((128,3),np.float32))})
 records.append({'role':'log',**store.bytes('logs','runner-validation-20261116/synthetic_updates.csv',b'update,coordinate_mse\n0,0\n')})
 records.append({'role':'metadata',**store.json('logs','runner-validation-20261116/synthetic_validation.json',{'validation_only':True,'optimizer_updates':0,'protocol_sha256':B.PIN})})
 require(all(store.ledger.get(r['job'])['state']=='queued' for r in records),'Publication blocked on OneDrive unexpectedly')
 with (HERE/'writer_receipts.json').open('x',encoding='utf-8') as f:json.dump({'passed':True,'actual_writer':'local_store.LocalStore methods through RunnerStore bindings','records':records,'producer_pid':os.getpid(),'backups_were_queued_without_cloud_wait':True,'training_updates':0},f,indent=2)
 print('Actual runner writer methods passed; queued',len(records),'immutable artifacts',flush=True)
finally:store.close()
