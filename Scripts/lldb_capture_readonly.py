"""Read thread backtraces of our development-signed app, then detach.

No target expressions, code, memory writes, register changes or JIT setup.
"""
from pathlib import Path
import json
import time
import lldb


def capture(debugger, destination):
    report = {'readOnlyDebuggerObservation':True,'threads':[],'captureCompleted':False}
    process = None
    try:
        for _ in range(200):
            process = debugger.GetSelectedTarget().GetProcess()
            if process.IsValid() and process.GetState() == lldb.eStateStopped:break
            time.sleep(.1)
        if process is None or process.GetState() != lldb.eStateStopped:raise RuntimeError('Attach did not produce a stopped process')
        report['processID'] = process.GetProcessID()
        for thread in process:
            frames = []
            for frame in list(thread)[:40]:
                frames.append({'pc':hex(frame.GetPC()),'symbol':frame.GetDisplayFunctionName(),
                               'module':str(frame.GetModule().GetFileSpec())})
            report['threads'].append({'id':thread.GetThreadID(),'name':thread.GetName(),'frames':frames})
        report['captureCompleted'] = True
    finally:
        if process and process.IsValid() and process.GetState() not in (lldb.eStateDetached,lldb.eStateExited):
            report['detach'] = str(process.Detach())
        Path(destination).write_text(json.dumps(report,indent=2)+'\n')
