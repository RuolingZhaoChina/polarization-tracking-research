"""Restore an evicted synthetic shard from a NEW cloud download and recover CP."""
from pathlib import Path
import json,time,zipfile,os,shutil
import numpy as np
from cache import Config,Catalog,Guard,require,sha,SafetyError
HERE=Path(__file__).resolve().parent

def exact(a,b):
 import torch
 if isinstance(a,torch.Tensor):return isinstance(b,torch.Tensor) and a.dtype==b.dtype and a.shape==b.shape and torch.equal(a,b)
 if isinstance(a,dict):return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
 if isinstance(a,(tuple,list)):return type(a)==type(b) and len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
 return a==b

def main():
 cfg=Config.load();cat=Catalog(cfg);g=Guard(cfg);request=json.loads((HERE/'validation/restore_download_request.json').read_text());eviction=json.loads((HERE/'validation/eviction_test.json').read_text());require(eviction['passed'],'No validated eviction');r=cat.get(request['id']);require(not Path(r['path']).exists(),'Cache was restored without the fresh cloud test')
 folder=Path(request['directory']);before={x['Name'] for x in request['before']};deadline=time.monotonic()+1800;last=0
 while True:
  g.check();files=[p for p in folder.glob(request['id']+'*.zip') if p.name not in before]
  if files:break
  require(time.monotonic()<deadline,'Fresh restoration download timed out')
  if time.monotonic()-last>30:print('Waiting for fresh independent restoration download; checkpoint remains protected.',flush=True);last=time.monotonic()
  time.sleep(2)
 require(len(files)==1,'Ambiguous restoration download');archive=files[0];acq={'method':'authenticated-onedrive-web-download','cloud_url':request['cloud_url'],'download_path':str(archive),'archive_sha256':sha(archive),'acquired_at':time.time(),'fresh_download_after_eviction':True}
 out=cfg.c/'readbacks/restore'/Path(r['path']).name;out.parent.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(archive) as z:
  infos=[i for i in z.infolist() if not i.is_dir()];require(len(infos)==1 and infos[0].file_size==r['bytes'],'Wrong restored cloud member')
  with g.reserve('C',r['bytes']),z.open(infos[0]) as src,out.open('xb') as dst:
   for b in iter(lambda:src.read(4*1024*1024),b''):g.check('C',len(b));dst.write(b)
   dst.flush();os.fsync(dst.fileno())
  acq['archive_member']=infos[0].filename
 require(sha(out)==r['sha'],'Fresh restore hash differs')
 cat.restore(r['id'],out,acq);require(sha(r['path'])==r['sha'],'Restored local cache differs')
 a=np.load(r['path'],mmap_mode='r',allow_pickle=False);require(a.shape==(4096,2,3,768) and a.dtype==np.float32 and np.isfinite(a).all(),'Restored representation format changed');a._mmap.close()
 # Recover protected checkpoint into another directory; never remove its
 # protected copy, original, historical local copy or cloud replica.
 first=json.loads((HERE/'validation/first_cloud_readback.json').read_text());cp=next(x for x in json.loads((HERE/'validation/objects.json').read_text()) if x['kind']=='protected-checkpoint');readback=Path(next(x['proof']['download'] for x in first['objects'] if x['id']==cp['id']));target=cfg.d/'recovery/protected_step3900_restored.pt';target.parent.mkdir(parents=True,exist_ok=True)
 with g.reserve('D',cp['bytes']),readback.open('rb') as src,target.open('xb') as dst:shutil.copyfileobj(src,dst);dst.flush();os.fsync(dst.fileno())
 require(sha(target)==cp['sha256'],'Recovered protected checkpoint hash differs')
 import torch
 recovered=torch.load(target,map_location='cpu',weights_only=True);protected=torch.load(cp['path'],map_location='cpu',weights_only=True);require(exact(recovered,protected),'Recovered head/optimizer/training metadata differ');require(recovered['update']==3900,'Wrong checkpoint step')
 report={'passed':True,'synthetic_shard_restored_from_fresh_cloud_download':True,'restored_bytes':r['bytes'],'restored_sha256':sha(r['path']),'shape':[4096,2,3,768],'dtype':'float32','restored_checkpoint_from_independent_cloud_download':True,'protected_checkpoint_head_optimizer_metadata_bitwise_equal':True,'protected_checkpoint_never_evicted':True,'checkpoint_update':3900,'checkpoint_sha256':sha(target),'historical_rng_snapshot_present':False,'benchmark_updates_executed':0,'acquisition':acq}
 with (HERE/'validation/restoration_test.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
 cat.close();print(json.dumps(report,indent=2))
if __name__=='__main__':main()