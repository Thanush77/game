#!/usr/bin/env python3
"""Verify the real app handoff stops a child after publishing release status."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TEST = r'''
#include <assert.h>
#include <stdio.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include "WineIOSDebuggerHandoff.h"
struct controls { volatile int requested, completed, result, calls; };
static struct controls *shared;
static int release(void) { ++shared->calls; return shared->result; }
static void run_case(int result) {
    *shared = (struct controls){.requested = 1, .result = result};
    pid_t child = fork();
    assert(child >= 0);
    if (!child) {
        assert(pc_wine_debugger_handoff(&shared->requested, &shared->completed,
                                       &shared->result, release) == 1);
        assert(pc_wine_debugger_handoff(&shared->requested, &shared->completed,
                                       &shared->result, release) == 0);
        _exit(shared->calls == 1 ? 0 : 2);
    }
    int status;
    assert(waitpid(child, &status, WUNTRACED) == child);
    assert(WIFSTOPPED(status) && WSTOPSIG(status) == SIGSTOP);
    assert(shared->requested == 0 && shared->completed == 1);
    assert(shared->result == result && shared->calls == 1);
    assert(kill(child, SIGCONT) == 0);
    assert(waitpid(child, &status, 0) == child);
    assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
}
int main(void) {
    shared = mmap(NULL, sizeof(*shared), PROT_READ | PROT_WRITE,
                  MAP_ANON | MAP_SHARED, -1, 0);
    assert(shared != MAP_FAILED);
    assert(pc_wine_debugger_handoff(&shared->requested, &shared->completed,
                                   &shared->result, release) == 0);
    assert(shared->calls == 0 && shared->completed == 0);
    run_case(0); run_case(4); run_case(-1);
    assert(munmap(shared, sizeof(*shared)) == 0);
    puts("Debugger handoff: real SIGSTOP, publication, resume, errors and one-shot release passed");
}
'''
with tempfile.TemporaryDirectory(prefix='wine-debugger-handoff-') as temporary:
    source = Path(temporary) / 'test.c'
    binary = Path(temporary) / 'test'
    source.write_text(TEST)
    subprocess.run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-I', str(ROOT / 'ThirdParty/Compat'),
                    str(source), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, timeout=20)
