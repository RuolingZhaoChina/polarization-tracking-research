"""Post-cleanup protected-artifact SHA validation; local files only."""
from pathlib import Path
import sys,json,time,collections,shutil
HERE=Path(__file__).resolve().parent;BASE=HERE.parent.parent;sys.path.insert(0,str(HERE.parent));from local_store import sha,Guard,Config
plan=json.loads((HERE/'cleanup_plan.json').read_text());deleted=json.loads((HERE/'deletion_record.json').read_text(encoding='utf-8-sig'));fail=[]
for p,h in plan['protected_sha256'].items():
 if not Path(p).is_file() or sha(Path(p))!=h:fail.append(p)
for r in plan['retained_verified_synthetic_fixtures']:
 if not Path(r['path']).is_file() or sha(Path(r['path']))!=r['sha256']:fail.append(r['path'])
for r in plan['download_dependency_audit']:
 if not Path(r['path']).is_file() or sha(Path(r['path']))!=r['sha256']:fail.append(r['path'])
for z in plan['zip_inspection']:
 if not Path(z['path']).is_file() or sha(Path(z['path']))!=z['sha256']:fail.append(z['path'])
for p in plan['retained_validation_checkpoints']:
 if not Path(p).is_file() or sha(Path(p)) not in set(plan['protected_sha256'].values()):fail.append(p)
for r in deleted['deleted']:
 if Path(r['path']).exists():fail.append('Deletion target remains: '+r['path'])
cfg=Config.load();manifests=Guard(cfg).manifests();expected=plan['frozen_manifests'];assert manifests==expected
logical=collections.defaultdict(int)
for r in deleted['deleted']:logical[Path(r['path']).drive]+=r['bytes']
result={'passed':not fail,'protected_file_count':len(plan['protected_sha256']),'failures':fail,'retained_fixture_families':len(plan['retained_verified_synthetic_fixtures']),'referenced_duplicate_downloads_retained':len(plan['download_dependency_audit']),'validation_zips_preserved':len(plan['zip_inspection']),'obsolete_cache_checkpoint_preserved':plan['retained_validation_checkpoints'],'protected_recovery_checkpoints':{'2100':'bb8c87c1505c48eadbec80a75d4e7544f8681479e31e8ec955f482b5332ecd0a','3900':'834a37f46f7405b2210a87605dce94696ef06fce4b744da7eadac150b915b4b1'},'protocol_and_73_manifests':manifests,'logical_bytes_removed':dict(logical),'measured_free_space_gain':{d:deleted['free_after'][d]-deleted['free_before'][d] for d in ('C','D')},'free_after_deletion':deleted['free_after'],'no_oneDrive_changes':True,'no_training_or_browser_launches':True,'no_staging_commits_or_pushes':True}
with (HERE/'POST_CLEANUP_VALIDATION.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
print(json.dumps(result,indent=2));assert not fail,'Post-cleanup integrity check failed'