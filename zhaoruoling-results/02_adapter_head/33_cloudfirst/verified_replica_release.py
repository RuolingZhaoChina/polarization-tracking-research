"""Explicit verified-only dehydration of a disposable OneDrive replica.
Never hydrate/read an online-only file. Never delete a cloud object or primary.
"""
from pathlib import Path
import ctypes,ctypes.wintypes as W,json,sys,time
from cache import Config,Catalog,require,sha
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'33_storage_readiness'))
from cloud_metadata import inspect_file

def dehydrate_verified(cat,key):
 r=cat.get(key);require(r['proof'] and json.loads(r['proof']).get('independent_cloud') is True,'Independent cloud SHA proof required');require(r['kind']=='feature' and not r['protected'],'Only disposable verified feature replica')
 primary=Path(r['path']);require(primary.is_file() and sha(primary)==r['sha'],'Local primary must remain verified')
 target=(cat.cfg.replica/key/primary.name).resolve();require(target.is_relative_to(cat.cfg.replica.resolve()),'Not owned replica');m=inspect_file(target)
 require(m.get('in_sync_state')==1 and m.get('modified_bytes')==0,'Not clean/in sync')
 if m.get('on_disk_bytes')==0:return {'already_online_only':True,'content_read':False,'metadata':m}
 require(m.get('on_disk_bytes')==r['bytes'] and sha(target)==r['sha'],'Resident replica integrity mismatch')
 require(m.get('pin_state')==2,'Replica must already be explicitly unpinned after independent verification')
 api=ctypes.WinDLL('CldApi',use_last_error=True)
 op=api.CfOpenFileWithOplock;op.argtypes=[W.LPCWSTR,W.DWORD,ctypes.POINTER(W.HANDLE)];op.restype=ctypes.c_long
 close=api.CfCloseHandle;close.argtypes=[W.HANDLE];close.restype=None
 fn=api.CfDehydratePlaceholder;fn.argtypes=[W.HANDLE,ctypes.c_longlong,ctypes.c_longlong,W.DWORD,ctypes.c_void_p];fn.restype=ctypes.c_long
 h=W.HANDLE();hr=op(str(target),3,ctypes.byref(h));require(hr>=0,'Exclusive replica open refused: '+hex(hr&0xffffffff))
 try:hr=fn(h,0,-1,0,None);require(hr>=0,'Verified replica dehydration refused: '+hex(hr&0xffffffff))
 finally:close(h)
 after=inspect_file(target);require(after.get('on_disk_bytes')==0 and after['allocated_bytes']==0,'Provider did not actually free replica bytes')
 cat.event(key,'explicit-replica-dehydration-after-independent-proof','No content read after release')
 return {'passed':True,'method':'CfOpenFileWithOplock(EXCLUSIVE|WRITE_ACCESS) then CfDehydratePlaceholder','before':m,'after':after,'primary_retained':primary.exists(),'independent_cloud_verification_preceded_eviction':True,'zero_local_data_readback_used':False,'cloud_deleted':False}

def main():
 cat=Catalog(Config.load());key=json.loads((HERE/'validation/objects.json').read_text())[0]['id']
 try:
  result=dehydrate_verified(cat,key)
  with (HERE/'validation/explicit_replica_dehydration.json').open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
  print(json.dumps(result,indent=2))
 except Exception as e:
  record={'passed':False,'failure':str(e),'primary_retained':Path(cat.get(key)['path']).exists(),'replica_metadata':inspect_file(cat.cfg.replica/key/Path(cat.get(key)['path']).name),'no_cloud_delete':True}
  with (HERE/'validation/explicit_replica_dehydration_failure.json').open('x',encoding='utf-8') as f:json.dump(record,f,indent=2)
  raise
 finally:cat.close()
if __name__=='__main__':main()