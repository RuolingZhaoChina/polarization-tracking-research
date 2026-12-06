"""Replay/repair only. Does not execute the benchmark or launch browsers."""
from pathlib import Path
import sys,os,json,time,csv,io,math,copy,sqlite3,shutil
from dataclasses import replace
HERE=Path(__file__).resolve().parent;OLD=HERE.parent/'continuation_20261118_v1';sys.path.insert(0,str(OLD));sys.path.insert(0,str(HERE))
import continuation as C
from reconciled_store import ReconciledStore,exact
from local_store import Config,Guard,sha,require,SafetyError
L=C.L;B=C.B;torch=L.torch;np=L.np;start=time.perf_counter();cfg=Config.load();oldplan=json.loads(C.PLAN.read_text());C.admit(oldplan)
torch.set_num_threads(4);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
name=oldplan['candidate'];dep='D70';seed=123;lr=.003;step=2200;prefix=name+'/step2200'
store=ReconciledStore(cfg);audit=[]
for category in ('predictions','logs','checkpoints'):
 folder=cfg.primary/category/name
 if not folder.exists():continue
 for p in folder.iterdir():
  if 'step2200' not in p.name:continue
  row=store.ledger.db.execute('SELECT * FROM jobs WHERE path=?',(str(p),)).fetchone()
  audit.append({'category':category,'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p),'mtime_ns':p.stat().st_mtime_ns,'original_receipt':dict(row) if row else None})
with (HERE/'publication_audit_before.json').open('x',encoding='utf-8') as f:json.dump(audit,f,indent=2)
oldcfg=B.StorageConfig.load();lock=json.loads(oldcfg.manifest_lock_file.read_text());data=B.Data(oldcfg,json.loads((oldcfg.manifest_directory/'data_origins.json').read_text()));fit=data.labels(dep,'fit');lookup=data.fit_lookup(dep);batches=np.load(oldcfg.manifest_directory/f'{dep}_seed{seed}_minibatches.npy',mmap_mode='r',allow_pickle=False)
saved=torch.load(oldplan['checkpoint'],map_location='cpu',weights_only=True)
require(saved['update']==2100 and sha(Path(oldplan['checkpoint']))==oldplan['checkpoint_sha256'],'Wrong recovery source')
rows=list(csv.DictReader((OLD/'interrupted_log_through_2200.csv').open(newline='')));reference={int(r['update']):r for r in rows}
def make(s):
 h=B.initial_head('Raw',seed);h.load_state_dict(s['head_state_dict']);o=torch.optim.AdamW(h.parameters(),lr=lr,betas=(.9,.999),eps=1e-8,weight_decay=1e-4,foreach=False,fused=False);o.load_state_dict(s['optimizer_state_dict']);return h,o
def update(h,o,u,match_log=True):
 for drive in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):require(shutil.disk_usage(drive).free>=10_000_000_000,'Disk floor')
 h.train();o.zero_grad(set_to_none=True);ids=np.array(batches[u-1]);positions=lookup[ids];require(np.all(positions>=0),'Nonfitting minibatch')
 truth=torch.from_numpy(np.array(fit[positions],copy=True));p=h(torch.from_numpy(data.contexts(ids)),data.deltas(ids));loss=torch.nn.functional.mse_loss(p,truth,reduction='mean');loss.backward();params=list(h.parameters());require(torch.isfinite(loss) and all(p.grad is not None and torch.isfinite(p.grad).all() for p in params),'Nonfinite replay')
 norm=float(torch.nn.utils.clip_grad_norm_(params,1.,norm_type=2.,error_if_nonfinite=True));post=math.sqrt(sum(float(torch.sum(p.grad.double()**2)) for p in params));o.step()
 values={'coordinate_mse':float(loss.detach()),'gradient_norm_before_clip':norm,'gradient_norm_after_clip':post}
 if match_log:require(all(values[k]==float(reference[u][k]) for k in values),'Interrupted-log mismatch at '+str(u))
 return values
h,opt=make(saved);L.restore_rng(saved['rng_state'])
for u in range(2101,2201):update(h,opt,u)
dev_ids=data.ids[(dep,'dev')];features=C.NativeFeatures(data,store)
class PredictJob:
 state={'selections_locked':False}
 def __init__(self):self.data=data
 def progress(self,**kw):pass
raw=B.Benchmark.predict(PredictJob(),h,features,'Raw',dev_ids)
existing=cfg.primary/'predictions'/str(prefix+'_dev_raw.npy');native=np.load(existing,allow_pickle=False)
rawfile=HERE/'isolated_replay_step2200_dev_raw.npy'
with rawfile.open('xb') as f:np.save(f,raw,allow_pickle=False)
require(np.isfinite(raw).all() and raw.shape==(238000,3),'Invalid replay predictions')
comparison={'existing_path':str(existing),'existing_sha256':sha(existing),'replay_path':str(rawfile),'replay_sha256':sha(rawfile),'shape':list(raw.shape),'dtype':str(raw.dtype),'dtype_identical':raw.dtype==native.dtype,'array_exactly_equal':np.array_equal(raw,native),'serialized_bytes_identical':sha(rawfile)==sha(existing),'max_absolute_difference':float(np.max(np.abs(raw-native)))}
with (HERE/'prediction_comparison.json').open('x',encoding='utf-8') as f:json.dump(comparison,f,indent=2)
if not comparison['array_exactly_equal'] or not comparison['dtype_identical']:
 store.close();raise SafetyError('Existing prediction conflicts with deterministic replay; both versions retained, no checkpoint published')
# Actual native publication sequence: predictions, metrics, checkpoint; no overwrite.
pred_receipt=store.numpy('predictions',prefix+'_dev_raw.npy',raw)
ydev=np.array(data.labels(dep,'dev'));rid=data.rid(dev_ids)
per_record,summary,angle,unit=B.V.metrics(raw,ydev,rid);independent=B.independent_vector_metrics(raw,ydev,rid)
require(max(abs(summary[k]-v) for k,v in independent.items())<1e-8,'Independent metric mismatch')
active={'arm':'Raw','deployment':dep,'seed':seed,'lr':lr,'candidate':name,'update':step};summary={**active,'update':step,**summary}
metric_receipt=store.json('logs',prefix+'_dev_metrics.json',{'aggregate':summary,'per_recording':per_record,'independent_recomputation':independent})
rng=L.capture_rng();checkpoint={'head_state_dict':copy.deepcopy(h.state_dict()),'optimizer_state_dict':copy.deepcopy(opt.state_dict()),'protocol_sha256':B.PIN,'initial_head_digest':saved['initial_head_digest'],'candidate':active.copy(),'update':step,'minibatch_manifest_sha256':lock['manifests'][f'{dep}_seed{seed}_minibatches.npy'],'rng_state':rng}
blob=io.BytesIO();torch.save(checkpoint,blob);cp_receipt=store.bytes('checkpoints',prefix+'.pt',blob.getvalue())
loaded=torch.load(cp_receipt['path'],map_location='cpu',weights_only=True);require(exact(loaded,checkpoint),'Saved checkpoint differs from replay')
require(all(float(s['step'])==step for s in loaded['optimizer_state_dict']['state'].values()),'AdamW step mismatch')
reloaded,reloaded_opt=make(loaded);L.restore_rng(loaded['rng_state']);require(exact(L.capture_rng(),rng),'Checkpoint RNG restoration differs')
reloaded.eval()
with torch.no_grad():pred=reloaded(torch.from_numpy(data.contexts(dev_ids[:128])),data.deltas(dev_ids[:128])).numpy()
require(np.array_equal(pred,raw[:128]),'Saved checkpoint native prediction parity differs')
# A: continue existing replay. B: independently restore the checkpoint and advance.
L.restore_rng(rng);va=update(h,opt,2201,False);rng_a=L.capture_rng();ha=copy.deepcopy(h.state_dict());oa=copy.deepcopy(opt.state_dict())
second,secondopt=make(loaded);L.restore_rng(loaded['rng_state']);vb=update(second,secondopt,2201,False)
require(va==vb and exact(ha,second.state_dict()) and exact(oa,secondopt.state_dict()) and exact(rng_a,L.capture_rng()),'Update2201 continuation mismatch')
# Exercise immutable adoption/conflict behavior on isolated fresh fixtures.
private=replace(cfg,d_root=cfg.d_root/'tests/publication_20261119',c_root=cfg.c_root/'tests/publication_20261119',backup_root=HERE/'isolated-backup')
test=ReconciledStore(private,evidence_root=HERE/'isolated-adoption-evidence')
try:
 original=test.bytes('logs','fixture.bin',b'original');same=test.bytes('logs','fixture.bin',b'original');require(same['adopted_existing'],'Identical artifact not adopted')
 try:test.bytes('logs','fixture.bin',b'conflicting-replay')
 except SafetyError:pass
 else:raise RuntimeError('Conflict not rejected')
 require(Path(original['path']).read_bytes()==b'original' and any(p.read_bytes()==b'conflicting-replay' for p in (HERE/'isolated-adoption-evidence').glob('*.replay-conflict')),'Conflict versions not preserved')
finally:test.close()
# Check all existing update-2200 artifacts stayed byte- and timestamp-identical.
for r in audit:require(sha(Path(r['path']))==r['sha256'] and Path(r['path']).stat().st_mtime_ns==r['mtime_ns'],'Original publication changed')
C.admit(oldplan)
newplan=copy.deepcopy(oldplan);newplan.update(update=2200,checkpoint=cp_receipt['path'],checkpoint_sha256=cp_receipt['sha256'])
newplan['preserved_sha256'].update({r['path']:r['sha256'] for r in (pred_receipt,metric_receipt,cp_receipt)})
with (HERE/'recovery_plan.json').open('x',encoding='utf-8') as f:json.dump(newplan,f,indent=2)
with (OLD/'interrupted_log_through_2200.csv').open('rb') as a,(HERE/'interrupted_log_through_2200.csv').open('xb') as b:shutil.copyfileobj(a,b)
result={'passed':True,'full_benchmark_started':False,'prediction_comparison':comparison,'original_artifacts_audited':audit,'prediction_receipt':pred_receipt,'metrics_receipt':metric_receipt,'checkpoint_receipt':cp_receipt,'correct_head_optimizer_rng_saved':True,'adamw_step':2200,'native_prediction_reload_parity':True,'update2201_executed_in_isolation':True,'update2201_loss_and_gradients':vb,'update2201_head_optimizer_rng_bitwise_equal':True,'identical_adoption_test_passed':True,'conflicting_versions_retained_test_passed':True,'all_old_protected_hashes_reverified':True,'completed_candidates_preserved':len(newplan['completed_candidates']),'saved_selections_preserved':newplan['selection_count'],'frozen_manifests':Guard(cfg).manifests(),'supervision_reads':data.supervision_reads,'deployment_evaluation_labels_read':False,'wall_seconds':time.perf_counter()-start}
with (HERE/'REPLAY_VALIDATION.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
store.close();print(json.dumps(result,indent=2))