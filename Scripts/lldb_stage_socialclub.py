"""Apply a verified staged test DLL using public POSIX calls in our idle app.

Called only from public LLDB attached to our development-signed host before
Wine starts. Atomic rename retains app ownership; no game-memory patching.
"""
import json
from pathlib import Path
import re
import time
import lldb


def apply(debugger, output, expected_bytes=1708544):
    target = debugger.GetSelectedTarget()
    process = target.GetProcess()
    record = {'status': 'FAILED', 'scope': 'Native app-owned file staging before Wine',
              'gameplayVerified': False, 'processIdentifier': process.GetProcessID()}
    try:
        if not isinstance(expected_bytes, int) or not 0 < expected_bytes <= 8 * 1024 * 1024:
            raise RuntimeError('Unexpected staged DLL size')
        deadline = time.monotonic() + 60
        while process.GetState() in (lldb.eStateAttaching, lldb.eStateConnected, lldb.eStateLaunching) and time.monotonic() < deadline:
            time.sleep(0.1)
        if process.GetState() == lldb.eStateRunning:
            process.Stop()
            while process.GetState() == lldb.eStateRunning and time.monotonic() < deadline:
                time.sleep(0.1)
        if process.GetState() != lldb.eStateStopped:
            raise RuntimeError('Host must be stopped before staging')
        options = lldb.SBExpressionOptions()
        options.SetLanguage(lldb.eLanguageTypeC)
        options.SetTimeoutInMicroSeconds(15000000)
        options.SetIgnoreBreakpoints(True)
        options.SetTryAllThreads(False)
        expression = r'''
int open(const char *, int, ...);
long read(int, void *, unsigned long);
long write(int, const void *, unsigned long);
int close(int);
int fsync(int);
int rename(const char *, const char *);
int unlink(const char *);
char *getenv(const char *);
int snprintf(char *, unsigned long, const char *, ...);
int *__error(void);
({
    char source[1024], destination[1024], temporary[1024], buffer[32768];
    char *home = getenv("HOME");
    long result = -1000;
    int input = -1, output = -1, owns_temporary = 0;
    long total = 0;
    if (home &&
        snprintf(source, sizeof(source), "%s/Documents/Incoming/socialclub-compat-test.dll", home) < sizeof(source) &&
        snprintf(destination, sizeof(destination), "%s/Documents/wine-probe/writable-game/game/socialclub.dll", home) < sizeof(destination) &&
        snprintf(temporary, sizeof(temporary), "%s/Documents/wine-probe/writable-game/game/.socialclub-pcg-b178453e.tmp", home) < sizeof(temporary)) {
        input = open(source, 0);
        if (input < 0) result = -2000 - *__error();
        else {
            output = open(temporary, 1 | 0x200 | 0x800, 0600);
            if (output < 0) result = -3000 - *__error();
            else {
                owns_temporary = 1;
                result = 0;
                for (;;) {
                    long count = read(input, buffer, sizeof(buffer));
                    if (count < 0 && *__error() == 4) continue;
                    if (count < 0) { result = -4000 - *__error(); break; }
                    if (!count) break;
                    long offset = 0;
                    while (offset < count) {
                        long written = write(output, buffer + offset, (unsigned long)(count - offset));
                        if (written < 0 && *__error() == 4) continue;
                        if (written <= 0) { result = -5000 - *__error(); break; }
                        offset += written;
                    }
                    if (result < 0) break;
                    total += count;
                    if (total > 1708544) { result = -6000; break; }
                }
                if (result == 0 && total != 1708544) result = -7000;
                if (result == 0 && fsync(output)) result = -8000 - *__error();
                if (close(output) && result == 0) result = -9000 - *__error();
                output = -1;
                if (result == 0 && rename(temporary, destination)) result = -10000 - *__error();
                if (result == 0) { owns_temporary = 0; result = total; }
            }
        }
    }
    if (input >= 0) close(input);
    if (output >= 0) close(output);
    if (owns_temporary) unlink(temporary);
    result;
})
'''
        expression = expression.replace('1708544', str(expected_bytes))
        # Avoid LLDB binding common local names to unrelated dyld symbols.
        for name in ('source', 'destination', 'temporary', 'buffer', 'home',
                     'result', 'input', 'output', 'owns_temporary', 'total',
                     'count', 'offset', 'written'):
            expression = re.sub(r'\b' + name + r'\b', 'pcg_stage_' + name, expression)
        value = target.EvaluateExpression(expression, options)
        if value.GetError().Fail():
            raise RuntimeError(str(value.GetError()))
        result = value.GetValueAsSigned(-1)
        record['result'] = result
        if result != expected_bytes:
            raise RuntimeError('Native staging returned ' + str(result))
        record['status'] = 'APPLIED_PENDING_USB_HASH_VERIFICATION'
    except Exception as error:
        record['error'] = str(error)
    finally:
        Path(output).write_text(json.dumps(record, indent=2) + '\n')
        if process.GetState() == lldb.eStateStopped:
            process.Detach()
    print(json.dumps(record))
