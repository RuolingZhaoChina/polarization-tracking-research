"""Approved runtime plumbing only: immutable validated numerical runner unchanged."""
from pathlib import Path
import sys,os,json,time,shutil,inspect,textwrap,types,sqlite3,urllib.parse,hashlib
HERE=Path(__file__).resolve().parent
VALID=HERE.parent/'runner_validation_20261116'
sys.path.insert(0,str(VALID));sys.path.insert(0,str(HERE.parent/'final_validation_20261116'))
import runtime as R
import runner_binding as V
from runner_storage_hooks import FamilyTurnover
from cache import process_lock,SafetyError
B=V.L.B
CFG=R.config('cloudfirst-runtime-20261116')
STOP=HERE/'STOP.json'

def write_json(path,value):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 temp=path.with_name(path.name+'.'+str(os.getpid())+'.new')
 with temp.open('x',encoding='utf-8') as f:json.dump(value,f,indent=2,allow_nan=False);f.flush();os.fsync(f.fileno())
 os.replace(temp,path)

def fail(role,error):
 if not STOP.exists():write_json(STOP,{'role':role,'error':str(error),'utc_epoch':time.time(),'automatic_retry':False,'training_must_stop':True})

def check_stop():
 R.require(not STOP.exists(),'Shared safety stop: '+(STOP.read_text(encoding='utf-8') if STOP.exists() else ''))
 for drive in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):R.require(shutil.disk_usage(drive).free>=10_000_000_000+1_048_576,'10 GB drive floor: '+drive)

def check_services():
 check_stop()
 supervisor=HERE/'supervisor_status.json'
 if supervisor.exists():R.require(time.time()-json.loads(supervisor.read_text(encoding='utf-8'))['heartbeat']<180,'Supervisor heartbeat stale')
 for role in ('uploader','verifier'):
  path=HERE/(role+'_status.json');R.require(path.is_file(),'Missing '+role+' heartbeat')
  state=json.loads(path.read_text(encoding='utf-8'));R.require(state['status'] not in ('failed','stopped'),'Backup service unavailable: '+role)
  R.require(time.time()-state['heartbeat']<180,'Stale '+role+' heartbeat')

def status(role,**values):
 check_stop();write_json(HERE/(role+'_status.json'),{'pid':os.getpid(),'heartbeat':time.time(),'status':'running',**values})

def validate_gate():
 gate=json.loads((VALID/'FINAL_VALIDATION.json').read_text(encoding='utf-8'));R.require(gate['all_required_checks_passed'] and gate['storage_ready'],'Final storage gate failed')
 manifest=json.loads((VALID/'SHA256_FINAL.json').read_text(encoding='utf-8'))
 for name,digest in manifest['files'].items():R.require(R.sha(VALID/name)==digest,'Reviewed validation artifact changed: '+name)
 for name,digest in json.loads((VALID/'source_manifest.json').read_text(encoding='utf-8'))['registered_sources'].items():
  source=V.L.HERE/'localfirst_runner.py' if name=='registered_training_source' else V.L.FULL/'run_benchmark.py'
  R.require(R.sha(source)==digest,'Registered runner source changed')
 R.require(R.sha(B.PROTOCOL)==B.PIN,'Protocol v3 changed');R.RunnerGuard(CFG).require_ready()
 auth=json.loads((HERE/'authorization.json').read_text(encoding='utf-8'));R.require(auth['approved'] and auth['resume_update']==3900,'Missing current resume authorization')
 return gate

class LiveStore(R.RunnerStore):
 pass

# Retain all validated write guards and LocalStore calls. Mark live artifacts as
# scientific-run artifacts and apply safe queue backpressure before publication.
src=textwrap.dedent(inspect.getsource(R.RunnerStore.bytes))
src=src.replace("receipt=super().bytes(category,relative,data,_fault)","receipt=R.LocalStore.bytes(self,category,relative,data,_fault)")
R.require(src.count("'validation_only':True")==1,'Artifact metadata binding changed')
src=src.replace("'validation_only':True","'validation_only':False,'run_id':self.config.run_id")
g=dict(R.__dict__);g['R']=R;exec(compile(src,'<validated-live-immutable-writer>','exec'),g);validated_bytes=g['bytes']
def live_bytes(self,category,relative,data,_fault=None):
 check_services()
 while True:
  pending=self.catalog.db.execute('SELECT coalesce(sum(bytes),0) FROM objects WHERE proof IS NULL').fetchone()[0]
  if pending+len(data)<=self.catalog.cfg.pending_cap:break
  check_services();self.catalog.guard.check();self.progress(stage='waiting_for_verified_backup_capacity',backup_pending_bytes=pending);time.sleep(2)
 return validated_bytes(self,category,relative,data,_fault)
