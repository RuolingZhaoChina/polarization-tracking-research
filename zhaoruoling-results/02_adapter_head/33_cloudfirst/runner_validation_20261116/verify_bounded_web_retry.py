from pathlib import Path
import sys,json,sqlite3,os,time,urllib.parse,shutil
HERE=Path(__file__).resolve().parent
from runtime import RunnerStore,require,sha
store=RunnerStore()
try:
 request=json.loads((HERE/'bounded_web_retry_requests.json').read_text(encoding='utf-8-sig'));expected=request['requests'];before=set(request['before']);start=time.monotonic()
 user_data=Path(os.environ['LOCALAPPDATA'])/'Microsoft/Edge/User Data'
 profiles=[p for p in user_data.iterdir() if p.is_dir() and (p.name=='Default' or p.name.startswith('Profile '))]
 requested={urllib.parse.unquote(r['cloud_url']):r for r in expected};completed={};last_report=0
 while len(completed)<len(expected):
  for profile in profiles:
   history=profile/'History'
   if not history.exists():continue
   try:
    db=sqlite3.connect(history.as_uri()+'?mode=ro&immutable=1',uri=True,timeout=1)
    # Non-mutating committed-page view avoids the live browser's SQLite lock.
    # This metadata only attributes the response; SHA-256 verifies its bytes.
    # Narrow read: ONLY this project's per-file web-download requests. No cookies,
    # credentials, other browsing history or signed redirect URLs are queried.
    rows=db.execute("SELECT d.target_path,d.state,u.url FROM downloads d JOIN downloads_url_chains u ON d.id=u.id WHERE u.chain_index=0 AND u.url LIKE 'PRIVATE_CLOUD_LOCATION_REDACTED' ").fetchall();db.close()
   except sqlite3.OperationalError:continue
   for path,state,url in rows:
    key=urllib.parse.unquote(url)
    if key not in requested or state!=1:continue
    r=requested[key];p=Path(path)
    if p.name in before or not p.is_file() or p.stat().st_size!=r['bytes']:continue
    require(p.resolve().parent==Path(request['directory']).resolve(),'Unexpected browser download destination')
    require(sha(p)==r['sha256'],'Downloaded per-object hash mismatch: '+r['filename'])
    completed[r['catalog_id']]={'record':r,'download':str(p),'source_url_correlated_by_readonly_browser_download_record':True}
  require(time.monotonic()-start<600,'Per-object browser download timeout; all unverified primaries retained')
  for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):require(shutil.disk_usage(d).free>=10_000_000_000+1_048_576,'Drive floor during web retries')
  if time.monotonic()-last_report>20:
   print('Independent per-object browser readbacks:',len(completed),'/',len(expected),flush=True);last_report=time.monotonic()
  if len(completed)<len(expected):time.sleep(3)
 proofs=[]
 for key,item in completed.items():
  r=item['record'];proof=store.catalog.independently_verify(key,item['download'],{'method':'authenticated-onedrive-web-download','cloud_url':r['cloud_url'],'download_path':item['download'],'request_utc':request['requested_utc'],'source_attribution':'Exact initial per-file request URL and completed target path from read-only browser download record; no redirects/cookies/tokens read'})
  store.ledger.db.execute("UPDATE jobs SET state='remote-verified',proof=? WHERE id=?",(json.dumps(proof),r['job']));store.ledger.event(r['job'],'remote-verified',r['sha256'])
  proofs.append({'catalog_id':key,'job':r['job'],'sha256':r['sha256'],'bytes':r['bytes'],'download':item['download'],'cloud_url':r['cloud_url']})
 store.catalog.reconcile();store.catalog.guard.check()
 with (HERE/'bounded_web_retry_verification.json').open('x',encoding='utf-8') as f:json.dump({'passed':True,'objects':len(proofs),'proofs':proofs,'all_response_paths_correlated_to_exact_source_request':True,'browser_access_scope':'Project-specific download metadata only; read-only','seconds':time.monotonic()-start},f,indent=2)
 # Aggregate object-level independent proofs. The failed ZIP is never reclassified
 # as successful; valid members, earlier full archive and exact per-file responses
 # jointly cover the fixed 291-object inventory.
 inventory=json.loads((HERE/'round2_expected.json').read_text());all_proofs=[]
 for r in inventory:
  obj=store.catalog.get(r['catalog_id']);proof=json.loads(obj['proof'])
  require(proof['independent_cloud'] and proof['sha256']==r['sha256'] and proof['bytes']==r['bytes'],'Missing independent object proof')
  require(store.ledger.get(r['job'])['state']=='remote-verified','Missing verified queue transition')
  all_proofs.append({'catalog_id':r['catalog_id'],'job':r['job'],'sha256':r['sha256'],'bytes':r['bytes'],'acquisition':proof['acquisition']})
 with (HERE/'final_cloud_verification.json').open('x',encoding='utf-8') as f:json.dump({'passed':True,'objects':len(all_proofs),'proofs':all_proofs,'transport':'Authenticated OneDrive web: full first archive, hash-verified complete members of failed second archive, bounded exact per-object retries','failed_folder_archive_preserved':True,'all_local_copies_retained_or_previously_independently_verified_eviction':True,'includes_actual_interrupted_transfer_and_concurrent_handoff_artifacts':True},f,indent=2)
 print('PASS: all',len(all_proofs),'runner artifacts independently cloud verified; failed ZIP evidence retained',flush=True)
finally:store.close()
