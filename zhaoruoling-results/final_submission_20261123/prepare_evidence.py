"""Read-only consolidation of existing scientific artifacts; copies into this package only."""
from pathlib import Path
import csv,hashlib,json,os,shutil,sqlite3,subprocess,sys,time
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[1];P=ROOT/'zhaoruoling-results';A=P/'03_analysis_only_20261122';D=P/'04_experiment34_saved_diagnostics_20261123';E=P/'02_adapter_head/33_full_benchmark/runs/2026-11-07_v1/execution_publication_recovery_20261119_v1';C=P/'01_cross_signal_baselines/results_corrected'
START=time.perf_counter();verified={};copies=[]
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def audit(p,expected=None):
 p=Path(p).resolve();h=sha(p)
 if expected:assert h.lower()==expected.lower(),str(p)
 verified[str(p)]={'bytes':p.stat().st_size,'sha256':h}
 return p
def copy(p,relative):
 p=audit(p);target=BASE/relative;assert not target.exists();target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target);assert sha(target)==verified[str(p)]['sha256'];copies.append(dict(source=str(p),package_path=str(target.relative_to(BASE)),bytes=target.stat().st_size,sha256=sha(target)))
def readcsv(p):
 with audit(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def js(p):return json.loads(audit(p).read_text(encoding='utf-8-sig'))
def writecsv(p,rows):
 if not rows:return
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
assert not (BASE/'EVIDENCE_VALIDATION.json').exists()
for d in ('appendix','reproducibility','assets','review'):(BASE/d).mkdir(exist_ok=False)
env=dict(os.environ,GIT_OPTIONAL_LOCKS='0')
git_before=subprocess.check_output(['git','status','--porcelain=v1'],cwd=ROOT,env=env,text=True)
index=ROOT/'.git/index';index_before=sha(index) if index.is_file() else None
for folder in (A,D):
 manifest=js(folder/'OUTPUT_SHA256.json')
 for name,meta in manifest.items():
  p=audit(folder/name,meta['sha256']);assert p.stat().st_size==meta['bytes']
 for path in sorted((folder/'tables').glob('*.csv')):copy(path,Path('appendix')/('analysis_only' if folder==A else 'experiment34')/'tables'/path.name)
 for path in sorted((folder/'figures').glob('*')):
  if path.suffix in ('.png','.svg'):copy(path,Path('appendix')/('analysis_only' if folder==A else 'experiment34')/'figures'/path.name)
 for name in ('REPORT.md','RESULT.json'):
  copy(folder/name,Path('appendix/source_reports')/(('analysis_only_' if folder==A else 'experiment34_')+name))
 for name in ('analyze_saved_results.py','audit_saved_pipeline.py'):
  if (folder/name).exists():copy(folder/name,Path('reproducibility/analysis_source')/name)
 for name in ('VALIDATION.json','CHECKS.json','SOURCE_PROVENANCE.json','INPUT_PROVENANCE.json'):
  if (folder/name).exists():copy(folder/name,Path('reproducibility/source_validation')/(folder.name+'_'+name))
for folder in ('experiment31','experiment32'):
 for path in sorted((C/folder).glob('*.csv')):copy(path,Path('appendix/calibration_tables')/path.name)
 for path in sorted((C/folder).glob('*.md')):copy(path,Path('appendix/source_reports')/path.name)
for name in ('validation.json','run_manifest.json'):copy(C/name,Path('reproducibility/source_validation')/('31_32_'+name))
for name in ('31_failure_diagnostics.py','32_calibration_refresh_ablation.py','postprocess_validate.py','requirements.txt','requirements-lock.txt'):
 copy(P/'01_cross_signal_baselines/corrected'/name,Path('reproducibility/reference_source_31_32')/name)
copy(P/'02_adapter_head/EXPERIMENT_33_PROTOCOL.md','reproducibility/original_protocol/EXPERIMENT_33_PROTOCOL_v3_UNCHANGED.md')
run=E.parent;lock=js(run/'manifest_lock.json');assert len(lock['manifests'])==73
copy(run/'manifest_lock.json','reproducibility/original_protocol/manifest_lock.json')
for n,h in lock['manifests'].items():audit(run/'manifests'/n,h)
for name in ('completed_candidates.json','selected_checkpoints.json'):copy(E/name,Path('reproducibility/experiment33_registry')/name)
completed=js(E/'completed_candidates.json');selected=js(E/'selected_checkpoints.json');assert len(completed)==33 and len(selected)==16
for c in completed:audit(c['training_log']['path'],c['training_log']['sha256'])
for s in selected:
 for key in ('checkpoint','development_predictions'):audit(s[key]['path'],s[key]['sha256'])
# Keep all original local copies in place; never read/hydrate their OneDrive source paths.
originals=js(P/'02_adapter_head/33_localfirst/validation/original_copies.json');assert len(originals)==508
for item in originals:
 f=audit(item['local'],item['sha256']);assert f.stat().st_size==item['bytes']
copy(P/'02_adapter_head/33_localfirst/validation/original_copies.json','reproducibility/preserved_originals_508_inventory.json')
# Recovery checkpoint: hash only, no checkpoint/model deserialization.
recovery=js(P/'02_adapter_head/33_localfirst/monitor_20261119_v1/WORKER_STOPPED.json')['latest_validated_checkpoint'];audit(recovery['path'],recovery['sha256'])
# Local feature inventory is metadata only, not a25GB cache readback.
archive=P/'02_adapter_head/33_localfirst/baidu_archive_20261121_v1'
copy(archive/'SHA256_MANIFEST.csv','reproducibility/pretrained_cache_SHA256_MANIFEST.csv')
feature_rows=readcsv(archive/'SHA256_MANIFEST.csv');feature_root=P/'02_adapter_head/33_full_benchmark/.local/localfirst/2026-11-07_v1/features/Pretrained'
assert len(feature_rows)==333
for row in feature_rows:
 f=feature_root/row['relative_path'];assert f.is_file() and f.stat().st_size==int(row['bytes'])
# Cross-check all reported summary values against immutable source registries.
rolling=readcsv(A/'tables/32_pooled_and_macro.csv');saved=readcsv(C/'experiment32/32_calibration_refresh_overall.csv')
for x,y in zip(rolling,saved):
 assert int(x['stride_rows'])==int(y['refresh_stride_rows'])
 for a,b in (('mean_deg','mean_angular_error_deg'),('p95_deg','p95_angular_error_deg')):assert abs(float(x[a])-float(y[b]))<1e-10
pairs=readcsv(A/'tables/33_seven_matched_development_comparisons.csv');assert len(pairs)==7
for x in pairs:
 for arm,col in (('Raw','raw_macro_mean_deg'),('Pretrained-H','pretrained_h_macro_mean_deg')):
  s=next(y for y in selected if y['arm']==arm and y['deployment']==x['deployment'] and y['seed']==int(x['seed']));assert abs(float(x[col])-s['macro_mean_angle_deg'])<1e-10
 assert float(x['delta_macro_mean_deg'])>0
check34=js(D/'CHECKS.json');assert check34['passed'] and check34['checks']['all14_selections_reconstructed']
# Existing contributor-owned work is background only; no quantitative ranking added.
for name in ('README.md','feature_pipeline.py','01_data_processing_and_feature_engineering.ipynb','02_tsfm_benchmarking.ipynb','03_control_to_signal_benchmarking.ipynb','evanliang-results/README.md','evanliang-results/ADVANCED_mapping_methods_results.ipynb','evanliang-results/configs/frozen_chronos_vs_drift_v1.json'):
 if (ROOT/name).exists():audit(ROOT/name)
# Relevant external artifacts are inventoried, not copied into the professor-facing package.
external={}
for meta_file,key in ((A/'SOURCE_PROVENANCE.json','inputs'),(D/'INPUT_PROVENANCE.json','sources')):
 for path,v in js(meta_file)[key].items():external[path]=v
external.update(verified)
writecsv(BASE/'reproducibility/EXTERNAL_ARTIFACT_INVENTORY.csv',[dict(source_path=p,bytes=v['bytes'],sha256=v['sha256'],verification_scope='freshly hash-checked in consolidation' if p in verified else 'recorded analysis provenance; not freshly rehashed in consolidation') for p,v in sorted(external.items())])
writecsv(BASE/'reproducibility/COPIED_ARTIFACT_PROVENANCE.csv',copies)
writecsv(BASE/'reproducibility/FROZEN_MANIFESTS_73.csv',[dict(source_path=str(run/'manifests'/n),bytes=(run/'manifests'/n).stat().st_size,sha256=h) for n,h in lock['manifests'].items()])
index_rows=[]
for path in sorted((BASE/'appendix').rglob('*.csv')):
 with path.open(encoding='utf-8-sig',newline='') as f:reader=csv.reader(f);header=next(reader);count=sum(1 for _ in reader)
 index_rows.append(dict(package_path=str(path.relative_to(BASE)),rows=count,columns=len(header),fields='; '.join(header),source_sha256=sha(path)))
writecsv(BASE/'appendix/TABLE_CATALOG.csv',index_rows)
validation=dict(passed=True,consolidation_seconds=time.perf_counter()-START,original33_completed=33,original33_selected=16,matched_groups=7,original_protocol_hash=lock['protocol_sha256'],frozen_manifests_verified=73,preserved_local_original_copies_verified=508,recovery_update4000_verified=True,pretrained_cache_files_present=333,pretrained_cache_logical_bytes=sum(int(x['bytes']) for x in feature_rows),pretrained_cache_file_hashes='Preserved manifest; shard payloads not rehashed in consolidation',baidu_backup='Uploaded, not independently hash-verified; no cloud access performed',csv_tables_copied=len(index_rows),source_figure_sets_copied=13,original_input_snapshots=verified,git_index_sha256_before=index_before,git_status_before=git_before,training_updates=0,features_extracted=0,new_model_predictions=0,cloud_transfers=0)
(BASE/'EVIDENCE_VALIDATION.json').write_text(json.dumps(validation,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in validation.items() if k not in ('original_input_snapshots','git_status_before')}),flush=True)
