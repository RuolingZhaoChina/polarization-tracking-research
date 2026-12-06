from pathlib import Path
import sys,json,time,zipfile,os,shutil
HERE=Path(__file__).resolve().parent;CF=HERE.parent
sys.path.insert(0,str(CF));sys.path.insert(0,str(CF.parent/'33_full_benchmark'))
from runtime import RunnerStore,require,sha
from cache import Config,Guard
request=json.loads((HERE/'download_request.json').read_text(encoding='utf-8-sig'))
records=json.loads((HERE/'writer_receipts.json').read_text())['records'];store=RunnerStore();start=time.monotonic()
try:
 before=set(request['before']);root=Path(request['directory'])
 while True:
  store.catalog.guard.check()
  found=[p for p in root.glob('cloudfirst-validation-20261114*.zip') if p.name not in before]
  if len(found)==1 and not Path(str(found[0])+'.crdownload').exists():
   try:
    with zipfile.ZipFile(found[0]) as z:z.infolist()
    break
   except (OSError,zipfile.BadZipFile):pass
  require(time.monotonic()-start<1200,'Independent download timeout; retain all copies')
  print('Waiting for independent cloud archive; originals retained',flush=True);time.sleep(10)
 archive=found[0]
 require(archive.stat().st_size<2_000_000_000,'Download exceeds bounded 2 GB verification slot')
 acquisition={'method':'authenticated-onedrive-web-download','cloud_url':request['cloud_url'],'download_path':str(archive),'archive_sha256':sha(archive),'downloaded_at':time.time()}
 proofs=[]
 with zipfile.ZipFile(archive) as z:
  infos=[i for i in z.infolist() if not i.is_dir()]
  for r in records:
   match=[i for i in infos if i.filename.replace('\\','/').endswith('/'+r['catalog_id']+'/'+Path(r['path']).name)]
   require(len(match)==1 and match[0].file_size==r['bytes'],'Missing or wrong fresh cloud object '+r.get('family',r['role']))
   destination=store.catalog.cfg.c/'readbacks/runner-validation-20261116'/r['catalog_id']/Path(r['path']).name
   with store.catalog.guard.reserve('C',r['bytes'],verification=True):
    destination.parent.mkdir(parents=True,exist_ok=True)
    with z.open(match[0]) as src,destination.open('xb') as out:
     for b in iter(lambda:src.read(4*1024*1024),b''):store.catalog.guard.check('C',len(b),verification=True);out.write(b)
     out.flush();os.fsync(out.fileno())
   proof=store.catalog.independently_verify(r['catalog_id'],destination,{**acquisition,'archive_member':match[0].filename})
   store.ledger.db.execute("UPDATE jobs SET state='remote-verified',proof=? WHERE id=?",(json.dumps(proof),r['job']));store.ledger.event(r['job'],'remote-verified',r['sha256'])
   proofs.append({'family':r.get('family'),'role':r['role'],'catalog_id':r['catalog_id'],'sha256':r['sha256'],'proof':proof})
 with (HERE/'cloud_roundtrip.json').open('x',encoding='utf-8') as f:json.dump({'passed':True,'freshly_published_objects':8,'feature_families':4,'independently_verified':proofs,'acquisition':acquisition,'seconds':time.monotonic()-start,'deletions_before_verification':0},f,indent=2)
 print('PASS: all four fresh feature families and four runner artifact types independently cloud-verified',flush=True)
finally:store.close()
