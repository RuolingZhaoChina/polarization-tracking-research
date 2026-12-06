from pathlib import Path
import sys,json,shutil,time,subprocess
HERE=Path(__file__).resolve().parent;CF=HERE.parent
sys.path.insert(0,str(CF));sys.path.insert(0,str(CF.parent/'33_full_benchmark'))
from runtime import RunnerStore,require,sha
from cache import usage
from storage import StorageConfig,StorageGuard
import numpy as np
store=RunnerStore();start=time.perf_counter()
try:
 baseline=json.loads((CF.parent/'33_storage_recovery/baseline.json').read_text())
 originals=baseline['original_artifacts'];require(len(originals)==508,'Wrong original count')
 for r in originals:require(sha(r['path'])==r['sha256'],'Original artifact changed: '+r['path'])
 copies=json.loads((CF.parent/'33_localfirst/validation/original_copies.json').read_text())
 require(len(copies)==508 and all(sha(r['local'])==r['sha256'] for r in copies),'Historical copies changed')
 for path,digest in baseline['original_source_sha256'].items():require(sha(path)==digest,'Original source changed')
 for name in ('33_localfirst','33_cloudfirst'):
  old=json.loads((CF.parent/name/'SHA256.json').read_text())
  require(all(sha(CF.parent/name/p)==h for p,h in old['files'].items()),'Historical validation changed')
 cfg=StorageConfig.load();frozen=StorageGuard(cfg).verify_manifests()
 resume=json.loads((CF.parent/'33_storage_recovery/resume_equivalence.json').read_text());require(resume['passed'],'Saved resume proof failed')
 family_sizes={}
 for tag in ('Pretrained','Random_42','Random_123','Random_2026'):
  a=np.load(cfg.manifest_directory/(tag+'_cache_ids.npy'),mmap_mode='r',allow_pickle=False);n=len(a)
  family_sizes[tag]={'rows':n,'bytes':n*2*3*768*4+128*((n+4095)//4096)}
 largest=max(x['bytes'] for x in family_sizes.values());require(largest+usage(store.catalog.cfg.d)<store.catalog.cfg.d_cap,'Active full family cannot fit D cap')
 old_progress=json.loads((CF.parent/'33_full_benchmark/runs/2026-11-07_v1/execution/progress.json').read_text())
 completed=json.loads((CF.parent/'33_full_benchmark/runs/2026-11-07_v1/execution/completed_candidates.json').read_text())
 require(len(completed)==2 and old_progress['update']==3900 and old_progress['status']=='stopped_on_failure','Benchmark state changed unexpectedly')
 matches={json.loads(r['identity']).get('job'):dict(r) for r in store.catalog.db.execute('SELECT * FROM objects').fetchall()}
 jobs=store.ledger.db.execute('SELECT * FROM jobs ORDER BY rowid').fetchall();expected=[]
 for row in jobs:
  r=dict(row);obj=matches[r['id']];expected.append({'job':r['id'],'catalog_id':obj['id'],'path':r['path'],'relative':r['relative'],'category':r['category'],'sha256':r['sha'],'bytes':r['bytes']})
 with (HERE/'round2_expected.json').open('x',encoding='utf-8') as f:json.dump(expected,f,indent=2)
 result={'passed':True,'original_artifacts_unchanged':508,'historical_local_copies_unchanged':508,'frozen_manifests':frozen,'protocol_sha256':frozen['protocol_sha256'],'historical_source_and_evidence_unchanged':True,'two_completed_candidates_preserved':True,'protected_resume_update':3900,'saved_resume_equivalence_passed':True,'full_family_sizes':family_sizes,'largest_family_plus_existing_D_validation_bytes':largest+usage(store.catalog.cfg.d),'D_cap':store.catalog.cfg.d_cap,'C_cap':store.catalog.cfg.c_cap,'joint_managed_cap':store.catalog.cfg.c_cap+store.catalog.cfg.d_cap,'new_validation_artifacts_frozen_for_final_readback':len(expected),'free_bytes':{d:shutil.disk_usage(d+':/').free for d in ('C','D')},'original_progress_sha256':sha(CF.parent/'33_full_benchmark/runs/2026-11-07_v1/execution/progress.json'),'git_cached_stat':subprocess.check_output(['git','diff','--cached','--stat'],text=True),'seconds':time.perf_counter()-start}
 require(not result['git_cached_stat'].strip(),'Unexpected staged changes')
 with (HERE/'preservation_and_capacity.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
 print(json.dumps(result,indent=2))
finally:store.close()
