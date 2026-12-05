#!/usr/bin/env python3
"""Exercise the actual Wine message-wait helper against deterministic NT wakes."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / 'ThirdParty/downloads/madeira/build/win32u-unix/message_ios.c'
text = source.read_text()
start = text.index('static DWORD wait_message_objects(')
end = text.index('/* wait for message or signaled handle */', start)
helper = text[start:end]
harness = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
typedef uint32_t DWORD;
typedef int BOOL;
typedef uintptr_t HANDLE;
typedef int WAIT_TYPE;
typedef struct { int64_t QuadPart; } LARGE_INTEGER;
#define QS_ALLINPUT 0x4ff
#define WAIT_TIMEOUT 258u
static DWORD returns[16];
static unsigned waits, polls, nreturns;
static int64_t clock_value;
static BOOL has_message, observed_alertable;
static WAIT_TYPE observed_type;
static DWORD observed_wake, observed_changed;
static DWORD NtWaitForMultipleObjects(DWORD n, const HANDLE *h, WAIT_TYPE t,
                                     BOOL a, const LARGE_INTEGER *deadline) {
    (void)n; (void)h; (void)deadline;
    assert(waits < nreturns); /* Detect the old infinite retry immediately. */
    observed_alertable = a; observed_type = t;
    clock_value += 10;
    return returns[waits++];
}
static BOOL process_driver_events(DWORD events, DWORD wake, DWORD changed) {
    assert(events == QS_ALLINPUT);
    observed_wake = wake; observed_changed = changed; polls++;
    return has_message;
}
static void NtQuerySystemTime(LARGE_INTEGER *now) { now->QuadPart = clock_value; }
'''
cases = r'''
static void reset(void) {
    waits = polls = 0; clock_value = 0; has_message = 0; nreturns = 16;
    for (unsigned i=0;i<16;i++) returns[i]=2; /* Last handle = empty queue. */
}
int main(void) {
    HANDLE handles[3]={1,2,3}; LARGE_INTEGER deadline={25};
    reset(); nreturns=3;
    assert(wait_message_objects(3,handles,0,0,&deadline,3,4)==WAIT_TIMEOUT);
    assert(waits==3 && polls==3 && observed_wake==3 && observed_changed==4);
    reset(); deadline.QuadPart=0; nreturns=1;
    assert(wait_message_objects(3,handles,0,0,&deadline,0,0)==WAIT_TIMEOUT);
    reset(); deadline.QuadPart=10; nreturns=1;
    assert(wait_message_objects(3,handles,0,0,&deadline,0,0)==WAIT_TIMEOUT);
    reset(); returns[0]=0; deadline.QuadPart=0;
    assert(wait_message_objects(3,handles,0,0,&deadline,0,0)==0 && polls==0);
    reset(); has_message=1;
    assert(wait_message_objects(3,handles,0,0,&deadline,1,1)==2 && polls==1);
    reset(); returns[2]=1;
    assert(wait_message_objects(3,handles,0,0,NULL,0,0)==1 && waits==3);
    reset(); returns[0]=0xc0000008u;
    assert(wait_message_objects(3,handles,0,0,NULL,0,0)==0xc0000008u && polls==0);
    reset(); returns[0]=0xc0;
    assert(wait_message_objects(3,handles,0,1,NULL,0,0)==0xc0 && observed_alertable==1);
    reset(); returns[0]=WAIT_TIMEOUT;
    assert(wait_message_objects(0,NULL,0,0,&deadline,0,0)==WAIT_TIMEOUT && polls==0);
    reset(); returns[0]=0;
    assert(wait_message_objects(3,handles,1,0,NULL,0,0)==0 && observed_type==1);
    puts("10 message-wait scenarios passed: deadlines, spurious wakes, real signals, APC, errors, WaitAll");
}
'''
with tempfile.TemporaryDirectory(prefix='wine-message-timeout-') as tmp:
    cfile, executable = Path(tmp)/'test.c', Path(tmp)/'test'
    cfile.write_text(harness + helper + cases)
    subprocess.run(['xcrun','clang','-Wall','-Wextra','-Werror',
                    '-fsanitize=address,undefined',str(cfile),'-o',str(executable)],check=True)
    subprocess.run([str(executable)],check=True)
