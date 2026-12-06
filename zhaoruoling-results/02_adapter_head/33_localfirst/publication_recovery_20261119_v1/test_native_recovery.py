"""Exercise the actual registered loop in private storage for exactly one update."""
from pathlib import Path
import sys,json,io,csv,copy,inspect,shutil,math,time
from dataclasses import replace
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE));import publication_continuation as P
from local_store import Config,require,sha
from reconciled_store import ReconciledStore,exact
L=P.L;B=P.B;torch=L.torch;np=L.np;start=time.perf_counter();plan=json.loads(P.PLAN.read_text());admission=P.admit(plan)
torch.set_num_threads(4);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
real=Config.load();cfg=B.StorageConfig.load();data=B.Data(cfg,json.loads((cfg.manifest_directory/'data_origins.json').read_text()));lock=json.loads(cfg.manifest_lock_file.read_text())
private=replace(real,d_root=real.d_root/'tests/native_publication_recovery_20261119',c_root=real.c_root/'tests/native_publication_recovery_20261119',backup_root=HERE/'isolated-native-backup')
store=ReconciledStore(private,evidence_root=HERE/'isolated-native-adoptions')
probe=P.Continuation.__new__(P.Continuation);probe.local=private;probe.cfg=cfg;probe.plan=plan;probe.done=set(plan['completed_candidates']);probe.data=data;probe.store=store;probe.input_lock=lock;probe.checks=[];probe.current_log=[];probe.active={};probe.state={'completed_optimizer_updates':77200,'completed_checkpoints':772,'free_bytes':{d:shutil.disk_usage(d).free for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')}}
seen=[]
def progress(**kw):seen.append(kw);probe.state.update(kw)
probe.progress=progress
probe.check=lambda name,ok,**kw:require(ok,name)
probe.existing_scores=lambda *args:[] # No checkpoint selection is reached in this test.
loaded=torch.load(plan['checkpoint'],map_location='cpu',weights_only=True)
h=B.initial_head('Raw',123);opt=torch.optim.AdamW(h.parameters(),lr=.003,betas=(.9,.999),eps=1e-8,weight_decay=1e-4,foreach=False,fused=False)
sink=io.StringIO();writer=csv.DictWriter(sink,fieldnames=['update','coordinate_mse','gradient_norm_before_clip','gradient_norm_after_clip'])
u,_,_=probe.restore(plan['candidate'],h,opt,writer)
require(u==2200 and len(sink.getvalue().splitlines())==2200 and exact(L.capture_rng(),loaded['rng_state']),'Actual new restore helper differs')
# Independent reference step2201, identical registered math and fitting origins.
batches=np.load(cfg.manifest_directory/'D70_seed123_minibatches.npy',mmap_mode='r',allow_pickle=False);ids=np.array(batches[2200]);lookup=data.fit_lookup('D70');truth=torch.from_numpy(np.array(data.labels('D70','fit')[lookup[ids]],copy=True))
h.train();opt.zero_grad(set_to_none=True);pred=h(torch.from_numpy(data.contexts(ids)),data.deltas(ids));loss=torch.nn.functional.mse_loss(pred,truth,reduction='mean');loss.backward();norm=float(torch.nn.utils.clip_grad_norm_(list(h.parameters()),1.,norm_type=2.,error_if_nonfinite=True));opt.step();expected_head=copy.deepcopy(h.state_dict());expected_opt=copy.deepcopy(opt.state_dict());expected_rng=L.capture_rng()
class StopAfterOne(Exception):pass
captured={};feature_calls=[]
class Features:
 def get(self,ids,arm):
  frame=inspect.currentframe().f_back;locals_=frame.f_locals;step=locals_['step'];feature_calls.append(step)
  if step==2202:
   captured['head']=copy.deepcopy(locals_['head'].state_dict());captured['optimizer']=copy.deepcopy(locals_['opt'].state_dict());captured['rng']=L.capture_rng();raise StopAfterOne()
  require(step==2201,'Registered loop started at wrong update')
  return torch.from_numpy(data.contexts(ids))
try:
 try:probe.train_group(Features(),['Raw'],B.SEEDS)
 except StopAfterOne:pass
 else:raise RuntimeError('Native-loop isolated stop did not execute')
 require(feature_calls==[2201,2202],'Unexpected native update sequence')
 require(exact(captured['head'],expected_head) and exact(captured['optimizer'],expected_opt) and exact(captured['rng'],expected_rng),'Actual native-loop continuation differs')
 require(len(probe.current_log)==1 and probe.current_log[0]['update']==2201,'Native-loop update count differs')
 require(probe.current_log[0]['coordinate_mse']==float(loss.detach()) and probe.current_log[0]['gradient_norm_before_clip']==norm,'Native loss/gradient differs')
 log=private.scratch/'publication_recovery_20261119_v1/live_logs'/str(plan['candidate']+'.csv');rows=list(csv.DictReader(log.open()));require([int(r['update']) for r in rows]==list(range(1,2202)),'Native resumed log prefix differs')
 require(len(seen)==1 and seen[0]['candidate']==plan['candidate'],'Completed candidate was entered')
 actual=P.Continuation.__new__(P.Continuation);actual.local=real;actual.plan=plan;actual.done=probe.done;scores=actual.existing_scores('Raw','D70',123);require(len(scores)==72,'Reconciled metric not included in selection history')
 # Positive idempotent publication of all reconciled artifacts. No original bytes change.
 live=ReconciledStore(real)
 try:
  for category,suffix in (('predictions','_dev_raw.npy'),('logs','_dev_metrics.json'),('checkpoints','.pt')):
   relative=plan['candidate']+'/step2200'+suffix;p=real.artifact(category,relative);r=live.bytes(category,relative,p.read_bytes());require(r['adopted_existing'],'Existing native artifact not adopted')
 finally:live.close()
 P.admit(plan)
 result={'passed':True,'full_benchmark_started':False,'native_registered_loop_tested':True,'native_updates_executed':[2201],'next_step_intercepted_before_execution':2202,'head_optimizer_rng_bitwise_equal':True,'actual_restore_helper_verified':True,'resumed_log_rows':len(rows),'completed_candidates_skipped':len(probe.done),'saved_selections_preserved':plan['selection_count'],'paired_development_scores_preserved':len(scores),'all_three_update2200_artifacts_idempotently_adopted':True,'deployment_evaluation_labels_read':any(r['region']=='eval' for r in data.supervision_reads),'admission':admission,'wall_seconds':time.perf_counter()-start,'recovery_plan_sha256':sha(P.PLAN),'source_sha256':{p.name:sha(p) for p in HERE.glob('*.py')}}
 require(not result['deployment_evaluation_labels_read'],'Evaluation labels accessed')
 with (HERE/'VALIDATION.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
 print(json.dumps(result,indent=2))
finally:store.close()