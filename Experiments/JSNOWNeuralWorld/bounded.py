"""Supervise only a newly created child process group; preserve budget evidence."""
import json
import os
from pathlib import Path
import signal
import subprocess
import time


class BudgetExceeded(RuntimeError): pass


def supervise(command, output, seconds=1800, rss_bytes=2*1024**3, disk_bytes=1024**3):
    output = Path(output).resolve()
    if not output.is_dir() or min(seconds, rss_bytes, disk_bytes) <= 0:
        raise ValueError('Existing isolated output and positive budgets required')
    env = dict(os.environ, OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2')
    start = time.monotonic(); peak = 0; stopped = None
    def disk_size():
        total = 0
        for directory, dirs, files in os.walk(output, followlinks=False):
            dirs[:] = [n for n in dirs if not (Path(directory)/n).is_symlink()]
            for n in files:
                p = Path(directory)/n
                try:
                    if not p.is_symlink(): total += p.stat().st_size
                except FileNotFoundError: pass  # An atomic writer replaced a temporary name.
        return total
    def members(pgid):
        text = subprocess.check_output(['ps', '-axo', 'pgid=,pid=,state=,rss='], text=True)
        result = []
        for line in text.splitlines():
            fields = line.split()
            if len(fields) == 4 and int(fields[0]) == pgid and not fields[2].startswith('Z'):
                result.append((int(fields[1]), int(fields[3])*1024))
        return result
    with (output/'child.stdout').open('w') as so, (output/'child.stderr').open('w') as se:
        proc = subprocess.Popen(command, cwd=output, env=env, stdout=so, stderr=se, start_new_session=True)
        try:
            while True:
                peak = max(peak, sum(rss for _, rss in members(proc.pid)))
                elapsed = time.monotonic()-start
                size = disk_size()
                if elapsed > seconds: stopped = 'wall-time limit'
                elif peak > rss_bytes: stopped = 'process-group RSS limit'
                elif size > disk_bytes: stopped = 'artifact disk limit'
                if stopped: break
                if proc.poll() is not None:
                    if any(pid != proc.pid for pid, _ in members(proc.pid)):
                        stopped = 'leader exited with live descendants'
                    break
                time.sleep(0.2)
        except BaseException as e:
            stopped = 'supervisor error: '+type(e).__name__+': '+str(e)
            raise
        finally:
            # The group is ours even if its leader has exited. Waiting for just
            # the leader would miss grandchildren that ignore SIGTERM.
            proc.poll()  # Reap an exited leader before signaling a possibly empty group.
            def send(sig):
                if not members(proc.pid): return
                try: os.killpg(proc.pid, sig)
                except (ProcessLookupError, PermissionError):
                    if members(proc.pid): raise
            send(signal.SIGTERM)
            deadline = time.monotonic()+2
            while members(proc.pid) and time.monotonic() < deadline: time.sleep(.05)
            if members(proc.pid):
                send(signal.SIGKILL)
            proc.wait()
            result = {'status': 'BUDGET_STOP' if stopped else ('COMPLETED_WITHIN_BUDGET' if proc.returncode == 0 else 'CHILD_FAILED'),
                      'returnCode': proc.returncode, 'stopReason': stopped, 'wallSeconds': time.monotonic()-start,
                      'sampledPeakGroupRSSBytes': peak, 'artifactBytesBeforeSupervisorReceipt': disk_size(),
                      'sampleIntervalSeconds': 0.2, 'command': list(command),
                      'limits': {'wallSeconds': seconds, 'groupRSSBytes': rss_bytes, 'artifactBytes': disk_bytes},
                      'limitMethod': 'sampled watchdog; short-lived allocation/write overshoot is possible'}
            (output/'supervisor.json').write_text(json.dumps(result, indent=2)+'\n')
    if stopped == 'leader exited with live descendants': raise ChildProcessError(stopped)
    if stopped: raise BudgetExceeded(stopped)
    return result
