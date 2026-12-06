"""Protocol-v3 continuation. Original source and incomplete attempt are immutable."""
from pathlib import Path
import argparse,copy,csv,inspect,io,json,os,sys,time,traceback,textwrap,sqlite3,threading,ctypes
import run_benchmark as B
from run_benchmark import *
from verified_resume_io import VerifiedStore
ATTEMPT='resume_20261113_v1';RECOVERY=BASE.parent/'33_storage_recovery'
class Resume(B.Benchmark):
 def __init__(self,cfg,preflight=False):
  self.cfg=cfg;self.run=BASE/'runs'/cfg.run_id;self.out=self.run/('execution_'+ATTEMPT+('_preflight' if preflight else ''))
  self.out.mkdir(parents=True,exist_ok=False);self.start=time.perf_counter();self.process=psutil.Process();self.peak=self.process.memory_info().rss
  self.original=json.loads((self.run/'execution/FAILURE.json').read_text());baseline=json.loads((RECOVERY/'baseline.json').read_text())
  require(len(baseline['original_artifacts'])==508,'Wrong originals')
  for r in baseline['original_artifacts']:require(sha_stream(Path(r['path']))==r['sha256'],'Original changed: '+r['path'])
  for n,h in baseline['original_source_sha256'].items():require(sha_stream(Path(n))==h,'Original source changed')
  evidence=json.loads((RECOVERY/'recovery_checksums.json').read_text())
  for n,h in evidence['files'].items():require(sha_stream(RECOVERY/n)==h,'Recovery evidence changed')
  require(json.loads((RECOVERY/'resume_equivalence.json').read_text())['passed'],'Missing resume equivalence')
  remote=json.loads((RECOVERY/'remote_verification.json').read_text());require(remote['passed'],'Missing cloud proof')
  require(sha_stream(Path(remote['archive']['downloaded_archive']))==remote['archive']['downloaded_archive_sha256'],'Independent readback archive changed')
  self.receipts={r['path']:r for r in baseline['original_artifacts']}
  self.candidates=json.loads((self.run/'execution/completed_candidates.json').read_text());require(len(self.candidates)==2,'Wrong preserved completions')
  self.done={r['candidate'] for r in self.candidates};self.selected=json.loads((self.run/'execution/selected_checkpoints.json').read_text());require(len(self.selected)==1,'Wrong selection prefix')
  self.state={'status':'running','stage':'resume_preflight','registered_candidates':90,'completed_candidates':2,'completed_optimizer_updates':13900,'completed_checkpoints':139,'selections_locked':False,'scientific_conclusion':None,'protocol_sha256':PIN,'process_id':os.getpid(),'candidate':'Raw_D50_seed123_lr0.001','update':3900,'attempt':ATTEMPT}
  self.checks=[];self.cache_indexes={};self.active={};self.current_log=[]
  self.store=VerifiedStore(cfg,self.progress,self.out,ATTEMPT+('_preflight' if preflight else ''),baseline['original_artifacts'])
  self.origin=json.loads((cfg.manifest_directory/'data_origins.json').read_text());self.data=Data(cfg,self.origin);self.input_lock=json.loads(cfg.manifest_lock_file.read_text())
  self.registration=json.loads((ROOT/'evanliang-results/configs/frozen_chronos_vs_drift_v1.json').read_text())
  self.progress(stage='resume_preflight')
 def preflight(self):
  self.check('protocol_unchanged',sha_stream(PROTOCOL)==PIN);self.store.guard.require_ready()
  for n,h in self.input_lock['derived_data_files'].items():self.check('prepared_'+n,sha_stream(self.data.local/n)==h)
  self.check('pinned_torch',torch.__version__=='2.4.1+cpu')
  self.check('source_revision',subprocess.check_output(['git','rev-parse','HEAD'],cwd=FEAS/'.local/chronos-source',text=True).strip()==SOURCE_PIN)
  for n,h in self.registration['checkpoint_files_sha256'].items():self.check('backbone_'+n,sha_stream(FEAS/'.local/checkpoint'/n)==h)
  self.store.json('logs','continuation_authorization.json',{'protocol_sha256':PIN,'manifest_lock':sha_stream(self.cfg.manifest_lock_file),'two_completed_reused':True,'resume_update':3900,'source_sha256':{p.name:sha_stream(p) for p in (Path(__file__),BASE/'verified_resume_io.py',BASE/'run_benchmark.py')},'remote_verification':'Backed-up zero-local-data provider download per new artifact; independent original archive remains verified'})
  self.progress(stage='resume_ready',candidate='Raw_D50_seed123_lr0.001',update=3900)
 def existing_scores(self,arm,dep,seed):
  result=[]
  if (arm,dep,seed)!=('Raw','D50',123):return result
  name='Raw_D50_seed123_lr0.001'
  for step in range(100,3901,100):
   stem=f'{name}/step{step:04d}';metric=self.cfg.artifact_root/'logs'/self.cfg.run_id/(stem+'_dev_metrics.json')
   summary=json.loads(metric.read_text())['aggregate'];cp=str(self.cfg.artifact_root/'checkpoints'/self.cfg.run_id/(stem+'.pt'));pred=str(self.cfg.artifact_root/'predictions'/self.cfg.run_id/(stem+'_dev_raw.npy'))
   result.append({**summary,'checkpoint':self.receipts[cp],'development_predictions':self.receipts[pred]})
  return result
 def restore(self,name,head,opt,writer):
  if name!='Raw_D50_seed123_lr0.001':return 0,0,0.
  cp=self.cfg.artifact_root/'checkpoints'/self.cfg.run_id/name/'step3900.pt';saved=torch.load(cp,map_location='cpu',weights_only=True)
  require(sha_stream(cp)=='834a37f46f7405b2210a87605dce94696ef06fce4b744da7eadac150b915b4b1','Resume checkpoint changed')
  require(saved['update']==3900 and saved['protocol_sha256']==PIN and saved['minibatch_manifest_sha256']==self.input_lock['manifests']['D50_seed123_minibatches.npy'],'Resume metadata differs')
  head.load_state_dict(saved['head_state_dict']);opt.load_state_dict(saved['optimizer_state_dict'])
  rows=list(csv.DictReader(self.cfg.scratch('live_logs/'+name+'.csv').open(newline='')));rows=[r for r in rows if int(r['update'])<=3900]
  require([int(r['update']) for r in rows]==list(range(1,3901)),'Wrong preserved log prefix');writer.writerows(rows)
  return 3900,sum(float(r['gradient_norm_before_clip'])>1 for r in rows),max(float(r['gradient_norm_before_clip']) for r in rows)

