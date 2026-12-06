"""Prepare approved cleanup; never deletes, hydrates cloud files or launches browsers."""
from pathlib import Path
import sys,os,json,hashlib,sqlite3,collections,zipfile,time,shutil
HERE=Path(__file__).resolve().parent;BASE=HERE.parent.parent
sys.path.insert(0,str(HERE.parent));from local_store import Config,sha,Guard
cfg=Config.load();fixture=Path(os.environ['LOCALAPPDATA'])/'FiO-Polarization-Research/Experiment-33/cloudfirst-validation-20261114';dcache=BASE/'33_full_benchmark/.local/cloudfirst-validation-20261114/cache';graph=BASE/'33_graph_validation/20261117_v1/.local';pip=Path(os.environ['LOCALAPPDATA'])/'pip/Cache';downloads=Path.home()/'Downloads'
free={d:shutil.disk_usage(d).free for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')};assert min(free.values())>=10_000_000_000
recovery=json.loads((BASE/'33_localfirst/continuation_20261118_v1/recovery_plan.json').read_text());protected=dict(recovery['preserved_sha256'])
for root in (cfg.manifests,BASE/'33_chronos2_feasibility/.local/checkpoint',BASE/'33_chronos2_feasibility/.local/chronos-source/src'):
 for p in root.rglob('*'):
  if p.is_file() and not p.is_symlink():protected.setdefault(str(p),sha(p))
protected[str(BASE/'EXPERIMENT_33_PROTOCOL.md')]=sha(BASE/'EXPERIMENT_33_PROTOCOL.md');protected[str(cfg.lock)]=sha(cfg.lock)
# Preserve project source, reports and recovery/test records. Package installations
# explicitly approved for retirement are excluded; no package source is a project source.
for root,dirs,files in os.walk(BASE):
 dirs[:]=[d for d in dirs if d not in ('.venv','.local','.git','__pycache__') and Path(root)/d!=HERE]
 for name in files:
  p=Path(root)/name
  if p.suffix in ('.py','.ps1','.md','.json','.ipynb','.csv','.pt','.npy','.npz') or p.name.endswith('.csv.gz'):protected.setdefault(str(p),sha(p))
for root in (BASE/'33_training_smoke/.local',BASE/'33_full_benchmark/.local/2026-11-07_v1'):
 for p in root.rglob('*'):
  if p.is_file() and not p.is_symlink():protected.setdefault(str(p),sha(p))
for p,h in protected.items():assert sha(Path(p))==h,'Protected checksum failed: '+p
large=[p for p in fixture.rglob('*') if p.is_file() and not p.is_symlink() and p.stat().st_size>=70_000_000 and (p.suffix=='.npy' or p.name=='received.partial')]
groups=collections.defaultdict(list)
for p in large:groups[sha(p)].append(p)
retained=[];delete=[]
for digest,paths in groups.items():
 paths.sort(key=lambda p:(0 if 'readbacks/first/' in p.as_posix() else 1,str(p)));keep=paths[0];retained.append({'path':str(keep),'bytes':keep.stat().st_size,'sha256':digest})
 for p in paths[1:]:delete.append({'path':str(p),'bytes':p.stat().st_size,'sha256':digest,'category':'C_duplicate_synthetic_fixture'})
for p in dcache.rglob('*.npy'):
 if not p.is_file() or p.is_symlink():continue
 digest=sha(p)
 if digest in groups:delete.append({'path':str(p),'bytes':p.stat().st_size,'sha256':digest,'category':'D_obsolete_synthetic_cache'})
# Retain scientific checkpoints even where the directory is otherwise obsolete.
retained_checkpoints=[str(p) for p in dcache.rglob('*.pt')]
# All downloaded candidate files have source-attribution dependencies in receipts.
c=sqlite3.connect(cfg.database.as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row;jobs=[dict(r) for r in c.execute('select * from jobs')];c.close()
refs=collections.defaultdict(list)
def find_paths(x,where):
 if isinstance(x,dict):
  for v in x.values():find_paths(v,where)
 elif isinstance(x,list):
  for v in x:find_paths(v,where)
 elif isinstance(x,str):
  if x.lower().startswith(str(downloads).lower()):refs[x.lower()].append(where)
  elif x.startswith('{') or x.startswith('['):
   try:find_paths(json.loads(x),where)
   except (ValueError,RecursionError):pass
for r in jobs:
 if r['proof']:find_paths(json.loads(r['proof']),'queue proof '+r['id'])
for root,dirs,files in os.walk(BASE):
 dirs[:]=[d for d in dirs if d not in ('.venv','.local','.git','__pycache__') and Path(root)/d!=HERE]
 for name in files:
  if name.endswith('.json'):
   p=Path(root)/name
   try:find_paths(json.loads(p.read_text(encoding='utf-8-sig')),str(p))
   except (ValueError,UnicodeError):pass
byhash={(r['bytes'],r['sha']):r for r in jobs};duplicate_downloads=[]
import re
for p in downloads.iterdir():
 if not p.is_file() or not re.match(r'^(step\d+.*\.(pt|npy|json)|candidate_validation.*\.json|training_updates.*\.csv)$',p.name):continue
 digest=sha(p)
 if (p.stat().st_size,digest) not in byhash:continue
 deps=refs.get(str(p).lower(),[])
 duplicate_downloads.append({'path':str(p),'bytes':p.stat().st_size,'sha256':digest,'dependencies':deps,'decision':'retain' if deps else 'eligible-after-final-check'})
 if not deps:delete.append({'path':str(p),'bytes':p.stat().st_size,'sha256':digest,'category':'C_unreferenced_duplicate_download'})
packages=[graph/'Microsoft.Graph.Authentication.2.41.2.zip',graph/'modules',graph/'PowerShell-7.7.0-win-x64.zip',graph/'pwsh']
# Only four named package payloads and pip cache, never the provenance records.
trees=[]
for p,cat in [(pip,'C_pip_cache')]+[(p,'D_obsolete_Graph_package') for p in packages]:
 assert p.exists() and p.resolve()==p.absolute() and not p.is_symlink()
 paths=[p] if p.is_file() else [f for f in p.rglob('*') if f.is_file() and not f.is_symlink()]
 assert not any(str(f) in protected for f in paths),'Protected artifact in cleanup tree'
 trees.append({'path':str(p),'category':cat,'bytes':sum(f.stat().st_size for f in paths),'files':len(paths)})
for r in delete:assert r['path'] not in protected and not Path(r['path']).is_symlink()
assert not any('OneDrive' in r['path'] for r in delete+trees)
# Inspect every ZIP member without extracting or modifying the archives.
zips=[]
for p in sorted(downloads.glob('cloudfirst-validation-20261114*.zip')):
 members=[]
 with zipfile.ZipFile(p) as z:
  for i in z.infolist():
   if i.is_dir():continue
   h=hashlib.sha256()
   with z.open(i) as f:
    for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
   members.append({'name':i.filename,'bytes':i.file_size,'sha256':h.hexdigest()})
 zips.append({'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p),'members':members})
for z in zips:
 other={r['sha256'] for zz in zips if zz is not z for r in zz['members']};unique=[r for r in z['members'] if r['sha256'] not in other];z['unique_content_vs_other_two']={'files':len(unique),'bytes':sum(r['bytes'] for r in unique),'members':unique}
plan={'approved_scope':'Conservative first-round cleanup; ZIPs/OneDrive/scientific artifacts retained','free_before':free,'delete_files':delete,'delete_trees':trees,'retained_verified_synthetic_fixtures':retained,'retained_validation_checkpoints':retained_checkpoints,'download_dependency_audit':duplicate_downloads,'protected_sha256':protected,'frozen_manifests':Guard(cfg).manifests(),'zip_inspection':zips}
with (HERE/'cleanup_plan.json').open('x',encoding='utf-8') as f:json.dump(plan,f,indent=2)
print(json.dumps({'protected_files_verified':len(protected),'retained_fixture_families':len(retained),'delete_file_categories':{cat:sum(r['bytes'] for r in delete if r['category']==cat) for cat in {r['category'] for r in delete}},'delete_trees':trees,'duplicate_downloads':len(duplicate_downloads),'downloads_retained_due_dependencies':sum(bool(r['dependencies']) for r in duplicate_downloads),'retained_checkpoints_in_obsolete_cache':retained_checkpoints,'ZIPs':[{'name':Path(z['path']).name,'members':len(z['members']),'unique_content_vs_other_two':{k:v for k,v in z['unique_content_vs_other_two'].items() if k!='members'}} for z in zips]},indent=2))