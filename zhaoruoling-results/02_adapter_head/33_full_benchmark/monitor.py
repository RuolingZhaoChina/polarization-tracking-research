"""Read-only full benchmark progress; never starts/restarts a job."""
from pathlib import Path
import json
BASE=Path(__file__).resolve().parent
cfg=json.loads((BASE/'storage_config.json').read_text())
run=BASE/'runs'/cfg['run_id']; launch=json.loads((run/'launcher/launch.json').read_text())
progress=run/'execution/progress.json';failure=run/'execution/FAILURE.json'
result={'run_id':cfg['run_id'],'launch_pid':launch['PID'],'registered_candidates':90,
        'state':json.loads(progress.read_text()) if progress.exists() else {'stage':'startup_or_preflight','completed_candidates':0,'scientific_conclusion':None},
        'failure_record_present':failure.exists(),'final_report_present':(run/'execution/FINAL_REPORT.md').exists()}
try:
    import psutil
    result['launch_process_alive']=psutil.pid_exists(launch['PID'])
    pid=result['state'].get('process_id')
    if pid:result['worker_process_alive']=psutil.pid_exists(pid)
except ImportError:result['process_liveness']='Use the pinned environment for psutil process checks'
print(json.dumps(result,indent=2))
