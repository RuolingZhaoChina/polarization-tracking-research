from pathlib import Path
from dataclasses import replace
import sys,json
HERE=Path(__file__).resolve().parent
from runtime import RunnerStore,require,sha
from cache import Guard,SafetyError
store=RunnerStore();checks=[]
try:
 for blocked_drive in ('C','D'):
  guard=Guard(store.catalog.cfg,free=lambda p:10_000_000_000 if p[0]==blocked_drive else 10**12)
  try:guard.check()
  except SafetyError as e:require('10 GB reserve' in str(e),'Wrong guard failure');checks.append({'name':blocked_drive+'_floor_blocks_admission','passed':True})
  else:raise AssertionError('Drive floor not enforced')
 original=store.catalog.cfg;pending=store.catalog.db.execute('SELECT coalesce(sum(bytes),0) FROM objects WHERE proof IS NULL').fetchone()[0]
 store.catalog.cfg=replace(original,pending_cap=pending+10)
 relative='runner-validation-20261116/queue-must-not-write.bin';target=store.config.artifact('logs',relative)
 try:store.bytes('logs',relative,b'x'*11)
 except SafetyError as e:require('queue full' in str(e),'Wrong queue failure')
 else:raise AssertionError('Queue limit not enforced')
 require(not target.exists(),'Rejected queue publication wrote a file')
 store.catalog.cfg=original;store.catalog.guard.check()
 checks.append({'name':'queue_rejects_before_artifact_write','passed':True})
 with (HERE/'runtime_safety_guards.json').open('x',encoding='utf-8') as f:json.dump({'passed':True,'checks':checks,'only_test_instances_changed':True,'persistent_configuration_changed':False,'training_updates':0},f,indent=2)
 print('PASS: runner integration enforces both drive floors and rejects full-queue writes before publication')
finally:store.close()
