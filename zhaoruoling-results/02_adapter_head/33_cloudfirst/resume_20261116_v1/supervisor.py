"""Persistent supervisor: no retries, no protocol edits, stop on safety failure."""
from common import *
import subprocess,psutil,traceback

if __name__=='__main__':
 children={};logs=[]
 try:
  validate_gate();check_stop()
  with process_lock(CFG.d_root/'state/live-supervisor.lock'):
   for role in ('uploader','verifier'):
    out=(HERE/(role+'.stdout.log')).open('xb');err=(HERE/(role+'.stderr.log')).open('xb');logs.extend([out,err])
    children[role]=subprocess.Popen([sys.executable,'-B',str(HERE/'services.py'),role],stdin=subprocess.DEVNULL,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
   deadline=time.monotonic()+120
   while not all((HERE/(r+'_status.json')).exists() for r in children):
    check_stop();R.require(time.monotonic()<deadline,'Backup services did not start');time.sleep(1)
   check_services()
   control=LiveStore(CFG)
   try:canary=control.json('logs','control/resume_20261116_service_canary.json',{'experiment':33,'purpose':'Live service pipeline preflight before numerical restart','optimizer_updates':0,'protocol_sha256':B.PIN})
   finally:control.close()
   deadline=time.monotonic()+600
   while not (HERE/'verified_jobs'/(canary['job']+'.json')).exists():
    check_services();R.require(time.monotonic()<deadline,'Live backup/independent-verification pipeline canary timed out')
    write_json(HERE/'supervisor_status.json',{'supervisor_pid':os.getpid(),'heartbeat':time.time(),'status':'live_backup_preflight','canary_job':canary['job']});time.sleep(2)
   proof=json.loads((HERE/'verified_jobs'/(canary['job']+'.json')).read_text(encoding='utf-8'))
   R.require(proof['sha256']==canary['sha256'] and proof['independent_cloud'],'Live independent SHA preflight failed')
   write_json(HERE/'live_services_preflight.json',{'passed':True,'canary':canary,'proof':proof,'training_not_yet_started':True,'completed_at':time.time()})
   out=(HERE/'worker.stdout.log').open('xb');err=(HERE/'worker.stderr.log').open('xb');logs.extend([out,err])
   children['worker']=subprocess.Popen([sys.executable,'-B',str(HERE/'worker.py')],stdin=subprocess.DEVNULL,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
   last_integrity=0
   while True:
    check_services()
    for role,process in children.items():
     if process.poll() is not None:
      if role=='worker' and process.returncode==0 and (HERE/'worker_finished.json').exists():
       write_json(HERE/'supervisor_complete.json',{'pid':os.getpid(),'time':time.time(),'all_registered_work_complete':True});sys.exit(0)
      raise SafetyError(role+' exited unexpectedly: '+str(process.returncode))
    if time.time()-last_integrity>60:
     R.RunnerGuard(CFG).require_ready();R.require(R.sha(B.PROTOCOL)==B.PIN,'Protocol integrity failure');last_integrity=time.time()
    snapshot={'supervisor_pid':os.getpid(),'heartbeat':time.time(),'status':'running','free_bytes':{d:shutil.disk_usage(d+':/').free for d in ('C','D')}}
    if (HERE/'worker_identity.json').exists():
     ident=json.loads((HERE/'worker_identity.json').read_text(encoding='utf-8'));snapshot.update(worker_pid=ident['actual_pid'])
     p=Path(ident['progress_path'])
     if p.exists():snapshot['training_progress']=json.loads(p.read_text(encoding='utf-8'))
    write_json(HERE/'supervisor_status.json',snapshot);time.sleep(2)
 except BaseException as error:
  if isinstance(error,SystemExit) and error.code==0:raise
  fail('supervisor',error);write_json(HERE/'supervisor_failure.json',{'error':str(error),'traceback':traceback.format_exc(),'pid':os.getpid(),'time':time.time()});raise
 finally:
  for log in logs:log.close()
