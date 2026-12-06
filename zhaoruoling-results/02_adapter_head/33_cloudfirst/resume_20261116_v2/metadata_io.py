"""Windows-share-safe atomic metadata IO. Does not publish scientific artifacts."""
from pathlib import Path
import os,json,time,uuid

def read_json(path):
 path=Path(path)
 if os.name=='nt':
  import ctypes,ctypes.wintypes as W,msvcrt
  kernel=ctypes.WinDLL('kernel32',use_last_error=True)
  create=kernel.CreateFileW;create.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,ctypes.c_void_p,W.DWORD,W.DWORD,W.HANDLE];create.restype=W.HANDLE
  handle=create(str(path),0x80000000,7,None,3,0x80,None)
  if handle==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
  try:fd=msvcrt.open_osfhandle(handle,os.O_RDONLY|os.O_BINARY)
  except BaseException:
   kernel.CloseHandle.argtypes=[W.HANDLE];kernel.CloseHandle(handle);raise
  with os.fdopen(fd,'r',encoding='utf-8-sig') as f:return json.load(f)
 with path.open('r',encoding='utf-8-sig') as f:return json.load(f)

def write_json(path,value,replace_timeout=5.0):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 temp=path.with_name(path.name+'.'+str(os.getpid())+'.'+uuid.uuid4().hex+'.new')
 with temp.open('x',encoding='utf-8') as f:
  json.dump(value,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
 deadline=time.monotonic()+replace_timeout
 while True:
  try:os.replace(temp,path);return
  except OSError as e:
   if getattr(e,'winerror',None) not in (5,32,33) or time.monotonic()>=deadline:raise
   time.sleep(.02)
