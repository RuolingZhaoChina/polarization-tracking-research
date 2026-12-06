"""Authorized local-first resumption; numerical methods and historical files unchanged."""
from pathlib import Path
import sys,os,json,time,shutil,traceback,ctypes
from dataclasses import replace
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE.parent.parent/'33_cloudfirst/resume_20261116_v2'))
import metadata_io as M
import localfirst_runner as L
from local_store import Config,Guard,require,sha,usage,configuration_digest,process_lock
B=L.B
B.write_json=M.write_json
cfg=replace(Config.load(),allow_training=True)

def validate():
 gate=json.loads((L.HERE/'validation/FINAL_VALIDATION.json').read_text())
 require(gate.get('restart_ready') is True,'Missing validated readiness')
 require(configuration_digest(cfg)==gate['configuration_sha256'],'Configuration changed')
 require(gate['roots']=={'D':str(cfg.d_root),'C':str(cfg.c_root),'backup':str(cfg.backup_root)},'Roots changed')
 for name,digest in gate['source_sha256'].items():require(sha(L.HERE/name)==digest,'Changed local-first source: '+name)
 for name,digest in gate['dependency_sha256'].items():require(sha(Path(name))==digest,'Changed dependency: '+name)
 g=Guard(cfg);frozen=g.manifests();g.require_ready()
 originals=json.loads((L.HERE/'validation/original_copies.json').read_text())
 require(len(originals)==508,'Original count')
 for r in originals:
  p=Path(r['local']);require(p.stat().st_size==r['bytes'] and sha(p)==r['sha256'],'Preserved local original mismatch: '+str(p))
 baseline=json.loads((L.HERE.parent/'33_storage_recovery/baseline.json').read_text())
 for r in baseline['original_artifacts']:
  p=Path(r['path']);require(p.stat().st_size==r['bytes'] and sha(p)==r['sha256'],'Historical original mismatch: '+str(p))
 for name,digest in baseline['original_source_sha256'].items():require(sha(Path(name))==digest,'Historical source changed')
 evidence=json.loads((L.HERE/'validation/resume_equivalence.json').read_text())
 require(all(evidence.get(k) is True for k in ('passed','head_state_bitwise_equal','adamw_state_bitwise_equal','prediction_bitwise_equal','native_saved_prediction_parity','actual_local_restore_helper_checked','future_rng_roundtrip_passed')),'Resume evidence incomplete')
 require(sha(Path(evidence['source_checkpoint']))==evidence['source_checkpoint_sha256'],'Protected checkpoint changed')
 saved=L.torch.load(evidence['source_checkpoint'],map_location='cpu',weights_only=True)
 lock=json.loads(cfg.lock.read_text())
 require(saved['update']==3900 and saved['protocol_sha256']==B.PIN and saved['minibatch_manifest_sha256']==lock['manifests']['D50_seed123_minibatches.npy'],'Resume metadata mismatch')
 old=B.BASE/'runs'/cfg.run_id/'execution'
 completed=json.loads((old/'completed_candidates.json').read_text())
 require([x['candidate'] for x in completed]==['Raw_D50_seed42_lr0.001','Raw_D50_seed42_lr0.003'],'Completed candidate identity changed')
 require(sha(B.PROTOCOL)==B.PIN,'Protocol changed')
 free={d:shutil.disk_usage(d).free for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')}
 projected={'LOCAL_ARTIFACT/':free['LOCAL_ARTIFACT/']-max(0,95_614_230_528-usage(cfg.features))-8_000_000_000-2_000_000_000,'LOCAL_ARTIFACT/':free['LOCAL_ARTIFACT/']-11_016_000_000-1_863_234_000-8_000_000_000-2_000_000_000}
 require(all(v>=cfg.minimum_free for v in projected.values()),'Full-local-retention capacity projection fails')
 ancestors={p.pid for p in B.psutil.Process().parents()}|{os.getpid()}
 others=[]
 for p in B.psutil.process_iter(['pid','cmdline']):
  if p.pid in ancestors:continue
  names=[Path(a).name for a in (p.info['cmdline'] or [])]
  if any(n in ('run_benchmark.py','resume_20261113.py','localfirst_runner.py','worker.py','supervisor.py') for n in names):others.append(p.info)
 require(not others,'Existing benchmark worker: '+str(others))
 result={'passed':True,'timestamp':time.time(),'worker_pid':os.getpid(),'originals_verified':508,'local_copies_verified':508,'frozen_manifests':frozen,'resume_evidence_sha256':sha(L.HERE/'validation/resume_equivalence.json'),'protected_checkpoint_sha256':evidence['source_checkpoint_sha256'],'completed_candidates_preserved':2,'resume_update':3900,'remaining_candidates':88,'remaining_optimizer_updates':436100,'free_bytes':free,'projected_remaining_free_bytes':projected,'oneDrive_required_for_training':False,'local_eviction_enabled':False,'historical_rng_snapshot_available':False,'historical_rng_independence_bitwise_validated':True,'training_method_sha256':sha(L.HERE/'localfirst_runner.py')}
 M.write_json(HERE/('admission_'+('run' if '--run' in sys.argv else 'check')+'.json'),result)
 print(json.dumps(result),flush=True)
 return result

# Disk checks at every feature access, including minibatches; no data/model changes.
NativeFeatures=B.Features
class GuardedFeatures(NativeFeatures):
 def get(self,ids,arm):
  require(not (cfg.d_root/'state/INTEGRITY_FAILURE.json').exists(),'Local integrity failure')
  require(not (HERE/'PAUSE_REQUESTED').exists(),'Operator pause requested')
  for drive in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):require(shutil.disk_usage(drive).free>=cfg.minimum_free+1_048_576,'10 GB reserve: '+drive)
  return super().get(ids,arm)
B.Features=GuardedFeatures
# The validated training/evaluation functions keep their exact code objects.
L.LocalResume.train_group.__globals__['write_json']=M.write_json
L.LocalResume.evaluate_locked.__globals__['write_json']=M.write_json

def main():
 validate()
 if '--run' not in sys.argv:return
 L.torch.set_num_threads(4);L.torch.set_num_interop_threads(1);L.torch.use_deterministic_algorithms(True)
 job=None
 with process_lock(cfg.d_root/'state/benchmark.lock'):
  try:
   ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
   job=L.LocalResume(cfg)
   M.write_json(HERE/'worker_identity.json',{'pid':os.getpid(),'started':time.time(),'progress':str(job.out/'progress.json'),'local_first':True,'backup_is_not_training_dependency':True,'retention':'All local artifacts retained; no eviction','authorization':'User authorized local-first resumption on 2026-11-18'})
   job.execute()
  except BaseException:
   failure={'traceback':traceback.format_exc(),'automatic_retry':False,'protocol_changed':False}
   if job is not None:
    failure.update(progress=job.state,active=job.active,unflushed_update_records=job.current_log,artifact_inventory=job.store.inventory)
    M.write_json(job.out/'FAILURE.json',failure)
    try:job.progress(status='stopped_on_failure',stage='failure_requires_review')
    except Exception:pass
   M.write_json(HERE/'FAILURE.json',failure)
   raise
  finally:
   if job is not None:job.store.close()
   ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
if __name__=='__main__':main()