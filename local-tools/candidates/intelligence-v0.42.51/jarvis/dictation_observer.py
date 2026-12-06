"""Bounded Windows input/recognizer metadata only. Never activates a capture stream."""
import ctypes as c
import json, os, subprocess
from pathlib import Path
from .state import require

def capture_metadata():
    require(os.name=='nt','Windows capture metadata unavailable')
    from .endpoint_observer import GUID, _hr, _method
    import winreg
    ole=c.WinDLL('ole32')
    ole.CoInitializeEx.argtypes=[c.c_void_p,c.c_uint32];ole.CoInitializeEx.restype=c.c_int32
    ole.CoCreateInstance.argtypes=[c.POINTER(GUID),c.c_void_p,c.c_uint32,c.POINTER(GUID),c.POINTER(c.c_void_p)];ole.CoCreateInstance.restype=c.c_int32
    ole.CoTaskMemFree.argtypes=[c.c_void_p];ole.CoTaskMemFree.restype=None
    ole.CoUninitialize.argtypes=[];ole.CoUninitialize.restype=None
    enum=c.c_void_p();collection=c.c_void_p();rows=[]
    _hr(ole.CoInitializeEx(None,0))
    try:
        _hr(ole.CoCreateInstance(c.byref(GUID('BCDE0395-E52F-467C-8E3D-C4579291692E')),None,1,c.byref(GUID('A95664D2-9614-4F35-A746-DE8DB63617E6')),c.byref(enum)))
        _hr(_method(enum,3,c.c_int32,c.c_int32,c.c_uint32,c.POINTER(c.c_void_p))(enum,1,1,c.byref(collection)))
        count=c.c_uint32();_hr(_method(collection,3,c.c_int32,c.POINTER(c.c_uint32))(collection,c.byref(count)))
        require(count.value<=64,'Capture endpoint inventory exceeds bound')
        for i in range(count.value):
            device=c.c_void_p();value=c.c_void_p();endpoint=c.c_void_p()
            try:
                _hr(_method(collection,4,c.c_int32,c.c_uint32,c.POINTER(c.c_void_p))(collection,i,c.byref(device)))
                _hr(_method(device,5,c.c_int32,c.POINTER(c.c_void_p))(device,c.byref(value)));identity=c.wstring_at(value)
                state=c.c_uint32();flow=c.c_int32()
                _hr(_method(device,6,c.c_int32,c.POINTER(c.c_uint32))(device,c.byref(state)))
                _hr(_method(device,0,c.c_int32,c.POINTER(GUID),c.POINTER(c.c_void_p))(device,c.byref(GUID('1BE09788-6894-4089-8586-9A2A6C265AC5')),c.byref(endpoint)))
                _hr(_method(endpoint,3,c.c_int32,c.POINTER(c.c_int32))(endpoint,c.byref(flow)))
                require(state.value==1 and flow.value==1,'Capture identity changed during observation')
                name=identity
                try:
                    keypath='SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\MMDevices\\Audio\\Capture\\'+identity.rsplit('.',1)[-1]+r'\Properties'
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,keypath) as key:
                        name=winreg.QueryValueEx(key,'{a45c254e-df1c-4efd-8020-67d146a850e0},2')[0]
                except OSError: pass # The exact endpoint ID remains usable as the label.
                rows.append(dict(id=identity,name=str(name),state='active'))
            finally:
                if value.value:ole.CoTaskMemFree(value)
                for obj in (endpoint,device):
                    if obj.value:_method(obj,2,c.c_uint32)(obj)
        return rows
    finally:
        for obj in (collection,enum):
            if obj.value:_method(obj,2,c.c_uint32)(obj)
        ole.CoUninitialize()

def recognizer_metadata():
    require(os.name=='nt','Windows recognizer metadata unavailable')
    executable=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
    # Fixed script: enumerate metadata, never construct a recognition engine.
    script="""$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);
Add-Type -AssemblyName System.Speech;
$items=@([System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() | ForEach-Object {
 [pscustomobject]@{id=$_.Id;name=$_.Name;culture=$_.Culture.Name}});
ConvertTo-Json -InputObject $items -Compress
"""
    result=subprocess.run([str(executable),'-NoLogo','-NoProfile','-NonInteractive','-Command',script],
        stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20,
        creationflags=subprocess.CREATE_NO_WINDOW)
    require(result.returncode==0,'Installed-recognizer metadata query failed')
    require(len(result.stdout)<=131072,'Recognizer metadata exceeds bound')
    rows=json.loads(result.stdout.decode('utf-8-sig'))
    require(isinstance(rows,list) and len(rows)<=64,'Invalid installed-recognizer inventory')
    return rows

def observe():
    report=dict(origin='windows-metadata',audio_stream_opened=False)
    for key,error,reader in (('microphones','microphone_error',capture_metadata),('recognizers','recognizer_error',recognizer_metadata)):
        try: report[key]=reader();report[error]=None
        except Exception as exc: report[key]=[];report[error]=type(exc).__name__+': metadata observation failed'
    return report
