"""Metadata-only Windows Cloud Files queries; never mark files in-sync."""
import ctypes,os
from ctypes import wintypes

class Standard(ctypes.Structure):
    _fields_=[("OnDiskDataSize",ctypes.c_longlong),("ValidatedDataSize",ctypes.c_longlong),
              ("ModifiedDataSize",ctypes.c_longlong),("PropertiesSize",ctypes.c_longlong),
              ("PinState",wintypes.DWORD),("InSyncState",wintypes.DWORD),
              ("FileId",ctypes.c_longlong),("SyncRootFileId",ctypes.c_longlong),("FileIdentityLength",wintypes.ULONG)]

class FileStandard(ctypes.Structure):
    _fields_=[("AllocationSize",ctypes.c_longlong),("EndOfFile",ctypes.c_longlong),
              ("NumberOfLinks",wintypes.DWORD),("DeletePending",ctypes.c_ubyte),("Directory",ctypes.c_ubyte)]

def inspect_file(path):
    if os.name!='nt':
        s=path.stat();return {"logical_bytes":s.st_size,"allocated_bytes":s.st_blocks*512,"cloud_info_available":False}
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    create=kernel.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE
    handle=create(str(path),0x80,7,None,3,0x00200000|0x02000000,None)
    if handle==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    close=kernel.CloseHandle;close.argtypes=[wintypes.HANDLE]
    try:
        stat_fn=kernel.GetFileInformationByHandleEx
        stat_fn.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD]
        fs=FileStandard()
        if not stat_fn(handle,1,ctypes.byref(fs),ctypes.sizeof(fs)):raise ctypes.WinError(ctypes.get_last_error())
        out={"logical_bytes":fs.EndOfFile,"allocated_bytes":fs.AllocationSize}
        buf=ctypes.create_string_buffer(8192); returned=wintypes.DWORD()
        fn=ctypes.WinDLL('CldApi').CfGetPlaceholderInfo
        fn.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
        fn.restype=ctypes.c_long
        hr=fn(handle,1,buf,len(buf),ctypes.byref(returned))
        out.update(cloud_hresult=hex(hr&0xffffffff),cloud_info_available=hr>=0)
        if hr>=0:
            info=Standard.from_buffer(buf)
            out.update(on_disk_bytes=info.OnDiskDataSize,validated_bytes=info.ValidatedDataSize,
                       modified_bytes=info.ModifiedDataSize,pin_state=info.PinState,in_sync_state=info.InSyncState,
                       file_id=info.FileId)
        return out
    finally:close(handle)
