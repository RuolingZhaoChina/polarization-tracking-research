"""Cross-process reservation tests; no large allocations and no deletions."""
from pathlib import Path
from dataclasses import replace
import subprocess,sys,json,os
from cache import Config,Guard,require,SafetyError
HERE=Path(__file__).resolve().parent;c=Config.load();cfg=replace(c,d=c.d/'reservation-tests-final',c=c.c/'reservation-tests-final',replica=c.replica/'reservation-tests-final');checks=[]
free=lambda p:10_000_000_000+1_048_576+1000
g=Guard(cfg,free)
with g.reserve('C',700):
 try:g.check('C',400)
 except SafetyError:checks.append('same-process competing allocation blocked')
 else:raise SafetyError('Reservation not counted')
 code="from dataclasses import replace;from cache import Config,Guard,SafetyError;c=Config.load();c=replace(c,d=c.d/'reservation-tests-final',c=c.c/'reservation-tests-final',replica=c.replica/'reservation-tests-final');g=Guard(c,lambda p:10000000000+1048576+1000)\ntry:g.check('C',400)\nexcept SafetyError:print('BLOCKED')\nelse:raise RuntimeError('Concurrent allocation incorrectly passed')"
 result=subprocess.run([sys.executable,'-B','-c',code],cwd=HERE,capture_output=True,text=True,timeout=30);require(result.returncode==0 and 'BLOCKED' in result.stdout,'Cross-process reserve not enforced');checks.append('second process sees first-process reservation')
g.check('C',1000);checks.append('reservation released on normal exit')
code="from dataclasses import replace;from cache import Config,Guard;import os;c=Config.load();c=replace(c,d=c.d/'reservation-tests-final',c=c.c/'reservation-tests-final',replica=c.replica/'reservation-tests-final');g=Guard(c,lambda p:10000000000+1048576+1000);r=g.reserve('C',700);r.__enter__();os._exit(0)"
result=subprocess.run([sys.executable,'-B','-c',code],cwd=HERE,capture_output=True,timeout=30);require(result.returncode==0,'Owned reservation child failed');g.check('C',1000);checks.append('dead owner reservation safely reconciled by PID and creation time')
g=Guard(cfg,lambda p:1_000_000_000_000)
for where,amount in [('C',cfg.c_cap-1_000_000),('D',cfg.d_cap-1_000_000)]:
 with g.reserve(where,amount,verification=(where=='C')):
  try:g.check(where,2_000_000,verification=(where=='C'))
  except SafetyError:checks.append(where+' cap counts outstanding reservations')
  else:raise SafetyError('Reservation cap exceeded')
report={'passed':True,'count':len(checks),'checks':checks,'actual_large_allocations':0,'benchmark_started':False}
with (HERE/'validation/reservation_tests_final.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
print(json.dumps(report,indent=2))