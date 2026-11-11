"""Contain all Windows worker descendants, including children between samples."""
import os,time,signal
class ProcessGroup:
 def __init__(self):
  self.handle=None;self.pid=None;self.inherit_group=os.name!='nt' and os.environ.get('MITSUKERU_WORKER_GROUP')=='1'
  if os.name=='nt':
   import ctypes
   from ctypes import wintypes as w
   self.ct=ctypes;self.k=ctypes.WinDLL('kernel32',use_last_error=True)
   class Basic(ctypes.Structure):_fields_=[('PerProcessUserTimeLimit',ctypes.c_int64),('PerJobUserTimeLimit',ctypes.c_int64),('LimitFlags',w.DWORD),('MinimumWorkingSetSize',ctypes.c_size_t),('MaximumWorkingSetSize',ctypes.c_size_t),('ActiveProcessLimit',w.DWORD),('Affinity',ctypes.c_size_t),('PriorityClass',w.DWORD),('SchedulingClass',w.DWORD)]
   class IO(ctypes.Structure):_fields_=[(n,ctypes.c_uint64) for n in ['ReadOperationCount','WriteOperationCount','OtherOperationCount','ReadTransferCount','WriteTransferCount','OtherTransferCount']]
   class Extended(ctypes.Structure):_fields_=[('BasicLimitInformation',Basic),('IoInfo',IO),('ProcessMemoryLimit',ctypes.c_size_t),('JobMemoryLimit',ctypes.c_size_t),('PeakProcessMemoryUsed',ctypes.c_size_t),('PeakJobMemoryUsed',ctypes.c_size_t)]
   class Accounting(ctypes.Structure):_fields_=[('TotalUserTime',ctypes.c_int64),('TotalKernelTime',ctypes.c_int64),('ThisPeriodTotalUserTime',ctypes.c_int64),('ThisPeriodTotalKernelTime',ctypes.c_int64),('TotalPageFaultCount',w.DWORD),('TotalProcesses',w.DWORD),('ActiveProcesses',w.DWORD),('TotalTerminatedProcesses',w.DWORD)]
   self.Accounting=Accounting
   self.k.CreateJobObjectW.argtypes=[ctypes.c_void_p,w.LPCWSTR];self.k.CreateJobObjectW.restype=w.HANDLE
   self.k.SetInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD];self.k.SetInformationJobObject.restype=w.BOOL
   self.k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE];self.k.AssignProcessToJobObject.restype=w.BOOL
   self.k.QueryInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD,ctypes.c_void_p];self.k.QueryInformationJobObject.restype=w.BOOL
   self.k.TerminateJobObject.argtypes=[w.HANDLE,w.UINT];self.k.TerminateJobObject.restype=w.BOOL
   self.k.CloseHandle.argtypes=[w.HANDLE];self.k.CloseHandle.restype=w.BOOL
   self.k.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];self.k.OpenProcess.restype=w.HANDLE
   self.k.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD];self.k.WaitForSingleObject.restype=w.DWORD
   self.handle=self.k.CreateJobObjectW(None,None)
   if not self.handle:raise ctypes.WinError(ctypes.get_last_error())
   info=Extended();info.BasicLimitInformation.LimitFlags=0x2000
   if not self.k.SetInformationJobObject(self.handle,9,ctypes.byref(info),ctypes.sizeof(info)):self.close();raise ctypes.WinError(ctypes.get_last_error())
 def options(self):
  import subprocess
  return {'creationflags':subprocess.CREATE_NO_WINDOW|0x4} if os.name=='nt' else ({} if self.inherit_group else {'start_new_session':True})
 def attach(self,p):
  self.pid=p.pid
  if os.name=='nt':
   import psutil
   if not self.k.AssignProcessToJobObject(self.handle,int(p._handle)):raise self.ct.WinError(self.ct.get_last_error())
   psutil.Process(p.pid).resume()
 def active(self):
  if os.name=='nt':
   info=self.Accounting()
   if not self.k.QueryInformationJobObject(self.handle,1,self.ct.byref(info),self.ct.sizeof(info),None):raise self.ct.WinError(self.ct.get_last_error())
   return info.ActiveProcesses
  return 0
 def _member_ids(self):
  # JobObjectBasicProcessIdList includes nested-job descendants as well.
  from ctypes import wintypes as w
  capacity=16
  while True:
   class Members(self.ct.Structure):
    _fields_=[('assigned',w.DWORD),('count',w.DWORD),('pids',self.ct.c_size_t*capacity)]
   info=Members()
   ok=self.k.QueryInformationJobObject(self.handle,3,self.ct.byref(info),self.ct.sizeof(info),None)
   error=self.ct.get_last_error()
   if ok and info.count==info.assigned:return list(info.pids[:info.count])
   if not ok and error!=234:raise self.ct.WinError(error)
   capacity=max(capacity*2,info.assigned)
 def _capture_stopped_members(self,handles,deadline):
  import psutil
  # Freeze observed members before taking another census. Once no new member
  # remains, no running member can create a child between census and terminate.
  while True:
   added=False
   for pid in self._member_ids():
    if pid in handles:continue
    handle=self.k.OpenProcess(0x100000|0x1000,False,pid) # SYNCHRONIZE | QUERY_LIMITED_INFORMATION
    if not handle:
     error=self.ct.get_last_error()
     if error==87:continue # exited before its handle could be opened
     raise self.ct.WinError(error)
    handles[pid]=handle;added=True
    if self.k.WaitForSingleObject(handle,0)==0:continue
    try:psutil.Process(pid).suspend()
    except (psutil.NoSuchProcess,psutil.AccessDenied):
     # An exiting process may reject suspension before its handle is signaled.
     grace=min(100,max(0,int((deadline-time.monotonic())*1000)))
     if self.k.WaitForSingleObject(handle,grace)!=0:raise
   if not added and all(pid in handles for pid in self._member_ids()):return
   if time.monotonic()>=deadline:raise RuntimeError('Could not stop worker descendants before termination')
 def terminate(self):
  if os.name=='nt' and self.handle:
   handles={};until=time.monotonic()+10
   try:
    try:self._capture_stopped_members(handles,until)
    finally:
     if not self.k.TerminateJobObject(self.handle,1):raise self.ct.WinError(self.ct.get_last_error())
    # TerminateJobObject initiates asynchronous TerminateProcess operations.
    # Accounting.ActiveProcesses alone is not a descendant-exit barrier.
    for handle in handles.values():
     milliseconds=max(0,int((until-time.monotonic())*1000))
     status=self.k.WaitForSingleObject(handle,milliseconds)
     if status==258:raise RuntimeError('Worker descendant termination did not finish; result withheld')
     if status!=0:raise self.ct.WinError(self.ct.get_last_error())
   finally:
    for handle in handles.values():self.k.CloseHandle(handle)
   while self.active():
    if time.monotonic()>until:raise RuntimeError('Worker descendants did not terminate; result withheld')
    time.sleep(.02)
  elif self.pid:
   if self.inherit_group:
    import psutil
    try:
     process=psutil.Process(self.pid);children=process.children(recursive=True)
     for child in reversed(children):
      try:child.kill()
      except psutil.NoSuchProcess:pass
     process.kill();psutil.wait_procs(children+[process],timeout=10)
    except psutil.NoSuchProcess:pass
    return
   try:os.killpg(self.pid,signal.SIGKILL)
   except ProcessLookupError:pass
 def close(self):
  if self.handle:self.k.CloseHandle(self.handle);self.handle=None
