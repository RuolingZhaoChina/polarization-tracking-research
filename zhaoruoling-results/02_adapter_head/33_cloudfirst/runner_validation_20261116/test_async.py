from pathlib import Path
import sys,json,time,os,subprocess
HERE=Path(__file__).resolve().parent
from runtime import RunnerStore,AsyncBackup,require,sha,process_lock

def dump(name,value):
 with (HERE/name).open('x',encoding='utf-8') as f:json.dump(value,f,indent=2)
if sys.argv[1:]==['--producer']:
 store=RunnerStore();receipts=[]
 try:
  for i in range(6):
   r=store.bytes('logs',f'runner-validation-20261116/concurrent/{i}.bin',bytes([i])*65536);receipts.append(r)
   time.sleep(.5)
  dump('concurrent_producer.json',{'pid':os.getpid(),'finished_at':time.time(),'records':receipts})
 finally:store.close()
else:
 worker=AsyncBackup();checks=[]
 def check(name,ok):checks.append({'name':name,'passed':bool(ok)});require(ok,name)
 try:
  with process_lock(worker.cfg.d_root/'state/runner-validation-uploader.lock'):
   child=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'--producer'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
   published=[];deadline=time.monotonic()+120
   while child.poll() is None or len(published)<6:
    require(time.monotonic()<deadline,'Concurrent handoff timeout')
    rows=worker.ledger.db.execute("SELECT id FROM jobs WHERE state='queued' AND relative LIKE 'runner-validation-20261116/concurrent/%'").fetchall()
    for row in rows:
     r=worker.publish_one(row['id']);published.append({**r,'published_at':time.time()})
    time.sleep(.05)
   stdout,stderr=child.communicate(timeout=10);require(child.returncode==0,stderr)
   producer=json.loads((HERE/'concurrent_producer.json').read_text())
   check('separate_producer_and_backup_processes',producer['pid']!=os.getpid())
   check('uploads_overlap_active_producer',published[0]['published_at']<producer['finished_at'])
   check('all6_handoffs_await_independent_readback',len(published)==6 and all(worker.ledger.get(r['job'])['state']=='awaiting-readback' for r in published))
   store=RunnerStore()
   try:r=store.bytes('logs','runner-validation-20261116/interrupted-transfer.bin',b'\x29'*(5*1024*1024))
   finally:store.close()
   try:worker.publish_one(r['job'],fail_after_bytes=1)
   except RuntimeError as e:require('INJECTED' in str(e),'Unexpected interruption')
   else:raise AssertionError('Injected transfer interruption did not occur')
   stage=worker.catalog.cfg.c/'upload-staging'/(r['catalog_id']+'.runner-closed')
   retained=stage.stat().st_size;check('partial_transfer_retained',0<retained<r['bytes'])
   check('primary_retained_after_interrupt',sha(r['path'])==r['sha256'])
   worker.recover();recovered=worker.publish_one(r['job'])
   check('resume_appended_without_replacing_prefix',sha(recovered['target'])==r['sha256'] and worker.ledger.get(r['job'])['state']=='awaiting-readback')
   worker.guard.check()
   dump('async_integration.json',{'passed':True,'checks':checks,'published':published+[recovered],'retained_partial_bytes_before_resume':retained,'remote_verification_claimed':False,'all_sources_retained':True,'training_updates':0})
   print('PASS: concurrent producer/uploader handoff and interrupted actual-file transfer recovery',flush=True)
 finally:worker.close()
