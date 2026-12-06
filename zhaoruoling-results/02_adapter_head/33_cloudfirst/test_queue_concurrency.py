"""Queue admission and checkpoint defaults on C:; no artifact eviction."""
from pathlib import Path
from dataclasses import replace
import sys,subprocess,json
from cache import Config,Catalog,require,SafetyError
HERE=Path(__file__).resolve().parent;c=Config.load();cfg=replace(c,d=c.d/'queue-concurrency-passed',c=c.c/'queue-concurrency-passed',replica=c.replica/'queue-concurrency-passed',pending_cap=3);cat=Catalog(cfg);cfg.cache.mkdir(parents=True,exist_ok=True)
for name in ('a','b'):(cfg.cache/name).write_bytes(b'xx')
code="from pathlib import Path;from dataclasses import replace;from cache import Config,Catalog,SafetyError;import sys;c=Config.load();c=replace(c,d=c.d/'queue-concurrency-passed',c=c.c/'queue-concurrency-passed',replica=c.replica/'queue-concurrency-passed',pending_cap=3);x=Catalog(c)\ntry:x.register(c.cache/sys.argv[1],{'test':True});print('ADMITTED')\nexcept SafetyError:print('BLOCKED')\nfinally:x.close()"
a=subprocess.Popen([sys.executable,'-B','-c',code,'a'],cwd=HERE,stdout=subprocess.PIPE,stderr=subprocess.PIPE);b=subprocess.Popen([sys.executable,'-B','-c',code,'b'],cwd=HERE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
ra=a.communicate(timeout=30);rb=b.communicate(timeout=30);(HERE/'validation/queue_child_final.json').write_text(json.dumps({'a_rc':a.returncode,'b_rc':b.returncode,'a_stdout':ra[0].decode(errors='replace'),'b_stdout':rb[0].decode(errors='replace'),'a_stderr':ra[1].decode(errors='replace'),'b_stderr':rb[1].decode(errors='replace')},indent=2));require(a.returncode==0 and b.returncode==0,'Queue test child error');require(sum(b'ADMITTED' in r[0] for r in (ra,rb))==1,'Queue admitted both competing objects');require(cat.db.execute('SELECT sum(bytes) FROM objects').fetchone()[0]==2,'Pending bound violated');cat.close()
# A new test checkpoint on C is protected even if the caller omits protection.
cfg=replace(c,d=c.d/'checkpoint-default-test',c=c.c/'checkpoint-default-test',replica=c.replica/'checkpoint-default-test');cat=Catalog(cfg);cfg.aux_cache.mkdir(parents=True,exist_ok=True);p=cfg.aux_cache/'test-checkpoint.bin';p.write_bytes(b'checkpoint-format-independent-storage-test');key=cat.register(p,{'synthetic':True},kind='checkpoint',pinned=False,protected=False);r=cat.get(key);require(r['protected']==1 and r['pinned']==1,'Checkpoint defaults unsafe')
try:cat.pin(key,False)
except SafetyError:pass
else:raise SafetyError('Checkpoint default pin bypass')
cat.close();report={'passed':True,'atomic_queue_admission':True,'competing_processes_admitted':1,'C_checkpoint_defaults_pinned_and_protected':True,'actual_evictions':0}
with (HERE/'validation/concurrency_checkpoint_policy_tests.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
print(json.dumps(report,indent=2))