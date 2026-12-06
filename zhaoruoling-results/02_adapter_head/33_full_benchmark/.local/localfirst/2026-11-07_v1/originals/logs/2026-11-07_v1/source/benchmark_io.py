"""Single-writer guarded immutable artifact I/O for Protocol-v3 benchmark."""
from pathlib import Path
import io,json,os,subprocess,time,uuid
import numpy as np
from storage import StorageGuard,StorageBlocked,sha_stream,require
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'33_storage_readiness'))
from cloud_metadata import inspect_file

class ArtifactStore:
    def __init__(self,config,progress):
        self.config=config;self.guard=StorageGuard(config);self.guard.require_ready()
        self.progress=progress;self.inventory=[]
    def bytes(self,category,relative,data):
        require(len(data)<=self.config.maximum_shard_bytes,'Artifact must be sharded')
        stage='stage/'+uuid.uuid4().hex+'.part'
        saved=self.guard.checked_write_scratch(stage,(data[i:i+8*1024*1024] for i in range(0,len(data),8*1024*1024)),len(data))
        source=Path(saved['path'])
        result=self.guard.checked_copy(source,category,relative)
        require(source.resolve().is_relative_to((self.config.scratch_root/self.config.run_id).resolve()),'Unsafe scratch cleanup')
        require(sha_stream(source)==saved['sha256'],'Scratch changed before cleanup')
        source.unlink() # only this newly created temporary shard, after verified immutable copy
        self.inventory.append(result)
        return result
    def json(self,category,relative,obj):
        return self.bytes(category,relative,(json.dumps(obj,indent=2,allow_nan=False)+'\n').encode())
    def numpy(self,category,relative,array):
        f=io.BytesIO();np.save(f,array,allow_pickle=False)
        return self.bytes(category,relative,f.getvalue())
    def file(self,category,relative,path):
        size=path.stat().st_size
        require(size<=self.config.maximum_shard_bytes,'File exceeds shard size')
        with path.open('rb') as f:return self.bytes(category,relative,f.read())
    def read_array(self,path,expected_sha=None,mmap=False):
        m=inspect_file(path)
        if m.get('on_disk_bytes',m['allocated_bytes'])<m['logical_bytes']:
            actual=self.guard.checked_hash_after_hydration(path)
        else:
            self.guard.check('artifacts',0);actual=sha_stream(path) if expected_sha else None
        if expected_sha:require(actual==expected_sha,'Artifact read checksum mismatch: '+str(path))
        return np.load(path,mmap_mode='r' if mmap else None,allow_pickle=False)
    def wait_synced(self,path,timeout=7200):
        deadline=time.monotonic()+timeout;last=0
        while True:
            m=inspect_file(path)
            if m.get('in_sync_state')==1 and m.get('modified_bytes')==0 and m.get('validated_bytes',0)>=m['logical_bytes']:
                return m
            require(time.monotonic()<deadline,'OneDrive upload timed out: '+str(path))
            self.guard.check('artifacts',0)
            if time.monotonic()-last>30:
                self.progress(stage='waiting_for_onedrive_upload',artifact=path.name,cloud_metadata=m)
                last=time.monotonic()
            time.sleep(2)
    def verify_and_release(self,receipt):
        """Produce a real provider-readback receipt, then release immutable data.

The initial unpin is a controlled verification roundtrip: it is permitted only
for a closed owned shard whose local SHA and authenticated OneDrive upload /
validated-byte state match. It is not claimed as remote SHA verification yet.
After zero-data dehydration, provider rehydration must reproduce SHA-256 before
an authenticated readback receipt is issued for the normal release API.
"""
        path=Path(receipt['path']);expected=receipt['sha256']
        cfg=self.config
        require(any(path.resolve().is_relative_to((cfg.artifact_root/c/cfg.run_id).resolve()) for c in ('features','checkpoints','predictions','logs','manifests')),'Not owned run artifact')
        self.guard.require_ready();require(self.guard.checked_hash_after_hydration(path)==expected,'Local immutable shard changed')
        initial=self.wait_synced(path)
        self.progress(stage='verifying_cloud_roundtrip',artifact=path.name)
        subprocess.run(['attrib','+U','-P',str(path)],check=True,capture_output=True)
        deadline=time.monotonic()+120
        while True:
            released=inspect_file(path)
            if released.get('on_disk_bytes')==0:break
            require(time.monotonic()<deadline,'Owned shard did not dehydrate: '+str(path))
            self.guard.check('artifacts',0);time.sleep(1)
        actual=self.guard.checked_hash_after_hydration(path)
        require(actual==expected,'Cloud provider readback SHA-256 mismatch: '+str(path))
        proof={'local_path':str(path),'bytes':receipt['bytes'],'sha256':actual,'authenticated_remote_verified':True,
               'verification_method':'Authenticated OneDrive Files On-Demand zero-local-data readback',
               'not_independent_browser_download':True,'initial_upload_metadata':initial,'zero_local_data_metadata':released}
        self.guard.checked_release(path,proof)
        deadline=time.monotonic()+120
        while inspect_file(path).get('on_disk_bytes')!=0:
            require(time.monotonic()<deadline,'Final cache release timed out: '+str(path));time.sleep(1)
        return proof
