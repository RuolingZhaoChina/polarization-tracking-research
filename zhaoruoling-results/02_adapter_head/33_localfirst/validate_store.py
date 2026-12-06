"""Local-first fault validation; synthetic backup tests are never cloud proof."""
from pathlib import Path
from dataclasses import replace
import sys,json,io,time,subprocess,os,hashlib,shutil
from local_store import Config,Guard,LocalStore,require,sha,SafetyError
from backup_worker import Uploader
HERE=Path(__file__).resolve().parent

def isolated(cfg,name):return replace(cfg,d_root=cfg.d_root/'tests'/name,c_root=cfg.c_root/'tests'/name,backup_root=cfg.c_root/'simulated-server'/name)
def main():
 cfg=Config.load();out=HERE/'validation';out.mkdir(exist_ok=False);checks=[]
 def check(name,ok):
  checks.append({'check':name,'passed':bool(ok)});require(ok,name)
 def blocked(name,f):
  try:f()
  except (SafetyError,ValueError,FileExistsError):check(name,True)
  else:check(name,False)
 check('training_disabled',not cfg.allow_training)
 check('primary_outside_OneDrive',not cfg.c_root.is_relative_to(cfg.backup_root) and not cfg.d_root.is_relative_to(cfg.backup_root))
 s=LocalStore(isolated(cfg,'publish'));r=s.bytes('features','a.bin',b'feature');p=Path(r['path'])
 check('features_routed_D',p.drive.upper()=='D:')
 check('local_hash_and_queued',sha(p)==r['sha256'] and s.ledger.get(r['job'])['state']=='queued')
 for category in ('checkpoints','predictions','logs','manifests'):
  x=s.bytes(category,category+'.bin',category.encode());check(category+'_routed_C',Path(x['path']).drive.upper()=='C:')
 blocked('immutable_no_overwrite',lambda:s.bytes('features','a.bin',b'changed'));check('original_not_overwritten',p.read_bytes()==b'feature')
 blocked('reject_path_escape',lambda:s.bytes('features','../bad',b'bad'))
 blocked('reject_absolute_path',lambda:s.bytes('logs',str(cfg.c_root/'bad'),b'bad'))
 for drive in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):
  old=s.guard.free_reader;s.guard.free_reader=lambda x,bad=drive:9_999_999_999 if x==bad else 500_000_000_000
  blocked(drive[0]+'_10GB_guard',lambda:s.bytes('logs','blocked'+drive[0],b'x'));s.guard.free_reader=old
 s.close()
 for kind,category in [('features','features'),('primary','logs')]:
  c=isolated(cfg,'cap-'+kind);c=replace(c,**({'features_cap':3} if kind=='features' else {'primary_c_cap':3}));ss=LocalStore(c)
  blocked(kind+'_cap',lambda:ss.bytes(category,'too-big',b'1234'));ss.close()
 c=isolated(cfg,'crash');s=LocalStore(c);blocked('simulated_crash_after_rename',lambda:s.bytes('checkpoints','cp.pt',b'checkpoint',_fault='rename'));s.close();s=LocalStore(c);recovered=s.recover();check('recovery_queues_committed_file',len(recovered)==1 and s.ledger.get(recovered[0])['state']=='queued')
 blocked('simulated_partial_write',lambda:s.bytes('features','partial',b'a'*(5*1024*1024),_fault='partial'));s.recover();row=dict(s.ledger.db.execute("SELECT * FROM jobs WHERE relative='partial'").fetchone());check('partial_retained_and_not_queued',row['state']=='incomplete' and Path(row['temp']).exists());s.close()
 c=isolated(cfg,'async');s=LocalStore(c);one=s.bytes('logs','first.bin',b'one')
 childcode="""from pathlib import Path
from dataclasses import replace
import time,sys
from local_store import Config
from backup_worker import Uploader
c=Config.load();c=replace(c,d_root=c.d_root/'tests/async',c_root=c.c_root/'tests/async',backup_root=c.c_root/'simulated-server/async')
u=Uploader(c)
def offline(src,dst,guard):
 (c.d_root/'started').write_text('ready');time.sleep(4);raise ConnectionError('SIMULATED offline transport')
try:u.publish_one(offline)
except ConnectionError:pass
finally:u.close()
"""
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1');child=subprocess.Popen([sys.executable,'-B','-c',childcode],cwd=HERE,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 deadline=time.monotonic()+30
 while not (c.d_root/'started').exists():require(time.monotonic()<deadline,'Offline worker did not start');time.sleep(.05)
 start=time.monotonic();two=s.bytes('logs','second.bin',b'two');duration=time.monotonic()-start
 check('producer_unblocked_while_uploader_waits',duration<3 and child.poll() is None)
 stdout,stderr=child.communicate(timeout=20);require(child.returncode==0,stderr.decode(errors='replace'))
 check('uploader_outage_blocks_backup_only',s.ledger.get(one['job'])['state']=='backup-blocked' and s.ledger.get(two['job'])['state']=='queued')
 check('outage_preserves_both_primaries',Path(one['path']).exists() and Path(two['path']).exists());s.close()
 c=isolated(cfg,'verify');s=LocalStore(c);r=s.bytes('logs','good.bin',b'good');u=Uploader(c);u.publish_one(lambda src,dst,g:(dst.parent.mkdir(parents=True,exist_ok=True),shutil.copyfile(src,dst)))
 check('local_replica_is_not_remote_verified',u.ledger.get(r['job'])['state']=='awaiting-readback')
 proof=u.verify_stream(r['job'],io.BytesIO(b'good'),{'method':'SYNTHETIC TEST ONLY'})
 check('matching_download_state_and_retention',u.ledger.get(r['job'])['state']=='remote-verified' and Path(r['path']).exists() and Path(u.ledger.get(r['job'])['replica']).exists() and proof['eviction_performed'] is False);s.close();u.close()
 c=isolated(cfg,'mismatch');s=LocalStore(c);r=s.bytes('logs','bad.bin',b'good');u=Uploader(c);u.publish_one(lambda src,dst,g:(dst.parent.mkdir(parents=True,exist_ok=True),shutil.copyfile(src,dst)))
 blocked('reject_independent_hash_mismatch',lambda:u.verify_stream(r['job'],io.BytesIO(b'evil'),{'method':'SYNTHETIC TEST ONLY'}));check('hash_failure_retains_primary_and_flags_integrity',Path(r['path']).read_bytes()==b'good' and (c.d_root/'state/INTEGRITY_FAILURE.json').exists());blocked('integrity_failure_prevents_new_primary_writes',lambda:s.bytes('logs','should-stop',b'bad'));s.close();u.close()
 # Add real filesystem canaries to the production queue; only uploader is run.
 live=LocalStore(cfg)
 import numpy as np,torch
 a=np.arange(192,dtype=np.float32).reshape(64,3)/192
 rs=[live.numpy('features','validation/features.npy',a),live.numpy('predictions','validation/prediction.npy',a)]
 f=io.BytesIO();torch.save({'canary':torch.from_numpy(a.copy()),'not_benchmark_checkpoint':True},f);rs.append(live.bytes('checkpoints','validation/checkpoint.pt',f.getvalue()))
 rs.append(live.bytes('logs','validation/log.csv',b'update,test\n0,canary\n'));rs.append(live.json('manifests','validation/canary.json',{'test':True,'not_frozen_manifest':True}))
 with (out/'live_canaries.json').open('x',encoding='utf-8') as f:json.dump(rs,f,indent=2)
 live.close()
 report={'passed':all(c['passed'] for c in checks),'checks':checks,'count':len(checks),'async_publication_seconds':duration,'cloud_test_claimed':False,'benchmark_training_started':False}
 with (out/'store_tests.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()