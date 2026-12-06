"""Configurable Experiment-33 storage API. No training or automatic eviction.

All archive reads/writes must use this API from one writer process. Guards apply
before each allocation/chunk and stop rather than reduce origins or precision.
"""
from pathlib import Path
from dataclasses import dataclass
import contextlib,hashlib,json,os,shutil,threading

CATEGORIES=('features','checkpoints','predictions','logs','manifests')
BASE=Path(__file__).resolve().parent

class StorageBlocked(RuntimeError):pass

def require(ok,message):
    if not ok:raise StorageBlocked(message)

def sha_stream(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
    return h.hexdigest()

def northwestern_root():
    require(os.name=='nt','Set an explicit artifact root on a non-Windows host')
    import winreg
    matches=[]
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\OneDrive\Accounts') as root:
        i=0
        while True:
            try:name=winreg.EnumKey(root,i);i+=1
            except OSError:break
            if not name.startswith('Business'):continue
            with winreg.OpenKey(root,name) as h:
                try:folder=winreg.QueryValueEx(h,'UserFolder')[0];email=winreg.QueryValueEx(h,'UserEmail')[0]
                except OSError:continue
                if str(email).lower().endswith(('@ads.northwestern.edu','@northwestern.edu')):matches.append(Path(folder).resolve())
    matches=list(dict.fromkeys(matches))
    require(len(matches)==1,'Northwestern sync root absent/ambiguous; configure EX33_ARTIFACT_ROOT explicitly')
    return matches[0]

def local_path(value,parent):
    p=Path(os.path.expandvars(os.path.expanduser(value)))
    return (p if p.is_absolute() else parent/p).resolve()

@dataclass(frozen=True)
class StorageConfig:
    artifact_root:Path
    scratch_root:Path
    repository_root:Path
    run_id:str
    minimum_free_bytes:int
    maximum_local_artifact_bytes:int
    maximum_scratch_bytes:int
    maximum_shard_bytes:int
    required_cloud_free_bytes:int
    manifest_directory:Path
    manifest_lock_file:Path
    readiness_record:Path

    @classmethod
    def load(cls,path=BASE/'storage_config.json'):
        path=Path(path).resolve();d=json.loads(path.read_text(encoding='utf-8')); parent=path.parent
        artifact=os.environ.get(d['artifact_root_env']) or d.get('artifact_root')
        if artifact:artifact=local_path(artifact,parent)
        else:artifact=northwestern_root()/d['northwestern_relative_folder']
        scratch=os.environ.get(d['scratch_root_env']) or d.get('scratch_root')
        scratch=local_path(scratch,parent) if scratch else (parent/d['scratch_relative_folder']).resolve()
        run=d['run_id'];require(run and Path(run).name==run and run not in ('.','..'),'Unsafe run ID')
        cfg=cls(artifact.resolve(),scratch,BASE.parents[2],run,d['minimum_free_bytes'],d['maximum_local_artifact_bytes'],
                d['maximum_scratch_bytes'],d['maximum_shard_bytes'],d['required_cloud_free_bytes'],
                local_path(d['frozen_manifest_directory'],parent),local_path(d['manifest_lock_file'],parent),local_path(d['readiness_record'],parent))
        require(cfg.minimum_free_bytes>=10_000_000_000,'Cannot lower approved 10 GB reserve')
        require(0<cfg.maximum_shard_bytes<=2_000_000_000,'Invalid shard limit')
        require(cfg.maximum_local_artifact_bytes<=60_000_000_000 and cfg.maximum_scratch_bytes<=8_000_000_000,'Cannot raise approved working-set caps')
        require(not cfg.scratch_root.is_relative_to(cfg.artifact_root),'Scratch must not be under synced artifacts')
        require(not cfg.artifact_root.is_relative_to(cfg.repository_root),'Artifacts must be outside repository')
        require(not cfg.repository_root.is_relative_to(cfg.artifact_root),'Repository must remain outside sync tree')
        require(all((cfg.artifact_root/x).is_dir() for x in CATEGORIES),'Missing artifact subfolder')
        return cfg

    def artifact(self,category,relative):
        require(category in CATEGORIES,'Unknown artifact category')
        rel=Path(relative)
        require(not rel.is_absolute() and '..' not in rel.parts and str(rel) not in ('.',''),'Unsafe artifact relative path')
        root=(self.artifact_root/category/self.run_id).resolve();p=(root/rel).resolve()
        require(p.is_relative_to(root),'Artifact path escapes run folder')
        return p

    def scratch(self,relative):
        rel=Path(relative)
        require(not rel.is_absolute() and '..' not in rel.parts and str(rel) not in ('.',''),'Unsafe scratch relative path')
        root=(self.scratch_root/self.run_id).resolve();p=(root/rel).resolve()
        require(p.is_relative_to(root),'Scratch path escapes run folder')
        return p

class StorageGuard:
    def __init__(self,config,usage_reader=None,free_reader=None):
        self.config=config;self._lock=threading.RLock()
        self._usage_reader=usage_reader or self._metadata_usage
        self._free_reader=free_reader or (lambda anchor:shutil.disk_usage(anchor).free)
        self._reserved={'artifacts':0,'scratch':0}

    def verify_manifests(self):
        cfg=self.config;lock=json.loads(cfg.manifest_lock_file.read_text(encoding='utf-8'))
        require(len(lock['manifests'])==73,'Frozen manifest inventory changed')
        for name,digest in lock['manifests'].items():
            p=(cfg.manifest_directory/name).resolve()
            require(p.parent==cfg.manifest_directory.resolve(),'Unsafe frozen manifest entry')
            require(sha_stream(p)==digest,'Frozen manifest checksum mismatch: '+name)
        return {'count':73,'lock_sha256':sha_stream(cfg.manifest_lock_file),'protocol_sha256':lock['protocol_sha256']}

    def require_ready(self):
        cfg=self.config
        require(cfg.readiness_record.is_file(),'Storage-readiness record is missing; benchmark disabled')
        r=json.loads(cfg.readiness_record.read_text(encoding='utf-8'))
        for field in ('all_five_in_sync','independent_web_downloads_verified','hydration_and_cache_release_passed','created_files_removed','manifest_hashes_verified'):
            require(r.get(field) is True,'Storage gate incomplete: '+field)
        require(Path(r.get('artifact_root','')).resolve()==cfg.artifact_root,'Readiness belongs to a different artifact root')
        require(r.get('cloud_remaining_bytes_verified') is True,'Authenticated cloud free quota remains unverified')
        require(r.get('cloud_remaining_bytes',-1)>=cfg.required_cloud_free_bytes,'Insufficient verified cloud free quota')
        self.verify_manifests();self.check('artifacts',0)
        return r

    def _metadata_usage(self):
        # No content reads, hashes or recursive scans of other OneDrive archives.
        import sys
        helper=BASE.parent/'33_storage_readiness'
        if str(helper) not in sys.path:sys.path.insert(0,str(helper))
        from cloud_metadata import inspect_file
        def allocated(root):
            if not root.exists():return 0
            total=0
            for folder,dirs,files in os.walk(root,followlinks=False):
                dirs[:]=[d for d in dirs if not (Path(folder)/d).is_symlink()]
                for name in files:
                    p=Path(folder)/name
                    require(not p.is_symlink(),'Managed storage contains a symlink')
                    total+=inspect_file(p)['allocated_bytes']
            return total
        artifact=sum(allocated(self.config.artifact_root/c/self.config.run_id) for c in CATEGORIES)
        return {'artifacts':artifact,'scratch':allocated(self.config.scratch_root/self.config.run_id)}

    def check(self,kind,incoming_bytes):
        with self._lock:return self._check_unlocked(kind,incoming_bytes)

    def _check_unlocked(self,kind,incoming_bytes):
        require(kind in self._reserved,'Unknown allocation kind')
        require(isinstance(incoming_bytes,int) and incoming_bytes>=0,'Invalid allocation size')
        cfg=self.config
        usage=self._usage_reader()
        cap={'artifacts':cfg.maximum_local_artifact_bytes,'scratch':cfg.maximum_scratch_bytes}[kind]
        require(usage[kind]+self._reserved[kind]+incoming_bytes<=cap,'Working-set cap would be exceeded')
        anchors={cfg.artifact_root.anchor,cfg.scratch_root.anchor,cfg.repository_root.anchor}
        dest=cfg.artifact_root.anchor if kind=='artifacts' else cfg.scratch_root.anchor
        for anchor in anchors:
            pending=sum(v for k,v in self._reserved.items() if (cfg.artifact_root.anchor if k=='artifacts' else cfg.scratch_root.anchor)==anchor)
            needed=cfg.minimum_free_bytes+pending+(incoming_bytes if dest==anchor else 0)
            require(self._free_reader(anchor)>=needed,'Free-space reserve would be breached: '+anchor)
        return {'usage':usage,'incoming_bytes':incoming_bytes,'kind':kind}

    @contextlib.contextmanager
    def reservation(self,kind,bytes_needed):
        with self._lock:
            self.check(kind,bytes_needed);self._reserved[kind]+=bytes_needed
        try:yield
        finally:
            with self._lock:self._reserved[kind]-=bytes_needed

    def checked_copy(self,source,category,relative):
        """Stage immutable closed shards only. Never overwrite or move a source."""
        cfg=self.config;source=Path(source).resolve()
        require(source.is_relative_to((cfg.scratch_root/cfg.run_id).resolve()),'Source is outside managed scratch')
        require(source.is_file(),'Scratch source missing')
        size=source.stat().st_size;require(size<=cfg.maximum_shard_bytes,'Shard exceeds registered storage limit')
        self.require_ready();destination=cfg.artifact(category,relative)
        with self._lock:
            self.check('artifacts',size)
            destination.parent.mkdir(parents=True,exist_ok=True)
            require(not destination.exists(),'Refuse to overwrite existing artifact')
            h=hashlib.sha256()
            with source.open('rb') as src,destination.open('xb') as dst:
                for block in iter(lambda:src.read(8*1024*1024),b''):
                    # Reservations are conservative; verify live free space throughout the copy.
                    self.check('artifacts',len(block));dst.write(block);h.update(block)
                dst.flush();os.fsync(dst.fileno())
        require(sha_stream(destination)==h.hexdigest(),'Copy SHA-256 mismatch')
        return {'path':str(destination),'bytes':size,'sha256':h.hexdigest(),'remote_upload_verified':False}

    def checked_hash_after_hydration(self,path):
        """Only hydrate one declared <=2GB managed artifact after headroom checks."""
        cfg=self.config;path=Path(path).resolve()
        require(any(path.is_relative_to((cfg.artifact_root/c/cfg.run_id).resolve()) for c in CATEGORIES),'Not a managed run artifact')
        self.require_ready()
        import sys
        helper=BASE.parent/'33_storage_readiness'
        if str(helper) not in sys.path:sys.path.insert(0,str(helper))
        from cloud_metadata import inspect_file
        m=inspect_file(path);require(m['logical_bytes']<=cfg.maximum_shard_bytes,'Refuse monolithic archive hydration')
        incoming=max(0,m['logical_bytes']-m['allocated_bytes'])
        with self._lock:
            self.check('artifacts',incoming)
            return sha_stream(path)

    def checked_write_scratch(self,relative,chunks,expected_bytes):
        """Write a new bounded scratch shard; no source movement or overwrite."""
        require(isinstance(expected_bytes,int) and 0<=expected_bytes<=self.config.maximum_shard_bytes,'Invalid scratch shard size')
        self.require_ready();destination=self.config.scratch(relative)
        with self._lock:
            self.check('scratch',expected_bytes)
            require(not destination.exists(),'Refuse to overwrite scratch file')
            destination.parent.mkdir(parents=True,exist_ok=True)
            count=0;h=hashlib.sha256()
            with destination.open('xb') as out:
                for block in chunks:
                    require(count+len(block)<=expected_bytes,'Scratch writer exceeded declared bytes')
                    self.check('scratch',len(block));out.write(block);h.update(block);count+=len(block)
                out.flush();os.fsync(out.fileno())
            require(count==expected_bytes,'Scratch writer did not supply declared bytes')
            return {'path':str(destination),'bytes':count,'sha256':h.hexdigest()}

    def checked_release(self,path,remote_receipt):
        """Caller must supply authenticated remote evidence; never infer upload from local hash."""
        self.require_ready();path=Path(path).resolve();cfg=self.config
        require(any(path.is_relative_to((cfg.artifact_root/c/cfg.run_id).resolve()) for c in CATEGORIES),'Not managed artifact')
        require(remote_receipt.get('authenticated_remote_verified') is True,'No authenticated upload receipt')
        require(Path(remote_receipt.get('local_path','')).resolve()==path,'Receipt belongs to a different artifact')
        require(isinstance(remote_receipt.get('sha256'),str) and len(remote_receipt['sha256'])==64,'Missing remote SHA-256 evidence')
        import sys,subprocess
        sys.path.insert(0,str(BASE.parent/'33_storage_readiness'))
        from cloud_metadata import inspect_file
        m=inspect_file(path)
        require(m.get('in_sync_state')==1 and m.get('modified_bytes')==0,'Cannot release dirty or unsynced file')
        require(remote_receipt.get('bytes')==m['logical_bytes'],'Receipt size mismatch')
        if m.get('on_disk_bytes')==0:
            return {'already_online_only':True,'content_hydrated':False}
        require(remote_receipt['sha256']==self.checked_hash_after_hydration(path),'Remote SHA-256 evidence mismatch')
        subprocess.run(['attrib','+U','-P',str(path)],check=True,capture_output=True)
        return {'dehydration_requested':True,'must_poll_on_disk_bytes_before_reusing_budget':True}

if __name__=='__main__':
    cfg=StorageConfig.load();guard=StorageGuard(cfg)
    print(json.dumps({'artifact_root':str(cfg.artifact_root),'scratch_root':str(cfg.scratch_root),
        'run_id':cfg.run_id,'manifests':guard.verify_manifests(),'local_capacity':guard.check('artifacts',0)},indent=2))
