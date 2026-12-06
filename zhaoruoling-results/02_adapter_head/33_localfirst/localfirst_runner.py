"""Protocol-v3 local-first adapter. Training remains disabled in config.json."""
from pathlib import Path
import sys,copy,json,os,time,inspect,textwrap,random
HERE=Path(__file__).resolve().parent;FULL=HERE.parent/'33_full_benchmark';sys.path.insert(0,str(FULL))
import resume_20261113 as R
import run_benchmark as B
from local_store import Config,LocalStore,Guard,require,sha,configuration_digest
import numpy as np
import torch

def capture_rng():
 n=np.random.get_state()
 return {'torch':torch.get_rng_state().clone(),'numpy':{'name':n[0],'keys':torch.from_numpy(n[1].astype(np.int64)),'position':n[2],'has_gauss':n[3],'cached_gaussian':n[4]},'python':random.getstate()}
def restore_rng(x):
 torch.set_rng_state(x['torch']);n=x['numpy'];np.random.set_state((n['name'],n['keys'].numpy().astype(np.uint32),n['position'],n['has_gauss'],n['cached_gaussian']));random.setstate(x['python'])

def remap(obj,mapping):
 if isinstance(obj,str):return mapping.get(obj,obj)
 if isinstance(obj,list):return [remap(x,mapping) for x in obj]
 if isinstance(obj,dict):return {k:remap(v,mapping) for k,v in obj.items()}
 return obj

