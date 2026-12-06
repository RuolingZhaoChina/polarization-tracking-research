"""Persistent 30-second report companion. Never changes or restarts training."""
from pathlib import Path
import sys,json,time,os,datetime,zoneinfo,sqlite3,shutil,uuid,psutil
HERE=Path(__file__).resolve().parent;BASE=HERE.parent.parent
sys.path.insert(0,str(HERE.parent));sys.path.insert(0,str(BASE/'33_cloudfirst/resume_20261116_v2'))
from local_store import Config,Guard,sha,process_lock,require
from metadata_io import read_json,write_json
CFG=Config.load();RUN=BASE/'33_full_benchmark/runs'/CFG.run_id/'execution_publication_recovery_20261119_v1';CONTROL=HERE.parent/'publication_recovery_20261119_v1';TZ=zoneinfo.ZoneInfo('Asia/Shanghai');INTERVAL=30

def timestamp(value=None):return datetime.datetime.fromtimestamp(value if value is not None else time.time(),TZ).strftime('%Y-%m-%d %H:%M:%S %Z')
def append(name,value):
 with (HERE/name).open('a',encoding='utf-8') as f:f.write(json.dumps(value)+'\n');f.flush();os.fsync(f.fileno())
def text_atomic(path,value):
 p=Path(path);temp=p.with_name(p.name+'.'+uuid.uuid4().hex+'.new')
 with temp.open('x',encoding='utf-8') as f:f.write(value);f.flush();os.fsync(f.fileno())
 end=time.monotonic()+5
 while True:
  try:os.replace(temp,p);return
  except OSError as exc:
   if getattr(exc,'winerror',None) not in (5,32,33) or time.monotonic()>=end:raise
   time.sleep(.025)
def pause(reason):
 p=CONTROL/'PAUSE_REQUESTED'
 if not p.exists():
  try:
   with p.open('x',encoding='utf-8') as f:f.write(reason+'\n')
  except FileExistsError:pass
 append('report_alerts.jsonl',{'time':time.time(),'reason':reason,'cooperative_pause_requested':True,'forced_process_signal':False})

