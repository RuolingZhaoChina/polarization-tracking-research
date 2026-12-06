"""Additional cap/recovery/gating tests. No benchmark runs."""
from pathlib import Path
from dataclasses import replace
import sys,io,json,shutil
from local_store import *
from backup_worker import Uploader
from validate_store import isolated
from localfirst_runner import LocalResume
HERE=Path(__file__).resolve().parent
cfg=Config.load();checks=[]
def test(name,f):
 try:f()
 except SafetyError:checks.append({'check':name,'passed':True})
 else:raise AssertionError(name)
for key in ('scratch','originals','replica','readback'):
 c=isolated(cfg,'extra-'+key);c=replace(c,**{dict(scratch='scratch_cap',originals='originals_cap',replica='replica_cap',readback='readback_cap')[key]:3})
 test(key+'_bound',lambda:Guard(c).check(key,4))
c=isolated(cfg,'extra-recovery');s=LocalStore(c);r=s.bytes('logs','recover.bin',b'recover');u=Uploader(c)
u.publish_one(lambda src,dst,g:(dst.parent.mkdir(parents=True,exist_ok=True),shutil.copyfile(src,dst)))
u.ledger.db.execute("UPDATE jobs SET state='uploading' WHERE id=?",(r['job'],));u.recover();require(u.ledger.get(r['job'])['state']=='awaiting-readback','Upload crash recovery failed');checks.append({'check':'uploader_crash_recovery_preserves_replica','passed':True})
s.close();u.close()
c=isolated(cfg,'extra-corrupt-primary');s=LocalStore(c);r=s.bytes('logs','bad.bin',b'original');Path(r['path']).write_bytes(b'corrupt!');u=Uploader(c)
test('source_hash_mismatch_stops_uploader',lambda:u.publish_one());require(Path(r['path']).exists() and (c.d_root/'state/INTEGRITY_FAILURE.json').exists(),'Corruption not retained/flagged');s.close();u.close()
c=isolated(cfg,'extra-log');s=LocalStore(c);p=c.scratch/'live_logs/any.csv';p.parent.mkdir(parents=True,exist_ok=True);p.write_text('update,loss\n1,0.1\n');r=s.file('logs','closed.csv',p);require(p.exists() and Path(r['path']).exists() and p.is_relative_to(c.scratch),'Live log retention/routing failed');s.close();checks.append({'check':'new_live_log_ownership_and_retention','passed':True})
x=LocalResume.__new__(LocalResume);x.local=cfg;test('execute_rejects_training_disabled',lambda:x.execute())
with (HERE/'validation/extra_tests.json').open('x',encoding='utf-8') as f:json.dump({'passed':True,'count':len(checks),'checks':checks},f,indent=2)
print(json.dumps({'passed':True,'count':len(checks),'checks':checks},indent=2))