class LocalResume(B.Benchmark):
 def __init__(self,local,prepared_only=False):
  self.local=local;self.cfg=B.StorageConfig.load();self.run=B.BASE/'runs'/self.cfg.run_id;self.out=self.run/('execution_localfirst_20261114_v1'+('_prepared' if prepared_only else ''))
  self.out.mkdir(parents=True,exist_ok=False);self.start=time.perf_counter();self.process=B.psutil.Process();self.peak=self.process.memory_info().rss
  self.originals=json.loads((HERE/'validation/original_copies.json').read_text());self.pathmap={x['source']:x['local'] for x in self.originals}
  self.receipts={x['source']:{'path':x['local'],'bytes':x['bytes'],'sha256':x['sha256'],'historical_cloud_receipt_preserved':True} for x in self.originals}
  self.candidates=remap(json.loads((self.run/'execution/completed_candidates.json').read_text()),self.pathmap);require(len(self.candidates)==2,'Wrong completed candidate count')
  self.selected=remap(json.loads((self.run/'execution/selected_checkpoints.json').read_text()),self.pathmap);self.done={c['candidate'] for c in self.candidates}
  self.state={'status':'prepared' if prepared_only else 'running','stage':'localfirst_preflight','registered_candidates':90,'completed_candidates':2,'completed_optimizer_updates':13900,'completed_checkpoints':139,'selections_locked':False,'scientific_conclusion':None,'protocol_sha256':B.PIN,'process_id':os.getpid(),'candidate':'Raw_D50_seed123_lr0.001','update':3900,'backup_independent':True}
  self.checks=[];self.cache_indexes={};self.active={};self.current_log=[];self.store=LocalStore(local,self.progress)
  self.store.inventory=list(self.receipts.values());self.store.recover()
  self.origin=json.loads((self.cfg.manifest_directory/'data_origins.json').read_text());self.data=B.Data(self.cfg,self.origin);self.input_lock=json.loads(self.cfg.manifest_lock_file.read_text())
  self.registration=json.loads((B.ROOT/'evanliang-results/configs/frozen_chronos_vs_drift_v1.json').read_text())
  self.progress(stage='localfirst_prepared')
 def preflight(self):
  self.check('protocol_pin',sha(B.PROTOCOL)==B.PIN);self.store.guard.require_ready()
  for x in self.originals:self.check('original_copy_'+Path(x['local']).name,sha(Path(x['local']))==x['sha256'])
  for n,h in self.input_lock['derived_data_files'].items():self.check('prepared_'+n,sha(self.data.local/n)==h)
  baseline=json.loads((HERE.parent/'33_storage_recovery/baseline.json').read_text())
  for name,digest in baseline['original_source_sha256'].items():self.check('preserved_source_'+Path(name).name,sha(Path(name))==digest)
  self.check('registration_pin',sha(B.ROOT/'evanliang-results/configs/frozen_chronos_vs_drift_v1.json')==self.origin['source_registration_sha256'])
  smoke_provenance=json.loads((B.SMOKE/'results/2026-11-07_v1/provenance.json').read_text())
  self.check('validated_heads_unchanged',sha(B.SMOKE/'33_training_smoke.py')==smoke_provenance['script_sha256'])
  self.check('torch_pin',torch.__version__=='2.4.1+cpu')
  self.check('source_pin',B.subprocess.check_output(['git','rev-parse','HEAD'],cwd=B.FEAS/'.local/chronos-source',text=True).strip()==B.SOURCE_PIN)
  for name in ('model.py','pipeline.py','dataset.py','config.py','layers.py'):self.check('backbone_source_'+name,sha(Path(B.chronos.__file__).parent/'chronos2'/name)==sha(B.FEAS/'.local/chronos-source/src/chronos/chronos2'/name))
  for n,h in self.registration['checkpoint_files_sha256'].items():self.check('backbone_'+n,sha(B.FEAS/'.local/checkpoint'/n)==h)
 def existing_scores(self,arm,dep,seed):
  out=[]
  if (arm,dep,seed)!=('Raw','D50',123):return out
  cloud=self.cfg.artifact_root;name='Raw_D50_seed123_lr0.001'
  for step in range(100,3901,100):
   stem=f'{name}/step{step:04d}';mp=str(cloud/'logs'/self.cfg.run_id/(stem+'_dev_metrics.json'));metric=json.loads(Path(self.pathmap[mp]).read_text())['aggregate']
   cp=str(cloud/'checkpoints'/self.cfg.run_id/(stem+'.pt'));pred=str(cloud/'predictions'/self.cfg.run_id/(stem+'_dev_raw.npy'))
   out.append({**metric,'checkpoint':self.receipts[cp],'development_predictions':self.receipts[pred]})
  return out
 def restore(self,name,head,opt,writer):
  if name!='Raw_D50_seed123_lr0.001':return 0,0,0.
  p=self.local.originals/'checkpoints'/self.cfg.run_id/name/'step3900.pt';saved=torch.load(p,map_location='cpu',weights_only=True)
  require(sha(p)=='834a37f46f7405b2210a87605dce94696ef06fce4b744da7eadac150b915b4b1','Local resume checkpoint differs')
  require(saved['update']==3900 and saved['protocol_sha256']==B.PIN and saved['minibatch_manifest_sha256']==self.input_lock['manifests']['D50_seed123_minibatches.npy'],'Wrong resume origin')
  head.load_state_dict(saved['head_state_dict']);opt.load_state_dict(saved['optimizer_state_dict'])
  if 'rng_state' in saved:restore_rng(saved['rng_state'])
  # Historical checkpoint has no RNG snapshot. The bitwise replay test must
  # demonstrate non-consumption and RNG independence; never invent old state.
  rows=list(B.csv.DictReader(self.cfg.scratch('live_logs/'+name+'.csv').open(newline='')));rows=[r for r in rows if int(r['update'])<=3900]
  require([int(r['update']) for r in rows]==list(range(1,3901)),'Log prefix differs');writer.writerows(rows)
  return 3900,sum(float(r['gradient_norm_before_clip'])>1 for r in rows),max(float(r['gradient_norm_before_clip']) for r in rows)
 def archive_cache(self,tag):
  self.progress(stage='cache_retained_locally',cache_family=tag,backup_pending_independent=True)
  B.write_json(self.out/f'{tag}_local_retention.json',{'primary_retained':True,'cloud_backup_independent':True,'shards':self.cache_indexes[tag]['shards']})
 def execute(self):
  require(self.local.allow_training,'Training disabled pending final approval')
  result=json.loads((HERE/'validation/FINAL_VALIDATION.json').read_text());require(result.get('restart_ready') is True,'Final validation gate incomplete')
  require(result.get('roots')=={'D':str(self.local.d_root),'C':str(self.local.c_root),'backup':str(self.local.backup_root)},'Validation belongs to different roots')
  require(configuration_digest(self.local)==result['configuration_sha256'],'Storage settings changed after validation')
  for name,digest in result['source_sha256'].items():require(sha(HERE/name)==digest,'Implementation changed after validation')
  for path,digest in result['dependency_sha256'].items():require(sha(Path(path))==digest,'Registered dependency changed after validation')
  return super().execute()

