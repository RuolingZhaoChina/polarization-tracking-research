from pathlib import Path
from dataclasses import replace
import sys,json
from cache import Config,Guard,Catalog,SafetyError,require
HERE=Path(__file__).resolve().parent;c=Config.load();test=replace(c,d=c.d/'verification-headroom-tests',c=c.c/'verification-headroom-tests',replica=c.replica/'verification-headroom-tests');g=Guard(test,lambda p:1_000_000_000_000)
checks=[]
with g.reserve('C',5_999_000_000):
 try:g.check('C',2_000_000)
 except SafetyError:checks.append('normal C allocations preserve 2 GB verification headroom')
 else:raise SafetyError('Verification reserve consumed')
 g.check('C',1_000_000,verification=True);checks.append('independent readback can use verification reserve')
 g.check('D',1_000_000);checks.append('D work does not consume C verification reserve')
cat=Catalog(c);key=json.loads((HERE/'validation/objects.json').read_text())[0]['id'];before=Path(cat.get(key)['proof'] and json.loads(cat.get(key)['proof'])['download']);r=cat.discard_verified_readback(key,dry_run=True);require(r['authorized'] and before.exists(),'Dry-run verification-cache reclaim failed');checks.append('verified readback cleanup permission checked without removing files');cat.close()
report={'passed':True,'count':len(checks),'checks':checks,'actual_files_removed':0}
with (HERE/'validation/verification_headroom_tests.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
print(json.dumps(report,indent=2))