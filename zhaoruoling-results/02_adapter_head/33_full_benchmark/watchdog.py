"""Independent read-only benchmark watchdog; signals worker only on actual failures.

No training/protocol changes or automatic restart. Milestones go to a durable
local event log and Windows notifications, not an unavailable chat scheduler.
"""
from pathlib import Path
import argparse,base64,ctypes,datetime,hashlib,json,os,subprocess,sys,time,traceback
from ctypes import wintypes
from xml.sax.saxutils import escape
import psutil
from storage import StorageConfig,StorageGuard,sha_stream,require
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'33_storage_readiness'))
from cloud_metadata import inspect_file


def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def write(path,obj):
    temp=path.with_name(path.name+'.new');temp.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf-8');os.replace(temp,path)
def load(path):
    for attempt in range(3):
        try:return json.loads(path.read_text(encoding='utf-8'))
        except (PermissionError,json.JSONDecodeError):
            if attempt==2:raise
            time.sleep(.1)


def provider_status(root):
    api=ctypes.WinDLL('CldApi').CfGetSyncRootInfoByPath
    api.argtypes=[wintypes.LPCWSTR,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
    api.restype=ctypes.c_long
    buf=ctypes.create_string_buffer(8192);returned=wintypes.DWORD()
    hr=api(str(root),1,buf,len(buf),ctypes.byref(returned))
    if hr<0:return {'query_error':hex(hr&0xffffffff)}
    # LARGE_INTEGER + two 4-byte policies + InSyncPolicy + HardLinkPolicy.
    status=ctypes.c_uint32.from_buffer(buf,24).value
    return {'raw':status,'hex':hex(status),'connectivity_lost':bool(status&0x40),
            'error_or_terminated':status in (0xc0000001,0xc0000002),'idle':status==1}


def toast(title,message):
    xml='<toast><visual><binding template="ToastGeneric"><text>'+escape(title)+'</text><text>'+escape(message)+'</text></binding></visual></toast>'
    xml64=base64.b64encode(xml.encode('utf-8')).decode()
    ps="""$ErrorActionPreference='Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime] > $null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType=WindowsRuntime] > $null
$xml=[Windows.Data.Xml.Dom.XmlDocument]::new()
$xml.LoadXml([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('"""+xml64+"""')))
$toast=[Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Microsoft.Windows.PowerShell').Show($toast)
"""
    result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-EncodedCommand',base64.b64encode(ps.encode('utf-16-le')).decode()],
        capture_output=True,text=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
    return {'submitted':result.returncode==0,'error':result.stderr[-500:] if result.returncode else None,
            'delivery_or_user_read_not_guaranteed':True}


def target_identity(pid,script,expected_created):
    try:
        p=psutil.Process(pid)
        return abs(p.create_time()-expected_created)<.1 and any(Path(a).resolve()==script.resolve() for a in p.cmdline() if str(a).lower().endswith('.py'))
    except psutil.Error:return False


def graceful_stop(pid,launcher_pid,script,expected_created):
    """Deliver Ctrl+C only to the verified benchmark's dedicated console.

The worker already catches BaseException and preserves failure/checkpoint state.
Never force-kill, restart, signal unrelated jobs or change worker source.
"""
    if not psutil.pid_exists(pid):return {'worker_already_exited':True}
    if not target_identity(pid,script,expected_created):return {'safe_stop_refused':'PID identity does not match benchmark'}
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.FreeConsole()
    kernel.AttachConsole.argtypes=[wintypes.DWORD]
    if not kernel.AttachConsole(pid):return {'safe_stop_error':'AttachConsole','winerror':ctypes.get_last_error()}
    try:
        members=(wintypes.DWORD*16)()
        count=kernel.GetConsoleProcessList(members,16)
        allowed={pid,launcher_pid,os.getpid()}
        actual=set(int(members[i]) for i in range(min(count,16)))
        if count>16 or not actual.issubset(allowed):return {'safe_stop_refused':'Unexpected shared console members','members':sorted(actual)}
        kernel.SetConsoleCtrlHandler(None,True)
        if not kernel.GenerateConsoleCtrlEvent(0,0):return {'safe_stop_error':'GenerateConsoleCtrlEvent','winerror':ctypes.get_last_error()}
        return {'graceful_interrupt_sent':True,'only_verified_benchmark_console_members':sorted(actual),'force_kill':False}
    finally:
        kernel.FreeConsole();kernel.SetConsoleCtrlHandler(None,False)


class Watchdog:
    def __init__(self,audit=False):
        self.audit=audit
        self.cfg=StorageConfig.load();self.guard=StorageGuard(self.cfg)
        self.run=BASE/'runs'/self.cfg.run_id;self.execution=self.run/'execution'
        self.directory=self.execution/'monitoring';self.directory.mkdir(exist_ok=True)
        self.launch=load(self.run/'launcher/launch.json')
        p=load(self.execution/'progress.json');self.pid=p['process_id'];self.created=psutil.Process(self.pid).create_time()
        self.script=(BASE/'run_benchmark.py').resolve();require(target_identity(self.pid,self.script,self.created),'Worker identity mismatch')
        self.authorization=load(self.execution/'authorization.json')
        self.last_integrity=0;self.pending_since={};self.seen=set();self.stderr_position=0
        state=self.directory/'watchdog_state.json'
        if state.exists():self.seen=set(load(state).get('seen_event_ids',[]))
        self.chat_baseline=1 # First completed candidate already reported in the current chat.
    def event(self,event_id,kind,message,notify=True,**details):
        if self.audit or event_id in self.seen:return
        entry={'utc':utc(),'id':event_id,'kind':kind,'message':message,**details}
        if notify:
            try:entry['windows_notification']=toast('Experiment 33',message)
            except Exception as e:entry['windows_notification']={'submitted':False,'error':str(e)}
        with (self.directory/'events.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(entry)+'\n');f.flush()
        self.seen.add(event_id)
    def sync_snapshot(self):
        pending=[];count=0;now=time.monotonic();current=set()
        for category in ('features','checkpoints','predictions','logs','manifests'):
            root=self.cfg.artifact_root/category/self.cfg.run_id
            if not root.exists():continue
            for folder,dirs,files in os.walk(root,followlinks=False):
                dirs[:]=[d for d in dirs if not (Path(folder)/d).is_symlink()]
                for name in files:
                    p=Path(folder)/name
                    try:m=inspect_file(p)
                    except FileNotFoundError:continue
                    count+=1
                    if m.get('in_sync_state')!=1 or m.get('modified_bytes',0)>0:
                        key=str(p);current.add(key);first=self.pending_since.setdefault(key,now)
                        pending.append({'path':key,'pending_seconds':now-first,'modified_bytes':m.get('modified_bytes'),'cloud_hresult':m.get('cloud_hresult')})
        self.pending_since={k:v for k,v in self.pending_since.items() if k in current}
        return {'managed_files':count,'pending_count':len(pending),'oldest_pending_seconds':max([x['pending_seconds'] for x in pending],default=0),'pending_sample':pending[:5]}
    def check(self):
        p=load(self.execution/'progress.json');issues=[]
        failure=self.execution/'FAILURE.json'
        checks=load(self.execution/'validation_checks.json')
        bad=[c['check'] for c in checks if not c['passed']]
        if bad:issues.append('Validation failure: '+', '.join(bad[:3]))
        if failure.exists():issues.append('Worker recorded FAILURE.json')
        if p['status']=='stopped_on_failure':issues.append('Worker stopped on a failure')
        if p['status']=='running' and not target_identity(self.pid,self.script,self.created):issues.append('Worker exited unexpectedly or PID identity changed')
        try:capacity=self.guard.check('artifacts',0);self.guard.check('scratch',0)
        except Exception as e:capacity={'error':str(e)};issues.append('Storage guard: '+str(e))
        sync=provider_status(self.cfg.artifact_root)
        if sync.get('query_error'):issues.append('OneDrive provider status unavailable: '+sync['query_error'])
        if sync.get('connectivity_lost') or sync.get('error_or_terminated'):issues.append('OneDrive reported connectivity/error/termination: '+sync['hex'])
        uploads=self.sync_snapshot()
        if uploads['oldest_pending_seconds']>7200:issues.append('OneDrive file upload pending beyond existing 2-hour timeout')
        stderr=self.run/'launcher/console.stderr.log'
        with stderr.open('r',encoding='utf-8',errors='replace') as f:
            f.seek(self.stderr_position);new_error=f.read();self.stderr_position=f.tell()
        if any(x in new_error for x in ('Traceback (most recent call last)','StorageBlocked:','RuntimeError:','MemoryError:','FloatingPointError:')):issues.append('Worker stderr reports an exception')
        if time.monotonic()-self.last_integrity>=300:
            try:
                info=self.guard.verify_manifests()
                require(info['lock_sha256']==self.authorization['manifest_lock_sha256'],'Frozen manifest lock changed')
                require(sha_stream(BASE.parent/'EXPERIMENT_33_PROTOCOL.md')==self.authorization['protocol_sha256'],'Protocol changed')
                require(sha_stream(BASE/'storage_config.json')==self.authorization['storage_config_sha256'],'Approved storage configuration changed')
                for name,h in self.authorization['source_files'].items():require(sha_stream(BASE/name)==h,'Running source changed: '+name)
            except Exception as e:issues.append('Integrity check: '+str(e))
            self.last_integrity=time.monotonic()
        candidates=load(self.execution/'completed_candidates.json') if (self.execution/'completed_candidates.json').exists() else []
        for i,c in enumerate(candidates,1):
            event_id='candidate:'+c['candidate']
            self.event(event_id,'candidate_finished',f"Candidate {i}/90 complete: {c['arm']}, {c['deployment']}, seed {c['seed']}, LR {c['lr']}; 5000 updates / 50 validations.",notify=i>self.chat_baseline,candidate=c['candidate'],completed_candidates=i)
        for dep in ('D50','D60','D70'):
            subset=[c for c in candidates if c['deployment']==dep]
            if len(subset)==30:self.event('deployment:'+dep,'deployment_finished',f'{dep} complete: all 30 registered candidates; no partial scientific conclusion.')
            for arm in ('Raw','Random-H','Random-Q','Pretrained-H','Pretrained-Q'):
                if len([c for c in subset if c['arm']==arm])==6:self.event('arm_deployment:'+arm+dep,'arm_deployment_finished',f'{arm} / {dep} block complete: 6/6 seed-LR candidates.')
        record={'utc':utc(),'watchdog_pid':os.getpid(),'worker_pid':self.pid,'worker_status':p['status'],'stage':p['stage'],
                'completed_candidates':p['completed_candidates'],'completed_updates':p['completed_optimizer_updates'],'checkpoint_validations':p['completed_checkpoints'],
                'current_candidate':p.get('candidate'),'update':p.get('update'),'provider_status':sync,'upload_status':uploads,'capacity':capacity,
                'issues':issues,'seen_event_ids':sorted(self.seen),'scientific_conclusion':None,'chat_notifications_available':False,
                'notifications':'Windows toast submissions plus local durable events; no automatic restart'}
        write(self.directory/'watchdog_state.json',record)
        if issues:
            if self.audit:return False
            self.event('error:'+str(int(time.time())),'error','Benchmark safety check failed: '+issues[0]+'. Stopping only the affected worker.',issues=issues)
            stopping={'utc':utc(),'issues':issues,'worker_progress':p}
            if target_identity(self.pid,self.script,self.created) and p['status']=='running':
                stopping['stop_request']=graceful_stop(self.pid,self.launch['PID'],self.script,self.created)
                write(self.directory/'safety_stop.json',stopping)
                deadline=time.monotonic()+120
                while psutil.pid_exists(self.pid) and time.monotonic()<deadline:time.sleep(1)
                stopping['worker_exited']=not psutil.pid_exists(self.pid)
                stopping['failure_record_present']=failure.exists()
                write(self.directory/'safety_stop.json',stopping)
                if not stopping['worker_exited']:self.event('manual_stop_attention','error','Worker did not yet acknowledge safe stop; manual review required. No force-kill attempted.')
            else:write(self.directory/'safety_stop.json',stopping)
            return False
        if p['status']=='complete':
            complete=p['completed_candidates']==90 and p['completed_optimizer_updates']==450000 and p['completed_checkpoints']==4500 and p.get('selected_evaluations')==45 and not bad and (self.execution/'FINAL_REPORT.md').is_file()
            if not complete:
                self.event('completion_inconsistent','error','Completion counters/validation/report inconsistent; final results require review.')
            elif uploads['pending_count']==0:
                self.event('all_complete','all_finished','All 90 candidates and 45 final evaluations complete; validations passed. Final report is ready in the execution folder.')
                write(self.directory/'completion.json',{'utc':utc(),'registered_matrix_complete':True,'final_report':str(self.execution/'FINAL_REPORT.md'),'cloud_uploads_pending':0,'scientific_success_claim':False})
                return False
        return True


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--once',action='store_true');ap.add_argument('--audit',action='store_true');args=ap.parse_args()
    w=Watchdog(audit=args.audit);lock=w.directory/'watchdog.lock'
    if not (args.once or args.audit):
        try:
            with lock.open('x') as f:f.write(str(os.getpid()))
        except FileExistsError:raise RuntimeError('Watchdog lock exists; inspect it instead of launching duplicate watchers')
    try:
        if args.once or args.audit:w.check();return
        w.event('watchdog_started','monitoring_started','Background monitoring active; candidate/split and error notifications will be recorded.',notify=False)
        while True:
            start=time.monotonic()
            if not w.check():break
            time.sleep(max(1,20-(time.monotonic()-start)))
    except BaseException:
        record={'utc':utc(),'watchdog_error':traceback.format_exc(),'worker_interrupted':False}
        write(w.directory/'WATCHDOG_FAILURE.json',record)
        try:w.event('watchdog_failure','monitor_error','Monitoring process failed; benchmark was not restarted. Review monitoring records.')
        except Exception:pass
        raise
    finally:
        if not (args.once or args.audit) and lock.exists() and lock.read_text()==str(os.getpid()):lock.unlink()

if __name__=='__main__':main()