# Registered computation retained; only recovery, paths, retention and RNG
# checkpoint metadata differ. Save the complete diff for review.
src=R.src
old="self.cfg.scratch(ATTEMPT+'/live_logs/'+name+'.csv')";require(src.count(old)==1,'Log routing patch mismatch');src=src.replace(old,"self.local.scratch/'live_logs'/str(name+'.csv')")
old='                        logpath.unlink()';require(src.count(old)==0 or src.count(old)==1,'Unexpected log cleanup')
# Match the exact statement regardless of dedented indentation.
lines=src.splitlines(True);removed=[l for l in lines if 'logpath.unlink()' in l];require(len(removed)==1,'Expected one legacy log cleanup');src=''.join(l for l in lines if 'logpath.unlink()' not in l)
old="'minibatch_manifest_sha256':self.input_lock['manifests'][f'{dep}_seed{seed}_minibatches.npy']},blob)"
require(src.count(old)==1,'RNG metadata patch mismatch');src=src.replace(old,"'minibatch_manifest_sha256':self.input_lock['manifests'][f'{dep}_seed{seed}_minibatches.npy'],'rng_state':capture_rng()},blob)")
old="require(logpath.resolve().is_relative_to((self.cfg.scratch_root/self.cfg.run_id).resolve()),'Unsafe scratch log cleanup')"
require(src.count(old)==1,'Live log ownership patch mismatch');src=src.replace(old,"require(logpath.resolve().is_relative_to(self.local.scratch.resolve()),'Local live-log ownership failed')")
g=dict(B.__dict__);g.update(capture_rng=capture_rng,ATTEMPT='localfirst_20261114_v1');exec(compile(src,'<registered-localfirst-training-loop>','exec'),g);LocalResume.train_group=g['train_group']

esrc=textwrap.dedent(inspect.getsource(B.Benchmark.evaluate_locked));begin=esrc.index('        if tag:\n            proofs=');end=esrc.index("    require(len(metrics)==45",begin)
esrc=esrc[:begin]+esrc[end:];eg=dict(B.__dict__);exec(compile(esrc,'<registered-localfirst-evaluation>','exec'),eg);LocalResume.evaluate_locked=eg['evaluate_locked']

def main():
 import argparse,traceback,ctypes
 from local_store import process_lock
 p=argparse.ArgumentParser();mode=p.add_mutually_exclusive_group(required=True);mode.add_argument('--prepare-only',action='store_true');mode.add_argument('--run',action='store_true');args=p.parse_args()
 local=Config.load()
 if args.run:
  require(local.allow_training,'Training disabled: final approval is required')
  gate=json.loads((HERE/'validation/FINAL_VALIDATION.json').read_text());require(gate.get('restart_ready') is True,'Backup/final validation incomplete')
 torch.set_num_threads(4);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
 for proc in B.psutil.process_iter(['pid','cmdline']):
  if proc.info['pid']==os.getpid():continue
  names=[Path(a).name for a in (proc.info['cmdline'] or [])]
  require(not any(n in ('run_benchmark.py','resume_20261113.py','localfirst_runner.py') for n in names),'Another Experiment-33 worker is active')
 job=None
 with process_lock(local.d_root/'state/benchmark.lock'):
  try:
   job=LocalResume(local,prepared_only=args.prepare_only)
   if args.prepare_only:job.preflight();job.progress(status='prepared_not_running',stage='awaiting_final_approval')
   else:
    if os.name=='nt':ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    job.execute()
  except BaseException:
   if job is not None:
    B.write_json(job.out/'FAILURE.json',{'traceback':traceback.format_exc(),'active':job.active,'progress':job.state,'unflushed_update_records':job.current_log,'artifact_inventory':job.store.inventory,'automatic_retry':False})
    try:job.progress(status='stopped_on_failure',stage='failure_requires_review')
    except Exception:pass
   raise
  finally:
   if job is not None:job.store.close()
   if args.run and os.name=='nt':ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
if __name__=='__main__':main()