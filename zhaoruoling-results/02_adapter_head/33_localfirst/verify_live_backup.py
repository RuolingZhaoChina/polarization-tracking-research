"""Verify only the fresh independent browser download; never evict sources."""
from pathlib import Path
import json,time
from local_store import Config,Guard,sha,require
from backup_worker import Uploader
HERE=Path(__file__).resolve().parent
cfg=Config.load();g=Guard(cfg);request=json.loads((HERE/'validation/download_request.json').read_text());folder=Path(request['directory']);before={x['Name'] for x in request['before']};deadline=time.monotonic()+180
while True:
 g.check('readback',0)
 files=[p for p in folder.glob('localfirst_20261114_v1*.zip') if p.name not in before]
 if files:break
 require(time.monotonic()<deadline,'Independent browser download timed out');time.sleep(1)
require(len(files)==1,'Ambiguous independent download');download=files[0]
evidence={'method':'authenticated-onedrive-web-download','cloud_url':request['cloud_url'],'download_path':str(download),'archive_sha256':sha(download),'downloaded_at':time.time(),'source_and_synced_copies_retained':True}
ep=HERE/'validation/browser_acquisition.json'
with ep.open('x',encoding='utf-8') as f:json.dump(evidence,f,indent=2)
u=Uploader(cfg)
try:
 results=u.verify_archive(download,ep);require(len(results)==5,'Expected five independent verified canaries')
 records=[dict(r) for r in u.ledger.db.execute('SELECT id,state,sha,path,replica FROM jobs')]
 require(len(records)==5 and all(r['state']=='remote-verified' for r in records),'Incomplete live backup proof')
 require(all(Path(r['path']).is_file() and Path(r['replica']).is_file() and sha(Path(r['path']))==r['sha']==sha(Path(r['replica'])) for r in records),'Retention/hash mismatch')
 report={'passed':True,'verified_canaries':len(results),'results':results,'all_primary_and_replica_copies_retained':True,'zero_local_data_readback_used':False,'evictions_performed':False,'independent_archive':evidence}
 with (HERE/'validation/live_backup_verification.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
 print(json.dumps({k:v for k,v in report.items() if k!='results'},indent=2))
finally:u.close()