"""Verify a fresh official-client cloud download. Never deletes or uploads."""
from pathlib import Path
import argparse,csv,json,hashlib,shutil,os,time
HERE=Path(__file__).resolve().parent

def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(4*1024*1024),b''):h.update(chunk)
 return h.hexdigest()

def main():
 a=argparse.ArgumentParser();a.add_argument('--download-root',type=Path,required=True);a.add_argument('--acquisition-record',type=Path,required=True);a.add_argument('--report',type=Path,required=True);args=a.parse_args()
 plan=json.loads((HERE/'UPLOAD_PLAN.json').read_text());acq=json.loads(args.acquisition_record.read_text(encoding='utf-8'));root=args.download_root.resolve();source=Path(plan['source_folder']).resolve()
 assert root!=source and not root.is_relative_to(source) and not source.is_relative_to(root),'Independent destination required'
 assert acq['method']=='official-baidu-netdisk-client-download' and acq['completed'] is True,'Official completed download evidence required'
 assert acq['cloud_destination']==plan['proposed_cloud_destination'] and Path(acq['download_root']).resolve()==root,'Acquisition identity mismatch'
 assert acq.get('account_display_name') and acq.get('client_transfer_evidence'),'Missing account/official transfer evidence'
 assert not args.report.exists(),'Refusing to overwrite report'
 rows=list(csv.DictReader((HERE/'SHA256_MANIFEST.csv').open(encoding='utf-8')));assert len(rows)==333
 failures=[]
 for r in rows:
  assert '..' not in Path(r['relative_path']).parts and not Path(r['relative_path']).is_absolute()
  p=root/r['relative_path']
  if not p.is_file() or p.is_symlink():failures.append({'file':r['relative_path'],'error':'Missing or non-regular download'});continue
  s=p.stat();attrs=getattr(s,'st_file_attributes',0)
  if attrs & (0x1000|0x400000):failures.append({'file':r['relative_path'],'error':'Offline/recall-on-data-access file is not independent resident download'});continue
  for drive in ('LOCAL_ARTIFACT/','LOCAL_ARTIFACT/'):assert shutil.disk_usage(drive).free>=10_000_000_000,'10 GB disk reserve'
  if s.st_size!=int(r['bytes']) or sha(p)!=r['sha256']:failures.append({'file':r['relative_path'],'error':'Size or SHA-256 differs'})
 expected={r['relative_path'] for r in rows};extra=[p.name for p in root.iterdir() if p.name not in expected and p.name!='SHA256_MANIFEST.csv']
 if extra:failures.append({'error':'Unexpected downloaded entries','entries':extra})
 result={'passed':not failures,'expected_files':len(rows),'expected_shards':332,'independent_download_root':str(root),'acquisition':acq,'failures':failures,'all_local_sources_retained':True,'cleanup_authorized':False,'time':time.time()}
 with args.report.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
 print(json.dumps(result));assert not failures,'Verification failed; preserve all copies'
if __name__=='__main__':main()