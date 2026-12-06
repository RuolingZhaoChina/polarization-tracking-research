from pathlib import Path
from dataclasses import replace
import sys,json
HERE=Path(__file__).resolve().parent;CF=HERE.parent
from runtime import RunnerStore,require,sha
sys.path.insert(0,str(CF.parent/'33_storage_readiness'))
from cloud_metadata import inspect_file
from cache import Guard,usage
store=RunnerStore()
try:
 receipts=json.loads((HERE/'writer_receipts.json').read_text())['records'];pred=next(r for r in receipts if r['role']=='prediction')
 row=store.catalog.get(pred['catalog_id']);proof=json.loads(row['proof']);original_guard=store.catalog.guard
 require(Path(row['path']).exists() and sha(row['path'])==row['sha'],'Verified prediction fixture unavailable')
 resident=sum(inspect_file(p)['allocated_bytes'] for p in original_guard.cfg.replica.rglob('*') if p.is_file())
 occupied=usage(original_guard.cfg.c)+resident
 # Test-only smaller cap forces real admission/reclamation code; no persistent
 # configured cap or protocol value is changed.
 tight=replace(original_guard.cfg,c_cap=occupied+original_guard.cfg.verification_reserve+8192-1024)
 store.catalog.guard=Guard(tight)
 new=store.bytes('logs','runner-validation-20261116/cap-reclaim-test.bin',b'\x55'*4096)
 require(store.catalog.get(pred['catalog_id'])['state']=='REMOTE_ONLY' and not Path(pred['path']).exists(),'Actual writer did not reclaim verified prediction under cap pressure')
 store.catalog.guard=original_guard
 store.catalog.restore(pred['catalog_id'],proof['download'],proof['acquisition'])
 require(sha(pred['path'])==pred['sha256'],'Prediction restoration failed')
 protected=next(r for r in receipts if r['role']=='protected-checkpoint')
 require(Path(protected['path']).exists() and store.catalog.get(protected['catalog_id'])['protected'],'Protected checkpoint touched')
 result={'passed':True,'actual_writer_cap_pressure_reclaimed_only_independently_verified_prediction':True,'prediction_restored_from_independent_readback':True,'protected_checkpoint_retained':True,'persistent_cap_changed':False,'training_updates':0,'new_artifact':new}
 with (HERE/'runner_cache_pressure.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
 print('PASS: actual writer handles C-cap pressure through verified-only prediction eviction and restoration')
finally:store.close()
