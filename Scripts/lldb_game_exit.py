"""Bounded debugger observation of native process termination, never a gameplay verdict."""
from datetime import datetime, timezone
import json
from pathlib import Path
import time
import lldb


def capture(debugger, destination, seconds=45):
    target = debugger.GetSelectedTarget()
    process = target.GetProcess()
    if process.GetState() != lldb.eStateStopped:
        raise RuntimeError('Diagnostic requires a stopped process with its executable pool prepared.')
    path = Path(destination)
    record = {'schemaVersion': 1, 'debuggerAttachedDuringRun': True,
              'gameplayVerified': False, 'captureCompleted': False,
              'startedAtUTC': datetime.now(timezone.utc).isoformat(),
              'processIdentifier': process.GetProcessID(), 'startupProtocolFailures': []}
    breakpoints = [target.BreakpointCreateByName(name) for name in
                   ('exit', '_exit', 'abort', 'task_terminate', '__abort_with_payload')]
    record['breakpoints'] = [{'id': b.GetID(), 'locations': b.GetNumLocations()} for b in breakpoints]
    # Wine uses signals for guest exceptions; let its existing handlers run.
    signals = process.GetUnixSignals()
    for name in ('SIGSEGV', 'SIGBUS', 'SIGILL', 'SIGUSR1', 'SIGUSR2', 'SIGALRM', 'SIGCHLD', 'SIGWINCH'):
        number = signals.GetSignalNumberFromName(name)
        signals.SetShouldStop(number, False)
        signals.SetShouldNotify(number, False)
        signals.SetShouldSuppress(number, False)
    path.write_text(json.dumps(record, indent=2) + '\n')
    debugger.SetAsync(True)
    try:
        error = process.Continue()
        if error.Fail():
            raise RuntimeError(str(error))
        deadline = time.monotonic() + seconds
        time.sleep(0.25)
        while time.monotonic() < deadline:
            state = process.GetState()
            if state == lldb.eStateStopped and len(record['startupProtocolFailures']) < 16:
                # The runtime's trap_handler implements this exact optional
                # page-zero request as failure (x0=0; PC+=4) when detached.
                # Preserve that result for this known host handshake only;
                # no guest instruction or other exception is skipped.
                protocol = None
                for thread in process:
                    if thread.GetStopReason() != lldb.eStopReasonException:
                        continue
                    frame = thread.GetFrameAtIndex(0)
                    if frame.GetFunctionName() != 'init_syscall_frame':
                        continue
                    error = lldb.SBError()
                    instruction = process.ReadMemory(frame.GetPC(), 4, error)
                    if error.Success() and instruction == bytes.fromhex('a0013ed4') and frame.FindRegister('x16').GetValueAsUnsigned() == 3:
                        protocol = frame
                        break
                if protocol:
                    pc = protocol.GetPC()
                    if not protocol.FindRegister('x0').SetValueFromCString('0') or not protocol.SetPC(pc + 4):
                        raise RuntimeError('Cannot deliver failure for optional Wine startup protocol')
                    record['startupProtocolFailures'].append({'pc': hex(pc), 'request': 3, 'result': 0})
                    path.write_text(json.dumps(record, indent=2) + '\n')
                    error = process.Continue()
                    if error.Fail():
                        raise RuntimeError(str(error))
                    time.sleep(0.1)
                    continue
            if state in (lldb.eStateStopped, lldb.eStateCrashed, lldb.eStateExited, lldb.eStateDetached):
                break
            time.sleep(0.25)
        else:
            record['timedOut'] = True
            process.Stop()
            for _ in range(40):
                if process.GetState() == lldb.eStateStopped:
                    break
                time.sleep(0.25)
        state = process.GetState()
        record['state'] = lldb.SBDebugger.StateAsCString(state)
        record['exitStatus'] = process.GetExitStatus() if state == lldb.eStateExited else None
        record['exitDescription'] = process.GetExitDescription()
        record['threads'] = []
        if state in (lldb.eStateStopped, lldb.eStateCrashed):
            for thread in process:
                frames = []
                for frame in list(thread)[:24]:
                    frames.append({'pc': hex(frame.GetPC()), 'symbol': frame.GetDisplayFunctionName(),
                                   'module': str(frame.GetModule().GetFileSpec())})
                top = thread.GetFrameAtIndex(0)
                record['threads'].append({'id': thread.GetThreadID(),
                    'stopReason': thread.GetStopReason(), 'description': thread.GetStopDescription(1024),
                    'frames': frames,
                    'registers': {r: top.FindRegister(r).GetValue() for r in ('pc', 'lr', 'x0', 'x1', 'x2', 'x3')}})
        record['captureCompleted'] = True
    finally:
        for breakpoint in breakpoints:
            target.BreakpointDelete(breakpoint.GetID())
        if process.GetState() not in (lldb.eStateExited, lldb.eStateDetached):
            record['detachError'] = str(process.Detach())
        record['finishedAtUTC'] = datetime.now(timezone.utc).isoformat()
        path.write_text(json.dumps(record, indent=2) + '\n')
