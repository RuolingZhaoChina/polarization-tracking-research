"""Isolated continuation validation. Never calls Benchmark.execute."""
from pathlib import Path
import sys,json,time,csv,io,copy,math,shutil,sqlite3,difflib
from dataclasses import replace
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
import continuation as C
L=C.L;B=C.B;torch=L.torch;np=L.np
from local_store import Config,LocalStore,sha,require,configuration_digest
sys.path.insert(0,str(HERE.parent));from validate_resume import exact
start=time.perf_counter();local=Config.load();old=B.BASE/'runs'/local.run_id/'execution_localfirst_20261114_v1'
completed=json.loads((old/'completed_candidates.json').read_text());selected=json.loads((old/'selected_checkpoints.json').read_text());progress=json.loads((old/'progress.json').read_text())
originals,mapping,jobs=C.receipt_map(local);checks=json.loads((old/'validation_checks.json').read_text());validation={x['check']:x['passed'] for x in checks}
name=progress['candidate'];rs=[r for r in jobs if r['category']=='checkpoints' and r['relative'].startswith(name+'/step') and r['relative'].endswith('.pt')];rs.sort(key=lambda r:r['relative']);last=rs[-1];step=int(Path(last['path']).stem[4:])
require(all(validation.get(name+f'/step{step:04d}_'+s) is True for s in ('independent_metrics','reload_prediction_parity','head_changed')),'Resume checkpoint not validated')
source_log=local.scratch/'live_logs'/str(name+'.csv');preserved=HERE/'interrupted_log_through_2200.csv'
with source_log.open('rb') as src,preserved.open('xb') as dst:shutil.copyfileobj(src,dst)
require(sha(preserved)==sha(source_log),'Interrupted log copy differs')
for u in (step-100,step):
 src=Path(last['path']).with_name(f'step{u:04d}.pt');dst=HERE/f'isolated_step{u:04d}.pt'
 with src.open('rb') as a,dst.open('xb') as b:shutil.copyfileobj(a,b)
 require(sha(src)==sha(dst),'Isolated checkpoint copy differs')
pins={r['path']:r['sha'] for r in jobs};pins.update({r['local']:r['sha256'] for r in originals})
for p in old.iterdir():
 if p.is_file():pins[str(p)]=sha(p)
pins[str(source_log)]=sha(source_log)
for p in (HERE.parent/'resume_20261118_v1').glob('*'):
 if p.is_file():pins[str(p)]=sha(p)
plan={'previous_execution':str(old),'candidate':name,'update':step,'checkpoint':last['path'],'checkpoint_sha256':last['sha'],'completed_candidates':[r['candidate'] for r in completed],'selection_count':len(selected),'protocol_sha256':B.PIN,'configuration_sha256':configuration_digest(local),'interrupted_log_source':str(source_log),'interrupted_log_sha256':sha(preserved),'preserved_sha256':pins}
with C.PLAN.open('x',encoding='utf-8') as f:json.dump(plan,f,indent=2)
admission=C.admit(plan)
torch.set_num_threads(4);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
require(torch.__version__=='2.4.1+cpu','Torch version')
cfg=B.StorageConfig.load();lock=json.loads(cfg.manifest_lock_file.read_text());data=B.Data(cfg,json.loads((cfg.manifest_directory/'data_origins.json').read_text()))
dep=name.split('_')[1];seed=int(name.split('_seed')[1].split('_')[0]);lr=float(name.split('_lr')[1]);fit=data.labels(dep,'fit');lookup=data.fit_lookup(dep);batches=np.load(cfg.manifest_directory/f'{dep}_seed{seed}_minibatches.npy',mmap_mode='r',allow_pickle=False)
for n,h in lock['derived_data_files'].items():require(sha(data.local/n)==h,'Prepared data changed: '+n)
rows=list(csv.DictReader(preserved.open(newline='')));reference={int(r['update']):r for r in rows};last_logged=max(reference)
s0=torch.load(HERE/f'isolated_step{step-100:04d}.pt',map_location='cpu',weights_only=True);s1=torch.load(HERE/f'isolated_step{step:04d}.pt',map_location='cpu',weights_only=True)
def make(saved):
 h=B.initial_head('Raw',seed);h.load_state_dict(saved['head_state_dict']);o=torch.optim.AdamW(h.parameters(),lr=lr,betas=(.9,.999),eps=1e-8,weight_decay=1e-4,foreach=False,fused=False);o.load_state_dict(saved['optimizer_state_dict']);return h,o
def update(h,o,u):
 for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):require(shutil.disk_usage(d).free>=10_000_000_000,'Storage floor')
 h.train();o.zero_grad(set_to_none=True);ids=np.array(batches[u-1]);positions=lookup[ids];require(np.all(positions>=0),'Nonfitting batch')
 truth=torch.from_numpy(np.array(fit[positions],copy=True));pred=h(torch.from_numpy(data.contexts(ids)),data.deltas(ids));loss=torch.nn.functional.mse_loss(pred,truth,reduction='mean');loss.backward();params=list(h.parameters());norm=float(torch.nn.utils.clip_grad_norm_(params,1.,norm_type=2.,error_if_nonfinite=True));post=math.sqrt(sum(float(torch.sum(p.grad.double()**2)) for p in params));o.step()
 values={'coordinate_mse':float(loss.detach()),'gradient_norm_before_clip':norm,'gradient_norm_after_clip':post}
 require(all(values[k]==float(reference[u][k]) for k in values),'Interrupted-log mismatch at '+str(u))
