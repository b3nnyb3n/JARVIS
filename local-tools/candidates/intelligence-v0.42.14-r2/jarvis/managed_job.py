"""Windows-owned, suspended-start job process; no adoption of existing processes."""
import ctypes as C, ctypes.wintypes as W, os, pathlib, subprocess, threading, time
import _winapi, msvcrt
class Basic(C.Structure):
    _fields_=[("PerProcessUserTimeLimit",C.c_longlong),("PerJobUserTimeLimit",C.c_longlong),("LimitFlags",W.DWORD),("MinimumWorkingSetSize",C.c_size_t),("MaximumWorkingSetSize",C.c_size_t),("ActiveProcessLimit",W.DWORD),("Affinity",C.c_size_t),("PriorityClass",W.DWORD),("SchedulingClass",W.DWORD)]
class IO(C.Structure):
    _fields_=[(k,C.c_ulonglong) for k in ("ReadOperationCount","WriteOperationCount","OtherOperationCount","ReadTransferCount","WriteTransferCount","OtherTransferCount")]
class Extended(C.Structure):
    _fields_=[("BasicLimitInformation",Basic),("IoInfo",IO),("ProcessMemoryLimit",C.c_size_t),("JobMemoryLimit",C.c_size_t),("PeakProcessMemoryUsed",C.c_size_t),("PeakJobMemoryUsed",C.c_size_t)]
class Pids(C.Structure):
    _fields_=[("assigned",W.DWORD),("listed",W.DWORD),("pids",C.c_size_t*64)]
K=C.WinDLL("kernel32",use_last_error=True)
K.CreateJobObjectW.argtypes=[C.c_void_p,W.LPCWSTR];K.CreateJobObjectW.restype=W.HANDLE
K.SetInformationJobObject.argtypes=[W.HANDLE,C.c_int,C.c_void_p,W.DWORD];K.SetInformationJobObject.restype=W.BOOL
K.AssignProcessToJobObject.argtypes=[W.HANDLE,W.HANDLE];K.AssignProcessToJobObject.restype=W.BOOL
K.QueryInformationJobObject.argtypes=[W.HANDLE,C.c_int,C.c_void_p,W.DWORD,C.c_void_p];K.QueryInformationJobObject.restype=W.BOOL
K.TerminateJobObject.argtypes=[W.HANDLE,W.UINT];K.TerminateJobObject.restype=W.BOOL
K.CloseHandle.argtypes=[W.HANDLE];K.CloseHandle.restype=W.BOOL
K.ResumeThread.argtypes=[W.HANDLE];K.ResumeThread.restype=W.DWORD
def win(ok):
    if not ok:raise C.WinError(C.get_last_error())
