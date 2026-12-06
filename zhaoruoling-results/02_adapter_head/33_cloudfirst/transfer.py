"""Durable upload-session resume; session URLs encrypted with Windows DPAPI.
Graph tokens are process-environment only. No session URL/token is logged.
"""
from pathlib import Path
import ctypes,ctypes.wintypes as W,hashlib,json,os,time,urllib.request,urllib.error,urllib.parse,uuid
from cache import require,SafetyError,sha
class AuthError(SafetyError):pass
class TransferError(SafetyError):pass
class SessionExpired(SafetyError):pass
class DPAPI:
 class Blob(ctypes.Structure):_fields_=[('cbData',W.DWORD),('pbData',ctypes.POINTER(ctypes.c_ubyte))]
 @classmethod
 def transform(cls,data,decrypt=False):
  require(os.name=='nt','Windows user DPAPI required');buf=ctypes.create_string_buffer(data);inp=cls.Blob(len(data),ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte)));out=cls.Blob();api=ctypes.WinDLL('crypt32',use_last_error=True)
  if decrypt:ok=api.CryptUnprotectData(ctypes.byref(inp),None,None,None,None,1,ctypes.byref(out))
  else:ok=api.CryptProtectData(ctypes.byref(inp),'Experiment33 upload session',None,None,None,1,ctypes.byref(out))
  require(bool(ok),'DPAPI session protection failed')
  try:return ctypes.string_at(out.pbData,out.cbData)
  finally:ctypes.windll.kernel32.LocalFree(out.pbData)
 @classmethod
 def save(cls,path,text):
  data=cls.transform(text.encode());tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.new')
  with tmp.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
  os.replace(tmp,path)
 @classmethod
 def load(cls,path):return cls.transform(path.read_bytes(),True).decode()
def atomic_json(path,value):
 tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.new')
 with tmp.open('x',encoding='utf-8') as f:json.dump(value,f,indent=2);f.flush();os.fsync(f.fileno())
 os.replace(tmp,path)
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a):return None
class GraphBackend:
 def __init__(self,drive,parent):
  self.token=os.environ.get('EX33_GRAPH_TOKEN');require(bool(self.token),'Explicit Graph authentication is missing')
  self.drive=urllib.parse.quote(drive,safe='');self.parent=urllib.parse.quote(parent,safe='')
 def request(self,url,method='GET',payload=None,headers=None,auth=False):
  require(url.startswith('https://'),'HTTPS required');h=dict(headers or {})
  if auth:
   require(url.startswith('https://graph.microsoft.com/v1.0/'),'Bearer token restricted to Graph');h['Authorization']='Bearer '+self.token
  if isinstance(payload,dict):payload=json.dumps(payload).encode();h['Content-Type']='application/json'
  try:
   with urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(url,data=payload,headers=h,method=method),timeout=60) as r:
    body=r.read();return json.loads(body) if body else {}
  except urllib.error.HTTPError as e:
   if e.code in (401,403):raise AuthError('Cloud authentication/authorization failed') from None
   if e.code in (404,410):raise SessionExpired('Upload session unavailable; explicit reconciliation required') from None
   raise TransferError('Cloud HTTP status '+str(e.code)) from None
  except (urllib.error.URLError,TimeoutError):raise TransferError('Cloud connection interrupted; durable state retained') from None
 def create(self,size,name):
  url='https://graph.microsoft.com/v1.0/drives/'+self.drive+'/items/'+self.parent+':/'+urllib.parse.quote(name,safe='')+':/createUploadSession'
  return self.request(url,'POST',{'item':{'name':name,'@microsoft.graph.conflictBehavior':'fail'}},auth=True)
 def status(self,url):return self.request(url)
 def put(self,url,start,block,total):return self.request(url,'PUT',block,{'Content-Length':str(len(block)),'Content-Range':f'bytes {start}-{start+len(block)-1}/{total}'})
class ResumableUpload:
 CHUNK=320*1024*16
 def __init__(self,folder,guard):self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True);self.guard=guard
 def run(self,key,source,backend,stop_after=None):
  require(key and Path(key).name==key and key not in ('.','..'),'Unsafe transfer key');source=Path(source);digest=sha(source);size=source.stat().st_size;statefile=self.folder/(key+'.json');vault=self.folder/(key+'.dpapi')
  self.guard.check('C',1_048_576)
  if statefile.exists():
   s=json.loads(statefile.read_text());require(s['source_sha256']==digest and s['bytes']==size,'Upload source changed after interruption')
   if s.get('complete'):return s
  else:
   response=backend.create(size,key+source.suffix);url=response['uploadUrl'];require(url.startswith('https://'),'Upload session must use HTTPS');DPAPI.save(vault,url)
   s={'source_sha256':digest,'bytes':size,'offset':0,'complete':False,'session_hash':hashlib.sha256(url.encode()).hexdigest(),'session_expiry':response.get('expirationDateTime'),'last_error':None};atomic_json(statefile,s)
  url=DPAPI.load(vault);require(hashlib.sha256(url.encode()).hexdigest()==s['session_hash'],'Wrong encrypted session')
  try:
   remote=backend.status(url)
   if remote.get('id'):
    require(remote.get('size')==size,'Completed remote size differs');s.update(complete=True,remote={k:remote.get(k) for k in ('id','size','eTag','webUrl')});atomic_json(statefile,s);return s
   ranges=remote.get('nextExpectedRanges');require(ranges,'No authoritative server resume offset');offset=min(int(v.split('-')[0]) for v in ranges);require(0<=offset<size,'Invalid server resume offset');s['offset']=offset;atomic_json(statefile,s)
   chunks=0
   with source.open('rb') as f:
    f.seek(offset)
    while offset<size:
     self.guard.check('C',0);block=f.read(min(self.CHUNK,size-offset));require(block,'Unexpected source EOF');r=backend.put(url,offset,block,size);chunks+=1
     if r.get('id'):
      require(r.get('size')==size,'Remote commit size differs');offset=size;s.update(complete=True,remote={k:r.get(k) for k in ('id','size','eTag','webUrl')})
     else:
      expected=r.get('nextExpectedRanges');require(expected,'Missing upload acknowledgement');ack=min(int(v.split('-')[0]) for v in expected);require(ack==offset+len(block),'Unexpected acknowledged offset');offset=ack
     s['offset']=offset;s['last_error']=None;atomic_json(statefile,s)
     if stop_after is not None and chunks>=stop_after and not s['complete']:raise TransferError('INJECTED transfer interruption for validation')
   require(s['complete'],'Upload not committed');return s
  except (SafetyError,OSError):
   s['last_error']='interrupted_or_blocked';atomic_json(statefile,s);raise