a,ao=make(s0);L.restore_rng(s0['rng_state'])
for u in range(step-99,step+1):update(a,ao,u)
require(exact(a.state_dict(),s1['head_state_dict']),'2000->2100 parameters differ');require(exact(ao.state_dict(),s1['optimizer_state_dict']),'2000->2100 optimizer differs')
for u in range(step+1,last_logged+1):update(a,ao,u)
b,bo=make(s1);job=C.Continuation.__new__(C.Continuation);job.local=local;job.cfg=cfg;job.plan=plan;job.done=set(plan['completed_candidates']);job.input_lock=lock
sink=io.StringIO();writer=csv.DictWriter(sink,fieldnames=list(rows[0]));restored,_,_=job.restore(name,b,bo,writer)
require(restored==step and len(sink.getvalue().splitlines())==step,'Actual restore helper log prefix incorrect');require(exact(L.capture_rng(),s1['rng_state']),'Saved RNG restoration differs')
for u in range(step+1,last_logged+1):update(b,bo,u)
require(exact(a.state_dict(),b.state_dict()),'Continuation parameters differ');require(exact(ao.state_dict(),bo.state_dict()),'Continuation AdamW differs')
ids=data.ids[(dep,'dev')][:128];a.eval();b.eval()
with torch.no_grad():pa=a(torch.from_numpy(data.contexts(ids)),data.deltas(ids));pb=b(torch.from_numpy(data.contexts(ids)),data.deltas(ids))
require(torch.equal(pa,pb),'Continued predictions differ')
base,_=make(s1);base.eval()
with torch.no_grad():pred=base(torch.from_numpy(data.contexts(ids)),data.deltas(ids)).numpy()
native=np.load(local.primary/'predictions'/name/f'step{step:04d}_dev_raw.npy',mmap_mode='r',allow_pickle=False);require(np.array_equal(pred,native[:128]),'Native checkpoint prediction parity differs')
scores=job.existing_scores('Raw',dep,seed);require(len(scores)==71,'Missing retained development scores');require(sum(x['lr']==.001 for x in scores)==50 and sum(x['lr']==.003 for x in scores)==21,'Score pairing wrong')
# Exercise the actual orchestration until the first head would be constructed.
class FirstHead(Exception):pass
seen=[]
class DummyData:
 ids={(d,r):np.array([0]) for d in B.DEPS for r in ('fit','dev')}
 man=cfg.manifest_directory
 def labels(self,*args):return np.zeros((1,3),dtype=np.float32)
 def rid(self,ids):return np.zeros(len(ids),dtype=int)
 def fit_lookup(self,dep):return np.zeros(1,dtype=int)
class DummyGuard:
 def require_ready(self):return True
class DummyStore:guard=DummyGuard()
probe=C.Continuation.__new__(C.Continuation);probe.done=job.done;probe.data=DummyData();probe.store=DummyStore();probe.existing_scores=lambda *args:[];probe.progress=lambda **kw:seen.append(kw);probe.check=lambda *a,**k:None
original_head=C.Continuation.train_group.__globals__['initial_head']
def head_sentinel(*a,**kw):raise FirstHead()
C.Continuation.train_group.__globals__['initial_head']=head_sentinel
try:
 try:probe.train_group(None,['Raw'],B.SEEDS)
 except FirstHead:pass
finally:C.Continuation.train_group.__globals__['initial_head']=original_head
require(len(seen)==1 and seen[0]['candidate']==name,'Completed candidate rerun detected')
# Exercise immutable writer on fresh private roots, not scientific artifact roots.
private=replace(local,d_root=local.d_root/'tests/continuation_20261118',c_root=local.c_root/'tests/continuation_20261118',backup_root=HERE/'isolated-replicas')
store=LocalStore(private)
try:
 r=store.bytes('logs','immutable-sentinel.bin',b'preserve')
 try:store.bytes('logs','immutable-sentinel.bin',b'overwrite')
 except Exception:require(sha(Path(r['path']))==r['sha256'],'Overwrite changed sentinel')
 else:raise RuntimeError('Immutable writer allowed overwrite')
finally:store.close()
require(all(x['region']=='fit' for x in data.supervision_reads),'Nonfitting target labels accessed')
C.admit(plan)
(HERE/'training_orchestration.diff').write_text(''.join(difflib.unified_diff(L.src.splitlines(True),C.src.splitlines(True),fromfile='validated-localfirst-loop',tofile='continuation-loop')),encoding='utf-8')
result={'passed':True,'benchmark_started':False,'isolated_optimizer_updates':100+2*(last_logged-step),'checkpoint_reproduction':'2000 -> 2100 bitwise head and AdamW','continuation_log_match':'2101..2200 exact MSE and gradient norms','continuation_head_bitwise_equal':True,'continuation_optimizer_bitwise_equal':True,'prediction_bitwise_equal':True,'native_checkpoint_prediction_parity':True,'saved_rng_restored_exactly':True,'actual_restore_helper_tested':True,'actual_candidate_skip_loop_tested':True,'completed_candidates_skipped':len(job.done),'saved_selections_preserved':len(selected),'development_score_count':len(scores),'immutable_writer_overwrite_rejected':True,'preserved_files_rehashed_after_test':len(pins),'interrupted_log_preserved':str(preserved),'next_candidate':name,'restored_update':step,'next_update':step+1,'remaining_candidates':90-len(job.done),'remaining_optimizer_updates':450000-5000*len(job.done)-step,'protocol_and_manifests_unchanged':True,'evaluation_labels_read':False,'supervision_reads':data.supervision_reads,'admission':admission,'wall_seconds':time.perf_counter()-start,'source_sha256':{p.name:sha(p) for p in HERE.glob('*.py')}}
with (HERE/'VALIDATION.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
print(json.dumps(result,indent=2))