def main():
 Guard(CFG).require_ready();seen=set();transitions={};samples=[];cycle=0;last_success=time.monotonic();prior_event=HERE/'report_events.jsonl'
 if prior_event.exists():
  for line in prior_event.read_text().splitlines():
   e=json.loads(line)
   if e['event']=='candidate_complete':seen.add(e['candidate'])
   elif e['event'] in ('raw_complete','pretrained_extraction_started'):transitions[e['event']]=e
 with process_lock(CFG.d_root/'state/persistent-progress-reporter.lock'):
  write_json(HERE/'reporter_identity.json',{'pid':os.getpid(),'parent_pid':os.getppid(),'created':psutil.Process().create_time(),'interval_seconds':INTERVAL,'worker_pid':52112,'original_monitor_pid':52440,'report':str(HERE/'PROGRESS.md'),'automatic_restart':False,'browser_automation':False})
  while True:
   tick=time.monotonic()
   try:
    p=read_json(RUN/'progress.json');done=read_json(RUN/'completed_candidates.json');checks=read_json(RUN/'validation_checks.json');m=read_json(HERE/'status.json');now=time.time();free={d:shutil.disk_usage(d).free for d in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/')};failed=[r for r in checks if not r['passed']]
    alive=psutil.pid_exists(52112);monitor_alive=psutil.pid_exists(m['monitor_pid']);monitor_age=now-m['time'];raw=sum(r['arm']=='Raw' for r in done)
    for r in done:
     if r['candidate'] not in seen:
      append('report_events.jsonl',{'time':now,'event':'candidate_complete','candidate':r['candidate'],'updates':r['updates'],'completed_number':done.index(r)+1,'source':str(RUN/'completed_candidates.json'),'backfilled_on_reporter_start':cycle==0});seen.add(r['candidate'])
    if raw==18 and 'raw_complete' not in transitions:
     e={'time':now,'event':'raw_complete','raw_completed':18,'completed_total':len(done)};append('report_events.jsonl',e);transitions['raw_complete']=e
    extracting=p.get('stage')=='frozen_feature_extraction';family=p.get('cache_family');rows=p.get('cache_rows_completed',0);total=p.get('cache_total_rows',0)
    if extracting and family=='Pretrained' and 'pretrained_extraction_started' not in transitions:
     e={'time':now,'event':'pretrained_extraction_started','raw_completed':raw,'rows':rows,'total_rows':total,'source':'Actual worker progress record'};append('report_events.jsonl',e);transitions['pretrained_extraction_started']=e
    if extracting:
     samples.append((now,family,rows));samples=[x for x in samples if x[1]==family and now-x[0]<=600]
    else:samples=[]
    rate=None;eta=None
    if len(samples)>1 and now-samples[0][0]>=30 and rows>samples[0][2]:rate=(rows-samples[0][2])/(now-samples[0][0]);eta=(total-rows)/rate
    c=sqlite3.connect(CFG.database.as_uri()+'?mode=ro',uri=True,timeout=5);c.row_factory=sqlite3.Row
    try:
     backup=[dict(r) for r in c.execute('SELECT state,count(*) AS files,sum(bytes) AS bytes FROM jobs GROUP BY state')]
     features=[dict(r) for r in c.execute("SELECT relative,bytes,sha,state FROM jobs WHERE category='features' AND relative LIKE '%/shard_%'")]
    finally:c.close()
    checkpoint=m.get('latest_validated_checkpoint');freeze_checks=[r for r in checks if any(t in r['check'] for t in ('_frozen_eval','_backbone_unchanged','_no_backbone_gradients','pretrained_registered_digest','_parameter_count'))]
    reasons=[]
    if failed:reasons.append('Recorded numerical/checkpoint validation failure')
    if min(free.values())<10_001_048_576:reasons.append('LOCAL_ARTIFACT/D: minimum-free-space guard')
    if (CFG.d_root/'state/INTEGRITY_FAILURE.json').exists():reasons.append('Local integrity failure flag')
    if not monitor_alive or monitor_age>180:reasons.append('Original safety monitor unavailable or stale')
    if (RUN/'FAILURE.json').exists():reasons.append('Worker failure record exists')
    if reasons:pause('; '.join(reasons))
    cycle+=1;s={'time':now,'timestamp':timestamp(now),'cycle':cycle,'reporter_pid':os.getpid(),'worker_pid':52112,'worker_alive':alive,'original_monitor_pid':m['monitor_pid'],'original_monitor_alive':monitor_alive,'original_monitor_age_seconds':monitor_age,'completed_candidates':len(done),'raw_completed':raw,'candidate':p['candidate'],'update':p['update'],'stage':p['stage'],'status':p['status'],'feature_family':family if extracting else None,'feature_rows_completed':rows if extracting else None,'feature_rows_total':total if extracting else None,'feature_rows_per_second_measured':rate,'feature_eta_seconds_measured':eta,'latest_validated_checkpoint':checkpoint,'validation_count':len(checks),'failed_checks':failed,'frozen_backbone_checks':freeze_checks,'completed_feature_shards':len(features),'feature_shard_bytes':sum(r['bytes'] for r in features),'backup_status':backup,'free_bytes':free,'safety_reasons':reasons,'transitions':transitions,'browser_automation':False,'local_eviction':False}
    append('progress_history.jsonl',s);write_json(HERE/'reporter_status.json',s)
    lines=['# Experiment 33 — persistent progress report','',f'Updated: **{timestamp(now)}**. Poll interval: 30 seconds. Reporter cycle: {cycle}.','',f'Worker PID **52112**: {"alive" if alive else "stopped"}. Original safety monitor PID **{m["monitor_pid"]}**: {"alive" if monitor_alive else "stopped"}; heartbeat age {monitor_age:.1f}s.',f'Completed candidates: **{len(done)}/90**. Raw: **{raw}/18**.',f'Stage: **{p["stage"]}**.',f'{"Last head candidate (feature extraction is active)" if extracting else "Current candidate"}: `{p["candidate"]}`, update **{p["update"]}/5000**.','']
    if extracting:
     lines += [f'Feature family: **{family}**. Extracted rows: **{rows:,}/{total:,}** ({100*rows/total if total else 0:.2f}%).',f'Measured recent rate: {rate:.2f} rows/s; estimated remaining extraction time {eta/3600:.2f} hours.' if rate else 'Extraction ETA: waiting for at least two progress samples.',f'Published feature shards: {len(features)}; {sum(r["bytes"] for r in features)/1e9:.3f} GB. Native shape/finiteness checks run per batch; publication receipts record SHA-256.','']
    lines += ['## Raw → representation transition','',f'Raw 18/18: {timestamp(transitions["raw_complete"]["time"]) if "raw_complete" in transitions else "not reached yet"}.',f'Pretrained extraction actually started: {timestamp(transitions["pretrained_extraction_started"]["time"]) if "pretrained_extraction_started" in transitions else "not observed yet"}.','', '## Integrity and storage','',f'Validation records: {len(checks)}; failures: **{len(failed)}**.',f'Latest validated checkpoint: `{checkpoint["candidate"]}` update {checkpoint["update"]}, SHA-256 `{checkpoint["sha256"]}`.' if checkpoint else 'Latest validated checkpoint: see native validation records; none recorded for the new current candidate yet.',f'Free space: **C: {free["LOCAL_ARTIFACT/"]/1e9:.2f} GB; D: {free["LOCAL_ARTIFACT/"]/1e9:.2f} GB**. Minimum reserve: 10 GB on both drives.',f'Safety: {"; ".join(reasons) if reasons else "no detected failures"}.','', '## Backup status — independent of training','']
    for r in backup:lines.append(f'- {r["state"]}: {r["files"]} artifacts, {(r["bytes"] or 0)/1e9:.3f} GB.')
    lines += ['', 'No browser automation, upload retry or local eviction is performed by this reporter. Backup verification is incomplete while pending counts remain.','', '## Completed candidates','', '| # | Candidate | Updates |','|---|---|---:|']
    lines += [f'| {i+1} | `{r["candidate"]}` | {r["updates"]} |' for i,r in enumerate(done)]
    lines += ['', 'Persistent records: `progress_history.jsonl` (every poll), `report_events.jsonl` (candidate/transition events), `reporter_status.json` (machine-readable latest status), and original `candidate_*.json` verification reports.','', 'Monitoring is independent of the Codex turn. It does not automatically restart training or survive a Windows reboot. A stop or safety alert is recorded; no scientific success is declared until all 90 candidates and native final validations are complete.']
    text_atomic(HERE/'PROGRESS.md','\n'.join(lines)+'\n');last_success=time.monotonic()
    if not alive or p['status']=='complete':return
   except (OSError,ValueError,sqlite3.Error) as exc:
    append('report_io_errors.jsonl',{'time':time.time(),'error':str(exc)})
    if time.monotonic()-last_success>180:pause('Persistent reporter cannot read safety records for >180s');return
   time.sleep(max(.1,INTERVAL-(time.monotonic()-tick)))
if __name__=='__main__':main()