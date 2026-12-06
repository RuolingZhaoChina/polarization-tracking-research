"""Evict ONE verified synthetic cache shard; never touch protected originals."""
from pathlib import Path
import json
from cache import Config,Catalog,require,SafetyError,usage
HERE=Path(__file__).resolve().parent
cfg=Config.load();cat=Catalog(cfg);records=json.loads((HERE/'validation/objects.json').read_text());proof=json.loads((HERE/'validation/first_cloud_readback.json').read_text());require(proof['passed'] and proof['verified_objects']==4,'Independent cloud verification incomplete')
r=records[0];p=Path(r['path']);row=cat.get(r['id']);require(r['kind']=='feature' and p.name=='synthetic_00.npy' and p.is_relative_to(cfg.cache) and not row['protected'],'Only the newly created synthetic shard may be evicted')
cat.pin(r['id'],False)
with cat.reader(r['id']):
 try:cat.evict(r['id'])
 except SafetyError as exc:require('Open reader' in str(exc),'Wrong reader failure')
 else:raise SafetyError('Reader protection failed')
cat.pin(r['id'],True)
try:cat.evict(r['id'])
except SafetyError as exc:require('pinned' in str(exc),'Wrong pin failure')
else:raise SafetyError('Pinned object was evicted')
cat.pin(r['id'],False);before=usage(cfg.cache);cat.evict(r['id']);after=usage(cfg.cache);require(not p.exists() and before-after==75497600,'Verified eviction did not release expected cache bytes')
# Simulate a crash between filesystem removal and its metadata acknowledgement.
cat.db.execute('UPDATE objects SET state=? WHERE id=?',('REMOTE_VERIFIED',r['id']));cat.reconcile();require(cat.get(r['id'])['state']=='REMOTE_ONLY','Post-eviction reconciliation failed')
try:
 with cat.reader(r['id']):pass
except SafetyError:pass
else:raise SafetyError('Missing cache used without restoration')
report={'passed':True,'id':r['id'],'evicted_path':str(p),'evicted_synthetic_bytes':before-after,'independent_verification_preceded_eviction':True,'verified_open_reader_and_pin_protection':True,'metadata_recovery_after_eviction_passed':True,'requires_fresh_independent_restore':True,'protected_checkpoint_evicted':False,'original_508_touched':False}
with (HERE/'validation/eviction_test.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
cat.close();print(json.dumps(report,indent=2))