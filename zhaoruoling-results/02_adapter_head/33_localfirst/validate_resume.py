"""Isolated replay only: never calls Benchmark.execute or reads evaluation labels."""
from pathlib import Path
import sys,os,json,csv,time,math,copy,random,hashlib,io,shutil
os.environ['PYTHONDONTWRITEBYTECODE']='1'
HERE=Path(__file__).resolve().parent;FULL=HERE.parent/'33_full_benchmark';sys.path.insert(0,str(FULL))
import run_benchmark as B
import numpy as np
import torch
import psutil
from storage import StorageConfig,StorageGuard,require,sha_stream

def exact(a,b):
 if isinstance(a,torch.Tensor):return isinstance(b,torch.Tensor) and a.dtype==b.dtype and a.shape==b.shape and torch.equal(a,b)
 if isinstance(a,dict):return isinstance(b,dict) and a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
 if isinstance(a,(tuple,list)):return type(a)==type(b) and len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
 return a==b

def main():
 start=time.perf_counter();torch.set_num_threads(4);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
 require(torch.__version__=='2.4.1+cpu','Torch pin changed')
 cfg=StorageConfig.load();guard=StorageGuard(cfg);guard.require_ready()
 origin=json.loads((cfg.manifest_directory/'data_origins.json').read_text());data=B.Data(cfg,origin)
 fit=data.labels('D50','fit');lookup=data.fit_lookup('D50');batches=np.load(cfg.manifest_directory/'D50_seed123_minibatches.npy',mmap_mode='r',allow_pickle=False)
 lock=json.loads(cfg.manifest_lock_file.read_text()); require(sha_stream(cfg.manifest_directory/'D50_seed123_minibatches.npy')==lock['manifests']['D50_seed123_minibatches.npy'],'Batch manifest changed')
 name='Raw_D50_seed123_lr0.001'
 from local_store import Config,LocalStore
 from localfirst_runner import LocalResume,capture_rng,restore_rng
 local=Config.load();cp=local.originals/'checkpoints'/cfg.run_id/name
 s3800=torch.load(cp/'step3800.pt',map_location='cpu',weights_only=True);s3900=torch.load(cp/'step3900.pt',map_location='cpu',weights_only=True)
 require(s3900['update']==3900 and s3900['protocol_sha256']==B.PIN,'Checkpoint metadata mismatch')
 require(s3900['minibatch_manifest_sha256']==lock['manifests']['D50_seed123_minibatches.npy'],'Checkpoint batch origin mismatch')
 for k,h in lock['derived_data_files'].items():
  if k=='txp_unit.npy' or k=='D50_fit_labels.npy':require(sha_stream(data.local/k)==h,'Prepared fitting input changed')
 rows=list(csv.DictReader(cfg.scratch('live_logs/'+name+'.csv').open(newline='')));reference={int(x['update']):x for x in rows}
 def make(saved):
  head=B.initial_head('Raw',123);head.load_state_dict(saved['head_state_dict'])
  opt=torch.optim.AdamW(head.parameters(),lr=.001,betas=(.9,.999),eps=1e-8,weight_decay=1e-4,foreach=False,fused=False);opt.load_state_dict(saved['optimizer_state_dict'])
  require(all(p.dtype==torch.float32 for p in head.parameters()),'Precision differs')
  return head,opt
 def step(head,opt,u):
  for drive in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):require(shutil.disk_usage(drive).free>=10_000_000_000,'Free reserve violated')
  head.train();opt.zero_grad(set_to_none=True);ids=np.array(batches[u-1]);positions=lookup[ids];require(np.all(positions>=0),'Origin outside fitting')
  truth=torch.from_numpy(np.array(fit[positions],copy=True));pred=head(torch.from_numpy(data.contexts(ids)),data.deltas(ids))
  loss=torch.nn.functional.mse_loss(pred,truth,reduction='mean');loss.backward();params=list(head.parameters())
  require(torch.isfinite(loss) and all(p.grad is not None and torch.isfinite(p.grad).all() for p in params),'Nonfinite replay')
  norm=float(torch.nn.utils.clip_grad_norm_(params,1.,norm_type=2.,error_if_nonfinite=True));post=math.sqrt(sum(float(torch.sum(p.grad.double()**2)) for p in params));opt.step()
  values={'coordinate_mse':float(loss.detach()),'gradient_norm_before_clip':norm,'gradient_norm_after_clip':post}
  require(all(values[k]==float(reference[u][k]) for k in values),'Replay differs from original log at '+str(u))
  return values
 head,opt=make(s3800);before=(torch.get_rng_state().clone(),np.random.get_state(),random.getstate())
 for u in range(3801,3901):step(head,opt,u)
 require(exact(head.state_dict(),s3900['head_state_dict']),'3800->3900 head differs')
 require(exact(opt.state_dict(),s3900['optimizer_state_dict']),'3800->3900 AdamW differs')
 require(torch.equal(before[0],torch.get_rng_state()) and exact(before[2],random.getstate()),'Torch/Python RNG consumed')
 after=np.random.get_state();require(before[1][0]==after[0] and np.array_equal(before[1][1],after[1]) and before[1][2:]==after[2:],'NumPy RNG consumed')
 # Branch A continues uninterrupted from the reproduced state.
 for u in range(3901,3944):step(head,opt,u)
 continuous_head=copy.deepcopy(head.state_dict());continuous_opt=copy.deepcopy(opt.state_dict())
 # Branch B starts from the preserved checkpoint, through disk, with deliberately different global RNG states.
 out=HERE/'.local/resume-equivalence';out.mkdir(parents=True,exist_ok=False)
 isolated=out/'checkpoint3900.pt'
 with (cp/'step3900.pt').open('rb') as src,isolated.open('xb') as dst:shutil.copyfileobj(src,dst)
 require(sha_stream(isolated)==sha_stream(cp/'step3900.pt'),'Isolated copy differs')
 random.seed(987654);np.random.seed(987654);torch.manual_seed(987654)
 head2,opt2=make(torch.load(isolated,map_location='cpu',weights_only=True))
 z=LocalResume.__new__(LocalResume);z.cfg=cfg;z.local=local;z.input_lock=lock
 sink=io.StringIO();writer=csv.DictWriter(sink,fieldnames=['update','coordinate_mse','gradient_norm_before_clip','gradient_norm_after_clip'])
 restored,_,_=z.restore(name,head2,opt2,writer);require(restored==3900 and len(sink.getvalue().splitlines())==3900,'Actual local restore failed')
 rng=torch.get_rng_state().clone()
 for u in range(3901,3944):step(head2,opt2,u)
 require(exact(continuous_head,head2.state_dict()),'Resumed parameters differ')
 require(exact(continuous_opt,opt2.state_dict()),'Resumed optimizer differs')
 require(torch.equal(rng,torch.get_rng_state()),'Resumed path consumed RNG')
 ids=data.ids[('D50','dev')][:128];head.eval();head2.eval()
 with torch.no_grad():a=head(torch.from_numpy(data.contexts(ids)),data.deltas(ids));b=head2(torch.from_numpy(data.contexts(ids)),data.deltas(ids))
 require(torch.equal(a,b),'Resumed predictions differ')
 base3900,_=make(s3900);base3900.eval()
 with torch.no_grad():p=base3900(torch.from_numpy(data.contexts(ids)),data.deltas(ids)).numpy()
 original=np.load(local.originals/'predictions'/cfg.run_id/name/'step3900_dev_raw.npy',mmap_mode='r',allow_pickle=False)
 require(np.array_equal(p,original[:128]),'Original checkpoint prediction parity differs')
 require(all(x['region']=='fit' for x in data.supervision_reads),'Nonfitting labels read')
 result={'passed':True,'scope':'Isolated implementation replay, not a benchmark candidate or model-selection result','source_checkpoint':str(cp/'step3900.pt'),'source_checkpoint_sha256':sha_stream(cp/'step3900.pt'),'reproduced_saved_checkpoint_bitwise_from_update':3800,'reproduced_to_update':3900,'original_log_rows_matched':'3801..3943','resume_equivalence_updates':'3901..3943','isolated_replay_optimizer_updates':186,'head_state_bitwise_equal':True,'adamw_state_bitwise_equal':True,'prediction_bitwise_equal':True,'native_saved_prediction_parity':True,'historical_rng_states_saved':False,'rng_recovery_assessment':'Raw head has only Linear/GELU; frozen minibatches; no scheduler, dropout, shuffle, stochastic transforms or gradient accumulation. Replay consumes no Torch/NumPy/Python RNG. Deliberately different RNG states yield bitwise identical continuation. Historical RNG state cannot be reconstructed but is irrelevant to this candidate continuation.','backbone_loaded_or_trained':False,'evaluation_labels_read':False,'supervision_reads':data.supervision_reads,'torch_version':torch.__version__,'threads':torch.get_num_threads(),'float_precision':'float32','wall_seconds':time.perf_counter()-start,'rss_bytes':psutil.Process().memory_info().rss,'frozen_manifests_after':guard.verify_manifests(),'benchmark_started':False}
 # Future checkpoint RNG metadata must serialize with the existing safe loader.
 from dataclasses import replace
 private=replace(local,d_root=local.d_root/'tests/rng',c_root=local.c_root/'tests/rng',backup_root=local.c_root/'simulated-server/rng')
 store=LocalStore(private);snap=capture_rng();blob=io.BytesIO();torch.save({'rng_state':snap},blob)
 receipt=store.bytes('checkpoints','future_rng.pt',blob.getvalue());loaded=torch.load(receipt['path'],map_location='cpu',weights_only=True)
 torch.rand(9);np.random.random(9);random.random();restore_rng(loaded['rng_state']);roundtrip=capture_rng()
 require(exact(snap,roundtrip),'Future RNG serialization/restoration differs');store.close()
 result.update(future_rng_roundtrip_passed=True,actual_local_restore_helper_checked=True,checkpoint_source_is_local_D=True)
 with (HERE/'validation/resume_equivalence.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
 print(json.dumps(result,indent=2))
if __name__=='__main__':main()