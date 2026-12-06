"""First independent cloud readback. This step does not evict anything."""
from pathlib import Path
import json,time,zipfile,os
from cache import Config,Catalog,Guard,require,sha
HERE=Path(__file__).resolve().parent

def main():
 cfg=Config.load();cat=Catalog(cfg);g=Guard(cfg);records=json.loads((HERE/'validation/objects.json').read_text());request=json.loads((HERE/'validation/download_request.json').read_text());folder=Path(request['directory']);before={x['Name'] for x in request['before']};deadline=time.monotonic()+1800;last=0
 while True:
  g.check();found=[p for p in folder.glob('cloudfirst-validation-20261114*.zip') if p.name not in before]
  if found:break
  require(time.monotonic()<deadline,'Independent cloud download timed out')
  if time.monotonic()-last>30:
   print('Waiting for independent actual-size cloud download; all local sources retained.',flush=True);last=time.monotonic()
  time.sleep(2)
 require(len(found)==1,'Ambiguous independent archive');archive=found[0];acq={'method':'authenticated-onedrive-web-download','cloud_url':request['cloud_url'],'download_path':str(archive),'archive_sha256':sha(archive),'acquired_at':time.time()};results=[]
 with zipfile.ZipFile(archive) as z:
  infos=[i for i in z.infolist() if not i.is_dir()];require(len(infos)==4,'Unexpected archive objects')
  for r in records:
   matches=[i for i in infos if i.filename.replace('\\','/').endswith('/'+r['id']+'/'+Path(r['path']).name)]
   require(len(matches)==1 and matches[0].file_size==r['bytes'],'Missing/wrong cloud object');g.check('C',r['bytes']);p=cfg.c/'readbacks/first'/r['id']/Path(r['path']).name;p.parent.mkdir(parents=True,exist_ok=True)
   with z.open(matches[0]) as src,p.open('xb') as dst:
    for b in iter(lambda:src.read(4*1024*1024),b''):g.check('C',len(b));dst.write(b)
    dst.flush();os.fsync(dst.fileno())
   proof=cat.independently_verify(r['id'],p,{**acq,'archive_member':matches[0].filename});results.append({'id':r['id'],'sha256':r['sha256'],'bytes':r['bytes'],'proof':proof})
 report={'passed':True,'verified_objects':4,'feature_shards':3,'feature_bytes':3*75497600,'protected_checkpoint_verified':True,'objects':results,'archive':acq,'evictions_performed':0,'all_sources_and_replicas_retained':True}
 with (HERE/'validation/first_cloud_readback.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
 cat.close();print(json.dumps({k:v for k,v in report.items() if k!='objects'},indent=2))
if __name__=='__main__':main()