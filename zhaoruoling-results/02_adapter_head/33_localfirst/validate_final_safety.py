"""Final safety checks for cache permissions, queue bounds and restart gates."""
from pathlib import Path
from dataclasses import replace
import io,json,subprocess,sys
from local_store import *
from backup_worker import Uploader
from validate_store import isolated
HERE=Path(__file__).resolve().parent;cfg=Config.load();checks=[]
def blocked(name,f):
 try:f()
 except SafetyError:checks.append({'check':name,'passed':True})
 else:raise AssertionError(name)
c=isolated(cfg,'final-reclaim');s=LocalStore(c);r=s.bytes('logs','unverified.bin',b'abc');u=Uploader(c)
blocked('reclaim_refuses_unverified_primary',lambda:u.reclaim_verified(r['job'],replica=True,download=True))
u.publish_one(lambda src,dst,g:(dst.parent.mkdir(parents=True,exist_ok=True),__import__('shutil').copyfile(src,dst)))
blocked('reclaim_refuses_synced_but_unverified',lambda:u.reclaim_verified(r['job'],replica=True))
u.verify_stream(r['job'],io.BytesIO(b'abc'),{'method':'SYNTHETIC TEST ONLY'})
blocked('reclaim_refuses_synthetic_proof',lambda:u.reclaim_verified(r['job'],replica=True));require(Path(r['path']).exists(),'Primary lost');u.close();s.close()
# Use real, already independently verified canary evidence with injected NO-OP
# actions to validate authorization logic. No actual file is released or removed.
u=Uploader(cfg);row=u.ledger.db.execute('SELECT * FROM jobs WHERE state=?',('remote-verified',)).fetchone();require(row is not None,'Missing real readback proof');called=[]
proof=u.reclaim_verified(row['id'],replica=True,download=True,replica_action=lambda p:called.append(('replica-authorized-not-executed',str(p))),download_action=lambda p:called.append(('download-authorized-not-executed',str(p))))
require(len(called)==2 and Path(row['path']).exists() and Path(row['replica']).exists(),'No-op reclaim authorization wrong');checks.append({'check':'real_proof_authorizes_only_owned_replica_readback_NO_ACTION_EXECUTED','passed':True});u.close()
c=isolated(cfg,'final-queue-bound');s=LocalStore(c)
rows=[(str(i),'logs',str(i),str(c.primary/'dummy'),str(c.primary/'temp'),1,'test','queued',None,None,None) for i in range(20000)]
s.ledger.db.executemany('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?)',rows)
blocked('queue_metadata_cap_20000',lambda:s.bytes('logs','beyond-bound',b'x'));s.close()
cmd=[sys.executable,'-B',str(HERE/'localfirst_runner.py'),'--run'];result=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
require(result.returncode!=0 and 'Training disabled' in result.stderr,'CLI training gate failed');checks.append({'check':'run_CLI_refuses_before_final_approval','passed':True})
require(not (HERE.parent/'33_full_benchmark/runs/2026-11-07_v1/execution_localfirst_20261114_v1').exists(),'Training execution directory created unexpectedly')
checks.append({'check':'no_benchmark_execution_created','passed':True})
with (HERE/'validation/final_safety_tests.json').open('x',encoding='utf-8') as f:json.dump({'passed':True,'count':len(checks),'checks':checks,'actual_file_reclaims':0},f,indent=2)
print(json.dumps({'passed':True,'count':len(checks),'checks':checks,'actual_file_reclaims':0},indent=2))
if __name__=='__main__':pass