LiveStore.bytes=live_bytes

class GuardedFeature:
 def __init__(self,inner):self.inner=inner
 def get(self,ids,arm):check_stop();return self.inner.get(ids,arm)
 def close(self):return self.inner.close()

class LiveFeatures(V.BoundFeatures):
 def __call__(self,data,store,tag=None,index=None):
  if tag is None:return GuardedFeature(B.Features(data,store))
  for receipt in index['shards']:
   key=receipt['catalog_id'];row=store.catalog.get(key)
   if not Path(row['path']).exists():
    proof=json.loads(row['proof'])
    if not Path(proof['download']).is_file():
     request=HERE/'restore_requests'/(key+'.json')
     if not request.exists() or json.loads(request.read_text(encoding='utf-8'))['state'] in ('ready','consumed'):
      write_json(request,{'catalog_id':key,'requested':time.time(),'state':'requested'})
     start=time.monotonic()
     while True:
      check_services();value=json.loads(request.read_text(encoding='utf-8'))
      if value['state']=='ready':break
      R.require(time.monotonic()-start<900,'Fresh verified cloud restore timeout');time.sleep(2)
   start=time.monotonic()
   while not store.catalog.get(key)['proof']:
    check_services();R.require(time.monotonic()-start<900,'Feature verification barrier timed out');time.sleep(2)
  # Validated binding restores missing shards, pins every family and closes all
  # leases before family eviction. The wrapper only adds a cooperative stop gate.
  return GuardedFeature(super().__call__(data,store,tag,index))

class LiveResume(V.CloudResume):
 def progress(self,**changes):
  check_stop()
  if hasattr(self,'store'):check_services()
  return B.Benchmark.progress(self,**changes)
 def execute(self):
  check_services();R.require(self.local.allow_training,'Current authorization gate not enabled')
  R.require(self.train_group.__func__ is V.L.LocalResume.train_group,'Training computation changed')
  R.require(self.restore.__func__ is V.L.LocalResume.restore,'Recovery computation changed')
  return B.Benchmark.execute(self)

# Use the exact validated constructor with only the store-class binding replaced.
g=dict(V.CloudResume.__init__.__globals__);g['RunnerStore']=LiveStore
LiveResume.__init__=types.FunctionType(V.CloudResume.__init__.__code__,g,V.CloudResume.__init__.__name__,V.CloudResume.__init__.__defaults__,V.CloudResume.__init__.__closure__)

def cloud_url(key,filename):
 request=json.loads((VALID/'download_request_final.json').read_text(encoding='utf-8-sig'));parsed=urllib.parse.urlsplit(request['cloud_url'])
 folder=urllib.parse.parse_qs(parsed.query)['id'][0]
 site=request['cloud_url'].split('/_layouts/')[0]
 return site+'/_layouts/15/download.aspx?SourceUrl='+urllib.parse.quote(folder+'/'+key+'/'+filename,safe='')

def completed_download(url,after,before):
 root=Path(os.environ['LOCALAPPDATA'])/'Microsoft/Edge/User Data'
 wanted=urllib.parse.unquote(url);minimum=int((after+11644473600)*1_000_000)
 for profile in root.iterdir():
  if not (profile.name=='Default' or profile.name.startswith('Profile ')):continue
  history=profile/'History'
  if not history.is_file():continue
  try:
   db=sqlite3.connect(history.as_uri()+'?mode=ro&immutable=1',uri=True,timeout=1)
   rows=db.execute("SELECT d.target_path,d.state,u.url,d.start_time FROM downloads d JOIN downloads_url_chains u ON d.id=u.id WHERE u.chain_index=0 AND u.url LIKE 'PRIVATE_CLOUD_LOCATION_REDACTED' AND d.start_time>=?",(minimum-2_000_000,)).fetchall();db.close()
  except sqlite3.OperationalError:continue
  for path,state,source,stamp in rows:
   p=Path(path)
   if state==1 and urllib.parse.unquote(source)==wanted and p.name not in before and p.is_file():return p
 return None
