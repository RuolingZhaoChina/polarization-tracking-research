"""Create three exact-size synthetic shards and a pinned protected checkpoint copy."""
from pathlib import Path
import json,os,sys,time,shutil
import numpy as np
from cache import Config,Catalog,Guard,sha,require
HERE=Path(__file__).resolve().parent

def main():
 cfg=Config.load();g=Guard(cfg);out=HERE/'validation';out.mkdir(exist_ok=False);cat=Catalog(cfg);cfg.cache.mkdir(parents=True,exist_ok=True);records=[];start=time.perf_counter()
 for i in range(3):
  rng=np.random.default_rng(20261114+i);a=rng.standard_normal((4096,2,3,768),dtype=np.float32);require(np.isfinite(a).all(),'Invalid synthetic shard');g.check('D',a.nbytes+4096)
  p=cfg.cache/f'synthetic_{i:02d}.npy';require(not p.exists(),'Refuse overwrite')
  with p.open('xb') as f:np.save(f,a,allow_pickle=False);f.flush();os.fsync(f.fileno())
  require(p.stat().st_size==75_497_600,'Wrong exact shard size');key=cat.register(p,{'synthetic_storage_test':True,'shape':[4096,2,3,768],'dtype':'float32','seed':20261114+i},pinned=True)
  records.append({'id':key,'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p),'kind':'feature'});del a
 # Copy only the already preserved checkpoint, never move or alter its sources.
 base=HERE.parent/'33_full_benchmark';source=base/'.local/localfirst/2026-11-07_v1/originals/checkpoints/2026-11-07_v1/Raw_D50_seed123_lr0.001/step3900.pt';expected='834a37f46f7405b2210a87605dce94696ef06fce4b744da7eadac150b915b4b1'
 require(sha(source)==expected,'Protected checkpoint changed');p=cfg.cache/'protected_step3900.pt';g.check('D',source.stat().st_size)
 with source.open('rb') as src,p.open('xb') as dst:shutil.copyfileobj(src,dst);dst.flush();os.fsync(dst.fileno())
 key=cat.register(p,{'candidate':'Raw_D50_seed123_lr0.001','update':3900,'historical_rng_saved':False},kind='checkpoint',pinned=True,protected=True);records.append({'id':key,'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p),'kind':'protected-checkpoint'})
 # Stage closed copies outside the sync root, then atomically rename onto C:.
 staging=cfg.c/'upload-staging';staging.mkdir(parents=True,exist_ok=True)
 for r in records:
  source=Path(r['path']);target=cfg.replica/r['id']/source.name;g.check('C',2*r['bytes']);target.parent.mkdir(parents=True,exist_ok=True);tmp=staging/(r['id']+'.closed')
  with source.open('rb') as src,tmp.open('xb') as dst:
   for block in iter(lambda:src.read(4*1024*1024),b''):g.check('C',len(block));dst.write(block)
   dst.flush();os.fsync(dst.fileno())
  require(sha(tmp)==r['sha256'] and not target.exists(),'Replica stage hash/collision');os.rename(tmp,target);r['replica']=str(target)
 with (out/'objects.json').open('x',encoding='utf-8') as f:json.dump(records,f,indent=2)
 with (out/'preparation.json').open('x',encoding='utf-8') as f:json.dump({'synthetic_shards':3,'shape':[4096,2,3,768],'dtype':'float32','shard_bytes':75497600,'protected_checkpoint_preserved':True,'independently_cloud_verified':False,'seconds':time.perf_counter()-start},f,indent=2)
 cat.close();print(json.dumps({'objects':len(records),'synthetic_bytes':3*75_497_600,'elapsed_seconds':time.perf_counter()-start,'no_evictions':True}))
if __name__=='__main__':main()