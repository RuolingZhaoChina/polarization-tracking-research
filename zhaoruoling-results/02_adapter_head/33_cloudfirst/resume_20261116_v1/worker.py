"""Authorized numerical worker; no registered numerical code is changed."""
from common import *
from dataclasses import replace
import traceback,ctypes,psutil

if __name__=='__main__':
 job=None
 try:
  validate_gate();check_services()
  B.torch.set_num_threads(4);B.torch.set_num_interop_threads(1);B.torch.use_deterministic_algorithms(True)
  own_lineage={os.getpid()}|{p.pid for p in psutil.Process().parents()}
  for p in psutil.process_iter(['pid','cmdline']):
   if p.pid in own_lineage:continue
   try:names=[Path(a).name for a in (p.info['cmdline'] or [])]
   except (psutil.NoSuchProcess,psutil.AccessDenied):continue
   R.require(not any(n in ('run_benchmark.py','resume_20261113.py','localfirst_runner.py','worker.py') for n in names),'Duplicate Experiment-33 numerical worker')
  with process_lock(CFG.d_root/'state/benchmark.lock'):
   ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
   job=LiveResume(replace(CFG,allow_training=True),prepared_only=False)
   job.features=LiveFeatures(job)
   write_json(HERE/'worker_identity.json',{'actual_pid':os.getpid(),'progress_path':str(job.out/'progress.json'),'output_directory':str(job.out),'resume_update':3900,'candidate':'Raw_D50_seed123_lr0.001','threads':B.torch.get_num_threads(),'interop_threads':B.torch.get_num_interop_threads(),'deterministic_algorithms':B.torch.are_deterministic_algorithms_enabled(),'two_completed_preserved':len(job.candidates)==2,'registered_training_method_identical':job.train_group.__func__ is V.L.LocalResume.train_group})
   job.execute()
   # Numerical finalization is not archive finalization; require every queued
   # live artifact to have an independent remote SHA proof before worker exit.
   while job.store.ledger.db.execute("SELECT count(*) FROM jobs WHERE state!='remote-verified'").fetchone()[0]:
    check_services();job.progress(status='awaiting_final_cloud_verification',stage='numerical_complete_backup_pending',scientific_conclusion=None);time.sleep(2)
   job.progress(status='complete',stage='all_registered_comparisons_and_cloud_archives_validated')
   write_json(HERE/'worker_finished.json',{'pid':os.getpid(),'completed':True,'time':time.time()})
 except BaseException as error:
  fail('worker',error)
  failure={'pid':os.getpid(),'error':str(error),'traceback':traceback.format_exc(),'automatic_retry':False,'time':time.time()}
  if job is not None:
   failure.update(active=job.active,progress=job.state,unflushed_update_records=job.current_log,artifact_inventory=job.store.inventory)
   B.write_json(job.out/'FAILURE.json',failure)
   # Write stopped state through the original progress writer; the normal live
   # progress override intentionally rejects a shared STOP condition.
   try:B.Benchmark.progress(job,status='stopped_on_failure',stage='failure_requires_review')
   except Exception:pass
  write_json(HERE/'worker_failure.json',failure);raise
 finally:
  if job is not None:job.store.close()
  ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
