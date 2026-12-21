# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Matheus Potsclam Barro
"""Own the complete Windows subprocess tree, including silent grandchildren."""
import ctypes
from ctypes import wintypes as w
class IO(ctypes.Structure):_fields_=[(x,ctypes.c_ulonglong) for x in ('read','write','other','readbytes','writebytes','otherbytes')]
class Basic(ctypes.Structure):
    _fields_=[('process_time',ctypes.c_longlong),('job_time',ctypes.c_longlong),('flags',w.DWORD),('minwork',ctypes.c_size_t),('maxwork',ctypes.c_size_t),('active',w.DWORD),('affinity',ctypes.c_size_t),('priority',w.DWORD),('scheduling',w.DWORD)]
class Limits(ctypes.Structure):_fields_=[('basic',Basic),('io',IO),('process_memory',ctypes.c_size_t),('job_memory',ctypes.c_size_t),('peak_process',ctypes.c_size_t),('peak_job',ctypes.c_size_t)]
k=ctypes.WinDLL('kernel32',use_last_error=True)
k.CreateJobObjectW.argtypes=[ctypes.c_void_p,w.LPCWSTR];k.CreateJobObjectW.restype=w.HANDLE
k.SetInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD];k.SetInformationJobObject.restype=w.BOOL
k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE];k.AssignProcessToJobObject.restype=w.BOOL
k.TerminateJobObject.argtypes=[w.HANDLE,w.UINT];k.TerminateJobObject.restype=w.BOOL
k.CloseHandle.argtypes=[w.HANDLE];k.CloseHandle.restype=w.BOOL
n=ctypes.WinDLL('ntdll');n.NtResumeProcess.argtypes=[w.HANDLE];n.NtResumeProcess.restype=ctypes.c_long
class ProcessTree:
    def __init__(self):
        self.handle=k.CreateJobObjectW(None,None)
        if not self.handle:raise ctypes.WinError(ctypes.get_last_error())
        limits=Limits();limits.basic.flags=0x2000
        if not k.SetInformationJobObject(self.handle,9,ctypes.byref(limits),ctypes.sizeof(limits)):self.close();raise ctypes.WinError(ctypes.get_last_error())
    def attach_resume(self,process):
        if not k.AssignProcessToJobObject(self.handle,w.HANDLE(int(process._handle))):raise ctypes.WinError(ctypes.get_last_error())
        if n.NtResumeProcess(w.HANDLE(int(process._handle)))!=0:raise RuntimeError('Não foi possível iniciar o processo supervisionado.')
    def terminate(self):
        if self.handle and not k.TerminateJobObject(self.handle,1):raise ctypes.WinError(ctypes.get_last_error())
    def close(self):
        if self.handle:k.CloseHandle(self.handle);self.handle=None