# Derive the registered training loop from unchanged reviewed source. Only resume,
# completed-group skipping, prior-score restoration and new log namespace differ.
src=textwrap.dedent(inspect.getsource(B.Benchmark.train_group))
replacements=[("for seed in seeds:\n                scores=[]", "for seed in seeds:\n                if all(f'{arm}_{dep}_seed{seed}_lr{lr:g}' in self.done for lr in LRS):continue\n                scores=self.existing_scores(arm,dep,seed)"),
 ("self.cfg.scratch('live_logs/'+name+'.csv')","self.cfg.scratch(ATTEMPT+'/live_logs/'+name+'.csv')"),
 ("writer.writeheader();start=time.perf_counter();clipped=0;maxnorm=0.;self.current_log=[]","writer.writeheader();start=time.perf_counter();self.current_log=[]\n                    start_update,clipped,maxnorm=self.restore(name,head,opt,writer)"),
 ("for step in range(1,5001):","for step in range(start_update+1,5001):")]
for old,new in replacements:
 require(src.count(old)==1,'Training-loop transformation mismatch: '+old);src=src.replace(old,new,1)
exec(compile(src,str(BASE/'run_benchmark.py')+'[registered_resume_loop]','exec'),globals())
Resume.train_group=train_group

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--preflight-only',action='store_true');a=ap.parse_args()
 torch.set_num_threads(4);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
 cfg=StorageConfig.load();job=None
 lockpath=BASE/'runs'/cfg.run_id/'resume_worker.lock';lock=lockpath.open('a+b')
 if lock.seek(0,2)==0:lock.write(b'0');lock.flush()
 lock.seek(0);import msvcrt
 msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
 ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
 try:
  job=Resume(cfg,a.preflight_only)
  if a.preflight_only:
   job.preflight()
   job.progress(status='preflight_passed',stage='remote_storage_preflight_passed');return 0
  job.execute();return 0
 except BaseException:
  if job is not None:
   failure={'status':'stopped_on_failure','traceback':traceback.format_exc(),'active_run':job.active,'last_progress':job.state,'unflushed_update_records':job.current_log,'artifact_inventory':job.store.inventory,'supervision_reads':job.data.supervision_reads,'automatic_retry':False,'protocol_changed':False}
   write_json(job.out/'FAILURE.json',failure)
   try:job.progress(status='stopped_on_failure',stage='failure_requires_review')
   except Exception:pass
  print(traceback.format_exc(),file=sys.stderr,flush=True);return 1
 finally:
  ctypes.windll.kernel32.SetThreadExecutionState(0x80000000);lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1);lock.close()
if __name__=='__main__':sys.exit(main())