class OwnedJob:
    def __init__(self,limit_mib=8192):
        self.lock=threading.RLock();self.job=K.CreateJobObjectW(None,None);win(bool(self.job))
        self.process=None;self.pid=None;self.assigned=False;self.resumed=False;self.closed=False
        lim=Extended()
        lim.BasicLimitInformation.LimitFlags=0x2000|0x200|0x8 # kill on close, job memory, active processes
        lim.BasicLimitInformation.ActiveProcessLimit=16;lim.JobMemoryLimit=limit_mib*2**20
        self.configured_limit_mib=limit_mib
        try:
            win(K.SetInformationJobObject(self.job,9,C.byref(lim),C.sizeof(lim)))
            applied=Extended()
            win(K.QueryInformationJobObject(self.job,9,C.byref(applied),C.sizeof(applied),None))
            self.applied_limits=dict(job_memory_limit_mib=applied.JobMemoryLimit//2**20,
                                    limit_flags=applied.BasicLimitInformation.LimitFlags,
                                    active_process_limit=applied.BasicLimitInformation.ActiveProcessLimit)
            if applied.JobMemoryLimit!=limit_mib*2**20 or (applied.BasicLimitInformation.LimitFlags&0x2208)!=0x2208 or applied.BasicLimitInformation.ActiveProcessLimit!=16:
                raise RuntimeError("applied job limits differ from requested limits; no child started")
        except BaseException:
            K.CloseHandle(self.job);self.job=None;raise
    def pids(self):
        with self.lock:
            if not self.job:return set()
            d=Pids();win(K.QueryInformationJobObject(self.job,3,C.byref(d),C.sizeof(d),None))
            if d.assigned!=d.listed or d.listed>64:raise RuntimeError("job process enumeration incomplete")
            return set(d.pids[:d.listed])
    def start(self,exe,args,cwd,env,log):
        with self.lock:
            if not self.job or self.process is not None:raise RuntimeError("job unavailable/already started")
            exe=pathlib.Path(exe)
            if not exe.is_absolute() or not exe.is_file():raise RuntimeError("invalid executable")
            thread=None
            try:
                with open(os.devnull,"rb") as source,open(log,"xb") as sink:
                    hi=msvcrt.get_osfhandle(source.fileno());ho=msvcrt.get_osfhandle(sink.fileno())
                    handles=[hi,ho]
                    for h in handles:os.set_handle_inheritable(h,True)
                    try:
                        si=subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESTDHANDLES,hStdInput=hi,hStdOutput=ho,hStdError=ho,lpAttributeList={"handle_list":handles})
                        self.process,thread,self.pid,_=_winapi.CreateProcess(str(exe),subprocess.list2cmdline([str(exe),*map(str,args)]),None,None,True,0x4|subprocess.CREATE_NO_WINDOW|0x400|0x80000,env,str(cwd),si)
                    finally:
                        for h in handles:os.set_handle_inheritable(h,False)
                # The primary thread has not run. Assign before execution, not after a Popen race.
                win(K.AssignProcessToJobObject(self.job,W.HANDLE(int(self.process))))
                self.assigned=True
                if self.pid not in self.pids():raise RuntimeError("suspended child not owned")
                if K.ResumeThread(W.HANDLE(int(thread)))!=1:raise RuntimeError("unexpected suspended thread state")
                self.resumed=True
                return self.pid
            except BaseException:
                if self.process is not None and not self.assigned:
                    # Only our own suspended process can be terminated here.
                    _winapi.TerminateProcess(self.process,93)
                raise
            finally:
                if thread is not None:_winapi.CloseHandle(thread)
    def alive(self):
        with self.lock:return self.process is not None and _winapi.WaitForSingleObject(self.process,0)==258
    def terminate(self,code=91):
        with self.lock:
            if self.job and self.pids():win(K.TerminateJobObject(self.job,code))
    def close(self):
        with self.lock:
            if self.closed:return {"verified":True,"already_closed":True}
            result={"pid":self.pid,"assigned_before_resume":self.assigned and self.resumed,"verified":False,
                    "configured_job_memory_mib":self.configured_limit_mib,"applied_job_limits":self.applied_limits}
            err=None
            try:
                if self.job:
                    d=Extended()
                    win(K.QueryInformationJobObject(self.job,9,C.byref(d),C.sizeof(d),None))
                    result["peak_job_commit_mib"]=d.PeakJobMemoryUsed//2**20
                    result["job_limits_at_cleanup"]=dict(job_memory_limit_mib=d.JobMemoryLimit//2**20,
                        limit_flags=d.BasicLimitInformation.LimitFlags,active_process_limit=d.BasicLimitInformation.ActiveProcessLimit)
                    result["peak_process_commit_mib"]=d.PeakProcessMemoryUsed//2**20
                    self.terminate(0)
                if self.process is not None:
                    if not self.assigned and self.alive():_winapi.TerminateProcess(self.process,93)
                    if _winapi.WaitForSingleObject(self.process,12000)!=0:raise RuntimeError("owned root exit unverified")
                    result["exit_code"]=_winapi.GetExitCodeProcess(self.process)
                deadline=time.monotonic()+5
                while self.pids():
                    if time.monotonic()>=deadline:raise RuntimeError("owned descendants remain")
                    time.sleep(.05)
                result["verified"]=True
            except Exception as e:
                err=type(e).__name__;result["error"]=err
            finally:
                if self.job:
                    if not K.CloseHandle(self.job):result["verified"]=False;result["error"]="job handle close failed"
                    self.job=None
                if self.process is not None:_winapi.CloseHandle(self.process);self.process=None
                self.closed=True
            return result
