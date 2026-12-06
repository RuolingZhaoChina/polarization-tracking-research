"""Copy, never move, the 508 preserved artifacts to local D storage."""
from pathlib import Path
import json,sys,os,shutil,difflib,inspect,textwrap
from local_store import Config,Guard,sha,require
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent/'33_full_benchmark'))
from storage import StorageConfig

def main():
 cfg=Config.load();guard=Guard(cfg);old=StorageConfig.load();baseline=json.loads((HERE.parent/'33_storage_recovery/baseline.json').read_text());records=[]
 guard.require_ready()
 for r in baseline['original_artifacts']:
  source=Path(r['path']);require(source.stat().st_size==r['bytes'] and sha(source)==r['sha256'],'Original hash mismatch')
  relative=source.relative_to(old.artifact_root);target=cfg.originals/relative;require(not target.exists(),'Refuse original-copy overwrite');guard.check('originals',2*r['bytes']);target.parent.mkdir(parents=True,exist_ok=True);temp=target.with_name('.'+target.name+'.copy.partial')
  with source.open('rb') as src,temp.open('xb') as dst:
   for block in iter(lambda:src.read(4*1024*1024),b''):guard.check('originals',len(block));dst.write(block)
   dst.flush();os.fsync(dst.fileno())
  require(sha(temp)==r['sha256'],'Copy hash mismatch');os.rename(temp,target)
  records.append({'source':str(source),'local':str(target),'bytes':r['bytes'],'sha256':r['sha256']})
 require(len(records)==508,'Wrong original count')
 with (HERE/'validation/original_copies.json').open('x',encoding='utf-8') as f:json.dump(records,f,indent=2)
 import localfirst_runner as L
 diffs={'training_loop.patch':''.join(difflib.unified_diff(textwrap.dedent(inspect.getsource(L.B.Benchmark.train_group)).splitlines(True),L.src.splitlines(True),fromfile='registered',tofile='localfirst')),'evaluation_loop.patch':''.join(difflib.unified_diff(textwrap.dedent(inspect.getsource(L.B.Benchmark.evaluate_locked)).splitlines(True),L.esrc.splitlines(True),fromfile='registered',tofile='localfirst'))}
 for n,text in diffs.items():
  with (HERE/'validation'/n).open('x',encoding='utf-8') as f:f.write(text)
 print(json.dumps({'originals_copied_and_verified':len(records),'source_bytes':sum(r['bytes'] for r in records),'frozen':guard.manifests(),'free_GB':{v:shutil.disk_usage(v).free/1e9 for v in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')}}))
if __name__=='__main__':main()