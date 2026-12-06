from pathlib import Path
import sys,json,os,time,sqlite3,urllib.parse,shutil
import numpy as np
HERE=Path(__file__).resolve().parent
from runtime import RunnerStore,require,sha
sys.path.insert(0,str(HERE.parent.parent/'33_storage_readiness'))
from cloud_metadata import inspect_file
store=RunnerStore();start=time.monotonic()
try:
 request=json.loads((HERE/'post_eviction_web_requests.json').read_text(encoding='utf-8-sig'));before=set(request['before']);expected={urllib.parse.unquote(r['cloud_url']):r for r in request['requests']};completed={}
 for r in expected.values():require(store.catalog.get(r['catalog_id'])['state']=='REMOTE_ONLY' and not Path(store.catalog.get(r['catalog_id'])['path']).exists(),'Fresh recovery requires cold local feature')
 history=Path(os.environ['LOCALAPPDATA'])/'Microsoft/Edge/User Data/Default/History'
 with store.catalog.guard.reserve('C',sum(r['bytes'] for r in expected.values()),verification=True):
  while len(completed)<4:
   db=sqlite3.connect(history.as_uri()+'?mode=ro&immutable=1',uri=True)
   rows=db.execute("SELECT d.target_path,d.state,u.url FROM downloads d JOIN downloads_url_chains u ON d.id=u.id WHERE u.chain_index=0 AND u.url LIKE 'PRIVATE_CLOUD_LOCATION_REDACTED'").fetchall();db.close()
   for path,state,url in rows:
    key=urllib.parse.unquote(url)
    if key not in expected or state!=1:continue
    r=expected[key];p=Path(path)
    if p.name in before or not p.is_file() or p.stat().st_size!=r['bytes']:continue
    require(p.resolve().parent==Path(request['directory']).resolve() and sha(p)==r['sha256'],'Fresh cloud shard path/hash mismatch')
    completed[key]=p
   require(time.monotonic()-start<600,'Fresh post-eviction recovery download timeout')
   for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):require(shutil.disk_usage(d).free>=10_000_000_000+1_048_576,'Drive floor during fresh recovery')
   print('Fresh post-eviction shard downloads:',len(completed),'/4',flush=True)
   if len(completed)<4:time.sleep(10)
 results=[]
 for url,r in expected.items():
  key=r['catalog_id'];download=completed[url];acq={'method':'authenticated-onedrive-web-download','cloud_url':r['cloud_url'],'download_path':str(download),'request_utc':request['requested_utc'],'download_after_primary_and_synced_replica_eviction':True,'source_attribution':'Exact completed project download record; read-only; no cookies/tokens'}
  proof=store.catalog.independently_verify(key,download,acq);store.catalog.reconcile()
  store.catalog.restore(key,download,acq)
  with store.catalog.array_reader(key) as a:
   require(a.shape==(4096,2,3,768) and a.dtype==np.float32 and np.isfinite(a).all(),'Fresh restored shard shape/finite check failed')
  require(sha(store.catalog.get(key)['path'])==r['sha256'],'Fresh restored bytes differ')
  store.catalog.pin(key,False);store.catalog.evict(key)
  meta=inspect_file(store.catalog.cfg.replica/key/r['filename']);require(meta.get('on_disk_bytes')==0 and meta['allocated_bytes']==0,'Synced replica was unexpectedly hydrated')
  store.ledger.db.execute("UPDATE jobs SET proof=? WHERE id=?",(json.dumps(proof),r['job']))
  results.append({'family':r['family'],'catalog_id':key,'sha256':r['sha256'],'bytes':r['bytes'],'fresh_download':str(download),'restored_and_verified':True,'local_primary_safely_evicted_again':True,'synced_replica_allocated_bytes':0,'acquisition':acq})
 store.catalog.guard.check()
 with (HERE/'post_eviction_cloud_restore.json').open('x',encoding='utf-8') as f:json.dump({'passed':True,'four_family_fresh_cloud_restoration':results,'retained_old_readback_used':False,'optimizer_steps':0,'seconds':time.monotonic()-start,'free_bytes':{d:shutil.disk_usage(d+':/').free for d in ('C','D')}},f,indent=2)
 print('PASS: all four feature families freshly restored from cloud after eviction and safely released again',flush=True)
finally:store.close()
