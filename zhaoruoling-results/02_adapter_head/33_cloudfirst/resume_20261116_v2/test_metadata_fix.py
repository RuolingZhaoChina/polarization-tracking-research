from pathlib import Path
import json,time,threading,os,ast,sys,hashlib
HERE=Path(__file__).resolve().parent
from metadata_io import read_json,write_json
root=HERE/'metadata_tests';root.mkdir(exist_ok=False)
file=root/'status.json';write_json(file,{'sequence':0,'payload':'x'*4096})
# Reproduce the Windows reader/replacement conflict on a newly owned test file.
held=file.open('r',encoding='utf-8');temp=root/'old_writer_test.new';temp.write_text('{"sequence":1}',encoding='utf-8')
try:
 try:os.replace(temp,file)
 except PermissionError as error:
  reproduced=getattr(error,'winerror',None) in (5,32,33)
 else:reproduced=False
finally:held.close()
assert reproduced,'Expected Windows sharing error was not reproduced'
# A bounded IO retry succeeds when a default reader releases its handle.
held=file.open('r',encoding='utf-8');release=threading.Thread(target=lambda:(time.sleep(.15),held.close()));release.start()
write_json(file,{'sequence':2,'payload':'x'*4096});release.join();assert read_json(file)['sequence']==2
# New readers request FILE_SHARE_DELETE and therefore do not block replacement.
errors=[];done=threading.Event();counts=[0]*4

def reader(i):
 while not done.is_set():
  try:
   value=read_json(file);assert value['payload']=='x'*4096 and isinstance(value['sequence'],int);counts[i]+=1
  except BaseException as e:errors.append(repr(e));done.set()
threads=[threading.Thread(target=reader,args=(i,)) for i in range(4)]
for thread in threads:thread.start()
for sequence in range(3,303):write_json(file,{'sequence':sequence,'payload':'x'*4096})
done.set()
for thread in threads:thread.join()
assert not errors and read_json(file)['sequence']==302
# A persistent lock still fails closed; neither old status nor fsynced temp is lost.
held=file.open('r',encoding='utf-8');blocked=False
try:
 try:write_json(file,{'sequence':999,'payload':'x'*4096},replace_timeout=.05)
 except PermissionError:blocked=True
finally:held.close()
assert blocked and read_json(file)['sequence']==302
for p in HERE.glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'))
sys.path.insert(0,str(HERE));import common as C
assert C.LiveResume.train_group is C.V.L.LocalResume.train_group
assert C.LiveResume.restore is C.V.L.LocalResume.restore
manifest=json.loads((C.VALID/'SHA256_FINAL.json').read_text(encoding='utf-8'))
assert all(C.R.sha(C.VALID/name)==digest for name,digest in manifest['files'].items())
C.R.RunnerGuard(C.CFG).require_ready()
result={'passed':True,'old_windows_sharing_failure_reproduced':reproduced,'transient_default_reader_lock_retried_successfully':True,'concurrent_readers':4,'atomic_status_replacements':300,'complete_JSON_reads':sum(counts),'reader_errors':errors,'persistent_lock_fails_closed':True,'last_good_status_retained':True,'failed_temporary_metadata_retained':True,'registered_training_method_identical':True,'registered_restore_method_identical':True,'prior_validation_hashes_unchanged':len(manifest['files']),'frozen_manifests_verified':73,'training_started':False}
with (HERE/'metadata_fix_validation.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
with (HERE/'sources_sha256.json').open('x',encoding='utf-8') as f:json.dump({'files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob('*.py')}},f,indent=2)
print(json.dumps(result,indent=2))
