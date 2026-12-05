#!/usr/bin/env python3
"""Exercise the iOS wineserver signal function using real Darwin pthreads."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / 'ThirdParty/downloads/madeira/build/wineserver/mach_ios.c').read_text()
start = source.index('int send_thread_signal(')
end = source.index('\n#ifdef WINE_IOS\n/* iOS cross-thread context capture', start)
harness = r'''
#include <assert.h>
#include <errno.h>
#include <mach/mach.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdio.h>
#include <unistd.h>
#define WINE_IOS 1
struct thread { int unix_pid, unix_tid; unsigned id; };
static int debug_level;
static atomic_int ready, finished;
static volatile sig_atomic_t received;
static void handler(int sig) { received = sig; }
static void *worker(void *unused) {
    sigset_t mask;
    (void)unused;
    sigemptyset(&mask); sigaddset(&mask, SIGUSR1);
    assert(pthread_sigmask(SIG_UNBLOCK, &mask, NULL) == 0);
    atomic_store(&ready, 1);
    while (!atomic_load(&finished)) usleep(1000);
    return NULL;
}
'''
cases = r'''
int main(void) {
    pthread_t native;
    struct sigaction action = {0};
    struct thread target = {0};
    action.sa_handler = handler;
    sigemptyset(&action.sa_mask);
    assert(sigaction(SIGUSR1, &action, NULL) == 0);
    assert(pthread_create(&native, NULL, worker, NULL) == 0);
    while (!atomic_load(&ready)) usleep(1000);
    target.unix_pid = getpid();
    target.unix_tid = pthread_mach_thread_np(native);
    target.id = 1;
    assert(send_thread_signal(&target, 0));
    assert(send_thread_signal(&target, SIGUSR1));
    for (unsigned i = 0; i < 1000 && !received; ++i) usleep(1000);
    assert(received == SIGUSR1);
    assert(!send_thread_signal(&target, NSIG));
    assert(errno == EINVAL && target.unix_pid == getpid());
    target.unix_pid = getpid() + 1;
    assert(!send_thread_signal(&target, SIGUSR1));
    target.unix_pid = getpid(); target.unix_tid = -1;
    assert(!send_thread_signal(&target, SIGUSR1));
    target.unix_tid = MACH_PORT_NULL;
    assert(!send_thread_signal(&target, SIGUSR1));
    assert(errno == ESRCH && target.unix_pid == -1 && target.unix_tid == -1);
    atomic_store(&finished, 1);
    assert(pthread_join(native, NULL) == 0);
    puts("Wineserver signal checks passed: real cross-thread delivery, existence, invalid signal, foreign process, unknown thread");
}
'''
with tempfile.TemporaryDirectory(prefix='wine-thread-signal-') as tmp:
    cfile, executable = Path(tmp) / 'test.c', Path(tmp) / 'test'
    cfile.write_text(harness + source[start:end] + cases)
    subprocess.run(['xcrun', 'clang', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', str(cfile), '-o', str(executable)], check=True)
    subprocess.run([str(executable)], check=True, timeout=10)
