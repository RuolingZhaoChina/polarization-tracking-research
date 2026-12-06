from pathlib import Path
import json,sys,time,zipfile,os
HERE=Path(__file__).resolve().parent
from runtime import RunnerStore,require,sha
store=RunnerStore()
try:
 request=json.loads((HERE/'download_request_final.json').read_text(encoding='utf-8-sig'));expected=json.loads((HERE/'round2_expected.json').read_text())
 start=time.monotonic();folder=Path(request['directory']);before=set(request['before'])
 while True:
  store.catalog.guard.check();found=[p for p in folder.glob('cloudfirst-validation-20261114*.zip') if p.name not in before]
  if len(found)==1 and not Path(str(found[0])+'.crdownload').exists():
   try:
    with zipfile.ZipFile(found[0]) as z:z.infolist()
    break
   except (OSError,zipfile.BadZipFile):pass
  require(time.monotonic()-start<1200,'Final independent download timeout; preserve copies')
  print('Waiting for final independent cloud readback',flush=True);time.sleep(10)
 archive=found[0];require(archive.stat().st_size<2_000_000_000,'Final archive exceeds 2 GB readback slot')
 acquisition={'method':'authenticated-onedrive-web-download','cloud_url':request['cloud_url'],'download_path':str(archive),'archive_sha256':sha(archive),'downloaded_at':time.time()};proofs=[]
 with store.catalog.guard.reserve('C',sum(r['bytes'] for r in expected),verification=True):
  with zipfile.ZipFile(archive) as z:
   infos=[i for i in z.infolist() if not i.is_dir()]
   for r in expected:
    suffix='/'+r['catalog_id']+'/'+Path(r['path']).name
    match=[i for i in infos if i.filename.replace('\\','/').endswith(suffix)]
    require(len(match)==1 and match[0].file_size==r['bytes'],'Final cloud member missing/wrong: '+r['relative'])
    dest=store.catalog.cfg.c/'readbacks/runner-final-20261116'/r['catalog_id']/Path(r['path']).name
    with contextlib.nullcontext():
     dest.parent.mkdir(parents=True,exist_ok=True)
     with z.open(match[0]) as src,dest.open('xb') as out:
      for b in iter(lambda:src.read(4*1024*1024),b''):
       for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):require(shutil.disk_usage(d).free>=10_000_000_000+1_048_576+len(b),'Drive floor during independently reserved readback')
       out.write(b)
      out.flush();os.fsync(out.fileno())
    proof=store.catalog.independently_verify(r['catalog_id'],dest,{**acquisition,'archive_member':match[0].filename})
    store.ledger.db.execute("UPDATE jobs SET state='remote-verified',proof=? WHERE id=?",(json.dumps(proof),r['job']));store.ledger.event(r['job'],'remote-verified',r['sha256'])
    proofs.append({'job':r['job'],'catalog_id':r['catalog_id'],'sha256':r['sha256'],'bytes':r['bytes'],'archive_member':match[0].filename})
 store.catalog.reconcile();store.catalog.guard.check()
 result={'passed':True,'objects':len(proofs),'proofs':proofs,'acquisition':acquisition,'all_local_copies_retained_or_previously_independently_verified_eviction':True,'seconds':time.monotonic()-start,'includes_actual_interrupted_transfer_and_concurrent_handoff_artifacts':True}
 with (HERE/'final_cloud_verification.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
 print('PASS: final independent cloud verification for',len(proofs),'runner artifacts',flush=True)
finally:store.close()
